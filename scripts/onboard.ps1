#Requires -Version 5.1
<#
.SYNOPSIS
    Trợ lý thiết lập buổi Onboard & Kick-off Z-Store Lab trên Windows PowerShell.
.DESCRIPTION
    Chạy tuần tự: kiểm tra `uv` -> `uv sync` -> `init` -> nhập API Key & `auth`
    -> `doctor` & `whoami` -> tùy chọn chạy `kickoff --lab lab00 --accept`.
#>

$ErrorActionPreference = "Stop"

try {
    [Console]::InputEncoding  = [System.Text.UTF8Encoding]::new($false)
    [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
    $OutputEncoding = [System.Text.UTF8Encoding]::new($false)
} catch {
    # Giữ nguyên nếu host không hỗ trợ đổi console encoding
}
$env:PYTHONUTF8 = "1"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  Z-STORE LAB — TRỢ LÝ ONBOARD & KICK-OFF (WINDOWS)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Thư mục làm việc: $RepoRoot`n"

# Bước 1: Kiểm tra uv
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "[FAIL] Chưa tìm thấy lệnh 'uv' trên máy." -ForegroundColor Red
    Write-Host "Hãy cài đặt uv bằng lệnh sau, sau đó đóng và mở lại PowerShell:" -ForegroundColor Yellow
    Write-Host '  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"'
    exit 1
}
Write-Host "[1/5] Đồng bộ môi trường Python 3.12 qua uv sync..." -ForegroundColor Green
uv sync
if ($LASTEXITCODE -ne 0) {
    Write-Host "[FAIL] 'uv sync' thất bại. Xem thêm TROUBLESHOOTING.md." -ForegroundColor Red
    exit $LASTEXITCODE
}

# Bước 2: Khởi tạo hooks & .lab/current = lab00
Write-Host "`n[2/5] Khởi tạo git hooks và kiểm tra 3 cấu hình Coding Agent..." -ForegroundColor Green
uv run python tools/onboard.py init
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Bước 3: Gắn API Key zClass
Write-Host "`n[3/5] Xác thực API Key zClass và lưu an toàn ngoài repo" -ForegroundColor Green
Write-Host "  Mở https://zclass.zorinlab.space/student/keys để tạo API Key (bắt đầu bằng zst_live_...)."
$ZClassUrl = Read-Host "Địa chỉ cổng zClass (nhấn Enter để dùng mặc định https://zclass.zorinlab.space)"
if ([string]::IsNullOrWhiteSpace($ZClassUrl)) {
    $ZClassUrl = "https://zclass.zorinlab.space"
}

$ApiKey = Read-Host "Dán Personal API Key (bỏ trống nếu muốn bỏ qua bước này)"
if (-not [string]::IsNullOrWhiteSpace($ApiKey)) {
    uv run python tools/onboard.py auth --url $ZClassUrl --key $ApiKey.Trim()
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[WARN] Bước auth chưa thành công. Bạn có thể kiểm tra lại key và chạy lại sau." -ForegroundColor Yellow
    }
} else {
    Write-Host "[SKIP] Đã bỏ qua bước auth. Chạy lại sau bằng:" -ForegroundColor Yellow
    Write-Host "  uv run python tools/onboard.py auth --url $ZClassUrl --key zst_live_..."
}

# Bước 4: Chạy doctor & whoami
Write-Host "`n[4/5] Chẩn đoán sức khỏe môi trường (doctor)..." -ForegroundColor Green
uv run python tools/onboard.py doctor

Write-Host "`nKiểm tra danh tính API Key zClass đang lưu trên máy (whoami)..." -ForegroundColor Green
uv run python tools/onboard.py whoami

# Bước 5: Tùy chọn chạy kickoff
Write-Host "`n[5/5] Kiểm chứng đường ống Prompt Log (kickoff)" -ForegroundColor Green
$RunKickoff = Read-Host "Bạn có muốn chạy thử 'kickoff --lab lab00 --accept' ngay bây giờ không? [Y/n]"
if ([string]::IsNullOrWhiteSpace($RunKickoff) -or $RunKickoff -match "^[Yy]") {
    $ToolChoice = Read-Host "Chọn công cụ Coding Agent bạn dự định dùng [claude/codex/gemini] (mặc định: claude)"
    if ($ToolChoice -notin @("claude", "codex", "gemini")) {
        $ToolChoice = "claude"
    }
    uv run python tools/onboard.py kickoff --lab lab00 --tool $ToolChoice --accept
}

Write-Host "`n============================================================" -ForegroundColor Cyan
Write-Host "Hoàn tất trợ lý Onboard! Tiếp theo bạn có thể mở Coding Agent" -ForegroundColor Cyan
Write-Host "để thử hoàn thiện 'sandbox/hello_zstore.py' và chạy:" -ForegroundColor Cyan
Write-Host "  uv run pytest sandbox/" -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Cyan
