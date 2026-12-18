# Cẩm nang Xử lý Sự cố Onboard & Prompt Log (`TROUBLESHOOTING.md`)

Gặp lỗi khi cài đặt hay đồng bộ log là chuyện rất bình thường ở buổi đầu tiên — đừng lo lắng! Hãy đối chiếu đúng **triệu chứng / thông báo lỗi** bạn đang thấy trên màn hình theo 12 mục bên dưới và chạy lệnh xử lý tương ứng.

> **Mẹo chẩn đoán nhanh:** Trước khi tìm thủ công, hãy chạy lệnh sau để hệ thống tự chỉ ra mục nào đang lỗi:
> ```bash
> uv run python tools/onboard.py doctor
> ```

---

## 1. `'uv' is not recognized` / chưa nhận lệnh `uv` sau khi cài

### Triệu chứng
- Windows PowerShell: `uv : The term 'uv' is not recognized as the name of a cmdlet, function, script file, or operable program.`
- macOS / Linux: `zsh: command not found: uv` hoặc `bash: uv: command not found`.

### Nguyên nhân
Bộ cài `uv` đã ghi file thực thi vào thư mục `~/.local/bin` (hoặc `%USERPROFILE%\.local\bin` trên Windows) và cập nhật biến môi trường `PATH`, nhưng **cửa sổ terminal mở trước đó chưa nạp lại `PATH` mới**.

### Cách sửa
1. **Đóng hẳn** cửa sổ PowerShell / Terminal / VS Code hiện tại rồi mở lại một cửa sổ mới, sau đó thử `uv --version`.
2. Nếu mở lại vẫn chưa nhận:
   - **Windows PowerShell (nạp tạm cho phiên hiện tại và kiểm tra thư mục cài):**
     ```powershell
     $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
     uv --version
     ```
     Nếu lệnh trên chạy được, hãy thêm vĩnh viễn `%USERPROFILE%\.local\bin` vào biến `Path` của người dùng (*Start Menu → gõ "Edit environment variables for your account" → chọn `Path` → Edit → New → dán `%USERPROFILE%\.local\bin` → OK → mở lại terminal*).
   - **macOS / Linux:**
     ```bash
     export PATH="$HOME/.local/bin:$PATH"
     uv --version
     ```
     Thêm dòng `export PATH="$HOME/.local/bin:$PATH"` vào `~/.zshrc` (macOS) hoặc `~/.bashrc` (Linux), sau đó chạy `source ~/.zshrc` (hoặc `source ~/.bashrc`).

---

## 2. Windows PowerShell báo `running scripts is disabled on this system`

### Triệu chứng
Khi chạy `.\scripts\onboard.ps1` hoặc kích hoạt môi trường ảo trên Windows, PowerShell báo lỗi đỏ:
```text
File ...\onboard.ps1 cannot be loaded because running scripts is disabled on this system.
For more information, see about_Execution_Policies...
```

### Nguyên nhân
Chính sách bảo mật mặc định (`ExecutionPolicy = Restricted`) của Windows PowerShell chặn chạy file `.ps1` cục bộ.

### Cách sửa
Chọn 1 trong 2 cách an toàn sau (không cần quyền Administrator):

- **Cách 1 — Chỉ bỏ qua cho đúng 1 lần chạy script Onboard (an toàn nhất):**
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts/onboard.ps1
  ```
- **Cách 2 — Cho phép chạy script cục bộ cho riêng tài khoản của bạn:**
  ```powershell
  Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
  ```
  Bấm `Y` xác nhận rồi chạy lại `.\scripts\onboard.ps1`.

---

## 3. Lỗi đường dẫn Windows có dấu cách hoặc dấu tiếng Việt

### Triệu chứng
- Gõ `uv run onboard ...` hoặc `uv run lab ...` báo lỗi lạ như `Unable to create process using ...`, `FileNotFoundError`, hoặc không tìm thấy file khi thư mục nằm trong `OneDrive\Tài liệu\Phân tích dữ liệu\...`.

### Nguyên nhân
Một số file wrapper `.exe` trong `.venv\Scripts\` của Windows gặp vấn đề khi đường dẫn cha chứa dấu cách, dấu tiếng Việt hoặc quá dài (> 260 ký tự), hoặc khi OneDrive đang đồng bộ khóa file `.venv`.

### Cách sửa
1. **Cách nhanh ngay lập tức:** Luôn gọi trực tiếp qua Python bằng lệnh đầy đủ thay vì lệnh rút gọn:
   ```powershell
   uv run python tools/onboard.py init
   uv run python tools/onboard.py doctor
   uv run python tools/onboard.py check-prompts
   uv run python tools/onboard.py sync-logs
   ```
2. **Cách triệt để cho cả học kỳ:** Clone repo ra thư mục ngắn gọn, không dấu cách, không dấu tiếng Việt và nằm ngoài OneDrive, ví dụ:
   ```powershell
   mkdir C:\zstore -Force
   cd C:\zstore
   git clone <URL_REPO> onboard-zclass
   ```

---

## 4. Lỗi font / Unicode tiếng Việt trên terminal Windows

### Triệu chứng
- Chữ tiếng Việt in ra trên PowerShell / Command Prompt bị vỡ ký tự (ví dụ `Nguyá»…n VÄƒn An`, `Ä‘Ã£ Ä‘á»“ng bá»™`), hoặc Python báo `UnicodeEncodeError: 'charmap' codec can't encode character...`.

### Nguyên nhân
Terminal Windows mặc định dùng bảng mã cũ (`cp1252` / `cp437`) thay vì UTF-8 (`65001`).

### Cách sửa
Chạy 2 lệnh sau ở đầu phiên làm việc PowerShell (chúng tôi cũng đã cấu hình tự động trong `onboard.py` và `scripts/onboard.ps1`):

```powershell
chcp 65001
$env:PYTHONUTF8 = "1"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
```

> **Khuyên dùng:** Cài và sử dụng **Windows Terminal** (có sẵn trên Windows 11 hoặc tải từ Microsoft Store) — hiển thị tiếng Việt UTF-8 và bảng kết quả đẹp, sắc nét hơn hẳn Command Prompt cũ.

---

## 5. `git commit` / `git push` báo lỗi xác thực GitHub

### Triệu chứng
- `Author identity unknown — Please tell me who you are` khi lần đầu chạy `git commit` trên máy mới cài Git.
- Hoặc `git push` báo `remote: Support for password authentication was removed` / `Permission denied`.

### Nguyên nhân
1. Máy mới cài Git chưa từng đặt `user.name` và `user.email` cho Git (lệnh `onboard.py auth` chỉ lưu API Key zClass và không tự ý thay đổi cấu hình Git cá nhân của bạn).
2. GitHub không còn cho dùng mật khẩu tài khoản khi push qua HTTPS mà cần đăng nhập qua **Git Credential Manager** (trình duyệt) hoặc **Personal Access Token / SSH key**.

### Cách sửa
1. **Nếu máy mới chưa từng cấu hình Git** (gặp `Author identity unknown`), tự đặt tên & email GitHub của chính bạn (chỉ cần chạy nếu Git báo lỗi khi commit):
   ```bash
   git config --global user.name "Ten GitHub Cua Ban"
   git config --global user.email "email-github-cua-ban@example.com"
   ```
2. **Xác thực khi `git push`:**
   - Trên Windows: Git for Windows đi kèm **Git Credential Manager**. Khi `git push`, chọn **Sign in with your browser** rồi đăng nhập đúng tài khoản GitHub đã liên kết với zClass.
   - Nếu máy lưu nhầm tài khoản GitHub cũ của người khác: mở *Windows Credential Manager → Windows Credentials → xóa mục `git:https://github.com`* rồi `git push` lại để đăng nhập tài khoản của bạn.
   - Trên macOS / Linux: có thể dùng GitHub CLI (`gh auth login`) hoặc cấu hình SSH key theo hướng dẫn của GitHub.
3. **Kiểm tra tài khoản zClass đang gắn trên máy:** chạy `uv run python tools/onboard.py whoami` để xem API Key hiện tại đang thuộc về MSSV / tài khoản nào.

---

## 6. Codex CLI không tự ghi prompt log (`Untrusted project-local configuration`)

### Triệu chứng
- Bạn đã chat nhiều lượt với **Codex CLI**, nhưng kiểm tra thư mục `prompts/lab00/` vẫn trống trơn, hoặc Codex hiện dòng cảnh báo `Untrusted project-local configuration is disabled`.

### Nguyên nhân
Vì lý do bảo mật, Codex CLI chỉ chạy file hook cục bộ `.codex/hooks.json` khi:
1. Bạn mở `codex` **từ đúng thư mục gốc của repo** (`onboard-zclass/`), và
2. Bạn đã bấm chọn **Trust (Tin cậy)** thư mục dự án đó.

### Cách sửa
1. Thoát phiên Codex hiện tại (`/exit` hoặc `Ctrl+C`).
2. `cd` về đúng thư mục gốc `onboard-zclass/` (nơi có file `AGENTS.md` và `.codex/hooks.json`).
3. Chạy lại `codex`. Khi Codex hỏi có tin cậy thư mục này không, chọn **Yes / Trust project**.
4. Gửi 1 câu hỏi thử, sau đó chạy `uv run python tools/onboard.py check-prompts` để xác nhận file `.jsonl` đã xuất hiện trong `prompts/lab00/`.
5. Nếu bạn đang chạy Codex trên IDE/extension chưa hỗ trợ hook, xem thêm Mục 7 bên dưới.

---

## 7. Claude Code / Antigravity (App & `agy`) chưa kích hoạt hook tự động

### Triệu chứng
- Đã làm việc với Claude Code, Antigravity App / `agy` hoặc mở qua một tiện ích IDE khác, nhưng kiểm tra `prompts/lab00/` chưa có file `*_claude.jsonl` / `*_gemini.jsonl` (đuôi `gemini` là nhãn log nội bộ của Antigravity; hook nằm ở `.agents/hooks.json`, sự kiện `PreInvocation`/`Stop`).

### Nguyên nhân
- Mở agent sai thư mục gốc (không đứng ở `onboard-zclass/`), hoặc trên máy lệnh `python` không nằm trên PATH (chỉ có `python3` hoặc chỉ có trong `uv`), hoặc phiên bản IDE/client đang dùng chưa bắn sự kiện hook.

### Cách sửa
1. Kiểm tra `python --version` trong terminal. Trên macOS/Linux nếu chỉ có `python3`, hãy đảm bảo mở agent trong môi trường đã có `python` (hoặc kích hoạt `.venv/bin/activate` trước khi gọi agent).
2. Kiểm tra 3 file hook còn nguyên vẹn bằng `uv run python tools/onboard.py doctor`.
3. **Cơ chế dự phòng chính thức (khi hook chưa tự chạy):** Yêu cầu agent (hoặc tự bạn) gọi lệnh ghi log chuẩn qua script `log_prompt.py` với `--phase before` và ghi rõ model theo định dạng **`<provider> - <model>`** (tuyệt đối **không tự tạo hay sửa tay** file `.jsonl`):
   ```bash
   uv run python tools/promptlog/log_prompt.py \
     --tool claude \
     --phase before \
     --model "anthropic - claude-sonnet-4-5" \
     --prompt "Hoàn thiện 2 hàm trong sandbox/hello_zstore.py và chạy pytest kiểm tra" \
     --summary "Đã cài đặt format_student_badge và extract_last_digit_seed; pytest sandbox/ đạt 100%"
   ```
   *(Thay `--tool` thành `claude` / `codex` / `gemini` (Antigravity) và `--model` thành đúng model bạn dùng như `"openai - gpt-5-codex"` hoặc `"google - gemini-2.5-pro"`.)*
4. Sau đó chạy kiểm tra và đồng bộ:
   ```bash
   uv run python tools/onboard.py check-prompts
   uv run python tools/onboard.py sync-logs
   ```

---

## 8. Lỗi `HTTP 401` — API Key không hợp lệ hoặc đã bị thu hồi

### Triệu chứng
- Chạy `auth`, `whoami`, `sync-logs` hoặc `submit` báo:
  `[FAIL] Xác thực API Key thất bại (HTTP 401)` hoặc `UNAUTHENTICATED`.

### Nguyên nhân
- Bạn copy thiếu ký tự ở đầu/cuối khóa `zst_live_...`, hoặc dính dấu cách/xuống dòng khi dán.
- Hoặc khóa cũ đã bị bạn bấm **Revoke (Thu hồi)** trên cổng zClass.
- Hoặc bạn đang có biến môi trường cũ `ZCLASS_API_KEY` ghi đè lên file `~/.zstore-lab/credentials.json`.

### Cách sửa
1. Kiểm tra xem terminal có đang đặt biến môi trường `ZCLASS_API_KEY` cũ không:
   - PowerShell: `echo $env:ZCLASS_API_KEY` (nếu có giá trị cũ, xóa bằng `Remove-Item Env:ZCLASS_API_KEY`).
   - macOS / Linux: `echo "$ZCLASS_API_KEY"` (xóa bằng `unset ZCLASS_API_KEY`).
2. Mở [`https://zclass.zorinlab.space/student/keys`](https://zclass.zorinlab.space/student/keys), tạo một API Key mới.
3. Chạy lại lệnh `auth`:
   ```bash
   uv run python tools/onboard.py auth --url https://zclass.zorinlab.space --key zst_live_KHOA_MOI
   ```

---

## 9. Lỗi `HTTP 403` — Chưa liên kết MSSV hoặc chưa bấm Nhận lab trên zClass

### Triệu chứng
- Khi đẩy log (`sync-logs`), `kickoff --accept` hoặc `submit lab00`, hệ thống báo `HTTP 403 FORBIDDEN` (ví dụ: chưa hoàn tất liên kết MSSV hoặc chưa nhận bài lab).

### Nguyên nhân
1. Tài khoản GitHub trên zClass của bạn chưa hoàn thành bước nhập **MSSV + Họ tên** (Bước 1), hoặc hồ sơ đã bị giảng viên gỡ liên kết.
2. Bạn gửi log / nộp bài cho một mã lab (`lab00`, `lab01`...) mà bạn chưa bấm **Nhận bài (Accept)** trên web zClass.

### Cách sửa
1. Mở [`https://zclass.zorinlab.space`](https://zclass.zorinlab.space), kiểm tra hồ sơ xem đã hiện đúng MSSV và Lớp chưa (hoặc chạy `uv run python tools/onboard.py whoami`).
2. Vào mục **Danh sách Lab** trên zClass, tìm bài `lab00` (hoặc bài lab tương ứng) và bấm **Nhận bài**, hoặc chạy:
   ```bash
   uv run python tools/onboard.py kickoff --lab lab00 --accept
   ```
3. Nếu web báo `CONFLICT` (MSSV đã được gắn với tài khoản GitHub khác) hoặc tài khoản bị gỡ liên kết, hãy báo ngay cho giảng viên kiểm tra lại.

---

## 10. Lỗi `HTTP 409` — Bài lab đã đóng & cơ chế `.lab/rejected_sync.jsonl`

### Triệu chứng
- Chạy `sync-logs` thấy cảnh báo `Bỏ qua bản ghi bị từ chối vĩnh viễn (HTTP 409)` hoặc nhắc tới `.lab/rejected_sync.jsonl`.

### Nguyên nhân
Bài lab gắn trên dòng log cũ đó đã **quá hạn / đóng nhận log** trên zClass (hoặc mã lab không tồn tại / xung đột trạng thái). Thay vì để 1 dòng log cũ bị lỗi làm kẹt mãi toàn bộ các bài lab mới sau này, client sẽ tự tách riêng dòng bị từ chối vĩnh viễn sang **hàng đợi lưu vết `.lab/rejected_sync.jsonl`** và tiếp tục đồng bộ bình thường các bài đang mở.

### Cách sửa
1. Kiểm tra `.lab/current` xem bạn có đang để nhầm mã lab cũ đã đóng hay không:
   ```bash
   uv run python tools/onboard.py doctor
   ```
2. Đổi sang đúng mã lab đang mở hiện tại (ví dụ `lab00` hoặc `lab01`):
   ```bash
   uv run python tools/onboard.py start lab00
   ```
3. Các file gốc trong `prompts/<lab>/*.jsonl` vẫn được bảo toàn nguyên vẹn (không bị xóa) để đối chiếu khi cần.

---

## 11. Lỗi `HTTP 429` hoặc mất mạng giữa buổi (hàng đợi `.lab/pending_sync.jsonl`)

### Triệu chứng
- Giữa buổi mạng Wi-Fi trường chập chờn hoặc gửi quá nhanh gặp `HTTP 429 Too Many Requests` / `Lỗi mạng`, terminal hiện thông báo:
  `[promptlog sync queued] Chưa đẩy được lên zClass (...); đã lưu vào .lab/pending_sync.jsonl`.

### Nguyên nhân
Hệ thống được thiết kế **offline-first**: mất mạng **không bao giờ** làm gián đoạn việc làm bài hay làm mất prompt log. Bản ghi vẫn được ký SHA-256 vào `prompts/<lab>/*.jsonl` và xếp vào hàng đợi tạm `.lab/pending_sync.jsonl`.

### Cách sửa
1. Tiếp tục làm bài bình thường, **không xóa** thư mục `.lab/`.
2. Khi có mạng trở lại (hoặc đợi khoảng 30–60 giây nếu gặp `HTTP 429`), chạy đúng 1 lệnh:
   ```bash
   uv run python tools/onboard.py sync-logs
   ```
3. Khi thấy thông báo `[OK] Đã đồng bộ ... dòng log ... Đã xóa hàng đợi pending.`, mở [`https://zclass.zorinlab.space/student/logs`](https://zclass.zorinlab.space/student/logs) kiểm tra lại.

---

## 12. `check-prompts` báo đứt chuỗi `prev_hash` hoặc sai chữ ký `hash`

### Triệu chứng
Khi chạy `uv run python tools/onboard.py check-prompts` hoặc `git commit`, hệ thống chặn lại và báo đỏ:
- `Đứt chuỗi prev_hash (kỳ vọng ..., thấy ...)`
- hoặc `Sai chữ ký hash (dòng log có dấu hiệu bị sửa tay)`

### Nguyên nhân
Mỗi dòng trong `prompts/<lab>/*.jsonl` được móc nối thành một chuỗi băm mật mã **SHA-256** giống sổ cái: dòng sau chứa mã `hash` của dòng trước (`prev_hash`). Nếu ai đó **mở file `.jsonl` chỉnh sửa tay** (dù chỉ sửa 1 dấu cách, 1 ký tự, hay xóa bớt 1 dòng), hoặc trộn file bị conflict khi `git merge`, chữ ký sẽ lập tức không khớp.

### Cách xử lý trung thực
1. **Tuyệt đối không** dùng `git commit --no-verify` để lách hook, và **không** cố tính lại hash giả.
2. Nếu bạn vừa lỡ tay mở file `.jsonl` sửa thử trong lúc khám phá buổi Onboard (chưa commit):
   - Khôi phục lại bản nguyên vẹn từ lần commit gần nhất bằng:
     ```bash
     git checkout -- prompts/
     ```
   - Chạy lại `uv run python tools/onboard.py check-prompts`.
3. Nếu lỗi xảy ra do **xung đột Git (merge conflict)** hoặc máy bị sập nguồn ghi dở giữa dòng khi đang làm bài thật:
   - Giữ nguyên hiện trạng, chạy `uv run python tools/onboard.py check-prompts` chụp lại màn hình lỗi và nhắn cho giảng viên / trợ giảng để được hướng dẫn xử lý minh bạch.

---

## Vẫn chưa xử lý được?

Hãy chạy 2 lệnh sau và copy nguyên phần output (yên tâm: API Key đã được che tự động dạng `zst_live_...`) gửi cho giảng viên hoặc trợ giảng trên lớp:

```bash
uv run python tools/onboard.py doctor
uv run python tools/onboard.py check-prompts
```
