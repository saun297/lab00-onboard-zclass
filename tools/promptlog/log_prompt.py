#!/usr/bin/env python3
"""Hook ghi lại prompt sinh viên gửi cho Claude Code, Gemini CLI hoặc Codex CLI.

Chỉ dùng thư viện chuẩn Python; luôn trả JSON hợp lệ `{}` ra stdout để không chặn Agent.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path

if __package__:
    from . import sync_client
else:
    _THIS_DIR = str(Path(__file__).resolve().parent)
    if _THIS_DIR not in sys.path:
        sys.path.insert(0, _THIS_DIR)
    import sync_client  # type: ignore[no-redef]

SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bzst_live_[A-Za-z0-9_\-]{16,}"), "[REDACTED_ZCLASS_KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{25,}\b"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"\b(?:Bearer\s+)[A-Za-z0-9._\-]{20,}\b"), "Bearer [REDACTED_TOKEN]"),
    (
        re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"]?(?!\[REDACTED(?:_[A-Z_]+)?\])[^\s'\"]{8,}"),
        r"\1=[REDACTED]",
    ),
]


def _find_repo_root() -> Path:
    override = os.environ.get("ONBOARD_REPO_ROOT", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    script_root = Path(__file__).resolve().parents[2]
    if (script_root / "AGENTS.md").is_file():
        return script_root
    return Path.cwd().resolve()


def _should_skip_sync() -> bool:
    return os.environ.get("ZCLASS_SKIP_SYNC", "").strip().lower() in {"1", "true", "yes"}


def _redact(text: str) -> str:
    out = text
    for pat, repl in SECRET_PATTERNS:
        out = pat.sub(repl, out)
    return out


def _detect_lab(repo_root: Path, cwd_str: str | None) -> str:
    current_file = repo_root / ".lab" / "current"
    if current_file.is_file():
        val = current_file.read_text(encoding="utf-8").strip()
        if val:
            return val
    check_path = Path(cwd_str) if cwd_str else Path.cwd()
    parts = check_path.resolve().parts
    for i, part in enumerate(parts):
        if part == "labs" and i + 1 < len(parts):
            return parts[i + 1].split("_", 1)[0]
    return "lab00"


def _last_hash(jsonl_path: Path) -> str:
    if not jsonl_path.is_file():
        return "GENESIS"
    last_line = ""
    with jsonl_path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.strip():
                last_line = line.strip()
    if not last_line:
        return "GENESIS"
    try:
        obj = json.loads(last_line)
        return str(obj.get("hash") or "GENESIS")
    except json.JSONDecodeError:
        return "GENESIS"


def _compute_hash(record_without_hash: dict[str, object]) -> str:
    canonical = json.dumps(record_without_hash, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _infer_provider(model_name: str, tool: str) -> str:
    lowered = model_name.strip().lower()
    if "claude" in lowered or "anthropic" in lowered or "sonnet" in lowered or "opus" in lowered or "haiku" in lowered:
        return "anthropic"
    if "gemini" in lowered or "google" in lowered:
        return "google"
    if "gpt" in lowered or "codex" in lowered or "openai" in lowered or re.match(r"^o[134]\b", lowered):
        return "openai"
    if "deepseek" in lowered:
        return "deepseek"
    if "qwen" in lowered:
        return "alibaba"
    if "mistral" in lowered:
        return "mistral"
    if "llama" in lowered:
        return "meta"
    tool_map = {"claude": "anthropic", "codex": "openai", "gemini": "google"}
    return tool_map.get(tool.strip().lower(), tool.strip().lower() or "unknown")


def _detect_model(
    payload: dict[str, object],
    tool: str = "",
    cli_model: str | None = None,
    cli_provider: str | None = None,
) -> str:
    raw_model = (cli_model or "").strip()
    if not raw_model:
        for key in ("model", "model_name", "agent_model", "modelId", "modelName"):
            val = str(payload.get(key) or "").strip()
            if val:
                raw_model = val
                break
        if raw_model.lower() == "auto":
            raw_model = "google - antigravity-auto"
    if not raw_model:
        for env_key in (
            "AGENT_MODEL",
            "ANTHROPIC_MODEL",
            "CLAUDE_MODEL",
            "OPENAI_MODEL",
            "CODEX_MODEL",
            "GEMINI_MODEL",
        ):
            val = os.environ.get(env_key, "").strip()
            if val:
                raw_model = val
                break

    raw_provider = (cli_provider or "").strip()
    if not raw_provider:
        for key in ("provider", "model_provider"):
            val = str(payload.get(key) or "").strip()
            if val:
                raw_provider = val
                break
    if not raw_provider:
        for env_key in ("AGENT_PROVIDER", "MODEL_PROVIDER"):
            val = os.environ.get(env_key, "").strip()
            if val:
                raw_provider = val
                break

    if not raw_model:
        provider = raw_provider or _infer_provider("", tool)
        return f"{provider} - unknown"[:256]

    if " - " in raw_model:
        return raw_model[:256]
    if "/" in raw_model and not raw_provider:
        prov_part, model_part = raw_model.split("/", 1)
        if prov_part.strip() and model_part.strip():
            return f"{prov_part.strip()} - {model_part.strip()}"[:256]

    provider = raw_provider or _infer_provider(raw_model, tool)
    return f"{provider} - {raw_model}"[:256]


def _summarize_response(text: str, max_chars: int = 240) -> str:
    cleaned = re.sub(r"```[\s\S]*?```", " ", text.replace("\x00", ""))
    lines: list[str] = []
    for raw_line in cleaned.splitlines():
        line = re.sub(r"^#{1,6}\s*", "", raw_line.strip())
        line = re.sub(r"^[-*•]\s+", "", line)
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            lines.append(line)
        if len(lines) >= 2:
            break
    summary = "\n".join(lines).strip()
    if len(summary) > max_chars:
        summary = summary[: max_chars - 1].rstrip() + "…"
    return _redact(summary).replace("\x00", "") if summary else ""


def _extract_assistant_response(payload: dict[str, object]) -> str:
    for key in (
        "last_assistant_message",
        "prompt_response",
        "response",
        "assistant_message",
        "output",
        "content",
    ):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()

    transcript_raw = str(payload.get("transcript_path") or payload.get("transcriptPath") or "").strip()
    if transcript_raw:
        transcript_path = Path(transcript_raw)
        if transcript_path.is_file():
            try:
                for raw_line in reversed(
                    transcript_path.read_text(encoding="utf-8", errors="replace").splitlines()[-50:]
                ):
                    if not raw_line.strip():
                        continue
                    try:
                        obj = json.loads(raw_line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(obj, dict):
                        continue
                    role = obj.get("role") or obj.get("type") or obj.get("source") or (
                        obj.get("message", {}).get("role")
                        if isinstance(obj.get("message"), dict)
                        else None
                    )
                    if str(role).lower() not in {"assistant", "model", "agent", "planner_response"}:
                        continue
                    content = obj.get("content") or obj.get("text") or obj.get("response") or (
                        obj.get("message", {}).get("content")
                        if isinstance(obj.get("message"), dict)
                        else None
                    )
                    if isinstance(content, str) and content.strip():
                        return content.strip()
                    if isinstance(content, list):
                        parts = [
                            str(p.get("text") or "")
                            for p in content
                            if isinstance(p, dict) and p.get("type") == "text"
                        ]
                        joined = "\n".join(p for p in parts if p.strip()).strip()
                        if joined:
                            return joined
            except Exception:
                pass
    return ""


def _load_summaries(lab_prompts_dir: Path) -> dict[str, str]:
    summary_file = lab_prompts_dir / "_summaries.json"
    if not summary_file.is_file():
        return {}
    try:
        data = json.loads(summary_file.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items() if str(v).strip()}
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _save_summary_local(lab_prompts_dir: Path, prompt_hash: str, summary_text: str) -> None:
    lab_prompts_dir.mkdir(parents=True, exist_ok=True)
    summaries = _load_summaries(lab_prompts_dir)
    summaries[prompt_hash] = summary_text
    (lab_prompts_dir / "_summaries.json").write_text(
        json.dumps(summaries, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _render_markdown(lab_prompts_dir: Path) -> None:
    entries: list[dict[str, object]] = []
    for f in sorted(lab_prompts_dir.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    summaries = _load_summaries(lab_prompts_dir)
    lines = [
        f"# Lịch sử Prompt — {lab_prompts_dir.name}",
        "",
        "> File này được sinh tự động từ `*.jsonl`. Không chỉnh sửa thủ công.",
        "",
        f"Tổng số prompt ghi nhận: **{len(entries)}**",
        "",
    ]
    for idx, item in enumerate(entries, start=1):
        ts = item.get("ts", "")
        tool = item.get("tool", "")
        model = str(item.get("model") or "").strip() or "n/a"
        lab_name = str(item.get("lab") or lab_prompts_dir.name)
        prompt_hash = str(item.get("hash") or "")
        prompt_text = str(item.get("prompt", "")).strip()
        ai_summary = summaries.get(prompt_hash) or str(item.get("response_summary") or "").strip()

        lines.append(f"## #{idx} — `{ts}` (`{tool}` | model: `{model}` | lab: `{lab_name}`)")
        lines.append("")
        lines.append("```text")
        lines.append(prompt_text)
        lines.append("```")
        if ai_summary:
            lines.append("")
            lines.append(f"> **Tóm tắt kết quả AI:** {ai_summary.replace(chr(10), ' / ')}")
        lines.append("")

    (lab_prompts_dir / "PROMPTS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def _sync_remote(repo_root: Path, record: dict[str, object]) -> None:
    """Đẩy log lên zClass offline-first, giữ thứ tự FIFO và không làm rơi bản ghi."""
    if _should_skip_sync():
        return
    creds = sync_client.load_credentials()
    if creds is None:
        sync_client.enqueue_pending(repo_root, record)
        return

    pending = sync_client.pending_sync_path(repo_root)
    if pending.is_file() and pending.stat().st_size > 0:
        sync_client.enqueue_pending(repo_root, record)
        sync_client.sync_pending_logs(repo_root, creds, timeout=sync_client.DEFAULT_TIMEOUT_SECONDS)
        return

    res = sync_client.push_log_entry(creds, record, timeout=sync_client.DEFAULT_TIMEOUT_SECONDS)
    if res.ok:
        return

    if res.status not in sync_client.PERMANENT_REJECT_STATUSES:
        sync_client.enqueue_pending(repo_root, record)
        print(
            f"[promptlog sync queued] Chưa đẩy được lên zClass ({res.error_message}); đã lưu vào .lab/pending_sync.jsonl",
            file=sys.stderr,
        )
    else:
        print(
            f"[promptlog sync warning] zClass từ chối bản ghi (HTTP {res.status}): {res.error_message}",
            file=sys.stderr,
        )


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    parser = argparse.ArgumentParser(description="Ghi log prompt sinh viên theo hash-chain")
    parser.add_argument("--tool", default="unknown", help="Tên công cụ (claude|gemini|codex|manual)")
    parser.add_argument("--phase", choices=["before", "after"], default="before", help="Pha ghi nhận (trước/sau phản hồi AI)")
    parser.add_argument("--prompt", help="Ghi trực tiếp prompt (dùng cho kiểm thử/nhập tay)")
    parser.add_argument("--summary", help="Tóm tắt 1-2 dòng kết quả AI (tùy chọn)")
    parser.add_argument("--model", help="Tên model đang dùng (khuyên dùng dạng '<provider> - <model>')")
    parser.add_argument("--provider", help="Tên provider của model (vd. anthropic, openai, google)")
    parser.add_argument("--lab", help="Ghi đè mã bài lab")
    args = parser.parse_args()

    payload: dict[str, object] = {}
    if args.prompt is not None:
        prompt_text = args.prompt
    elif args.phase == "after" and args.summary is not None:
        prompt_text = ""
    else:
        raw_stdin = sys.stdin.read()
        if raw_stdin.strip():
            try:
                parsed = json.loads(raw_stdin)
                if isinstance(parsed, dict):
                    payload = parsed
            except json.JSONDecodeError:
                payload = {"prompt": raw_stdin}
        prompt_text = str(
            payload.get("prompt")
            or payload.get("user_prompt")
            or payload.get("input")
            or payload.get("lastUserInput")
            or ""
        )
        if args.phase == "before" and (
            payload.get("hookEventName") == "PreInvocation" or "invocationNum" in payload
        ):
            try:
                inv = int(payload.get("invocationNum", 0) or 0)
            except (TypeError, ValueError):
                inv = 0
            if inv > 0:
                sys.stdout.write("{}\n")
                return 0

    if args.phase == "after":
        try:
            repo_root = _find_repo_root()
            raw_response = args.summary if args.summary is not None else _extract_assistant_response(payload)
            summary_text = _summarize_response(raw_response)
            if summary_text:
                state_path = repo_root / ".lab" / f"last_prompt_{args.tool}.json"
                target_lab = args.lab or ""
                target_hash = ""
                if state_path.is_file():
                    try:
                        st = json.loads(state_path.read_text(encoding="utf-8"))
                        if isinstance(st, dict):
                            target_lab = target_lab or str(st.get("lab") or "")
                            target_hash = str(st.get("hash") or "")
                    except (OSError, json.JSONDecodeError):
                        pass

                if target_lab and target_hash:
                    lab_dir = repo_root / "prompts" / target_lab
                    _save_summary_local(lab_dir, target_hash, summary_text)
                    _render_markdown(lab_dir)

                    if not _should_skip_sync():
                        creds = sync_client.load_credentials()
                        if creds is not None:
                            res = sync_client.push_log_summary(
                                creds,
                                target_lab,
                                target_hash,
                                summary_text,
                                timeout=sync_client.DEFAULT_TIMEOUT_SECONDS,
                            )
                            if not res.ok and res.retryable:
                                sync_client.enqueue_pending_summary(
                                    repo_root, target_lab, target_hash, summary_text
                                )
        except Exception as exc:
            print(f"[promptlog summary warning] {exc}", file=sys.stderr)

        sys.stdout.write("{}\n")
        return 0

    prompt_text = prompt_text.replace("\x00", "").strip()
    if prompt_text:
        try:
            repo_root = _find_repo_root()
            ws = payload.get("workspacePaths")
            cwd_val = str(payload.get("cwd") or (ws[0] if isinstance(ws, list) and ws else "") or "")
            lab_id = args.lab or _detect_lab(repo_root, cwd_val)
            now = dt.datetime.now(dt.timezone.utc).astimezone()
            day_str = now.strftime("%Y-%m-%d")

            lab_dir = repo_root / "prompts" / lab_id
            lab_dir.mkdir(parents=True, exist_ok=True)
            jsonl_path = lab_dir / f"{day_str}_{args.tool}.jsonl"

            prev_hash = _last_hash(jsonl_path)
            record: dict[str, object] = {
                "ts": now.isoformat(timespec="seconds"),
                "tool": args.tool,
                "model": _detect_model(payload, args.tool, args.model, args.provider),
                "session_id": str(payload.get("session_id") or payload.get("conversationId") or ""),
                "lab": lab_id,
                "prompt": _redact(prompt_text),
                "prev_hash": prev_hash,
            }
            record["hash"] = _compute_hash(record)
            inline_summary = _summarize_response(args.summary) if args.summary else ""
            if inline_summary:
                record["response_summary"] = inline_summary
                _save_summary_local(lab_dir, str(record["hash"]), inline_summary)

            with jsonl_path.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")

            state_path = repo_root / ".lab" / f"last_prompt_{args.tool}.json"
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(
                json.dumps(
                    {
                        "lab": lab_id,
                        "hash": record["hash"],
                        "model": record["model"],
                        "session_id": record["session_id"],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            _render_markdown(lab_dir)

            try:
                _sync_remote(repo_root, record)
            except Exception as sync_exc:
                try:
                    sync_client.enqueue_pending(repo_root, record)
                except Exception:
                    pass
                print(f"[promptlog sync warning] {sync_exc}", file=sys.stderr)
        except Exception as exc:
            print(f"[promptlog warning] {exc}", file=sys.stderr)

    sys.stdout.write("{}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
