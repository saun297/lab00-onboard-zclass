"""CLI Onboard & Kick-off cho sinh viên Z-Store Lab.

Chạy qua:
  uv run python tools/onboard.py <lệnh>
hoặc:
  uv run onboard <lệnh>
  uv run lab <lệnh>
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if not __package__ and str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.promptlog import sync_client  # noqa: E402
from tools.promptlog.verify_log import verify_prompts_dir  # noqa: E402

HOOK_CONFIG_FILES: tuple[str, ...] = (
    ".claude/settings.json",
    ".codex/hooks.json",
    ".agents/hooks.json",
)

DEFAULT_MODEL_BY_TOOL: dict[str, str] = {
    "claude": "anthropic - claude-sonnet-4-5",
    "codex": "openai - gpt-5-codex",
    "gemini": "google - gemini-2.5-pro",
}


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _get_repo_root() -> Path:
    override = os.environ.get("ONBOARD_REPO_ROOT", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return REPO_ROOT


def _normalize_lab_code(raw: str) -> str:
    lab_id = raw.strip().lower()
    if lab_id.isdigit():
        return f"lab{int(lab_id):02d}"
    return lab_id


def _run_cmd(
    args: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: float = 10.0,
) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            args,
            cwd=str(cwd) if cwd else None,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _git_get(repo_root: Path, key: str, scope: str | None = None) -> str:
    cmd = ["git", "config"]
    if scope in {"local", "global"}:
        cmd.append(f"--{scope}")
    cmd.extend(["--get", key])
    proc = _run_cmd(cmd, cwd=repo_root)
    if proc is None or proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def _git_set(repo_root: Path, key: str, value: str, scope: str = "local") -> tuple[bool, str]:
    flag = "--global" if scope == "global" else "--local"
    proc = _run_cmd(["git", "config", flag, key, value], cwd=repo_root)
    if proc is None:
        return False, "Không tìm thấy lệnh `git` trên máy."
    if proc.returncode != 0:
        return False, proc.stderr.strip() or proc.stdout.strip() or f"git exit {proc.returncode}"
    return True, ""


def _format_class_label(profile: dict[str, object]) -> str:
    parts = [
        str(profile.get("class_group") or "").strip(),
        str(profile.get("course_class") or "").strip(),
    ]
    cleaned = [p for p in parts if p]
    return " / ".join(cleaned) if cleaned else "(chưa gán)"


def _print_profile_table(profile: dict[str, object], *, needs_onboarding: bool = False) -> None:
    full_name = str(profile.get("full_name") or "").strip() or "(chưa cập nhật)"
    mssv = str(profile.get("mssv") or "").strip() or "(chưa liên kết)"
    class_label = _format_class_label(profile)
    github_user = str(profile.get("github_username") or "").strip() or "(chưa liên kết)"
    email = str(profile.get("email") or "").strip() or "(chưa có)"

    rows = [
        ("Họ và tên", full_name),
        ("MSSV", mssv),
        ("Lớp", class_label),
        ("GitHub", github_user),
        ("Email", email),
    ]
    print("+------------+--------------------------------------------------+")
    for label, val in rows:
        print(f"| {label:<10} | {val:<48} |")
    print("+------------+--------------------------------------------------+")
    if needs_onboarding or not str(profile.get("mssv") or "").strip():
        print(
            "[WARN] Tài khoản của bạn chưa liên kết MSSV trên zClass. "
            "Hãy mở https://zclass.zorinlab.space đăng nhập bằng GitHub và hoàn tất hồ sơ trước khi nhận lab."
        )


def _count_jsonl_entries(prompts_dir: Path) -> int:
    if not prompts_dir.is_dir():
        return 0
    total = 0
    for path in prompts_dir.rglob("*.jsonl"):
        try:
            total += sum(1 for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip())
        except OSError:
            pass
    return total


def _count_lines(file_path: Path) -> int:
    if not file_path.is_file():
        return 0
    try:
        return sum(1 for ln in file_path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip())
    except OSError:
        return 0


def cmd_init(args: argparse.Namespace) -> int:
    repo_root = _get_repo_root()
    lab_id = _normalize_lab_code(getattr(args, "lab", "lab00") or "lab00")

    ok, err = _git_set(repo_root, "core.hooksPath", ".githooks", scope="local")
    if ok:
        print("[OK] Đã kích hoạt git hooks tại `.githooks/` (tự kiểm tra và gom `prompts/` khi commit).")
    else:
        print(f"[WARN] Chưa cấu hình được git hooks (repo đã `git init` chưa?): {err}")

    missing_hooks = 0
    for cfg in HOOK_CONFIG_FILES:
        cfg_path = repo_root / cfg
        if cfg_path.is_file():
            try:
                json.loads(cfg_path.read_text(encoding="utf-8"))
                print(f"  [OK] Hook config `{cfg}` hợp lệ.")
            except json.JSONDecodeError as exc:
                missing_hooks += 1
                print(f"  [WARN] Hook config `{cfg}` bị lỗi JSON: {exc}")
        else:
            missing_hooks += 1
            print(f"  [WARN] Thiếu hook config `{cfg}`.")

    state_file = repo_root / ".lab" / "current"
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(lab_id + "\n", encoding="utf-8", newline="\n")
    print(f"[OK] Đã đặt bài lab hiện tại `.lab/current = {lab_id}`.")

    prompts_dir = repo_root / "prompts"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    errs = verify_prompts_dir(prompts_dir)
    if errs:
        print("[WARN] Phát hiện lỗi tính toàn vẹn trong `prompts/`:")
        for item in errs:
            print(f"  - {item}")
    else:
        total = _count_jsonl_entries(prompts_dir)
        print(f"[OK] Thư mục `prompts/` sẵn sàng (hiện có {total} bản ghi hợp lệ).")

    print("\nBước tiếp theo:")
    print("  1. Gắn API Key zClass vào máy:")
    print(f"     uv run python tools/onboard.py auth --url {sync_client.DEFAULT_ZCLASS_URL} --key zst_live_...")
    print("  2. Kiểm tra sức khỏe môi trường & danh tính API Key:")
    print("     uv run python tools/onboard.py doctor")
    print("     uv run python tools/onboard.py whoami")
    print("  Lưu ý cho Codex CLI: chọn Trust thư mục dự án khi Codex hỏi để bật ghi prompt log tự động.")
    return 0 if missing_hooks == 0 else 0


def cmd_start(args: argparse.Namespace) -> int:
    repo_root = _get_repo_root()
    lab_id = _normalize_lab_code(args.lab)
    state_file = repo_root / ".lab" / "current"
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(lab_id + "\n", encoding="utf-8", newline="\n")
    print(f"[OK] Đã chọn bài lab hiện tại: `{lab_id}`. Mọi prompt sẽ được lưu vào `prompts/{lab_id}/`.")
    return 0


def cmd_auth(args: argparse.Namespace) -> int:
    repo_root = _get_repo_root()
    try:
        normalized_url = sync_client.normalize_base_url(args.url)
    except ValueError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1

    api_key = str(args.key or "").strip()
    if not api_key:
        print("[FAIL] API key không được để trống.", file=sys.stderr)
        return 1

    profile: dict[str, object] | None = None
    needs_onboarding = False

    if not args.no_verify:
        creds = sync_client.Credentials(url=normalized_url, api_key=api_key)
        me_res = sync_client.fetch_me(creds)
        if not me_res.ok:
            if me_res.status == 401:
                print(
                    "[FAIL] Xác thực API Key thất bại (HTTP 401): API Key sai, đã bị thu hồi, "
                    f"hoặc server tại {normalized_url} chưa mở Bearer cho `/api/v1/me`.\n"
                    f"  - Kiểm tra hoặc tạo khóa mới tại: {normalized_url}/student/keys\n"
                    "  - Nếu bạn đang cấu hình offline (không có mạng), có thể thêm cờ `--no-verify`.",
                    file=sys.stderr,
                )
            elif me_res.status == 404:
                print(
                    f"[FAIL] Không tìm thấy endpoint `{normalized_url}/api/v1/me` (HTTP 404).\n"
                    f"  - Kiểm tra lại `--url` (mặc định: {sync_client.DEFAULT_ZCLASS_URL}) hoặc phiên bản server zClass.\n"
                    "  - Nếu chỉ muốn lưu cấu hình cục bộ, dùng thêm cờ `--no-verify`.",
                    file=sys.stderr,
                )
            else:
                status_info = f"HTTP {me_res.status}" if me_res.status is not None else "Lỗi kết nối mạng"
                print(
                    f"[FAIL] Không gọi được `{normalized_url}/api/v1/me` ({status_info}): {me_res.error_message}\n"
                    "  - Kiểm tra kết nối Internet hoặc dùng `--no-verify` nếu muốn lưu offline.",
                    file=sys.stderr,
                )
            return 1

        profile = sync_client.extract_user_profile(me_res.body)
        if isinstance(me_res.body, dict):
            needs_onboarding = bool(me_res.body.get("needs_onboarding", False))
        print(f"[OK] Xác thực API Key thành công tại {normalized_url}!")
        if profile is not None:
            _print_profile_table(profile, needs_onboarding=needs_onboarding)

    cred_path = sync_client.save_credentials(normalized_url, api_key)
    try:
        cred_path.resolve().relative_to(repo_root.resolve())
        print(
            "[WARN] Đường dẫn file credentials đang nằm trong thư mục repo git; hãy giữ nó ở ngoài repo.",
            file=sys.stderr,
        )
    except ValueError:
        pass

    print(f"[OK] Đã lưu thông tin xác thực zClass tại `{cred_path}` (key: `{sync_client.mask_api_key(api_key)}`).")

    return 0


def cmd_whoami(_args: argparse.Namespace) -> int:
    creds = sync_client.load_credentials()
    if creds is None:
        print(
            "[FAIL] Chưa tìm thấy thông tin đăng nhập zClass tại `~/.zstore-lab/credentials.json`.\n"
            "  Chạy lệnh sau để gắn API Key:\n"
            f"  uv run python tools/onboard.py auth --url {sync_client.DEFAULT_ZCLASS_URL} --key zst_live_...",
            file=sys.stderr,
        )
        return 1

    print(f"zClass URL : {creds.url}")
    print(f"API Key    : {sync_client.mask_api_key(creds.api_key)}")
    print(f"Cred file  : {sync_client.get_credentials_path()}")

    me_res = sync_client.fetch_me(creds)
    if not me_res.ok:
        status_info = f"HTTP {me_res.status}" if me_res.status is not None else "Lỗi mạng"
        print(f"[FAIL] Không lấy được hồ sơ từ `/api/v1/me` ({status_info}): {me_res.error_message}", file=sys.stderr)
        return 1

    profile = sync_client.extract_user_profile(me_res.body)
    needs_onboarding = bool(isinstance(me_res.body, dict) and me_res.body.get("needs_onboarding", False))
    if profile is None:
        print("[FAIL] Phản hồi `/api/v1/me` không chứa thông tin hồ sơ sinh viên.", file=sys.stderr)
        return 1

    _print_profile_table(profile, needs_onboarding=needs_onboarding)
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    repo_root = _get_repo_root()
    results: list[tuple[str, str, str, str]] = []  # (status, item, detail, fix_hint)

    def add(status: str, item: str, detail: str, fix: str = "") -> None:
        results.append((status, item, detail, fix))

    # 1. Python >= 3.12 & uv
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if sys.version_info >= (3, 12):
        add("OK", "Python", f"v{py_ver} (>= 3.12)")
    else:
        add("FAIL", "Python", f"v{py_ver} (cần >= 3.12)", "Cài Python 3.12 qua `uv python install 3.12`")

    uv_path = shutil.which("uv")
    if uv_path:
        uv_proc = _run_cmd([uv_path, "--version"])
        uv_ver = uv_proc.stdout.strip() if uv_proc and uv_proc.returncode == 0 else "đã cài"
        add("OK", "uv", uv_ver)
    else:
        add(
            "FAIL",
            "uv",
            "Không tìm thấy lệnh `uv` trên PATH",
            'Windows: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`',
        )

    # 2. Đường dẫn thư mục hiện tại
    path_str = str(repo_root)
    has_non_ascii = any(ord(ch) > 127 for ch in path_str)
    has_spaces = " " in path_str
    too_deep = len(path_str) > 100 or len(repo_root.parts) > 7
    if has_non_ascii or has_spaces or too_deep:
        reasons: list[str] = []
        if has_spaces:
            reasons.append("có dấu cách")
        if has_non_ascii:
            reasons.append("có dấu tiếng Việt/Unicode")
        if too_deep:
            reasons.append(f"quá dài/sâu ({len(path_str)} ký tự)")
        add(
            "WARN",
            "Đường dẫn repo",
            f"{path_str} ({', '.join(reasons)})",
            "Ưu tiên clone vào đường dẫn ngắn như `C:\\zstore\\onboard-zclass` hoặc luôn gọi `uv run python tools/onboard.py ...`",
        )
    else:
        add("OK", "Đường dẫn repo", path_str)

    # 3. Git & core.hooksPath
    git_path = shutil.which("git")
    if git_path:
        git_proc = _run_cmd([git_path, "--version"])
        git_ver = git_proc.stdout.strip() if git_proc and git_proc.returncode == 0 else "đã cài"
        add("OK", "Git", git_ver)
    else:
        add("FAIL", "Git", "Không tìm thấy lệnh `git`", "Cài Git tại https://git-scm.com/downloads rồi mở lại terminal")

    hooks_path = _git_get(repo_root, "core.hooksPath")
    if hooks_path == ".githooks":
        add("OK", "Git hooksPath", ".githooks")
    else:
        add(
            "WARN",
            "Git hooksPath",
            f"hiện tại: `{hooks_path or '(chưa bật)'}` (kỳ vọng `.githooks`)",
            "Chạy `uv run python tools/onboard.py init`",
        )

    # 4. 3 hook config files
    missing_or_bad: list[str] = []
    for cfg in HOOK_CONFIG_FILES:
        cfg_file = repo_root / cfg
        if not cfg_file.is_file():
            missing_or_bad.append(f"{cfg} (thiếu)")
            continue
        try:
            json.loads(cfg_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            missing_or_bad.append(f"{cfg} (JSON hỏng)")
    if not missing_or_bad:
        add("OK", "Hook configs (3)", ".claude/settings.json, .codex/hooks.json, .agents/hooks.json")
    else:
        add(
            "FAIL",
            "Hook configs",
            ", ".join(missing_or_bad),
            "Khôi phục lại file hook gốc từ repo (`git checkout -- .claude .codex .agents`)",
        )

    # 5. Coding Agent CLIs on PATH
    found_agents: list[str] = []
    for agent_cli in ("claude", "codex", "agy", "gemini"):
        exe = shutil.which(agent_cli)
        if not exe:
            continue
        ver_proc = _run_cmd([exe, "--version"], timeout=5.0)
        ver_text = ""
        if ver_proc and ver_proc.returncode == 0:
            first_line = (ver_proc.stdout or ver_proc.stderr).strip().splitlines()
            ver_text = first_line[0] if first_line else ""
        found_agents.append(f"{agent_cli} ({ver_text or 'installed'})")

    if found_agents:
        add("OK", "Coding Agent CLI", "; ".join(found_agents))
    else:
        add(
            "WARN",
            "Coding Agent CLI",
            "Chưa phát hiện `claude`, `codex` hoặc `agy` (Antigravity CLI) trên PATH",
            "Cài ít nhất 1 công cụ (xem Bước 0 trong README.md)",
        )

    # 6. Credentials + /api/v1/health + /api/v1/me
    cred_path = sync_client.get_credentials_path()
    creds = sync_client.load_credentials()
    if creds is None:
        add(
            "WARN",
            "zClass credentials",
            f"Chưa cấu hình ({cred_path})",
            f"Chạy `uv run python tools/onboard.py auth --url {sync_client.DEFAULT_ZCLASS_URL} --key zst_live_...`",
        )
    else:
        add("OK", "zClass credentials", f"{creds.url} (key: {sync_client.mask_api_key(creds.api_key)})")
        if getattr(args, "offline", False):
            add("WARN", "zClass kết nối", "Bỏ qua kiểm tra mạng (`--offline`)", "Chạy lại `doctor` không có `--offline`")
        else:
            health = sync_client.check_health(creds.url, timeout=5.0)
            if health.ok:
                st = (health.body or {}).get("status", "ok")
                db = (health.body or {}).get("database", "up")
                add("OK", "zClass /health", f"status={st}, database={db}")
            else:
                add(
                    "FAIL",
                    "zClass /health",
                    f"Lỗi kết nối ({health.status or 'network'}): {health.error_message}",
                    "Kiểm tra kết nối Internet hoặc URL zClass",
                )

            me_res = sync_client.fetch_me(creds, timeout=5.0)
            if me_res.ok:
                profile = sync_client.extract_user_profile(me_res.body) or {}
                mssv = str(profile.get("mssv") or "").strip()
                full_name = str(profile.get("full_name") or "").strip()
                if mssv:
                    add("OK", "zClass /me", f"{full_name} (MSSV: {mssv})")
                else:
                    add(
                        "WARN",
                        "zClass /me",
                        f"{full_name} (chưa liên kết MSSV)",
                        f"Mở {creds.url} để hoàn tất liên kết MSSV",
                    )
            else:
                add(
                    "FAIL",
                    "zClass /me",
                    f"Xác thực thất bại ({me_res.status or 'network'}): {me_res.error_message}",
                    f"Tạo lại API Key tại {creds.url}/student/keys rồi chạy lại lệnh `auth`",
                )

    # 7. .lab/current & prompts/ integrity
    current_file = repo_root / ".lab" / "current"
    if current_file.is_file() and current_file.read_text(encoding="utf-8").strip():
        cur_lab = current_file.read_text(encoding="utf-8").strip()
        add("OK", ".lab/current", f"Đang trỏ bài `{cur_lab}`")
    else:
        add("WARN", ".lab/current", "Chưa thiết lập bài lab hiện tại", "Chạy `uv run python tools/onboard.py init`")

    prompts_dir = repo_root / "prompts"
    errs = verify_prompts_dir(prompts_dir)
    if errs:
        add("FAIL", "Prompt log hash", f"Có {len(errs)} lỗi tính toàn vẹn", "Chạy `uv run python tools/onboard.py check-prompts` xem chi tiết")
    else:
        total = _count_jsonl_entries(prompts_dir)
        pending_count = _count_lines(sync_client.pending_sync_path(repo_root))
        if pending_count > 0:
            add(
                "WARN",
                "Prompt log hash",
                f"{total} dòng hợp lệ, nhưng còn {pending_count} mục chờ đồng bộ",
                "Chạy `uv run python tools/onboard.py sync-logs`",
            )
        else:
            add("OK", "Prompt log hash", f"{total} dòng hợp lệ, không có hàng đợi pending")

    print("=== Z-STORE ONBOARD DOCTOR ===")
    ok_cnt = warn_cnt = fail_cnt = 0
    for status, item, detail, fix in results:
        if status == "OK":
            ok_cnt += 1
        elif status == "WARN":
            warn_cnt += 1
        else:
            fail_cnt += 1
        print(f"[{status:<4}] {item:<20} | {detail}")
        if fix:
            print(f"       -> Gợi ý sửa: {fix}")

    print(f"\nTổng kết: {ok_cnt} OK | {warn_cnt} WARN | {fail_cnt} FAIL")
    return 1 if fail_cnt > 0 else 0


def cmd_kickoff(args: argparse.Namespace) -> int:
    repo_root = _get_repo_root()
    lab_code = _normalize_lab_code(args.lab)
    tool = args.tool
    model_str = (args.model or DEFAULT_MODEL_BY_TOOL.get(tool, f"{tool} - unknown")).strip()

    # 1. Ghi .lab/current
    state_file = repo_root / ".lab" / "current"
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(lab_code + "\n", encoding="utf-8", newline="\n")
    print(f"[OK] Đã gắn `.lab/current = {lab_code}`.")

    creds = sync_client.load_credentials()

    # 2. Tùy chọn gọi POST /api/v1/labs/<lab>/accept
    if args.accept:
        if creds is None:
            print("[WARN] Bỏ qua bước `--accept` vì chưa cấu hình API Key zClass (chạy lệnh `auth` trước).")
        else:
            acc_res = sync_client.accept_lab(creds, lab_code)
            if acc_res.ok:
                enrollment = (acc_res.body or {}).get("enrollment") if isinstance(acc_res.body, dict) else None
                seed_info = ""
                if isinstance(enrollment, dict) and enrollment.get("assigned_seed") is not None:
                    seed_info = f" (assigned_seed={enrollment['assigned_seed']})"
                print(f"[OK] Đã nhận bài `{lab_code}` trên zClass{seed_info}.")
            else:
                status_tag = f"HTTP {acc_res.status}" if acc_res.status is not None else "Lỗi mạng"
                print(
                    f"[WARN] Chưa nhận tự động được `{lab_code}` ({status_tag}: {acc_res.error_message}). "
                    "Nếu giảng viên chưa mở bài này trên zClass thì không sao — vẫn tiếp tục kiểm tra log cục bộ."
                )

    # 3. Chạy log_prompt.py (--phase before và --phase after)
    log_script = repo_root / "tools" / "promptlog" / "log_prompt.py"
    if not log_script.is_file():
        log_script = Path(__file__).resolve().parent / "promptlog" / "log_prompt.py"

    sub_env = os.environ.copy()
    sub_env["ONBOARD_REPO_ROOT"] = str(repo_root)
    sub_env["PYTHONUTF8"] = "1"
    if args.skip_sync:
        sub_env["ZCLASS_SKIP_SYNC"] = "1"

    kickoff_prompt = (
        f"Xin chào Z-Store! Kiểm tra kết nối và nhật ký prompt buổi Onboard ({lab_code}) "
        "bằng tiếng Việt có dấu."
    )
    kickoff_summary = (
        f"Đã hoàn tất bước kick-off {lab_code}: ghi log chuẩn SHA-256 hash-chain và "
        "kiểm chứng đường ống đồng bộ tới zClass."
    )

    before_proc = _run_cmd(
        [
            sys.executable,
            str(log_script),
            "--tool",
            tool,
            "--phase",
            "before",
            "--lab",
            lab_code,
            "--model",
            model_str,
            "--prompt",
            kickoff_prompt,
        ],
        cwd=repo_root,
        env=sub_env,
        timeout=15.0,
    )
    if before_proc is None or before_proc.returncode != 0:
        err_msg = before_proc.stderr.strip() if before_proc else "không chạy được log_prompt.py"
        print(f"[FAIL] Ghi bản ghi kick-off (--phase before) thất bại: {err_msg}", file=sys.stderr)
        return 1
    if before_proc.stderr.strip():
        print(f"  [log_prompt] {before_proc.stderr.strip()}")

    after_proc = _run_cmd(
        [
            sys.executable,
            str(log_script),
            "--tool",
            tool,
            "--phase",
            "after",
            "--lab",
            lab_code,
            "--summary",
            kickoff_summary,
        ],
        cwd=repo_root,
        env=sub_env,
        timeout=15.0,
    )
    if after_proc is None or after_proc.returncode != 0:
        err_msg = after_proc.stderr.strip() if after_proc else "không chạy được log_prompt.py"
        print(f"[FAIL] Ghi tóm tắt kick-off (--phase after) thất bại: {err_msg}", file=sys.stderr)
        return 1
    if after_proc.stderr.strip():
        print(f"  [log_prompt] {after_proc.stderr.strip()}")

    # 4. Kiểm tra file prompts/<lab>/*.jsonl và hash-chain SHA-256
    lab_prompts_dir = repo_root / "prompts" / lab_code
    jsonl_files = sorted(lab_prompts_dir.glob("*.jsonl")) if lab_prompts_dir.is_dir() else []
    if not jsonl_files:
        print(f"[FAIL] Không thấy file log nào được tạo trong `prompts/{lab_code}/`.", file=sys.stderr)
        return 1

    errs = verify_prompts_dir(repo_root / "prompts")
    if errs:
        print("[FAIL] Kiểm tra hash-chain SHA-256 thất bại:", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print(
        f"[OK] Đã tạo & xác minh SHA-256 hash-chain thành công: "
        f"`{jsonl_files[-1].relative_to(repo_root)}` (model: `{model_str}`)."
    )

    # 5. Đồng bộ bù nếu còn hàng đợi pending
    if args.skip_sync:
        print("[OK] Đã bỏ qua đồng bộ mạng theo cờ `--skip-sync`.")
    elif creds is None:
        print(
            "[WARN] Chưa cấu hình credentials nên bản ghi mới chỉ lưu cục bộ. "
            "Sau khi chạy `auth`, chạy `uv run python tools/onboard.py sync-logs`."
        )
    else:
        pending_file = sync_client.pending_sync_path(repo_root)
        if pending_file.is_file():
            summary = sync_client.sync_pending_logs(repo_root, creds)
            if summary.ok:
                print(
                    f"[OK] Đã đồng bộ bổ sung {summary.synced_entries} mục từ hàng đợi pending lên zClass."
                )
            else:
                print(
                    f"[WARN] Một số mục trong pending chưa đồng bộ xong ({summary.remaining_entries} còn lại):",
                    file=sys.stderr,
                )
                for err in summary.errors:
                    print(f"  - {err}", file=sys.stderr)
        else:
            print("[OK] Bản ghi kick-off và tóm tắt đã được đẩy trực tiếp lên zClass!")

        logs_url = f"{creds.url}/student/logs"
        print(f"\nHãy mở trình duyệt kiểm tra bản ghi vừa lên tại:\n  {logs_url}")

    return 0


def cmd_check_prompts(_args: argparse.Namespace) -> int:
    repo_root = _get_repo_root()
    prompts_dir = repo_root / "prompts"
    errs = verify_prompts_dir(prompts_dir)
    if errs:
        for e in errs:
            print(f"[FAIL] {e}", file=sys.stderr)
        return 1
    total = _count_jsonl_entries(prompts_dir)
    print(f"[OK] Toàn bộ prompt log hợp lệ ({total} dòng, hash-chain SHA-256 nguyên vẹn).")
    return 0


def cmd_sync_logs(args: argparse.Namespace) -> int:
    repo_root = _get_repo_root()
    creds = sync_client.load_credentials()
    if creds is None:
        print(
            "[FAIL] Chưa cấu hình thông tin xác thực zClass. Chạy:\n"
            f"  uv run python tools/onboard.py auth --url {sync_client.DEFAULT_ZCLASS_URL} --key zst_live_...",
            file=sys.stderr,
        )
        return 1

    if getattr(args, "backfill", False):
        try:
            bf = sync_client.backfill_logs(repo_root, creds, batch_size=args.batch_size)
        except ValueError as exc:
            print(f"[FAIL] {exc}", file=sys.stderr)
            return 1
        if bf.ok:
            print(
                f"[OK] Backfill {bf.synced_entries}/{bf.total_entries} dòng từ prompts/ "
                f"(accepted={bf.accepted}, duplicates={bf.duplicates}, flagged={bf.flagged})."
            )
            return 0
        print(f"[FAIL] Backfill chưa hoàn tất ({bf.synced_entries}/{bf.total_entries}).", file=sys.stderr)
        for err in bf.errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    pending_file = sync_client.pending_sync_path(repo_root)
    if not pending_file.is_file():
        print("[OK] Không có prompt log nào đang chờ đồng bộ.")
        return 0

    try:
        summary = sync_client.sync_pending_logs(
            repo_root,
            creds,
            batch_size=args.batch_size,
        )
    except ValueError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1

    if summary.total_entries == 0:
        print("[OK] Không có prompt log nào đang chờ đồng bộ.")
        return 0

    if summary.ok:
        print(
            f"[OK] Đã đồng bộ {summary.synced_entries} dòng log "
            f"({summary.batches_sent} lô; accepted={summary.accepted}, "
            f"duplicates={summary.duplicates}, flagged={summary.flagged}). Đã xóa hàng đợi pending."
        )
        return 0

    print(
        f"[FAIL] Đồng bộ chưa hoàn tất: đã gửi {summary.synced_entries}/{summary.total_entries} dòng, "
        f"còn giữ lại {summary.remaining_entries} dòng trong `.lab/pending_sync.jsonl`.",
        file=sys.stderr,
    )
    for err in summary.errors:
        print(f"  - {err}", file=sys.stderr)
    return 1


def cmd_submit(args: argparse.Namespace) -> int:
    lab_code = _normalize_lab_code(args.lab)
    if not sync_client.LAB_CODE_RE.match(lab_code):
        print(
            f"[FAIL] Mã bài lab không hợp lệ: `{lab_code}` (định dạng chuẩn: lab00, lab01, lab02, lab9a...).",
            file=sys.stderr,
        )
        return 1

    repo_url = str(args.repo or "").strip()
    if not sync_client.GITHUB_REPO_RE.match(repo_url):
        print(
            f"[FAIL] URL repository GitHub không hợp lệ: `{repo_url}` "
            "(định dạng chuẩn: https://github.com/<owner>/<repo>).",
            file=sys.stderr,
        )
        return 1

    creds = sync_client.load_credentials()
    if creds is None:
        print(
            "[FAIL] Chưa cấu hình thông tin xác thực zClass. Chạy:\n"
            f"  uv run python tools/onboard.py auth --url {sync_client.DEFAULT_ZCLASS_URL} --key zst_live_...",
            file=sys.stderr,
        )
        return 1

    res = sync_client.submit_lab(creds, lab_code, repo_url)
    if not res.ok:
        status_info = f"HTTP {res.status}" if res.status is not None else "Lỗi mạng"
        print(f"[FAIL] Nộp bài `{lab_code}` thất bại ({status_info}): {res.error_message}", file=sys.stderr)
        return 1

    print(f"[OK] Đã nộp bài `{lab_code}` thành công!")
    enrollment = (res.body or {}).get("enrollment") if isinstance(res.body, dict) else None
    if isinstance(enrollment, dict):
        submitted_repo = enrollment.get("github_repo_url") or repo_url
        assigned_seed = enrollment.get("assigned_seed")
        submitted_at = enrollment.get("submitted_at")
        print(f"  - Repo: {submitted_repo}")
        if assigned_seed is not None:
            print(f"  - Assigned seed: {assigned_seed}")
        if submitted_at:
            print(f"  - Thời điểm nộp: {submitted_at}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="onboard",
        description="Công cụ Onboard, chẩn đoán môi trường và đồng bộ Prompt Log cho Z-Store Lab",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser(
        "init",
        aliases=["setup"],
        help="Kích hoạt git hook `.githooks`, kiểm tra 3 file hook agent và tạo `.lab/current = lab00`",
    )
    sp.add_argument("--lab", default="lab00", help="Mã bài lab khởi tạo mặc định (mặc định: lab00)")
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser(
        "auth",
        help="Xác thực API Key qua GET /api/v1/me và lưu credentials.json ngoài repo",
    )
    sp.add_argument(
        "--url",
        default=sync_client.DEFAULT_ZCLASS_URL,
        help=f"Địa chỉ cổng zClass (mặc định: {sync_client.DEFAULT_ZCLASS_URL})",
    )
    sp.add_argument("--key", required=True, help="Personal API Key tạo từ cổng zClass (dạng zst_live_...)")
    sp.add_argument(
        "--no-verify",
        action="store_true",
        help="Bỏ qua gọi GET /api/v1/me và chỉ lưu credentials cục bộ (chế độ offline)",
    )
    sp.set_defaults(func=cmd_auth)

    sp = sub.add_parser("whoami", help="Kiểm tra API Key zClass đang lưu trên máy thuộc tài khoản sinh viên nào")
    sp.set_defaults(func=cmd_whoami)

    sp = sub.add_parser("doctor", help="Tự chẩn đoán toàn bộ môi trường Python, uv, Git, Hook, Agent CLI và zClass")
    sp.add_argument("--offline", action="store_true", help="Bỏ qua kiểm tra kết nối mạng tới zClass")
    sp.set_defaults(func=cmd_doctor)

    sp = sub.add_parser("kickoff", help="Chạy kiểm chứng end-to-end đường ống ghi & đồng bộ prompt log buổi Onboard")
    sp.add_argument("--lab", default="lab00", help="Mã bài lab kick-off (mặc định: lab00)")
    sp.add_argument(
        "--tool",
        choices=["claude", "codex", "gemini"],
        default="claude",
        help="Tên Coding Agent mô phỏng cho bản ghi kick-off (mặc định: claude)",
    )
    sp.add_argument(
        "--model",
        default=None,
        help="Chuỗi model theo định dạng '<provider> - <model>' (mặc định suy theo --tool)",
    )
    sp.add_argument(
        "--accept",
        action="store_true",
        help="Tự động gọi POST /api/v1/labs/<lab>/accept để nhận bài trên zClass nếu GV đã mở",
    )
    sp.add_argument(
        "--skip-sync",
        action="store_true",
        help="Chỉ ghi log cục bộ và kiểm tra SHA-256, không đẩy lên zClass",
    )
    sp.set_defaults(func=cmd_kickoff)

    sp = sub.add_parser("start", help="Đánh dấu bài lab đang làm (vd. `uv run python tools/onboard.py start lab00`)")
    sp.add_argument("lab", help="Mã bài lab (vd. lab00, lab01, 01, lab9a)")
    sp.set_defaults(func=cmd_start)

    sp = sub.add_parser("check-prompts", help="Kiểm tra tính toàn vẹn hash-chain SHA-256 trong prompts/")
    sp.set_defaults(func=cmd_check_prompts)

    sp = sub.add_parser("sync-logs", help="Đồng bộ bù các prompt log trong .lab/pending_sync.jsonl lên zClass")
    sp.add_argument(
        "--batch-size",
        type=int,
        default=sync_client.MAX_BATCH_SIZE,
        help=f"Số dòng tối đa mỗi lô gửi lên server (1..{sync_client.MAX_BATCH_SIZE}, mặc định: {sync_client.MAX_BATCH_SIZE})",
    )
    sp.add_argument(
        "--backfill",
        action="store_true",
        help="Đẩy bù toàn bộ prompts/<lab>/*.jsonl theo thứ tự file (server bỏ qua bản ghi trùng)",
    )
    sp.set_defaults(func=cmd_sync_logs)

    sp = sub.add_parser("submit", help="Nộp link repository GitHub của bài lab lên zClass")
    sp.add_argument("lab", help="Mã bài lab (vd. lab00, lab01, 01, lab9a)")
    sp.add_argument("--repo", required=True, help="Link repository GitHub (vd. https://github.com/<owner>/<repo>)")
    sp.set_defaults(func=cmd_submit)

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
