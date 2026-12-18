"""Client đồng bộ Prompt Log, xác thực hồ sơ (/me) và nhận/nộp bài tới zClass.

Thuần thư viện chuẩn Python (``urllib.request``); xử lý lỗi an toàn để hook
luôn hoạt động theo nguyên tắc offline-first trên Windows/macOS/Linux.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_ZCLASS_URL = "https://zclass.zorinlab.space"
DEFAULT_TIMEOUT_SECONDS = 5.0
CLI_TIMEOUT_SECONDS = 10.0
MAX_BATCH_SIZE = 50
PERMANENT_REJECT_STATUSES = frozenset({400, 409})
TEMPORARY_RETRY_STATUSES = frozenset({401, 403, 404, 429})

PROMPT_ENTRY_FIELDS: tuple[str, ...] = (
    "ts",
    "tool",
    "model",
    "session_id",
    "lab",
    "prompt",
    "prev_hash",
    "hash",
)

LAB_CODE_RE = re.compile(r"^lab[0-9]{1,2}[a-z]?$")
GITHUB_REPO_RE = re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$")


@dataclass(frozen=True)
class Credentials:
    url: str
    api_key: str


@dataclass(frozen=True)
class HttpResult:
    ok: bool
    status: int | None
    body: dict[str, object] | None
    error_message: str = ""
    retryable: bool = False


@dataclass
class SyncSummary:
    ok: bool
    total_entries: int = 0
    synced_entries: int = 0
    rejected_entries: int = 0
    remaining_entries: int = 0
    batches_sent: int = 0
    accepted: int = 0
    duplicates: int = 0
    flagged: int = 0
    errors: list[str] = field(default_factory=list)


def normalize_base_url(url: str) -> str:
    cleaned = url.strip().rstrip("/")
    parsed = urllib.parse.urlsplit(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"URL không hợp lệ (cần http:// hoặc https://): {url!r}")
    return cleaned


def mask_api_key(api_key: str) -> str:
    trimmed = api_key.strip()
    if len(trimmed) <= 16:
        return "***"
    return f"{trimmed[:16]}..."


def get_credentials_path() -> Path:
    override = os.environ.get("ZCLASS_CREDENTIALS_PATH", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".zstore-lab" / "credentials.json"


def load_credentials() -> Credentials | None:
    file_url = ""
    file_key = ""
    cred_path = get_credentials_path()
    if cred_path.is_file():
        try:
            raw = json.loads(cred_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                file_url = str(raw.get("url") or "").strip()
                file_key = str(raw.get("api_key") or "").strip()
        except (OSError, json.JSONDecodeError):
            pass

    url = os.environ.get("ZCLASS_URL", "").strip() or file_url
    api_key = os.environ.get("ZCLASS_API_KEY", "").strip() or file_key
    if not url or not api_key:
        return None
    try:
        return Credentials(url=normalize_base_url(url), api_key=api_key)
    except ValueError:
        return None


def save_credentials(url: str, api_key: str) -> Path:
    normalized_url = normalize_base_url(url)
    cleaned_key = api_key.strip()
    if not cleaned_key:
        raise ValueError("API key không được để trống.")

    cred_path = get_credentials_path()
    cred_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "url": normalized_url,
        "api_key": cleaned_key,
    }
    cred_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    if os.name != "nt":
        try:
            os.chmod(cred_path, 0o600)
        except OSError:
            pass
    return cred_path


def pending_sync_path(repo_root: Path) -> Path:
    return repo_root / ".lab" / "pending_sync.jsonl"


def rejected_sync_path(repo_root: Path) -> Path:
    return repo_root / ".lab" / "rejected_sync.jsonl"


def enqueue_rejected(
    repo_root: Path,
    record: dict[str, object],
    *,
    status_code: int | None,
    error_message: str,
) -> Path:
    path = rejected_sync_path(repo_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    dead_letter = {
        "rejected_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "status_code": status_code,
        "error": error_message,
        "record": record,
    }
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(dead_letter, ensure_ascii=False) + "\n")
    return path


def sanitize_entry(record: dict[str, object]) -> dict[str, str]:
    """Trả về 8 trường chuẩn của ``promptEntrySchema`` và ``response_summary`` nếu có."""
    entry = {field_name: str(record.get(field_name, "")) for field_name in PROMPT_ENTRY_FIELDS}
    summary = str(record.get("response_summary") or "").strip()
    if summary:
        entry["response_summary"] = summary[:1000]
    return entry


def enqueue_pending(repo_root: Path, record: dict[str, object]) -> Path:
    path = pending_sync_path(repo_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = sanitize_entry(record)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return path


def enqueue_pending_summary(
    repo_root: Path,
    lab_code: str,
    prompt_hash: str,
    response_summary: str,
) -> Path:
    path = pending_sync_path(repo_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "type": "summary",
        "lab": lab_code,
        "hash": prompt_hash,
        "response_summary": response_summary[:1000],
    }
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return path


def _parse_json_object(raw_bytes: bytes) -> dict[str, object] | None:
    if not raw_bytes:
        return None
    try:
        parsed = json.loads(raw_bytes.decode("utf-8", errors="replace"))
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _extract_error_message(body: dict[str, object] | None, fallback: str) -> str:
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict):
            code = str(err.get("code") or "").strip()
            msg = str(err.get("message") or "").strip()
            if code and msg:
                return f"{code}: {msg}"
            if msg:
                return msg
        if isinstance(err, str) and err.strip():
            return err.strip()
        msg = body.get("message")
        if isinstance(msg, str) and msg.strip():
            return msg.strip()
    return fallback


def _request_json(
    method: str,
    url: str,
    *,
    api_key: str | None = None,
    payload: dict[str, object] | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> HttpResult:
    headers = {
        "Accept": "application/json",
        "User-Agent": "zstore-onboard-cli/0.1",
    }
    data: bytes | None = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(resp.status)
            body = _parse_json_object(resp.read())
            return HttpResult(ok=200 <= status < 300, status=status, body=body)
    except urllib.error.HTTPError as exc:
        try:
            raw_err = exc.read()
        finally:
            exc.close()
        status = int(exc.code)
        body = _parse_json_object(raw_err)
        msg = _extract_error_message(body, f"HTTP {status} {exc.reason}")
        return HttpResult(
            ok=False,
            status=status,
            body=body,
            error_message=msg,
            retryable=(status >= 500 or status == 429),
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return HttpResult(
            ok=False,
            status=None,
            body=None,
            error_message=str(reason),
            retryable=True,
        )


def check_health(base_url: str, timeout: float = CLI_TIMEOUT_SECONDS) -> HttpResult:
    normalized = normalize_base_url(base_url)
    return _request_json("GET", f"{normalized}/api/v1/health", timeout=timeout)


def fetch_me(creds: Credentials, timeout: float = CLI_TIMEOUT_SECONDS) -> HttpResult:
    """Gọi ``GET {url}/api/v1/me`` với Bearer API Key để xác thực & lấy hồ sơ sinh viên."""
    return _request_json(
        "GET",
        f"{creds.url}/api/v1/me",
        api_key=creds.api_key,
        timeout=timeout,
    )


def extract_user_profile(body: dict[str, object] | None) -> dict[str, object] | None:
    """Trích xuất đối tượng hồ sơ sinh viên chuẩn từ phản hồi ``GET /api/v1/me``."""
    if not isinstance(body, dict):
        return None
    user_obj = body.get("user")
    if isinstance(user_obj, dict):
        return user_obj
    if any(k in body for k in ("full_name", "mssv", "email", "github_username")):
        return body
    return None


def accept_lab(
    creds: Credentials,
    lab_code: str,
    timeout: float = CLI_TIMEOUT_SECONDS,
) -> HttpResult:
    """Gọi ``POST {url}/api/v1/labs/{lab_code}/accept`` với Bearer API Key để nhận bài lab."""
    safe_code = urllib.parse.quote(lab_code.strip().lower(), safe="")
    return _request_json(
        "POST",
        f"{creds.url}/api/v1/labs/{safe_code}/accept",
        api_key=creds.api_key,
        payload={},
        timeout=timeout,
    )


def push_log_entry(
    creds: Credentials,
    record: dict[str, object],
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> HttpResult:
    return _request_json(
        "POST",
        f"{creds.url}/api/v1/logs",
        api_key=creds.api_key,
        payload=sanitize_entry(record),
        timeout=timeout,
    )


def push_log_batch(
    creds: Credentials,
    entries: list[dict[str, object]],
    timeout: float = CLI_TIMEOUT_SECONDS,
) -> HttpResult:
    sanitized = [sanitize_entry(e) for e in entries]
    return _request_json(
        "POST",
        f"{creds.url}/api/v1/logs",
        api_key=creds.api_key,
        payload={"entries": sanitized},
        timeout=timeout,
    )


def push_log_summary(
    creds: Credentials,
    lab_code: str,
    prompt_hash: str,
    response_summary: str,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> HttpResult:
    return _request_json(
        "PATCH",
        f"{creds.url}/api/v1/logs",
        api_key=creds.api_key,
        payload={
            "lab": lab_code,
            "hash": prompt_hash,
            "response_summary": response_summary[:1000],
        },
        timeout=timeout,
    )


def submit_lab(
    creds: Credentials,
    lab_code: str,
    repo_url: str,
    timeout: float = CLI_TIMEOUT_SECONDS,
) -> HttpResult:
    safe_code = urllib.parse.quote(lab_code.strip().lower(), safe="")
    return _request_json(
        "POST",
        f"{creds.url}/api/v1/labs/{safe_code}/submit",
        api_key=creds.api_key,
        payload={"github_repo_url": repo_url.strip()},
        timeout=timeout,
    )


def _rewrite_pending(path: Path, raw_lines: list[str]) -> None:
    if not raw_lines:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".jsonl.tmp")
    tmp_path.write_text("\n".join(raw_lines) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp_path, path)


def _is_permanent_rejection(status: int | None) -> bool:
    return status in PERMANENT_REJECT_STATUSES


def _is_temporary_failure(status: int | None) -> bool:
    return status is None or status >= 500 or status in TEMPORARY_RETRY_STATUSES


def collect_backfill_entries(repo_root: Path) -> list[dict[str, str]]:
    """Đọc mọi bản ghi trong prompts/<lab>/*.jsonl theo thứ tự lab rồi tên file."""
    prompts_dir = repo_root / "prompts"
    entries: list[dict[str, str]] = []
    if not prompts_dir.is_dir():
        return entries
    for jsonl in sorted(prompts_dir.rglob("*.jsonl")):
        for raw in jsonl.read_text(encoding="utf-8", errors="replace").splitlines():
            if not raw.strip():
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and obj.get("hash"):
                entries.append(sanitize_entry(obj))
    return entries


def backfill_logs(
    repo_root: Path,
    creds: Credentials,
    *,
    batch_size: int = MAX_BATCH_SIZE,
    timeout: float = CLI_TIMEOUT_SECONDS,
) -> SyncSummary:
    """Đẩy bù toàn bộ prompts/*.jsonl (server idempotent: ON CONFLICT DO NOTHING)."""
    if batch_size < 1 or batch_size > MAX_BATCH_SIZE:
        raise ValueError(f"batch_size phải nằm trong [1, {MAX_BATCH_SIZE}]")
    entries = collect_backfill_entries(repo_root)
    summary = SyncSummary(ok=True, total_entries=len(entries))
    idx = 0
    while idx < len(entries):
        chunk = entries[idx : idx + batch_size]
        res = push_log_batch(creds, chunk, timeout=timeout)
        if not res.ok:
            summary.ok = False
            tag = f"HTTP {res.status}" if res.status is not None else "Lỗi mạng"
            summary.errors.append(f"Backfill dừng tại dòng {idx + 1} ({tag}): {res.error_message}")
            summary.remaining_entries = len(entries) - idx
            return summary
        summary.batches_sent += 1
        summary.synced_entries += len(chunk)
        if isinstance(res.body, dict):
            summary.accepted += int(res.body.get("accepted") or 0)
            summary.duplicates += int(res.body.get("duplicates") or 0)
            summary.flagged += int(res.body.get("flagged") or 0)
        idx += len(chunk)
    return summary


def sync_pending_logs(
    repo_root: Path,
    creds: Credentials,
    *,
    batch_size: int = MAX_BATCH_SIZE,
    timeout: float = CLI_TIMEOUT_SECONDS,
) -> SyncSummary:
    if batch_size < 1 or batch_size > MAX_BATCH_SIZE:
        raise ValueError(f"batch_size phải nằm trong [1, {MAX_BATCH_SIZE}]")

    path = pending_sync_path(repo_root)
    if not path.is_file():
        return SyncSummary(ok=True)

    valid_entries: list[dict[str, str]] = []
    summary_updates: list[dict[str, str]] = []
    malformed_lines: list[str] = []
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict) and obj.get("type") == "summary":
                lab_val = str(obj.get("lab") or "").strip()
                hash_val = str(obj.get("hash") or "").strip()
                sum_val = str(obj.get("response_summary") or "").strip()
                if lab_val and hash_val and sum_val:
                    summary_updates.append(
                        {
                            "type": "summary",
                            "lab": lab_val,
                            "hash": hash_val,
                            "response_summary": sum_val[:1000],
                        }
                    )
                else:
                    malformed_lines.append(line)
            elif isinstance(obj, dict):
                valid_entries.append(sanitize_entry(obj))
            else:
                malformed_lines.append(line)
        except json.JSONDecodeError:
            malformed_lines.append(line)

    if not valid_entries and not summary_updates and not malformed_lines:
        path.unlink(missing_ok=True)
        return SyncSummary(ok=True)

    summary = SyncSummary(
        ok=True,
        total_entries=len(valid_entries) + len(summary_updates) + len(malformed_lines),
    )
    remaining_lines: list[str] = list(malformed_lines)
    if malformed_lines:
        summary.ok = False
        summary.errors.append(f"Có {len(malformed_lines)} dòng JSON hỏng trong {path.name} được giữ lại.")

    blocked_hashes: set[str] = set()
    stop_temporary = False

    def _record_post_stats(body: dict[str, object] | None) -> None:
        if isinstance(body, dict):
            summary.accepted += int(body.get("accepted") or 0)
            summary.duplicates += int(body.get("duplicates") or 0)
            summary.flagged += int(body.get("flagged") or 0)

    idx = 0
    while idx < len(valid_entries):
        chunk = valid_entries[idx : idx + batch_size]
        res = push_log_batch(creds, chunk, timeout=timeout)
        if res.ok:
            summary.batches_sent += 1
            summary.synced_entries += len(chunk)
            _record_post_stats(res.body)
            idx += len(chunk)
            continue

        if _is_permanent_rejection(res.status):
            if len(chunk) == 1:
                bad_entry = chunk[0]
                enqueue_rejected(
                    repo_root,
                    dict(bad_entry),
                    status_code=res.status,
                    error_message=res.error_message,
                )
                summary.rejected_entries += 1
                summary.errors.append(
                    f"Bỏ qua bản ghi bị từ chối vĩnh viễn (HTTP {res.status}): {res.error_message}"
                )
                if bad_entry.get("hash"):
                    blocked_hashes.add(bad_entry["hash"])
                idx += 1
                continue

            for sub_idx, entry in enumerate(chunk):
                single_res = push_log_entry(creds, entry, timeout=timeout)
                if single_res.ok:
                    summary.batches_sent += 1
                    summary.synced_entries += 1
                    _record_post_stats(single_res.body)
                elif _is_permanent_rejection(single_res.status):
                    enqueue_rejected(
                        repo_root,
                        dict(entry),
                        status_code=single_res.status,
                        error_message=single_res.error_message,
                    )
                    summary.rejected_entries += 1
                    summary.errors.append(
                        f"Bỏ qua bản ghi bị từ chối vĩnh viễn (HTTP {single_res.status}): {single_res.error_message}"
                    )
                    if entry.get("hash"):
                        blocked_hashes.add(entry["hash"])
                else:
                    summary.ok = False
                    stop_temporary = True
                    status_tag = f"HTTP {single_res.status}" if single_res.status is not None else "Lỗi mạng"
                    summary.errors.append(
                        f"Tạm dừng sync tại dòng {idx + sub_idx + 1} ({status_tag}): {single_res.error_message}"
                    )
                    for pending in chunk[sub_idx:] + valid_entries[idx + len(chunk) :]:
                        if pending.get("hash"):
                            blocked_hashes.add(pending["hash"])
                        remaining_lines.append(json.dumps(pending, ensure_ascii=False))
                    break

            if stop_temporary:
                break
            idx += len(chunk)
            continue

        summary.ok = False
        stop_temporary = True
        status_tag = f"HTTP {res.status}" if res.status is not None else "Lỗi mạng"
        summary.errors.append(f"Lô từ dòng {idx + 1} thất bại ({status_tag}): {res.error_message}")
        for entry in valid_entries[idx:]:
            if entry.get("hash"):
                blocked_hashes.add(entry["hash"])
            remaining_lines.append(json.dumps(entry, ensure_ascii=False))
        break

    for s_idx, item in enumerate(summary_updates):
        if stop_temporary or item["hash"] in blocked_hashes:
            if item["hash"] in blocked_hashes and not stop_temporary:
                enqueue_rejected(
                    repo_root,
                    dict(item),
                    status_code=None,
                    error_message="Skipped summary because corresponding prompt POST was rejected",
                )
                summary.rejected_entries += 1
            else:
                remaining_lines.append(json.dumps(item, ensure_ascii=False))
            continue

        res = push_log_summary(
            creds,
            item["lab"],
            item["hash"],
            item["response_summary"],
            timeout=timeout,
        )
        if res.ok:
            summary.synced_entries += 1
        elif _is_permanent_rejection(res.status):
            enqueue_rejected(
                repo_root,
                dict(item),
                status_code=res.status,
                error_message=res.error_message,
            )
            summary.rejected_entries += 1
            summary.errors.append(
                f"Bỏ qua tóm tắt bị từ chối vĩnh viễn (HTTP {res.status}): {res.error_message}"
            )
        else:
            summary.ok = False
            status_tag = f"HTTP {res.status}" if res.status is not None else "Lỗi mạng"
            summary.errors.append(f"Cập nhật tóm tắt thất bại ({status_tag}): {res.error_message}")
            for rem in summary_updates[s_idx:]:
                remaining_lines.append(json.dumps(rem, ensure_ascii=False))
            break

    summary.remaining_entries = len(remaining_lines)
    _rewrite_pending(path, remaining_lines)
    return summary
