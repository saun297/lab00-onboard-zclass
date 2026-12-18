# Chào mừng gia nhập đội dữ liệu Z-Store — Cẩm nang Onboard & Kick-off (`lab00`)

> **Thời lượng dự kiến:** 15 – 20 phút  
> **Học phần:** Phân tích Dữ liệu bằng Python (2026)  
> **Cổng học tập:** [`https://zclass.zorinlab.space`](https://zclass.zorinlab.space)  
> **Slide tóm tắt nhanh (5 trang):** mở trực tiếp tệp [`slide_onboard.html`](slide_onboard.html) bằng trình duyệt để xem nhanh toàn bộ lộ trình Onboard trước khi thao tác.

Chào bạn! Trước khi bước vào các buổi thực hành phân tích dữ liệu bán lẻ thực tế cùng chuỗi **Z-Store** (`lab01` trở đi), chúng ta sẽ dành 15–20 phút ở buổi **Onboard (`lab00`)** này để chuẩn bị "bộ đồ nghề" trên máy tính cá nhân cho thật trơn tru:

1. Cài xong **Git**, **uv** (tự quản lý Python 3.12 gọn gàng, không xung đột máy) và **1 Coding Agent** (Claude Code, Codex CLI hoặc Antigravity App / Antigravity CLI `agy`).
2. Liên kết tài khoản **GitHub ↔ MSSV** trên cổng **zClass** và gắn **API Key** vào máy an toàn (ngoài thư mục git).
3. Kiểm chứng **đường ống ghi Nhật ký Prompt (Prompt Log)** có chữ ký chống sửa tay SHA-256 chạy thông suốt từ máy bạn lên cổng zClass — giúp buổi lab chính thức đầu tiên không bị vướng lỗi kỹ thuật.

---

## Checklist hoàn thành buổi Onboard (7 bước)

Bạn có thể đánh dấu từng mục khi hoàn thành:

- [ ] **Bước 0:** Máy đã có `git`, `uv` (Python 3.12) và ít nhất 1 Coding Agent (`claude` / `codex` / `agy`).
- [ ] **Bước 1:** Đã đăng nhập `https://zclass.zorinlab.space` bằng GitHub và liên kết đúng **MSSV + Họ và tên + Lớp**.
- [ ] **Bước 2:** Đã clone `onboard-zclass`, chạy `uv sync` và `uv run python tools/onboard.py init`.
- [ ] **Bước 3:** Đã tạo Personal API Key trên zClass (`/student/keys`) và chạy `auth` thành công.
- [ ] **Bước 4:** Chạy `doctor` và `whoami` đều báo **`[OK]`** (không còn mục `[FAIL]`, đúng tài khoản zClass của bạn).
- [ ] **Bước 5:** Đã chạy thử `kickoff --lab lab00` (và hoàn thiện bài khởi động `sandbox/hello_zstore.py` với Coding Agent), thấy file `prompts/lab00/*.jsonl`, `check-prompts` xanh và nhìn thấy bản ghi xuất hiện trên [`zclass.zorinlab.space/student/logs`](https://zclass.zorinlab.space/student/logs).
- [ ] **Bước 6:** (Nếu giảng viên yêu cầu) Đã push lên GitHub cá nhân và chạy `submit lab00`.

> **Mẹo chạy nhanh bằng Trợ lý tự động:** Nếu bạn đã xong Bước 0 và Bước 1, sau khi clone repo bạn có thể chạy thẳng trợ lý tương tác đi qua Bước 2 → Bước 5:
> - **Windows PowerShell:** `powershell -ExecutionPolicy Bypass -File scripts/onboard.ps1`
> - **macOS / Linux:** `bash scripts/onboard.sh`
>
> Tuy nhiên, bạn vẫn nên đọc qua từng bước bên dưới để hiểu rõ máy mình vừa làm gì và chủ động xử lý khi sang các bài lab chính thức.

---

## Bước 0: Cài đặt công cụ nền tảng (`Git`, `uv`, Coding Agent)

### 0.1. Cài đặt Git

- **Windows:** Tải bộ cài chính chủ tại [https://git-scm.com/downloads/win](https://git-scm.com/downloads/win) → bấm Next giữ nguyên mặc định.
- **macOS:** Mở Terminal gõ `xcode-select --install` (hoặc `brew install git`).
- **Linux (Ubuntu/Debian):** `sudo apt update && sudo apt install -y git`

Kiểm tra lại bằng lệnh:

```bash
git --version
```

*Kết quả kỳ vọng:* `git version 2.4x.x ...`

### 0.2. Cài đặt `uv` (Trình quản lý Python 3.12 & gói thư viện siêu nhanh)

Thay vì phải tự tải nhiều bản Python rời rạc dễ lỗi PATH, toàn khóa học dùng **`uv`**. Chỉ cần cài `uv`, khi chạy `uv sync` nó sẽ tự tải đúng Python 3.12 và thư viện cần thiết vào môi trường ảo `.venv/` riêng của từng repo.

- **Windows (PowerShell):**
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```
- **macOS / Linux:**
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

> **Quan trọng:** Sau khi cài xong `uv`, hãy **đóng cửa sổ terminal cũ và mở một cửa sổ terminal mới**, rồi kiểm tra:

```bash
uv --version
```

*Kết quả kỳ vọng:* `uv 0.x.x (...)`

*(Nếu Windows báo `'uv' is not recognized`, xem ngay Mục 1 trong [TROUBLESHOOTING.md](TROUBLESHOOTING.md).)*

### 0.3. Cài đặt 1 trong 3 Coding Agent CLI

Học phần cho phép bạn dùng **bất kỳ công cụ nào** trong 3 Coding Agent sau (chỉ cần cài **ít nhất 1 công cụ** bạn quen tay hoặc có tài khoản):

| Công cụ | Yêu cầu nền | Lệnh cài đặt nhanh | Khởi chạy trong repo |
|---|---|---|---|
| **Claude Code** | Node.js >= 18 hoặc bộ cài native | `npm install -g @anthropic-ai/claude-code` | `claude` |
| **Codex CLI** | Node.js >= 18 | `npm install -g @openai/codex` | `codex` |
| **Antigravity CLI (`agy`)** / Antigravity App | Cài theo hướng dẫn chính thức của Antigravity (App kèm lệnh `agy`) | Cài Antigravity rồi đăng nhập tài khoản Google | `agy` |

Nếu máy chưa có **Node.js** (để có lệnh `npm`), tải bản **LTS** tại [https://nodejs.org](https://nodejs.org), cài xong mở lại terminal rồi chạy một trong ba lệnh ở bảng trên.

Kiểm tra nhanh công cụ bạn vừa cài (ví dụ với `claude`, thay bằng `codex` hoặc `agy` tương ứng):

```bash
claude --version
```

> **Lưu ý đặc biệt với Codex CLI:** Lần đầu mở `codex` trong thư mục dự án, Codex sẽ hỏi bạn có **Trust (Tin cậy)** thư mục này không. Hãy chọn **Yes / Trust** để Codex kích hoạt hook ghi nhật ký prompt ở `.codex/hooks.json`.

---

## Bước 1: Đăng nhập zClass & liên kết hồ sơ sinh viên

1. Mở trình duyệt truy cập **[`https://zclass.zorinlab.space`](https://zclass.zorinlab.space)**.
2. Bấm **Đăng nhập bằng GitHub** (dùng đúng tài khoản GitHub cá nhân bạn sẽ nộp bài suốt học kỳ).
3. Ở màn hình liên kết hồ sơ lần đầu, nhập thật chính xác:
   - **MSSV** (chuỗi chỉ gồm các chữ số, ví dụ: `231124029217`),
   - **Họ và tên** (bạn tự nhập tiếng Việt có dấu đầy đủ, ví dụ: `Nguyễn Văn An`),
   - **Lớp học phần / Lớp sinh hoạt** (chọn từ gợi ý hoặc nhập tay, có thể để trống nếu chưa rõ).
4. Kiểm tra lại chính tả thật kỹ trước khi bấm xác nhận — vì **MSSV chỉ liên kết duy nhất 1 lần** để chống mạo danh. Nếu chẳng may gõ nhầm, hãy báo giảng viên hỗ trợ.

---

## Bước 2: Tải repo `onboard-zclass`, cài môi trường & khởi tạo (`init`)

### 2.1. Chọn thư mục lưu bài gọn gàng (tránh lỗi đường dẫn Windows)

Trên Windows, nếu bạn đặt thư mục bài làm quá sâu hoặc chứa dấu cách / dấu tiếng Việt (như `C:\Users\Admin\OneDrive\Tài liệu\Học kỳ 2\...`), một số lệnh rút gọn như `uv run onboard` đôi khi bị lỗi.

Hãy tạo một thư mục ngắn gọn, không dấu (ví dụ `C:\zstore` trên Windows hoặc `~/zstore` trên macOS/Linux) rồi clone repo vào đó:

**Windows (PowerShell):**
```powershell
mkdir C:\zstore -Force
cd C:\zstore
git clone https://github.com/hoainamdinh/lab00-onboard-zclass.git onboard-zclass
cd onboard-zclass
```

**macOS / Linux:**
```bash
mkdir -p ~/zstore && cd ~/zstore
git clone https://github.com/hoainamdinh/lab00-onboard-zclass.git onboard-zclass
cd onboard-zclass
```

*(Nếu lớp dùng GitHub Classroom cho buổi Onboard, hãy thay URL trên bằng link repo cá nhân của bạn.)*

### 2.2. Đồng bộ Python 3.12 và thư viện (`uv sync`)

```bash
uv sync
```

Lệnh này đọc file `pyproject.toml`, tự tạo thư mục môi trường ảo `.venv/` dùng đúng Python 3.12 và cài đặt `pytest` cùng 2 lệnh CLI (`onboard` và `lab`).

### 2.3. Kích hoạt hook & tạo trạng thái buổi Onboard (`init`)

```bash
uv run python tools/onboard.py init
```

> **Vì sao nên gõ `uv run python tools/onboard.py ...`?**  
> Cách gõ này chạy ổn định **100%** trên mọi máy Windows (kể cả khi đường dẫn có dấu cách hay dấu tiếng Việt). Ở máy có đường dẫn không dấu, bạn cũng có thể gõ gọn `uv run onboard init` hoặc `uv run lab init` — cả 3 cách đều chạy cùng một chương trình!

Lệnh `init` vừa thực hiện 4 việc:
- Kích hoạt `git config core.hooksPath .githooks` (để mỗi lần `git commit`, Git tự kiểm tra chữ ký SHA-256 và tự gom thư mục `prompts/` vào commit).
- Kiểm tra 3 tệp cấu hình hook của Coding Agent (`.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`).
- Tạo file `.lab/current` mang giá trị `lab00` (đánh dấu các prompt sắp tới thuộc về buổi Onboard `lab00`).
- Kiểm tra thư mục `prompts/`.

*Kết quả kỳ vọng:*

```text
[OK] Đã kích hoạt git hooks tại `.githooks/` (tự kiểm tra và gom `prompts/` khi commit).
  [OK] Hook config `.claude/settings.json` hợp lệ.
  [OK] Hook config `.codex/hooks.json` hợp lệ.
  [OK] Hook config `.agents/hooks.json` hợp lệ.
[OK] Đã đặt bài lab hiện tại `.lab/current = lab00`.
[OK] Thư mục `prompts/` sẵn sàng (hiện có 0 bản ghi hợp lệ).
```

---

## Bước 3: Tạo API Key trên zClass & xác thực về máy (`auth`)

### 3.1. Tạo Personal API Key trên web

1. Mở **[`https://zclass.zorinlab.space/student/keys`](https://zclass.zorinlab.space/student/keys)**.
2. Bấm **Tạo API Key mới**, đặt tên gợi nhớ (ví dụ: `Laptop-Ca-Nhan`).
3. Sao chép chuỗi khóa vừa hiện ra (có dạng **`zst_live_...`**). Khóa này chỉ hiển thị đầy đủ một lần duy nhất lúc tạo.

### 3.2. Gắn API Key về máy

Chạy lệnh sau (thay `zst_live_YOUR_KEY_HERE` bằng khóa bạn vừa copy):

```bash
uv run python tools/onboard.py auth \
  --url https://zclass.zorinlab.space \
  --key zst_live_YOUR_KEY_HERE
```

*(Trên Windows PowerShell, bạn có thể gõ gọn trên 1 dòng:)*

```powershell
uv run python tools/onboard.py auth --url https://zclass.zorinlab.space --key zst_live_YOUR_KEY_HERE
```

**Lệnh này làm những gì?**
- Gọi trực tiếp **`GET /api/v1/me`** với khóa của bạn để xác thực **thật** trên máy chủ zClass (nếu copy thiếu ký tự hoặc khóa đã bị thu hồi, lệnh báo ngay lỗi `HTTP 401`).
- In ra bảng hồ sơ sinh viên của bạn (`Họ và tên`, `MSSV`, `Lớp`, `GitHub`, `Email`) để bạn xác nhận đúng tài khoản zClass.
- Lưu khóa vào tệp riêng nằm **ngoài thư mục Git** tại:
  - Windows: `C:\Users\<TenTaiKhoan>\.zstore-lab\credentials.json`
  - macOS / Linux: `~/.zstore-lab/credentials.json` (tự đặt quyền chỉ chủ sở hữu đọc `chmod 600`)
- Hoàn toàn **không thay đổi `git config`** trên máy bạn — các dự án Git cá nhân khác trên máy được giữ nguyên 100%.

*Kết quả kỳ vọng:*

```text
[OK] Xác thực API Key thành công tại https://zclass.zorinlab.space!
+------------+--------------------------------------------------+
| Họ và tên  | Nguyễn Văn An                                    |
| MSSV       | 221121514201                                     |
| Lớp        | 49K21.1 / DA-Python-2026                         |
| GitHub     | nguyenvanan-due                                  |
| Email      | an.nv@due.edu.vn                                 |
+------------+--------------------------------------------------+
[OK] Đã lưu thông tin xác thực zClass tại `C:\Users\An\.zstore-lab\credentials.json` (key: `zst_live_a1b2c3d...`).
```

> **Nguyên tắc bảo mật bắt buộc:** Tuyệt đối **không bao giờ** dán chuỗi `zst_live_...` vào code, README, file ghi chú hay commit lên GitHub. Hệ thống đã cất sẵn khóa ở `~/.zstore-lab/credentials.json` nằm hoàn toàn bên ngoài git, đồng thời hook ghi prompt cũng có 2 lớp tự động che chuỗi bí mật nếu bạn lỡ gõ nhầm vào chat.

---

## Bước 4: Khám tổng quát môi trường (`doctor` & `whoami`)

Chạy 2 lệnh sau để kiểm tra toàn bộ 7 hạng mục của máy:

```bash
uv run python tools/onboard.py doctor
uv run python tools/onboard.py whoami
```

*Kết quả kỳ vọng của `doctor`:*

```text
=== Z-STORE ONBOARD DOCTOR ===
[OK  ] Python               | v3.12.x (>= 3.12)
[OK  ] uv                   | uv 0.x.x (...)
[OK  ] Đường dẫn repo       | C:\zstore\onboard-zclass
[OK  ] Git                  | git version 2.4x.x
[OK  ] Git hooksPath        | .githooks
[OK  ] Hook configs (3)     | .claude/settings.json, .codex/hooks.json, .agents/hooks.json
[OK  ] Coding Agent CLI     | claude (x.y.z)
[OK  ] zClass credentials   | https://zclass.zorinlab.space (key: zst_live_a1b2c3d...)
[OK  ] zClass /health       | status=ok, database=up
[OK  ] zClass /me           | Nguyễn Văn An (MSSV: 221121514201)
[OK  ] .lab/current         | Đang trỏ bài `lab00`
[OK  ] Prompt log hash      | 0 dòng hợp lệ, không có hàng đợi pending

Tổng kết: 12 OK | 0 WARN | 0 FAIL
```

Nếu có bất kỳ dòng nào báo `[WARN]` hoặc `[FAIL]`, lệnh `doctor` sẽ in kèm ngay dòng **`-> Gợi ý sửa:`** bên dưới. Bạn làm theo đúng gợi ý đó rồi chạy lại `doctor` đến khi không còn `[FAIL]`.

Lệnh `whoami` giúp bạn kiểm tra nhanh API Key zClass đang lưu trong máy (`~/.zstore-lab/credentials.json`) thuộc về tài khoản sinh viên nào — đặc biệt hữu ích khi bạn dùng máy phòng lab hoặc kiểm tra lại khóa trước khi đẩy nhật ký prompt.

---

## Bước 5: Thử Coding Agent thật & kiểm chứng đường ống Prompt Log

Có 2 cách kiểm chứng (khuyến khích làm **cả hai** — chỉ mất 3 phút!):

### Cách A: Chạy lệnh `kickoff` kiểm tra đường ống end-to-end

```bash
uv run python tools/onboard.py kickoff --lab lab00 --tool claude --accept
```

*(Thay `--tool claude` bằng `--tool codex` hoặc `--tool gemini` (dùng cho Antigravity App / `agy`; đây chỉ là nhãn log nội bộ) tùy công cụ bạn dùng.)*

Lệnh `kickoff` sẽ:
1. Gắn `.lab/current = lab00`.
2. Gọi API `POST /api/v1/labs/lab00/accept` (nếu giảng viên đã mở `lab00` trên zClass thì tự nhận bài luôn; nếu chưa mở thì chỉ cảnh báo nhẹ chứ không làm lỗi).
3. Chạy thử chính `tools/promptlog/log_prompt.py` ở cả 2 pha (`--phase before` và `--phase after`) với nội dung tiếng Việt có dấu.
4. Xác minh chuỗi hash SHA-256 hợp lệ và đẩy bản ghi trực tiếp lên zClass.

### Cách B: Thử làm bài tập khởi động `sandbox/hello_zstore.py` bằng Coding Agent thật

Đây là phần thú vị nhất để bạn kiểm chứng **hook thật** của Claude Code / Codex CLI / Antigravity (App hoặc `agy`):

1. Đứng ngay tại thư mục gốc `onboard-zclass/`, mở Coding Agent bạn đã cài (`claude`, `codex` hoặc `agy`).
2. Gửi thử lần lượt 2 prompt ngắn gọn, rõ ràng (tiếng Việt có dấu bình thường):
   - **Prompt mẫu 1:**  
     `Đọc giúp mình file sandbox/hello_zstore.py và sandbox/test_hello.py, giải thích ngắn gọn 2 hàm cần viết phải xử lý những trường hợp biên nào? Chưa sửa code vội.`
   - **Prompt mẫu 2:**  
     `Hãy hoàn thiện 2 hàm format_student_badge và extract_last_digit_seed trong sandbox/hello_zstore.py theo đúng yêu cầu docstring, rồi chạy uv run pytest sandbox/ để kiểm tra.`
   - **Prompt mẫu 3 (nếu muốn thử thêm):**  
     `Giải thích ngắn gọn bằng tiếng Việt đoạn code bạn vừa viết cho extract_last_digit_seed xử lý thế nào nếu chuỗi MSSV chỉ toàn chữ cái.`
3. Chạy kiểm thử bài tập khởi động:
   ```bash
   uv run pytest sandbox/
   ```
   *Kết quả kỳ vọng:* Tất cả test trong `sandbox/test_hello.py` đều **`PASSED`**!

### Start Prompt chuẩn cho buổi Onboard `lab00` (copy & dán vào lượt chat đầu tiên)

Nếu bạn mở Coding Agent (hoặc bất kỳ công cụ AI / IDE nào chưa tự nhận diện `AGENTS.md` và hook ghi log), hãy sao chép nguyên văn đoạn sau và dán vào **lượt chat đầu tiên** (chỉ thay `<claude|codex|gemini|manual>` bằng công cụ bạn dùng):

```text
Bắt đầu buổi Onboard lab00. Trước khi viết hoặc sửa bất kỳ file nào, hãy thực hiện đúng 4 bước khởi tạo sau:

1. Đọc AGENTS.md và README.md ở thư mục gốc repo; tuân thủ nguyên tắc làm từng bước nhỏ theo chỉ dẫn của mình, giải thích tên hàm/biến bằng tiếng Việt tự nhiên và không sửa sandbox/test_hello.py hay các file cấu hình hệ thống.
2. Kiểm tra tệp .lab/current đang là lab00 (nếu chưa, chạy `uv run python tools/onboard.py init`).
3. Kiểm tra thư mục prompts/lab00/ xem hook tự động (.agents/hooks.json, .codex/hooks.json hoặc .claude/settings.json) đã tự tạo bản ghi .jsonl cho lượt chat này chưa:
   - Nếu hook ĐÃ tự ghi: không gọi lệnh dự phòng để tránh trùng dòng.
   - Nếu hook CHƯA tự ghi: từ lượt này trở đi, cuối MỖI lượt có trao đổi/sửa bài hãy tự chạy lệnh ghi log dự phòng (tuyệt đối không sửa tay file .jsonl và không để dấu ngoặc kép trần bên trong chuỗi --prompt / --summary):
     `uv run python tools/promptlog/log_prompt.py --tool <claude|codex|gemini|manual> --phase before --model "<provider> - <model_bạn_đang_dùng>" --prompt "<yêu cầu của mình bằng tiếng Việt có dấu>" --summary "<tóm tắt 1-2 dòng việc đã làm>"`
4. Báo cáo ngắn gọn (chưa sửa code ngay): trạng thái .lab/current, trạng thái Prompt Hook (tự động hay dự phòng), và 2 hàm cần hoàn thiện trong sandbox/hello_zstore.py để mình chỉ đạo bước tiếp theo.
```

*(Nếu giữa buổi bạn thấy AI quên ghi log, chỉ cần dán câu nhắc 1 dòng:)*

```text
Kiểm tra prompts/lab00/ xem lượt vừa rồi đã có trong file .jsonl chưa; nếu hook chưa ghi, hãy chạy ngay lệnh dự phòng uv run python tools/promptlog/log_prompt.py --phase before kèm --model "<provider> - <model>", --prompt và --summary, sau đó chạy uv run python tools/onboard.py check-prompts và sync-logs (tuyệt đối không sửa tay file .jsonl).
```

### Kiểm tra file log cục bộ & đối chiếu trên web zClass

Sau khi xong Cách A hoặc Cách B, chạy 2 lệnh quen thuộc sẽ theo bạn suốt cả học kỳ:

```bash
uv run python tools/onboard.py check-prompts
uv run python tools/onboard.py sync-logs
```

*Kết quả kỳ vọng:*

```text
[OK] Toàn bộ prompt log hợp lệ (3 dòng, hash-chain SHA-256 nguyên vẹn).
[OK] Không có prompt log nào đang chờ đồng bộ.
```

Bây giờ mở thư mục `prompts/lab00/` bạn sẽ thấy:
- File `YYYY-MM-DD_<tool>.jsonl`: dữ liệu nhật ký gốc kèm trường `prev_hash` và `hash` (tuyệt đối **không sửa tay** file này).
- File `PROMPTS.md`: bản tóm tắt đẹp mắt tự động sinh ra để bạn đọc lại lịch sử trao đổi với AI.

Cuối cùng, mở trình duyệt vào **[`https://zclass.zorinlab.space/student/logs`](https://zclass.zorinlab.space/student/logs)** và lọc theo `lab00` — nếu nhìn thấy đúng các prompt tiếng Việt vừa gõ kèm tên model (`<provider> - <model>`) và tóm tắt kết quả AI, xin chúc mừng: **máy bạn đã sẵn sàng 100% cho toàn khóa học!**

---

## Bước 6: Đẩy bài kick-off lên GitHub & nộp `lab00` (nếu giảng viên yêu cầu)

Nếu giảng viên có mở bài `lab00` để thu bài kick-off thực hành quy trình nộp bài:

1. Kiểm tra file thay đổi (lưu ý `credentials.json` và `.lab/` đã được loại khỏi Git, không bao giờ lọt lên repo):
   ```bash
   git status
   ```
2. Commit và push lên repo GitHub cá nhân của bạn:
   ```bash
   git add sandbox/hello_zstore.py prompts/
   git commit -m "Complete onboard lab00 sandbox and verify prompt log"
   git push origin main
   ```
   *(Khi chạy `git commit`, pre-commit hook tại `.githooks/pre-commit` sẽ tự động chạy `verify_log.py` kiểm tra toàn vẹn `prompts/`.)*
3. Gửi link repo lên cổng zClass bằng lệnh `submit`:
   ```bash
   uv run python tools/onboard.py submit lab00 --repo https://github.com/<github-username>/<ten-repo>
   ```

---

## Bước 7: Gặp sự cố? Xem nhanh top lỗi hay gặp

| Triệu chứng gặp phải | Cách xử lý nhanh | Xem chi tiết |
|---|---|---|
| `'uv' is not recognized` sau khi cài | Đóng terminal cũ và mở lại terminal mới (hoặc thêm `%USERPROFILE%\.local\bin` vào PATH) | [Mục 1 — TROUBLESHOOTING.md](TROUBLESHOOTING.md#1-uv-is-not-recognized--chưa-nhận-lệnh-uv-sau-khi-cài) |
| PowerShell báo `running scripts is disabled` | Chạy `powershell -ExecutionPolicy Bypass -File scripts/onboard.ps1` | [Mục 2 — TROUBLESHOOTING.md](TROUBLESHOOTING.md#2-windows-powershell-báo-running-scripts-is-disabled-on-this-system) |
| Lệnh `uv run onboard` lỗi vì đường dẫn có dấu cách/tiếng Việt | Dùng `uv run python tools/onboard.py <lệnh>` | [Mục 3 — TROUBLESHOOTING.md](TROUBLESHOOTING.md#3-lỗi-đường-dẫn-windows-có-dấu-cách-hoặc-dấu-tiếng-việt) |
| Terminal Windows hiển thị lỗi font tiếng Việt | Chạy `chcp 65001` và đặt `$env:PYTHONUTF8 = "1"` | [Mục 4 — TROUBLESHOOTING.md](TROUBLESHOOTING.md#4-lỗi-font--unicode-tiếng-việt-trên-terminal-windows) |
| Codex CLI không tự tạo file trong `prompts/` | Mở `codex` đúng tại thư mục gốc repo và chọn **Trust project** | [Mục 6 — TROUBLESHOOTING.md](TROUBLESHOOTING.md#6-codex-cli-không-tự-ghi-prompt-log-untrusted-project-local-configuration) |
| `auth` báo `HTTP 401` | Kiểm tra lại API Key tại `/student/keys` (có thể copy thiếu hoặc key đã bị thu hồi) | [Mục 8 — TROUBLESHOOTING.md](TROUBLESHOOTING.md#8-lỗi-http-401--api-key-không-hợp-lệ-hoặc-đã-bị-thu-hồi) |
| Mất mạng giữa buổi, log chưa lên zClass | Log đã tự lưu trong `.lab/pending_sync.jsonl` → có mạng chạy `uv run python tools/onboard.py sync-logs` | [Mục 11 — TROUBLESHOOTING.md](TROUBLESHOOTING.md#11-lỗi-http-429-hoặc-mất-mạng-giữa-buổi-hàng-đợi-pending_syncjsonl) |

Xem đầy đủ **12 tình huống xử lý sự cố chi tiết** tại **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)**.

---

## Tóm tắt nhanh bảng lệnh CLI dùng suốt học kỳ

| Lệnh | Tác dụng |
|---|---|
| `uv run python tools/onboard.py init` | Kích hoạt `.githooks`, kiểm tra 3 hook Coding Agent, đặt `.lab/current = lab00` |
| `uv run python tools/onboard.py auth --url ... --key ...` | Xác thực API Key qua `/api/v1/me` và lưu an toàn vào `~/.zstore-lab/credentials.json` |
| `uv run python tools/onboard.py whoami` | Kiểm tra API Key zClass đang lưu trên máy thuộc tài khoản sinh viên nào |
| `uv run python tools/onboard.py doctor` | Tự chẩn đoán 7 nhóm cấu hình môi trường (`[OK]/[WARN]/[FAIL]` + lệnh sửa) |
| `uv run python tools/onboard.py kickoff --lab lab00 --accept` | Chạy kiểm chứng đường ống ghi & đồng bộ prompt log từ đầu tới cuối |
| `uv run python tools/onboard.py start <ma_lab>` | Đổi bài lab đang làm (ví dụ `lab00`, `lab01`) |
| `uv run python tools/onboard.py check-prompts` | Kiểm tra tính toàn vẹn chữ ký SHA-256 của thư mục `prompts/` |
| `uv run python tools/onboard.py sync-logs` | Đẩy bù các prompt còn nằm trong hàng đợi offline `.lab/pending_sync.jsonl` |
| `uv run python tools/onboard.py submit <ma_lab> --repo <URL>` | Nộp link repository GitHub của bài lab lên zClass |

*(Ghi chú: ở repo bài lab chính từ `lab01` trở đi, lệnh sẽ có tên `uv run python tools/lab_cli.py ...` với cùng bộ lệnh `setup`, `start`, `auth`, `check-prompts`, `sync-logs`, `submit`. Trong repo này `tools/lab_cli.py` cũng hoạt động tương đương 100% để bạn quen tay ngay từ hôm nay.)*
