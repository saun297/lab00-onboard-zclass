"""Bộ kiểm thử công khai cho bài tập khởi động `sandbox/hello_zstore.py`.

Lưu ý: Không chỉnh sửa file này. Hãy hoàn thiện 2 hàm trong `sandbox/hello_zstore.py`
rồi chạy:
    uv run pytest sandbox/
"""

from __future__ import annotations

import pytest

from sandbox.hello_zstore import extract_last_digit_seed, format_student_badge


def test_format_student_badge_basic() -> None:
    assert (
        format_student_badge("221121514201", "Nguyễn Văn An")
        == "[221121514201] Nguyễn Văn An — Z-Store Data Team"
    )


def test_format_student_badge_trims_and_collapses_spaces() -> None:
    assert (
        format_student_badge("  221121514209  ", "  Trần   Thị   Bình  ")
        == "[221121514209] Trần Thị Bình — Z-Store Data Team"
    )


@pytest.mark.parametrize(
    ("mssv", "full_name"),
    [
        ("", "Nguyễn Văn An"),
        ("   ", "Nguyễn Văn An"),
        ("221121514201", ""),
        ("221121514201", "   "),
    ],
)
def test_format_student_badge_rejects_blank_inputs(mssv: str, full_name: str) -> None:
    with pytest.raises(ValueError):
        format_student_badge(mssv, full_name)


def test_extract_last_digit_seed_numeric_mssv() -> None:
    assert extract_last_digit_seed("221121514207") == 7
    assert extract_last_digit_seed("221121514200") == 0


def test_extract_last_digit_seed_with_prefix_and_spaces() -> None:
    assert extract_last_digit_seed("  SV-2026-004  ") == 4
    assert extract_last_digit_seed("DUE_9") == 9


@pytest.mark.parametrize("bad_mssv", ["", "   ", "ABC-XYZ"])
def test_extract_last_digit_seed_rejects_no_digits(bad_mssv: str) -> None:
    with pytest.raises(ValueError):
        extract_last_digit_seed(bad_mssv)
