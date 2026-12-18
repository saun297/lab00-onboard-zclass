#!/usr/bin/env bash
# Trợ lý thiết lập buổi Onboard & Kick-off Z-Store Lab trên macOS / Linux.
set -euo pipefail

export PYTHONUTF8=1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

echo "============================================================"
echo "  Z-STORE LAB — TRỢ LÝ ONBOARD & KICK-OFF (macOS / Linux)"
echo "============================================================"
echo "Thư mục làm việc: ${REPO_ROOT}"
echo ""

# Bước 1: Kiểm tra uv
if ! command -v uv >/dev/null 2>&1; then
  echo "[FAIL] Chưa tìm thấy lệnh 'uv' trên máy." >&2
  echo "Hãy cài đặt uv bằng lệnh sau, sau đó mở lại terminal:" >&2
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh" >&2
  exit 1
fi

echo "[1/5] Đồng bộ môi trường Python 3.12 qua uv sync..."
uv sync

# Bước 2: Khởi tạo hooks & .lab/current = lab00
echo ""
echo "[2/5] Khởi tạo git hooks và kiểm tra 3 cấu hình Coding Agent..."
uv run python tools/onboard.py init

# Bước 3: Gắn API Key zClass
echo ""
echo "[3/5] Xác thực API Key zClass và lưu an toàn ngoài repo"
echo "  Mở https://zclass.zorinlab.space/student/keys để tạo API Key (bắt đầu bằng zst_live_...)."
read -r -p "Địa chỉ cổng zClass [https://zclass.zorinlab.space]: " ZCLASS_URL
ZCLASS_URL="${ZCLASS_URL:-https://zclass.zorinlab.space}"

read -r -p "Dán Personal API Key (nhấn Enter để bỏ qua): " API_KEY
if [[ -n "${API_KEY// }" ]]; then
  uv run python tools/onboard.py auth \
    --url "${ZCLASS_URL}" \
    --key "${API_KEY}" || echo "[WARN] Bước auth chưa thành công; bạn có thể thử lại sau."
else
  echo "[SKIP] Đã bỏ qua bước auth. Chạy lại sau bằng:"
  echo "  uv run python tools/onboard.py auth --url ${ZCLASS_URL} --key zst_live_..."
fi

# Bước 4: Chạy doctor & whoami
echo ""
echo "[4/5] Chẩn đoán sức khỏe môi trường (doctor)..."
uv run python tools/onboard.py doctor || true

echo ""
echo "Kiểm tra danh tính API Key zClass đang lưu trên máy (whoami)..."
uv run python tools/onboard.py whoami || true

# Bước 5: Tùy chọn chạy kickoff
echo ""
echo "[5/5] Kiểm chứng đường ống Prompt Log (kickoff)"
read -r -p "Bạn có muốn chạy thử 'kickoff --lab lab00 --accept' ngay bây giờ không? [Y/n]: " RUN_KICKOFF
RUN_KICKOFF="${RUN_KICKOFF:-Y}"
if [[ "${RUN_KICKOFF}" =~ ^[Yy]$ ]]; then
  read -r -p "Chọn công cụ Coding Agent bạn dự định dùng [claude/codex/gemini] (mặc định: claude): " TOOL_CHOICE
  case "${TOOL_CHOICE}" in
    claude|codex|gemini) ;;
    *) TOOL_CHOICE="claude" ;;
  esac
  uv run python tools/onboard.py kickoff --lab lab00 --tool "${TOOL_CHOICE}" --accept
fi

echo ""
echo "============================================================"
echo "Hoàn tất trợ lý Onboard! Tiếp theo bạn có thể mở Coding Agent"
echo "để thử hoàn thiện 'sandbox/hello_zstore.py' và chạy:"
echo "  uv run pytest sandbox/"
echo "============================================================"
