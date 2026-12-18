#!/usr/bin/env python3
"""Kiểm tra tính toàn vẹn hash-chain của toàn bộ thư mục prompts/."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path


HASHED_FIELDS = ("lab", "model", "prev_hash", "prompt", "session_id", "tool", "ts")


def _compute_hash(record: dict[str, object]) -> str:
    body = {k: record[k] for k in HASHED_FIELDS if k in record}
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_prompts_dir(prompts_dir: Path) -> list[str]:
    errors: list[str] = []
    if not prompts_dir.is_dir():
        return errors

    for jsonl in sorted(prompts_dir.rglob("*.jsonl")):
        prev = "GENESIS"
        for line_no, raw in enumerate(jsonl.read_text(encoding="utf-8").splitlines(), start=1):
            if not raw.strip():
                continue
            try:
                rec = json.loads(raw)
            except json.JSONDecodeError as exc:
                errors.append(f"{jsonl}:{line_no}: JSON lỗi ({exc})")
                continue

            if rec.get("prev_hash") != prev:
                errors.append(
                    f"{jsonl}:{line_no}: Đứt chuỗi prev_hash (kỳ vọng {prev[:12]}..., thấy {str(rec.get('prev_hash'))[:12]}...)"
                )
            expected_h = _compute_hash(rec)
            if rec.get("hash") != expected_h:
                errors.append(f"{jsonl}:{line_no}: Sai chữ ký hash (dòng log có dấu hiệu bị sửa tay)")
            prev = str(rec.get("hash") or "")

    return errors


def _default_repo_root() -> Path:
    override = os.environ.get("ONBOARD_REPO_ROOT", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return Path(__file__).resolve().parents[2]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    root = _default_repo_root()
    prompts_dir = root / "prompts"
    errs = verify_prompts_dir(prompts_dir)
    if errs:
        print("[FAIL] Phát hiện bất thường trong prompt log:", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        return 1
    total = (
        sum(
            sum(1 for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip())
            for p in prompts_dir.rglob("*.jsonl")
        )
        if prompts_dir.is_dir()
        else 0
    )
    print(f"[OK] Prompt log hợp lệ ({total} dòng, hash-chain nguyên vẹn).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
