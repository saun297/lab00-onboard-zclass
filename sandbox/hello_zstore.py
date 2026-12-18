"""Bài tập khởi động buổi Onboard — Làm quen Coding Agent & Prompt Log.

Mục tiêu:
  Bạn sẽ mở Coding Agent (Claude Code, Codex CLI hoặc Gemini CLI) ngay tại thư mục
  gốc của `onboard-zclass/` và ra lệnh hoàn thiện 2 hàm nhỏ bên dưới, sau đó chạy:
      uv run pytest sandbox/

  Khi bạn trò chuyện với Agent để hoàn thiện 2 hàm này, hook ghi nhật ký prompt sẽ
  tự động ghi vào `prompts/lab00/` và đẩy lên cổng zClass để bạn kiểm chứng thực tế!
"""

from __future__ import annotations


def format_student_badge(mssv: str, full_name: str) -> str:
    """Tạo thẻ tên chuẩn cho thành viên mới gia nhập đội dữ liệu Z-Store.

    Quy ước định dạng:
    - Cắt bỏ khoảng trắng thừa ở đầu và cuối của `mssv` và `full_name`.
    - Gộp các khoảng trắng liên tiếp bên trong `full_name` thành đúng 1 dấu cách
      (ví dụ `"  Nguyễn   Văn  An "` -> `"Nguyễn Văn An"`).
    - Nếu `mssv` hoặc `full_name` bị trống sau khi làm sạch, ném `ValueError`.
    - Trả về chuỗi theo mẫu: `"[<mssv>] <full_name> — Z-Store Data Team"`.

    Ví dụ:
        >>> format_student_badge(" 221121514201 ", " Nguyễn   Văn An ")
        '[221121514201] Nguyễn Văn An — Z-Store Data Team'
    """
    cleaned_mssv = mssv.strip()
    cleaned_name = " ".join(full_name.split())
    if not cleaned_mssv or not cleaned_name:
        raise ValueError("mssv và full_name không được để trống sau khi làm sạch.")
    return f"[{cleaned_mssv}] {cleaned_name} — Z-Store Data Team"


def extract_last_digit_seed(mssv: str) -> int:
    """Lấy chữ số cuối cùng trong mã số sinh viên làm mã seed (0..9) làm quen Z-Store.

    Trong các buổi lab sau, mỗi sinh viên sẽ nhận một bộ dữ liệu ứng với mã `seed`
    từ 0 đến 9. Hàm khởi động này giúp bạn trích xuất chữ số cuối cùng từ chuỗi `mssv`.

    Quy ước:
    - Loại bỏ khoảng trắng thừa hai đầu của `mssv`.
    - Tìm tất cả các ký tự chữ số (`0`..`9`) có trong `mssv`.
    - Nếu không tìm thấy chữ số nào (chuỗi trống hoặc toàn chữ cái), ném `ValueError`.
    - Trả về chữ số cuối cùng dưới dạng số nguyên `int` (trong đoạn `0..9`).

    Ví dụ:
        >>> extract_last_digit_seed("221121514207")
        7
        >>> extract_last_digit_seed(" SV-2026-004 ")
        4
    """
    cleaned_mssv = mssv.strip()
    digits = [ch for ch in cleaned_mssv if "0" <= ch <= "9"]
    if not digits:
        raise ValueError("Không tìm thấy chữ số nào (0..9) trong mssv.")
    return int(digits[-1])
