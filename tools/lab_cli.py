"""Alias tương thích ngược với `tools/lab_cli.py` ở repo bài lab chính."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if not __package__ and str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.onboard import (  # noqa: E402, F401
    build_parser,
    cmd_auth,
    cmd_check_prompts,
    cmd_doctor,
    cmd_init,
    cmd_kickoff,
    cmd_start,
    cmd_submit,
    cmd_sync_logs,
    cmd_whoami,
    main,
)


if __name__ == "__main__":
    raise SystemExit(main())
