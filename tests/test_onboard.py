"""Bộ kiểm thử tự động cho `onboard-zclass` CLI, Prompt Log và cấu trúc repo Onboard."""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

ONBOARD_ROOT = Path(__file__).resolve().parents[1]
if str(ONBOARD_ROOT) not in sys.path:
    sys.path.insert(0, str(ONBOARD_ROOT))

from tools import lab_cli, onboard  # noqa: E402
from tools.promptlog import sync_client  # noqa: E402
from tools.promptlog.verify_log import verify_prompts_dir  # noqa: E402

VALID_API_KEY = "zst_live_test_key_1234567890abcdef"


class MockZClassState:
    def __init__(self) -> None:
        self.expected_key = VALID_API_KEY
        self.user_profile: dict[str, Any] = {
            "id": "11111111-2222-3333-4444-555555555555",
            "email": "an.nguyen@due.edu.vn",
            "github_username": "nguyenvanan-due",
            "mssv": "221121514201",
            "full_name": "Nguyễn Văn An",
            "role": "student",
            "created_at": "2026-09-01T00:00:00Z",
            "class_group": "49K21.1",
            "course_class": "DA-Python-2026",
        }
        self.accept_status: int = 200
        self.requests: list[dict[str, Any]] = []
        self.posted_logs: list[dict[str, Any]] = []
        self.patched_summaries: list[dict[str, Any]] = []
        self.accepted_labs: list[str] = []
        self.logs_status: int = 200


def _start_mock_server(state: MockZClassState) -> tuple[ThreadingHTTPServer, str]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, body: dict[str, Any]) -> None:
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def _check_auth(self) -> bool:
            auth_header = self.headers.get("Authorization") or ""
            return auth_header == f"Bearer {state.expected_key}"

        def do_GET(self) -> None:  # noqa: N802
            state.requests.append({"method": "GET", "path": self.path, "auth": self.headers.get("Authorization")})
            if self.path == "/api/v1/health":
                self._send_json(200, {"status": "ok", "database": "up"})
                return
            if self.path == "/api/v1/me":
                if not self._check_auth():
                    self._send_json(401, {"error": {"code": "UNAUTHENTICATED", "message": "API Key không hợp lệ"}})
                    return
                self._send_json(
                    200,
                    {
                        "user": state.user_profile,
                        "needs_onboarding": state.user_profile.get("mssv") is None,
                    },
                )
                return
            self._send_json(404, {"error": {"code": "NOT_FOUND", "message": "Not found"}})

        def do_POST(self) -> None:  # noqa: N802
            body = self._read_json()
            state.requests.append(
                {"method": "POST", "path": self.path, "auth": self.headers.get("Authorization"), "body": body}
            )
            if not self._check_auth():
                self._send_json(401, {"error": {"code": "UNAUTHENTICATED", "message": "API Key không hợp lệ"}})
                return

            if self.path.startswith("/api/v1/labs/") and self.path.endswith("/accept"):
                lab_code = self.path.split("/")[4]
                if state.accept_status != 200:
                    self._send_json(
                        state.accept_status,
                        {"error": {"code": "NOT_FOUND", "message": f"Bài {lab_code} chưa mở"}},
                    )
                    return
                state.accepted_labs.append(lab_code)
                self._send_json(
                    200,
                    {
                        "enrollment": {
                            "id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
                            "lab_id": "bbbbbbbb-bbbb-cccc-dddd-eeeeeeeeeeee",
                            "student_id": state.user_profile["id"],
                            "assigned_seed": 1,
                            "github_repo_url": None,
                            "accepted_at": "2026-09-01T08:00:00Z",
                            "submitted_at": None,
                        },
                        "data_url": None,
                        "start_command": f"uv run python tools/onboard.py start {lab_code}",
                    },
                )
                return

            if self.path == "/api/v1/logs":
                if state.logs_status != 200:
                    self._send_json(state.logs_status, {"error": {"code": "X", "message": "reject"}})
                    return
                entries = body.get("entries") if "entries" in body else [body]
                state.posted_logs.extend(entries)
                self._send_json(200, {"accepted": len(entries), "duplicates": 0, "flagged": 0})
                return

            self._send_json(404, {"error": {"code": "NOT_FOUND", "message": "Not found"}})

        def do_PATCH(self) -> None:  # noqa: N802
            body = self._read_json()
            state.requests.append(
                {"method": "PATCH", "path": self.path, "auth": self.headers.get("Authorization"), "body": body}
            )
            if not self._check_auth():
                self._send_json(401, {"error": {"code": "UNAUTHENTICATED", "message": "API Key không hợp lệ"}})
                return

            if self.path == "/api/v1/logs":
                state.patched_summaries.append(body)
                self._send_json(200, {"updated": True})
                return

            self._send_json(404, {"error": {"code": "NOT_FOUND", "message": "Not found"}})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://{host}:{port}"


@pytest.fixture()
def isolated_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """Tạo bản sao git repo độc lập của `onboard-zclass` và file credentials tách biệt."""
    repo = tmp_path / "repo"
    repo.mkdir()
    for rel in (
        ".claude/settings.json",
        ".codex/hooks.json",
        ".agents/hooks.json",
        ".githooks/pre-commit",
        "AGENTS.md",
        "tools/promptlog/log_prompt.py",
        "tools/promptlog/sync_client.py",
        "tools/promptlog/verify_log.py",
    ):
        src = ONBOARD_ROOT / rel
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    (repo / "prompts").mkdir(exist_ok=True)
    subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True, text=True)

    cred_path = tmp_path / "home" / ".zstore-lab" / "credentials.json"
    monkeypatch.setenv("ONBOARD_REPO_ROOT", str(repo))
    monkeypatch.setenv("ZCLASS_CREDENTIALS_PATH", str(cred_path))
    monkeypatch.delenv("ZCLASS_URL", raising=False)
    monkeypatch.delenv("ZCLASS_API_KEY", raising=False)
    return repo, cred_path


@pytest.fixture()
def mock_zclass() -> tuple[MockZClassState, str]:
    state = MockZClassState()
    server, base_url = _start_mock_server(state)
    try:
        yield state, base_url
    finally:
        server.shutdown()
        server.server_close()


def _git_local(repo: Path, key: str) -> str:
    proc = subprocess.run(
        ["git", "config", "--local", "--get", key],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def test_init_sets_lab00_and_git_hooks(
    isolated_repo: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    repo, _ = isolated_repo
    rc = onboard.main(["init"])
    out = capsys.readouterr().out

    assert rc == 0
    assert (repo / ".lab" / "current").read_text(encoding="utf-8").strip() == "lab00"
    assert _git_local(repo, "core.hooksPath") == ".githooks"
    assert ".claude/settings.json" in out
    assert ".codex/hooks.json" in out
    assert ".agents/hooks.json" in out


def test_auth_verifies_me_saves_credentials_without_touching_git_config(
    isolated_repo: tuple[Path, Path],
    mock_zclass: tuple[MockZClassState, str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, cred_path = isolated_repo
    state, base_url = mock_zclass

    rc = onboard.main(["auth", "--url", base_url, "--key", VALID_API_KEY])
    captured = capsys.readouterr()

    assert rc == 0
    assert cred_path.is_file()
    saved = json.loads(cred_path.read_text(encoding="utf-8"))
    assert saved == {"url": base_url, "api_key": VALID_API_KEY}

    # Đảm bảo đã gọi thật GET /api/v1/me với Bearer key
    assert any(r["method"] == "GET" and r["path"] == "/api/v1/me" for r in state.requests)
    assert "Nguyễn Văn An" in captured.out
    assert "221121514201" in captured.out
    assert "49K21.1" in captured.out

    # Đảm bảo auth KHÔNG ghi đè git config user.name / user.email
    assert _git_local(repo, "user.name") == ""
    assert _git_local(repo, "user.email") == ""


def test_auth_rejects_invalid_key_401_and_does_not_write_creds(
    isolated_repo: tuple[Path, Path],
    mock_zclass: tuple[MockZClassState, str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, cred_path = isolated_repo
    _, base_url = mock_zclass

    rc = onboard.main(["auth", "--url", base_url, "--key", "zst_live_wrong_key_000000000000"])
    err = capsys.readouterr().err

    assert rc == 1
    assert "HTTP 401" in err
    assert not cred_path.exists()


def test_whoami_and_doctor_run_cleanly_with_utf8(
    isolated_repo: tuple[Path, Path],
    mock_zclass: tuple[MockZClassState, str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, base_url = mock_zclass

    assert onboard.main(["init"]) == 0
    assert onboard.main(["auth", "--url", base_url, "--key", VALID_API_KEY]) == 0
    capsys.readouterr()

    # whoami hiển thị danh tính API Key trên zClass mà không đối chiếu git config
    rc_who = onboard.main(["whoami"])
    out_who = capsys.readouterr().out
    assert rc_who == 0
    assert "Nguyễn Văn An" in out_who
    assert "221121514201" in out_who
    assert "nguyenvanan-due" in out_who
    assert "git user.name" not in out_who

    # doctor chạy sạch với 0 FAIL mà không cần git user.name/user.email
    rc_doc = onboard.main(["doctor"])
    out_doc = capsys.readouterr().out
    assert rc_doc == 0
    assert "Z-STORE ONBOARD DOCTOR" in out_doc
    assert "0 FAIL" in out_doc
    assert "Git identity" not in out_doc
    assert "zClass /health" in out_doc
    assert "zClass /me" in out_doc


def test_kickoff_writes_valid_hash_chain_and_syncs_post_and_patch(
    isolated_repo: tuple[Path, Path],
    mock_zclass: tuple[MockZClassState, str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, _ = isolated_repo
    state, base_url = mock_zclass

    sync_client.save_credentials(base_url, VALID_API_KEY)
    rc = onboard.main(
        [
            "kickoff",
            "--lab",
            "lab00",
            "--tool",
            "codex",
            "--model",
            "openai - gpt-5-codex",
            "--accept",
        ]
    )
    out = capsys.readouterr().out

    assert rc == 0
    assert (repo / ".lab" / "current").read_text(encoding="utf-8").strip() == "lab00"
    assert state.accepted_labs == ["lab00"]

    jsonl_files = sorted((repo / "prompts" / "lab00").glob("*_codex.jsonl"))
    assert len(jsonl_files) == 1
    lines = [ln for ln in jsonl_files[0].read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["lab"] == "lab00"
    assert rec["tool"] == "codex"
    assert rec["model"] == "openai - gpt-5-codex"
    assert "tiếng Việt có dấu" in rec["prompt"]

    # Toàn vẹn SHA-256 hash-chain
    assert verify_prompts_dir(repo / "prompts") == []

    # Đã gọi cả POST /api/v1/logs lẫn PATCH /api/v1/logs trên mock server
    assert len(state.posted_logs) == 1
    assert state.posted_logs[0]["hash"] == rec["hash"]
    assert len(state.patched_summaries) == 1
    assert state.patched_summaries[0]["hash"] == rec["hash"]
    assert state.patched_summaries[0]["lab"] == "lab00"
    assert "kick-off lab00" in state.patched_summaries[0]["response_summary"]
    assert f"{base_url}/student/logs" in out


def test_kickoff_handles_unopened_lab_gracefully_and_skip_sync(
    isolated_repo: tuple[Path, Path],
    mock_zclass: tuple[MockZClassState, str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, _ = isolated_repo
    state, base_url = mock_zclass
    state.accept_status = 404

    sync_client.save_credentials(base_url, VALID_API_KEY)
    rc = onboard.main(["kickoff", "--lab", "lab00", "--accept", "--skip-sync"])
    out = capsys.readouterr().out

    assert rc == 0
    assert "[WARN]" in out
    assert verify_prompts_dir(repo / "prompts") == []
    assert state.posted_logs == []
    assert state.patched_summaries == []


def test_sandbox_starter_and_alias_structure() -> None:
    hello_path = ONBOARD_ROOT / "sandbox" / "hello_zstore.py"
    test_hello_path = ONBOARD_ROOT / "sandbox" / "test_hello.py"
    assert hello_path.is_file()
    assert test_hello_path.is_file()

    # Đảm bảo file starter và file test parse AST hợp lệ (starter giữ TODO cho SV làm thử)
    tree = ast.parse(hello_path.read_text(encoding="utf-8"))
    func_names = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    assert {"format_student_badge", "extract_last_digit_seed"}.issubset(func_names)
    ast.parse(test_hello_path.read_text(encoding="utf-8"))

    # Alias lab_cli trỏ cùng entry point với onboard
    assert lab_cli.main is onboard.main

    # Đảm bảo tài liệu & script onboard đầy đủ
    for rel in (
        "README.md",
        "TROUBLESHOOTING.md",
        "AGENTS.md",
        "CLAUDE.md",
        "GEMINI.md",
        "scripts/onboard.ps1",
        "scripts/onboard.sh",
    ):
        assert (ONBOARD_ROOT / rel).is_file(), f"Thiếu file {rel}"

    # Đảm bảo repo gốc đã chặn onboard-zclass/ trong .studentignore
    studentignore = ONBOARD_ROOT.parent / ".studentignore"
    if studentignore.is_file():
        lines = [ln.strip() for ln in studentignore.read_text(encoding="utf-8").splitlines()]
        assert "onboard-zclass/" in lines


LOG_SCRIPT = "tools/promptlog/log_prompt.py"


def _run_hook(repo: Path, args: list[str], payload: dict[str, Any] | None, extra_env: dict[str, str] | None = None):
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["ONBOARD_REPO_ROOT"] = str(repo)
    env.pop("ZCLASS_SKIP_SYNC", None)
    env.update(extra_env or {})
    return subprocess.run(
        [sys.executable, str(repo / LOG_SCRIPT), *args],
        input=json.dumps(payload or {}, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=str(repo),
    )


def _all_records(repo: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for f in sorted((repo / "prompts").rglob("*.jsonl")):
        out += [json.loads(ln) for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return out


def test_agents_hooks_json_schema() -> None:
    cfg = json.loads((ONBOARD_ROOT / ".agents" / "hooks.json").read_text(encoding="utf-8"))
    hook = cfg["zstore-prompt-logger"]
    pre = hook["PreInvocation"][0]
    stop = hook["Stop"][0]
    assert pre["command"] == "python ../tools/promptlog/log_prompt.py --tool gemini --phase before"
    assert stop["command"] == "python ../tools/promptlog/log_prompt.py --tool gemini --phase after"
    assert not (ONBOARD_ROOT / ".gemini").exists()
    assert ".agents/hooks.json" in onboard.HOOK_CONFIG_FILES


def test_pre_invocation_logs_only_first_invocation(isolated_repo: tuple[Path, Path]) -> None:
    repo, _ = isolated_repo
    env = {"ZCLASS_SKIP_SYNC": "1"}
    base = {
        "hookEventName": "PreInvocation",
        "conversationId": "conv-123",
        "modelName": "auto",
        "workspacePaths": [str(repo)],
        "lastUserInput": "Xin chào Z-Store",
    }
    r0 = _run_hook(repo, ["--tool", "gemini", "--phase", "before"], {**base, "invocationNum": 0}, env)
    r1 = _run_hook(repo, ["--tool", "gemini", "--phase", "before"], {**base, "invocationNum": 1}, env)
    assert r0.stdout == "{}\n" and r1.stdout == "{}\n"
    recs = _all_records(repo)
    assert len(recs) == 1
    assert recs[0]["prompt"] == "Xin chào Z-Store"
    assert recs[0]["session_id"] == "conv-123"
    assert recs[0]["model"] == "google - antigravity-auto"
    assert verify_prompts_dir(repo / "prompts") == []


def test_stop_camelcase_transcript_path_adds_summary(isolated_repo: tuple[Path, Path]) -> None:
    repo, _ = isolated_repo
    env = {"ZCLASS_SKIP_SYNC": "1"}
    _run_hook(
        repo,
        ["--tool", "gemini", "--phase", "before"],
        {"hookEventName": "PreInvocation", "invocationNum": 0, "lastUserInput": "2+2?"},
        env,
    )
    tr = repo / "transcript.jsonl"
    tr.write_text(
        "not json\n"
        + json.dumps({"role": "user", "content": "2+2?"})
        + "\n"
        + json.dumps({"role": "assistant", "content": "2 + 2 = 4."})
        + "\n",
        encoding="utf-8",
    )
    r = _run_hook(
        repo,
        ["--tool", "gemini", "--phase", "after"],
        {"hookEventName": "Stop", "transcriptPath": str(tr)},
        env,
    )
    assert r.stdout == "{}\n"
    summaries = json.loads(next((repo / "prompts").rglob("_summaries.json")).read_text(encoding="utf-8"))
    assert list(summaries.values()) == ["2 + 2 = 4."]
    assert verify_prompts_dir(repo / "prompts") == []


def test_phase_before_with_summary_passes_verify(isolated_repo: tuple[Path, Path]) -> None:
    repo, _ = isolated_repo
    r = _run_hook(
        repo,
        ["--tool", "gemini", "--phase", "before", "--prompt", "Chào", "--summary", "Đã chào lại"],
        None,
        {"ZCLASS_SKIP_SYNC": "1"},
    )
    assert r.returncode == 0
    recs = _all_records(repo)
    assert recs[0]["response_summary"] == "Đã chào lại"
    assert verify_prompts_dir(repo / "prompts") == []


def test_fifo_pending_queue_when_first_gets_403(
    isolated_repo: tuple[Path, Path], mock_zclass: tuple[MockZClassState, str]
) -> None:
    repo, _ = isolated_repo
    state, base_url = mock_zclass
    sync_client.save_credentials(base_url, VALID_API_KEY)
    hook = ["--tool", "gemini", "--phase", "before"]

    state.logs_status = 403
    _run_hook(repo, hook, {"prompt": "prompt một"})
    pending = sync_client.pending_sync_path(repo)
    assert pending.is_file()
    assert len(pending.read_text(encoding="utf-8").splitlines()) == 1
    assert not (repo / ".lab" / "rejected_sync.jsonl").exists()

    state.logs_status = 200
    _run_hook(repo, hook, {"prompt": "prompt hai"})
    recs = _all_records(repo)
    assert [e["hash"] for e in state.posted_logs] == [r["hash"] for r in recs]
    assert not pending.exists()


def test_missing_credentials_still_queues_genesis(isolated_repo: tuple[Path, Path]) -> None:
    repo, _ = isolated_repo
    _run_hook(repo, ["--tool", "gemini", "--phase", "before"], {"prompt": "chưa auth"})
    lines = sync_client.pending_sync_path(repo).read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["prev_hash"] == "GENESIS"


def test_backfill_pushes_prompts_in_order(
    isolated_repo: tuple[Path, Path], mock_zclass: tuple[MockZClassState, str]
) -> None:
    repo, _ = isolated_repo
    state, base_url = mock_zclass
    for t in ("một", "hai"):
        _run_hook(repo, ["--tool", "gemini", "--phase", "before"], {"prompt": t}, {"ZCLASS_SKIP_SYNC": "1"})
    sync_client.save_credentials(base_url, VALID_API_KEY)
    assert onboard.main(["sync-logs", "--backfill"]) == 0
    assert [e["hash"] for e in state.posted_logs] == [r["hash"] for r in _all_records(repo)]
