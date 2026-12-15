# Hướng dẫn sử dụng: Chatbot tư vấn tâm lý học đường

Sinh viên hỏi về áp lực học tập, căng thẳng thi cử, thích nghi môi trường mới, mâu thuẫn bạn bè, quản lý thời gian.
Bot **chỉ trả lời dựa trên tài liệu có sẵn**. **Chỉ mang tính tham khảo, không thay thế chuyên gia tâm lý.**

Muốn hiểu cách hoạt động, API, vector...: đọc **TONG_QUAN_DU_AN.pdf**.

---

## 1. Cài đặt lần đầu (chỉ làm một lần)

Yêu cầu: Python, và một API key của Google Gemini (miễn phí tại Google AI Studio).

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
Tạo file `.env` ở thư mục dự án, nội dung một dòng:
```
GOOGLE_API_KEY=khoa_api_cua_ban
```
(Dự án này đã có sẵn `venv` và `.env` trên máy bạn nên có thể bỏ qua bước này.)

---

## 2. Chạy chatbot (hằng ngày)

```
venv\Scripts\activate
python app.py
```
Rồi mở trình duyệt: **http://localhost:8000** (nên dùng `localhost` thay vì `127.0.0.1`, vì nút đăng nhập Google chỉ chạy với địa chỉ `localhost`)

Tắt: bấm `Ctrl + C` trong cửa sổ đang chạy. Đầu dòng terminal phải có `(venv)`.

Trên trang chat: gõ câu hỏi rồi Enter (Shift + Enter để xuống dòng); bấm các câu gợi ý để thử nhanh;
nút **"+ Cuộc trò chuyện mới"** ở cột trái để bắt đầu cuộc khác.

**Lịch sử chat:**
- **Khách** (không đăng nhập): các cuộc trò chuyện vẫn hiện ở cột Lịch sử nhưng chỉ lưu trong trình duyệt đang dùng.
- Nút **☰** cạnh tên trang: đóng/mở cột Lịch sử.
- **Đăng ký / Đăng nhập** (2 nút ở góc trên bên phải): mỗi cuộc trò chuyện được lưu vào `chatbot.db` (SQLite) và hiện ở **cột Lịch sử bên trái**
  (bấm để mở lại, rê chuột vào rồi bấm × để xóa),
  đăng nhập lại vẫn xem được. Mật khẩu chỉ lưu dạng đã băm. Tắt rồi chạy lại server vẫn còn đăng nhập.
- **Đăng nhập bằng Google**: nút "Đăng nhập bằng Google" nằm trong hộp Đăng nhập và Đăng ký. Lần đầu bấm sẽ tự tạo tài khoản
  (tên lấy từ phần trước @ của email, trùng thì thêm số). Tài khoản này không có mật khẩu, chỉ đăng nhập lại được bằng nút Google.
- Xem dữ liệu trong `chatbot.db`: dùng phần mềm DB Browser for SQLite (miễn phí), hoặc extension SQLite trong VS Code.

**Bật nút đăng nhập Google (làm một lần).** Chưa cấu hình thì nút Google tự ẩn, các phần khác vẫn chạy bình thường.
1. Vào https://console.cloud.google.com, tạo một project (hoặc dùng project đang có).
2. **APIs & Services → OAuth consent screen**: chọn *External*, điền tên ứng dụng và email hỗ trợ, rồi lưu.
   Khi app còn ở chế độ *Testing*, thêm email Google của những người sẽ thử vào mục **Test users**.
3. **APIs & Services → Credentials → Create credentials → OAuth client ID**, Application type: **Web application**.
   Ở **Authorized JavaScript origins** thêm 2 dòng: `http://localhost` và `http://localhost:8000`. Bấm Create.
4. Chép **Client ID** (dạng `....apps.googleusercontent.com`) vào file `.env`, thêm một dòng:
   ```
   GOOGLE_CLIENT_ID=....apps.googleusercontent.com
   ```
5. Tắt rồi chạy lại `python app.py`, mở **http://localhost:8000**.

Cách hoạt động: nút Google trả về một *ID token* (chuỗi do Google ký). Trình duyệt gửi token lên `/api/google`,
server dùng thư viện `google-auth` kiểm tra chữ ký, Client ID và hạn dùng, rồi nhận diện người dùng bằng mã `sub` (không bằng email).
Không cần *Client Secret*.

---

## 3. Thêm hoặc đổi tài liệu

1. Bỏ file **PDF** vào thư mục `data/` (tên không dấu, không khoảng trắng, ví dụ `Quan-ly-thoi-gian.pdf`).
   Chọn PDF có chữ thật (bôi đen được chữ). Chỉ lấy tài liệu uy tín (bệnh viện, trường đại học, bộ ngành, tổ chức quốc tế).
2. Chạy:
   ```
   python ingest.py
   ```
   Việc này đọc PDF → chia đoạn → tạo vector → lưu vào `chroma_db/`. Mất vài phút vì gói miễn phí chỉ cho 100 lượt embedding mỗi phút
   (thấy đứng im giữa các lô là bình thường). Xong sẽ in `XONG!`.
3. Kiểm tra: mở `data_text/<tên file>.md` xem chữ đã đúng chưa (sửa tay được rồi chạy lại `ingest.py`),
   mở `chunks.txt` để xem các đoạn đã chia.
4. Khởi động lại `python app.py`.

**Đổi tài liệu xong nên đo lại ngưỡng** `MAX_DISTANCE` trong `config.py`: chạy `python demo.py "một câu hỏi trong tài liệu"` và
`python demo.py "một câu ngoài tài liệu"`, xem cột `distance`, đặt ngưỡng ở giữa hai nhóm.

---

## 4. Kiểm thử và trình diễn

| Lệnh | Làm gì |
|---|---|
| `python test_rag.py` | Chấm điểm: tìm đúng tài liệu, từ chối câu ngoài phạm vi, nhận diện câu nguy cấp. Thêm câu hỏi mẫu vào `IN_SCOPE` (kèm từ khóa lấy từ tài liệu) |
| `python demo.py "câu hỏi"` | Trình diễn từng bước: vector, đoạn tìm được, prompt gửi Gemini, câu trả lời (dùng khi bảo vệ) |
| `python list_models.py` | Liệt kê model Gemini dùng được (khi bị lỗi 404 model) |

---

## 5. Các file trong dự án

| File / thư mục | Việc làm |
|---|---|
| `app.py` | Web server (FastAPI): API hỏi đáp `/api/chat`, đăng ký/đăng nhập, lịch sử chat, phục vụ trang chat |
| `db.py` | SQLite: bảng `users` (tài khoản, mật khẩu đã băm), `sessions` (phiên đăng nhập), `conversations` (các cuộc trò chuyện) và `messages` (câu hỏi, câu trả lời, thời gian) |
| `rag.py` | Bộ não: kiểm tra nguy cấp → tìm tài liệu → ghép prompt → trả lời, có cache |
| `llm.py` | Gọi Gemini chat, nhiều model dự phòng, streaming |
| `ingest.py` | Nạp tài liệu: PDF → chữ → chia đoạn → vector → ChromaDB |
| `config.py` | **Mọi thông số** (model, cỡ đoạn, ngưỡng, từ khóa nguy cấp, liên hệ phòng tư vấn). Chỉ sửa, không chạy |
| `static/` | Giao diện, tách riêng 3 lớp: HTML (`index.html`), CSS (`css/theme.css` bảng màu, `css/chat.css`), JavaScript (`js/chat.js`). Đổi màu: sửa `--accent` trong `theme.css` |
| `chatbot.db` | Tài khoản + lịch sử chat (tự tạo khi chạy `app.py`) |
| `test_rag.py`, `demo.py`, `list_models.py` | Kiểm thử, trình diễn, tiện ích |
| `data/` | PDF tài liệu |
| `data_text/` | Văn bản trích từ PDF (sửa tay được) |
| `chroma_db/` | Kho vector (tự tạo khi chạy `ingest.py`) |
| `.env` | API key (**bí mật**, không chia sẻ) |

---

## 6. Các thông số hay chỉnh (trong `config.py`)

| Thông số | Ý nghĩa |
|---|---|
| `SCHOOL_COUNSELING_CONTACT` | **Cần điền**: thông tin phòng tư vấn của trường, hiện trong câu trả lời khi gặp tình huống nguy cấp |
| `LLM_MODELS` | Danh sách model chat theo thứ tự ưu tiên; hết model này tự chuyển sang model kế tiếp |
| `MAX_DISTANCE` | Ngưỡng bỏ đoạn lạc đề (đặt `None` để tắt). Đổi tài liệu thì đo lại |
| `TOP_K` | Số đoạn tìm mỗi lần (5) |
| `HISTORY_TURNS` | Số lượt hội thoại bot nhớ (3) |
| `ANSWER_CACHE_SIZE` | Số câu trả lời nhớ lại để trả lời ngay khi bị hỏi lại (0 = tắt) |
| `OCR_ALL_IMAGE_PAGES` | `False` nếu PDF nhiều hình trang trí và muốn nạp nhanh hơn |
| `CRISIS_KEYWORDS` | Từ khóa nhận diện tình huống nguy cấp (viết thường, không dấu) |

Đổi `EMBED_MODEL`, `CHUNK_SIZE`, `CHUNK_OVERLAP` thì **phải chạy lại** `python ingest.py`.

---

## 7. Giới hạn của gói miễn phí (rất quan trọng khi demo)

- Mỗi model chat chỉ có khoảng **20 lượt/ngày**. Mỗi câu hỏi tốn 1 lượt (câu nối tiếp tốn 2). Code có nhiều model dự phòng và tự chuyển khi hết
  (cửa sổ chạy server sẽ in dòng `[llm] ... đã hết hạn mức ngày`).
- Hết **tất cả** model: web báo "quá tải, thử lại sau". Hạn mức reset sau khoảng nửa ngày. Muốn dùng thoải mái: bật thanh toán (billing) cho API key.
- Embedding: 100 lượt/phút và 1000 lượt/ngày mỗi model. `ingest.py` tốn bằng số đoạn (361 đoạn), nên **đừng nạp lại nhiều lần trong một ngày**.
- **Trước buổi bảo vệ:** chỉ chạy thử vài câu, để dành hạn mức. Các câu hỏi đã hỏi rồi được nhớ lại (cache) nên hỏi lại ngay lập tức mà không tốn lượt.
- Tốc độ: thường thấy chữ đầu sau 2 đến 4 giây, nhưng lúc Gemini đông có thể 10 đến 20 giây.

---

## 8. Lỗi hay gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `ModuleNotFoundError` | Chưa `venv\Scripts\activate` |
| Mở web không được / "Không kết nối được máy chủ" | Chưa chạy `python app.py`, hoặc cổng 8000 đang bận (tắt server cũ bằng `Ctrl + C`) |
| Web báo "quá tải hoặc hết hạn mức" | Hết lượt gọi hoặc Google quá tải; xem dòng `[llm]` / `[LỖI]` trong cửa sổ chạy server, đợi rồi thử lại |
| Bot luôn trả lời "không tìm thấy thông tin" | Chưa chạy `python ingest.py` (kho trống), hoặc `MAX_DISTANCE` quá thấp so với tài liệu mới |
| `429 ... PerDay` khi `ingest.py` | Hết hạn mức embedding trong ngày. Kho cũ vẫn còn nguyên; chờ reset hoặc đổi `EMBED_MODEL` sang model khác rồi nạp lại |
| `404 model not found` | Chạy `python list_models.py`, sửa `LLM_MODELS` hoặc `EMBED_MODEL` trong `config.py` |
| Sửa code mà không thấy thay đổi | File chưa lưu (Ctrl + S) hoặc chưa khởi động lại `python app.py` |

---

## 9. Trước khi nộp / bảo vệ

- [ ] Điền `SCHOOL_COUNSELING_CONTACT` trong `config.py`.
- [ ] Kiểm tra lại số **115** và **111** trong `rag.py` (phần `CRISIS_ANSWER`).
- [ ] Chạy `python test_rag.py` và ghi kết quả vào báo cáo.
- [ ] Ghi rõ nguồn dữ liệu trong báo cáo (sổ tay viết cho học sinh phổ thông và giáo viên, ba bài còn lại là bài báo nghiên cứu).
- [ ] Xem phần đối chiếu kế hoạch ở mục 11 của `TONG_QUAN_DU_AN.pdf` để nói rõ phần đã làm và chưa làm (đăng nhập, trang quản trị).
- [ ] Chuẩn bị chạy `python demo.py` để trình bày từng bước.

---

## 10. Đưa web lên mạng cho người khác dùng

`localhost` chỉ mở được trên chính máy bạn. Muốn người khác mở từ máy của họ, chọn **một** trong hai cách:

| | Cách A: ngrok (khuyên dùng khi demo) | Cách B: Render (chạy cả ngày) |
|---|---|---|
| Máy bạn | Phải bật và đang chạy `python app.py` | Tắt máy vẫn chạy |
| Tài khoản, lịch sử chat | Giữ nguyên (nằm trong `chatbot.db` trên máy bạn) | **Mất mỗi khi server khởi động lại** (gói miễn phí không có ổ đĩa lưu lâu dài) |
| Tốc độ | Nhanh | Gói miễn phí "ngủ" sau 15 phút không ai dùng, lần mở đầu chờ khoảng 1 phút |
| Độ khó | Dễ, khoảng 10 phút | Cần GitHub, khoảng 30 phút |

### Cách A: ngrok (tạo đường link https trỏ về máy bạn)
1. Đăng ký miễn phí tại https://ngrok.com, tải ngrok cho Windows rồi giải nén.
2. Vào trang quản lý của ngrok, mục **Your Authtoken**, chép lệnh `ngrok config add-authtoken ...` và chạy nó một lần.
3. Mục **Domains**: bấm nhận **1 tên miền miễn phí cố định**, ví dụ `ten-cua-ban.ngrok-free.app`.
4. Chạy chatbot như bình thường (`python app.py`), rồi mở **một cửa sổ terminal khác** và chạy:
   ```
   ngrok http --url=ten-cua-ban.ngrok-free.app 8000
   ```
5. Google Cloud → **Clients** → client của bạn → **Authorized JavaScript origins** → thêm `https://ten-cua-ban.ngrok-free.app` → Save, chờ 5–10 phút.
6. Gửi link `https://ten-cua-ban.ngrok-free.app` cho mọi người. Lần đầu mở, ngrok hiện một trang cảnh báo, bấm **Visit Site** là vào.

Tắt terminal ngrok hoặc tắt máy thì link ngừng chạy. Lần sau chỉ cần làm lại bước 4.

### Cách B: Render (server chạy 24/7)
1. **Cho kho dữ liệu lên GitHub**: mở `.gitignore`, xóa dòng `chroma_db/` (server cần sẵn kho này; `.env` và `chatbot.db` vẫn phải để trong `.gitignore`).
2. Tạo repository trên https://github.com và đẩy code lên:
   ```
   git init
   git add .
   git commit -m "Chatbot tam ly"
   git branch -M main
   git remote add origin https://github.com/<ten-ban>/<ten-repo>.git
   git push -u origin main
   ```
   Trước khi push, chạy `git status` để chắc chắn **không có file `.env`** trong danh sách (file này chứa API key).
3. Vào https://render.com, đăng nhập bằng GitHub → **New → Web Service** → chọn repository vừa tạo.
4. Điền:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app:app --host 0.0.0.0 --port $PORT`
   - **Instance Type**: Free
   - **Environment Variables**: thêm `GOOGLE_API_KEY`, `GOOGLE_CLIENT_ID` (chép từ `.env`) và `PYTHON_VERSION` = `3.14.5` (giống bản Python trên máy bạn, đã chạy được với các thư viện trong requirements.txt)
5. Bấm **Create Web Service**, chờ build xong. Render cho link dạng `https://ten-app.onrender.com`.
6. Thêm `https://ten-app.onrender.com` vào **Authorized JavaScript origins** của Google như bước 5 ở Cách A.

Gói miễn phí có 512 MB RAM. Nếu log báo hết bộ nhớ (*Out of memory*) thì chuyển sang Cách A hoặc nâng gói.

### Lưu ý chung khi cho nhiều người dùng
- **Hạn mức Gemini miễn phí rất ít** (khoảng 20 lượt chat/ngày cho mỗi model, xem mục 7). Nhiều người dùng cùng lúc sẽ nhanh hết. Muốn dùng nhiều thì bật thanh toán cho API key.
- Người dùng chỉ đăng nhập Google được khi đã bấm **Publish app** trong Google Auth Platform → Audience.
- Đây là bản demo đồ án: dặn người dùng không nhập thông tin cá nhân thật.
