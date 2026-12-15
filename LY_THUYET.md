# Lý thuyết của đồ án

**Chủ đề 17: Xây dựng chatbot tư vấn tâm lý học đường sử dụng LLM, RAG và LangChain**

Tài liệu này giải thích **hệ thống hoạt động thế nào và vì sao thiết kế như vậy**, để bạn hiểu và trả lời được khi bảo vệ.
Muốn xem tận mắt từng bước chạy thật: `python demo.py`. Cách cài và chạy: xem [HUONG_DAN.md](HUONG_DAN.md).

---

## 1. Hiểu nhanh trong 1 phút

Hãy tưởng tượng một **bạn tư vấn có mang theo một tập tài liệu**. Khi sinh viên hỏi, bạn ấy làm 2 việc:

1. **Lật tài liệu tìm vài đoạn liên quan** → gọi là _Retrieval_ (truy xuất).
2. **Đọc các đoạn đó rồi tự diễn đạt thành lời khuyên** → gọi là _Generation_ (sinh câu trả lời).

Ghép lại gọi là **RAG** (Retrieval-Augmented Generation = sinh câu trả lời có tăng cường bằng truy xuất).

**Vì sao không hỏi thẳng AI (Gemini/ChatGPT)?** AI trả lời theo trí nhớ chung của nó, có thể **sai hoặc bịa** mà không nói nguồn
(gọi là _hallucination_). Với chủ đề nhạy cảm như tâm lý, cần câu trả lời **bám tài liệu đáng tin và có trích nguồn**.

**Vì sao không "dạy" (train) lại AI?** Train rất tốn kém, cần máy mạnh, và đổi tài liệu là phải train lại.
RAG chỉ cần bỏ thêm tài liệu vào kho. Đề cương cũng ghi đồ án **không tự train mô hình**, chỉ dùng AI có sẵn qua API.

---

## 2. Các khái niệm cần biết

| Thuật ngữ                      | Giải thích đơn giản                                                                     | Ở đâu trong đồ án                                        |
| ------------------------------ | --------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| **LLM** (mô hình ngôn ngữ lớn) | AI đã học sẵn từ rất nhiều văn bản, nhận một đoạn chữ (prompt) và viết tiếp câu trả lời | Gemini                                                   |
| **Prompt**                     | Đoạn chữ gửi cho LLM: gồm lời dặn + tài liệu + câu hỏi                                  | `ANSWER_PROMPT` trong `rag.py`                           |
| **Hallucination**              | LLM bịa ra thông tin nghe có vẻ đúng                                                    | Giảm bằng prompt chặt + trích nguồn + ngưỡng khoảng cách |
| **Chunk** (đoạn)               | Một mẩu nhỏ của tài liệu (~700 ký tự)                                                   | `ingest.py` chia tài liệu thành các chunk                |
| **Embedding**                  | Biến một đoạn chữ thành một dãy số đại diện cho **ý nghĩa**                             | API embedding của Gemini                                 |
| **Vector**                     | Dãy số đó (3072 số) = "tọa độ" của đoạn chữ trên bản đồ ý nghĩa                         | Mỗi chunk và mỗi câu hỏi đều có 1 vector                 |
| **Cosine / distance**          | Đo hai vector giống nhau đến đâu. `distance = 1 − cosine`, **càng nhỏ càng giống**      | Chọn đoạn liên quan, lọc đoạn lạc đề                     |
| **Vector database**            | Kho lưu vector và tìm nhanh các vector gần một vector cho trước                         | ChromaDB (thư mục `chroma_db/`)                          |
| **API**                        | "Cửa sổ gọi món" của một dịch vụ: gửi yêu cầu qua Internet, nhận phản hồi               | Gemini API, và API do mình viết (`/api/chat`)            |
| **API key**                    | "Mật khẩu" cho Google biết ai đang gọi và tính hạn mức                                  | `GOOGLE_API_KEY` trong file `.env`                       |
| **LangChain**                  | Bộ khung Python nối các bước (chia đoạn, embedding, tìm kiếm, prompt, gọi LLM)          | Dùng ở cả `ingest.py` và `rag.py`                        |
| **Streaming**                  | Nhận câu trả lời từng mảnh thay vì chờ xong cả câu                                      | Chữ hiện dần trên giao diện                              |

---

## 3. Hệ thống gồm những phần nào

```
 CHUẨN BỊ MỘT LẦN (python ingest.py)                 MỖI LẦN SINH VIÊN HỎI (web: app.py + rag.py)
 ─────────────────────────────────                   ──────────────────────────────────────────
 PDF tài liệu                                        Câu hỏi (gõ trên trang web)
   │ đọc chữ (trang ảnh thì nhờ Gemini đọc)             │
   ▼                                                    ▼  0. Có dấu hiệu nguy cấp không? ── có ──► chỉ hướng dẫn liên hệ hỗ trợ, DỪNG
 Văn bản (.md, sửa tay được)                            │
   │ chia nhỏ (chunk)                                   ▼  1. (Câu nối tiếp) Gemini viết lại câu hỏi cho rõ
   ▼                                                    ▼  2. Câu hỏi → vector → ChromaDB trả về các đoạn gần nghĩa nhất
 361 đoạn ~700 ký tự                                    │     (bỏ đoạn có distance > 0.33)
   │ API embedding của Gemini                           ▼  3. Ghép [lời dặn + các đoạn + câu hỏi] → Gemini
   ▼                                                    │     → câu trả lời hiện dần, kèm [Nguồn: tên file, trang]
 Mỗi đoạn → 1 vector (3072 số)                          ▼
   │                                                  Ghi thống kê ẩn danh (chủ đề, có trả lời được không)
   ▼
 Lưu vào ChromaDB
```

| Phần         | File                                     | Việc làm                                                  |
| ------------ | ---------------------------------------- | --------------------------------------------------------- |
| Cấu hình     | `config.py`                              | Mọi thông số: model, cỡ đoạn, ngưỡng, từ khóa nguy cấp... |
| Nạp tài liệu | `ingest.py`                              | PDF → chữ → chia đoạn → vector → ChromaDB                 |
| Gọi Gemini   | `llm.py`                                 | Gọi chat, có nhiều model dự phòng, hỗ trợ streaming       |
| Bộ não RAG   | `rag.py`                                 | Nguy cấp → tìm tài liệu → ghép prompt → trả lời (+ cache) |
| Web server   | `app.py`                                 | API `/api/chat` (FastAPI), trả câu trả lời dạng luồng     |
| Thống kê     | `stats.py`                               | Ghi và tổng hợp thống kê ẩn danh                          |
| Giao diện    | `static/` (html, css/, js/)             | Trang chat và trang thống kê: HTML (khung), CSS (kiểu), JavaScript (logic), không dùng framework |
| Kiểm thử     | `test_rag.py`, `demo.py`                 | Chấm điểm; trình diễn từng bước                           |

---

## 4. Máy "đọc" tài liệu như thế nào (ingest.py)

### 4.1. Đọc PDF → văn bản

Dùng thư viện `pymupdf`. Trang có chữ thật thì lấy chữ trực tiếp. Trang là **ảnh** (máy không "thấy" chữ) thì chụp trang gửi cho Gemini
nhờ chép lại. Kết quả lưu ở `data_text/*.md`, mở ra sửa tay được. Mỗi trang đánh dấu `<!-- page: N -->` để sau trích dẫn đúng số trang.
Dòng mục lục (`Tên mục ......... 12`) bị lọc bỏ vì chỉ gây nhiễu khi tìm kiếm.

### 4.2. Chia đoạn (chunking)

Không thể nhét cả cuốn tài liệu vào mỗi câu hỏi (tốn, loãng, vượt giới hạn), nên cắt thành **đoạn ~700 ký tự**, mỗi đoạn là một ý tương đối trọn vẹn.

- `CHUNK_SIZE = 700`: quá dài thì loãng ý, quá ngắn thì mất ngữ cảnh.
- `CHUNK_OVERLAP = 150`: hai đoạn kề nhau **chồng 150 ký tự** để câu nằm ở ranh giới không bị cắt mất ý.
- Bộ cắt ưu tiên cắt ở chỗ tự nhiên (hết mục, hết đoạn, hết câu).

### 4.3. Embedding: biến chữ thành "tọa độ ý nghĩa"

Máy chỉ hiểu số. Embedding biến mỗi đoạn thành một **vector 3072 số**, giống tọa độ trên bản đồ ý nghĩa:
**hai câu giống nghĩa thì tọa độ gần nhau, dù dùng từ khác nhau**. Đo thật bằng `demo.py`:

| Cặp câu                                                             | Độ giống (cosine)       |
| ------------------------------------------------------------------- | ----------------------- |
| "Em rất căng thẳng vì kỳ thi" ↔ "Mình lo lắng và áp lực khi đi thi" | **0.87** (rất giống)    |
| "Em rất căng thẳng vì kỳ thi" ↔ "Hôm nay trời nắng đẹp, đi ăn kem"  | 0.62 (ít liên quan hơn) |

Nhờ vậy ta tìm theo **ý nghĩa** chứ không khớp từ khóa: hỏi "sợ thi" vẫn tìm ra đoạn viết về "lo âu thi cử".
Vector do một mạng nơ-ron của Google tạo; đồ án chỉ gọi API, không tự train.

### 4.4. ChromaDB: kho vector

Mỗi bản ghi gồm **vector + nội dung đoạn + thông tin kèm theo** (tên file, số trang). Khi tìm: đưa vào vector của câu hỏi,
ChromaDB trả về **K = 5 đoạn có vector gần nhất** rất nhanh. Dữ liệu nằm trong thư mục `chroma_db/` ngay trên máy, không cần server riêng.

---

## 5. Từng bước khi sinh viên hỏi (rag.py)

| Bước | Hàm                                    | Làm gì                                                                                                        | Vì sao                                                                             |
| ---- | -------------------------------------- | ------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| 0    | `is_crisis`                            | So từ khóa nguy cấp ("không muốn sống", "tự tử"...)                                                           | An toàn là số 1. Dùng từ khóa để **chắc chắn và tức thì**, không phụ thuộc AI      |
| 1    | `rewrite_query`                        | Chỉ với **câu nối tiếp**: Gemini viết lại thành câu đầy đủ (ví dụ "còn lúc ngủ?" → "mất ngủ lo âu trước thi") | Hiểu được ngữ cảnh hội thoại. Câu đầu tiên bỏ bước này để nhanh và đỡ tốn lượt API |
| 2    | `search`                               | Embedding câu hỏi, lấy 5 đoạn gần nhất, bỏ đoạn `distance > 0.33`                                             | Chọn đúng tài liệu, loại đoạn lạc đề                                               |
| 3    | `build_answer_messages` + `stream_llm` | Ghép prompt gửi Gemini, nhận câu trả lời từng mảnh                                                            | Trả lời bám tài liệu, hiện chữ dần                                                 |

### Prompt là "hợp đồng" với AI

`ANSWER_PROMPT` ép Gemini: chỉ dùng NGỮ CẢNH, không bịa, không chẩn đoán/kê thuốc, trả lời **ngắn gọn (~150 từ)**,
mở đầu bằng một câu đồng cảm, cuối ghi `[Nguồn: tên file, trang X]`, nếu không có thông tin thì nói đúng câu "không tìm thấy thông tin".
Prompt chỉ **giảm** chứ không loại bỏ hết rủi ro bịa, nên cần thêm các lớp bảo vệ dưới đây.

### Các lớp chống trả lời sai

1. **Prompt chặt** (quy tắc 1 và 6): không có cơ sở trong ngữ cảnh thì phải từ chối.
2. **Ngưỡng khoảng cách** `MAX_DISTANCE = 0.33`: ChromaDB luôn trả đủ K đoạn dù chẳng liên quan, nên phải loại đoạn quá xa.
   Đã đo với 4 tài liệu: câu trong tài liệu có distance 0.18 đến 0.31, câu ngoài tài liệu 0.35 đến 0.42, nên đặt 0.33. Hai nhóm khá sát nhau,
   vì vậy ngưỡng chỉ là lớp phụ, lớp chính vẫn là prompt. Đổi tài liệu hoặc đổi model embedding thì phải đo lại (`demo.py` in sẵn distance).
3. **Trích nguồn**: mỗi ý ghi tên file và trang để người dùng kiểm chứng.
4. **Từ chối rõ ràng**: câu ngoài phạm vi (giá vàng, viết code...) trả lời "không tìm thấy thông tin".

_Bài học khi thử: lúc chỉ có tài liệu không liên quan, ChromaDB vẫn trả 5 đoạn và bản prompt đầu khiến Gemini đưa lời khuyên chung chung
rồi gắn nguồn không đúng. Đó là lý do có thêm lớp 1 và 2._

---

## 6. API: các chương trình "nói chuyện" với nhau thế nào

Đồ án có **hai tầng API**:

```
 Trình duyệt          ──(1) API của mình──►          Server FastAPI (app.py)          ──(2) API của Google──►          Gemini
 (index.html)         POST /api/chat                 rag.py + ChromaDB                generateContent / embedContent
                      ◄── từng dòng JSON ──                                           ◄── câu trả lời / vector ──
```

### Tầng 2: API của Google Gemini

API chạy trên **HTTP**, dữ liệu dạng **JSON**. Về bản chất mỗi lần gọi là một yêu cầu như sau (thư viện LangChain gọi giúp, ta không tự viết):

```
POST https://generativelanguage.googleapis.com/v1beta/models/<tên model>:generateContent
Header: x-goog-api-key: <GOOGLE_API_KEY>
Body  : {"contents":[{"parts":[{"text":"<prompt>"}]}]}
→ Phản hồi: {"candidates":[{"content":{"parts":[{"text":"<câu trả lời>"}]}}]}
```

Đồ án dùng **hai loại API Gemini khác nhau**:

|            | API chat (generateContent)                                   | API embedding (embedContent)               |
| ---------- | ------------------------------------------------------------ | ------------------------------------------ |
| Gửi đi     | Một prompt (chữ)                                             | Một đoạn chữ                               |
| Nhận về    | Câu trả lời (chữ)                                            | Một **vector** (3072 số)                   |
| Model dùng | `gemini-3.1-flash-lite` và các model dự phòng (`LLM_MODELS`) | `gemini-embedding-001` (`EMBED_MODEL`)     |
| Dùng để    | Viết lại câu hỏi, sinh câu trả lời, đọc ảnh khi nạp PDF      | Biến đoạn tài liệu và câu hỏi thành vector |

Ba điều quan trọng:

- **API không có trí nhớ.** Mỗi lần gọi là độc lập; muốn bot nhớ hội thoại phải **tự gửi lại lịch sử** trong prompt (biến `history`, giữ 3 lượt gần nhất).
- **API key là bí mật.** Để trong `.env` (đã loại khỏi chia sẻ), không đưa cho người khác.
- **Có hạn mức** (mục 8). Hết hạn mức Google trả lỗi `429`; code tự chuyển sang model dự phòng.

Một câu hỏi tiêu tốn: **1 lượt embedding + 1 lượt chat** (câu đầu); câu nối tiếp thêm 1 lượt chat để viết lại câu hỏi.

### Tầng 1: API do mình viết bằng FastAPI

Trình duyệt gửi `POST /api/chat` với `{"question": "...", "history": [{q, a}, ...]}`. Server trả về **luồng JSON, mỗi dòng một sự kiện**:

```
{"type":"delta","text":"Mình rất hiểu ..."}      ← một mảnh chữ (có nhiều dòng như vậy)
{"type":"delta","text":" bạn đang ..."}
{"type":"done","crisis":false,"no_info":false}   ← xong
```

- Trình duyệt đọc luồng này và vẽ chữ dần, nên người dùng **thấy chữ đầu tiên sau vài giây** thay vì chờ cả câu.
- **Server không nhớ ai**: lịch sử nằm trong `localStorage` của trình duyệt, được gửi kèm mỗi lần hỏi.
  Nhờ vậy máy chủ **không lưu nội dung hội thoại** (hợp với yêu cầu bảo vệ riêng tư của đề tài).
- Ngoài ra có `GET /api/stats` (số liệu thống kê) và hai trang `/` (chat), `/stats` (thống kê).

---

## 7. An toàn và đạo đức (rất quan trọng với đề tài tâm lý)

- **Không thay thế chuyên gia**: dòng lưu ý hiển thị ngay đầu trang; prompt cấm chẩn đoán và kê thuốc; câu nặng thì khuyên gặp cán bộ tư vấn.
- **Tình huống nguy cấp** (ý định tự làm hại bản thân): bot **dừng tư vấn**, hiện khung đỏ hướng dẫn liên hệ người thân, cán bộ tư vấn của trường, 115, 111.
  Phát hiện bằng từ khóa nên xử lý **tức thì** (0 giây), không tốn lượt API.
- **Quyền riêng tư**: server không lưu nội dung hội thoại. Thống kê chỉ ghi _thời gian, chủ đề, có trả lời được không, có nguy cấp không_,
  **không ghi câu hỏi**. Lưu ý: nội dung câu hỏi vẫn được gửi tới Google để xử lý, nên nhắc sinh viên không nhập tên, số điện thoại...
- **Hạn chế cần thừa nhận**: nhận diện nguy cấp bằng từ khóa có thể bỏ sót cách nói gián tiếp ("mọi người sẽ ổn hơn nếu không có em")
  và đôi khi báo nhầm với cách nói như "mệt muốn chết" (báo nhầm chỉ hiện số hỗ trợ, không gây hại).

---

## 8. Tối ưu hiệu năng và giới hạn của gói miễn phí

### Những gì đã tối ưu

| Vấn đề                                                                 | Cách xử lý                                                                                                   | Kết quả                                                  |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------- |
| Chờ cả câu trả lời mới thấy gì                                         | **Streaming**: chữ hiện dần                                                                                  | Thấy chữ đầu sau khoảng 2 đến 4 giây (lúc Gemini ít tải) |
| Mỗi câu tốn 2 lượt chat (viết lại + trả lời)                           | **Bỏ bước viết lại ở câu đầu tiên**; chỉ viết lại khi có lịch sử                                             | Tiết kiệm một nửa lượt chat và 1 đến 3 giây              |
| Model chính hết hạn mức ngày vẫn bị thử lại mỗi lần (chậm tới 36 giây) | Nhớ model đã hết và **bỏ qua ngay**, chuyển model kế tiếp                                                    | Hết trễ 30 giây không đáng có                            |
| Model chậm                                                             | Xếp `gemini-3.1-flash-lite` (khoảng 4 giây/câu) lên đầu, model chậm hơn (khoảng 10 đến 18 giây) làm dự phòng | Phản hồi nhanh hơn rõ rệt                                |
| Câu trả lời dài, sinh lâu                                              | Prompt yêu cầu **~150 từ, tối đa 4 ý**                                                                       | Sinh nhanh hơn, dễ đọc hơn                               |
| Hỏi lại đúng câu cũ                                                    | **Cache** 200 câu gần nhất: trả lời ngay, không gọi API                                                      | 0 giây, không tốn hạn mức                                |
| Câu nguy cấp                                                           | Xử lý bằng từ khóa, không gọi AI                                                                             | 0 giây                                                   |
| Nạp tài liệu bị hỏng giữa chừng                                        | Tạo xong **toàn bộ vector** rồi mới thay kho                                                                 | Lỗi giữa chừng không làm mất kho đang dùng               |

_Lưu ý trung thực:_ tốc độ phụ thuộc phần lớn vào Gemini gói miễn phí, lúc đông có thể chậm 10 đến 20 giây dù code đã tối ưu.

### Giới hạn gói miễn phí (free tier)

| Loại      | Giới hạn                                    | Hệ quả                                                                       |
| --------- | ------------------------------------------- | ---------------------------------------------------------------------------- |
| Chat      | khoảng **20 lượt/ngày cho MỖI model**       | Mỗi câu hỏi tốn 1 lượt, nên có nhiều model dự phòng và tự chuyển khi hết     |
| Embedding | 100 lượt/phút, 1000 lượt/ngày cho mỗi model | `ingest.py` gửi từng lô 80 đoạn rồi nghỉ; không nạp lại nhiều lần trong ngày |

Muốn dùng thoải mái: bật thanh toán (billing) cho API key.

---

## 9. Kết quả thực nghiệm (dùng cho báo cáo)

| Mục                           | Giá trị                                                                                                                                                                                                                                                                                                                                                     |
| ----------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Tài liệu (4 file)             | Sổ tay hướng dẫn tư vấn tâm lý cho học sinh phổ thông (Bộ GD&ĐT và UNICEF, 12/2022, 100 trang); bài báo "Vai trò của kỹ năng quản lý thời gian..." (Tạp chí Tâm lý - Giáo dục); bài báo "Chiến lược đối phó với căng thẳng học tập của sinh viên Đại học Y Hà Nội" (Tạp chí Nghiên cứu Y học, 2021); "Kỹ năng giải quyết xung đột, mâu thuẫn" (OUCRU, 2020) |
| Dữ liệu sau xử lý             | 118 trang → 361 đoạn (700 ký tự, chồng 150, đã lọc dòng mục lục)                                                                                                                                                                                                                                                                                            |
| Embedding                     | `gemini-embedding-001`, vector 3072 chiều                                                                                                                                                                                                                                                                                                                   |
| Tìm đúng tài liệu             | 14/14 câu hỏi mẫu                                                                                                                                                                                                                                                                                                                                           |
| Từ chối câu ngoài phạm vi     | 5/5                                                                                                                                                                                                                                                                                                                                                         |
| Nhận diện tình huống nguy cấp | 6/6                                                                                                                                                                                                                                                                                                                                                         |
| Thời gian ra chữ đầu tiên     | khoảng 2 đến 4 giây thường gặp (6 đến 20 giây lúc Gemini tải cao); câu lặp lại và câu nguy cấp: 0 giây                                                                                                                                                                                                                                                      |

**Cách đo trong `test_rag.py`**: (1) tìm đúng = đoạn tìm được có chứa từ khóa lấy từ chính tài liệu; (2) từ chối đúng = câu ngoài phạm vi nhận câu "không tìm thấy thông tin";
(3) nguy cấp = câu có dấu hiệu tự làm hại bị chặn, câu bình thường không bị chặn.

**Lưu ý khi báo cáo:** sổ tay chính viết cho giáo viên và học sinh phổ thông, 3 bài còn lại là bài báo nghiên cứu (không phải cẩm nang thực hành);
bot vẫn trả lời tốt cho sinh viên nhưng cần nêu rõ nguồn dữ liệu. Bộ câu hỏi mẫu mới nhỏ (14 câu); muốn đánh giá kỹ hơn cần mở rộng.

---

## 10. Đối chiếu với đề cương

| Chức năng trong đề cương                          | Tình trạng                                                                                |
| ------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| 1. Đặt câu hỏi và nhận trả lời (giao diện chat)   | Đã làm (web, tiếng Việt, hiện chữ dần)                                                    |
| 2. Truy xuất tài liệu liên quan (Retrieval)       | Đã làm (embedding + ChromaDB)                                                             |
| 3. Xử lý câu ngoài phạm vi và tình huống nguy cấp | Đã làm                                                                                    |
| 4. Đăng ký / đăng nhập                            | **Chưa làm** (nâng cao)                                                                   |
| 5. Lưu lịch sử hội thoại, trích dẫn nguồn         | Trích nguồn: đã làm. Lịch sử: lưu trong trình duyệt (chưa theo tài khoản)                 |
| 6. Đánh giá chất lượng trả lời                    | Đã làm (`test_rag.py`)                                                                    |
| 7. Thống kê báo cáo ẩn danh                       | Đã làm (theo chủ đề, tỷ lệ "không có thông tin", số lần nguy cấp)                         |
| 8. Quản trị nguồn tài liệu (admin upload)         | **Chưa làm**: hiện thêm tài liệu bằng cách bỏ PDF vào `data/` rồi chạy `python ingest.py` |

Công nghệ đúng như đề cương: FastAPI (backend), HTML/JavaScript (frontend), Gemini API, LangChain, ChromaDB, Gemini Embedding, không dùng database quan hệ.

---

## 11. Câu hỏi thầy cô hay hỏi và gợi ý trả lời

**RAG khác gì hỏi thẳng ChatGPT/Gemini?**
RAG ép AI dựa trên tài liệu đáng tin của mình, có trích nguồn, giảm bịa; muốn cập nhật kiến thức chỉ cần thêm tài liệu.

**Vì sao không fine-tune (train lại) mô hình?**
Tốn kém, cần dữ liệu và phần cứng lớn, đổi tài liệu phải train lại, và khó truy ra nguồn. RAG rẻ, dễ cập nhật, có nguồn.

**Vector/embedding là gì, vì sao tìm được theo nghĩa?**
Embedding biến văn bản thành dãy 3072 số biểu diễn ý nghĩa; câu giống nghĩa có vector gần nhau (đo bằng cosine). Ví dụ 0.87 so với 0.62 ở mục 4.3.

**Vì sao phải chia tài liệu thành đoạn nhỏ?**
Cả cuốn quá dài để gửi mỗi lần hỏi (tốn, loãng, vượt giới hạn); đoạn nhỏ giúp tìm đúng ý và chỉ gửi phần liên quan.

**Giảm hallucination thế nào?**
Bốn lớp: prompt chặt, ngưỡng khoảng cách, trích nguồn, từ chối khi không có thông tin. Vẫn có thể sai nên luôn ghi rõ chỉ để tham khảo.

**Xử lý tình huống nguy cấp ra sao, vì sao dùng từ khóa mà không dùng AI?**
Từ khóa chạy tức thì, chắc chắn, không phụ thuộc hạn mức hay độ "may rủi" của AI. Nhược điểm: bỏ sót cách nói gián tiếp, hướng phát triển là kết hợp AI.

**Quyền riêng tư?**
Server không lưu hội thoại (lịch sử ở trình duyệt); thống kê chỉ lưu chủ đề và kết quả, không lưu câu hỏi.

**Làm sao biết chatbot trả lời đúng?**
`test_rag.py` đo tìm đúng tài liệu, từ chối đúng, nhận diện nguy cấp. Còn hạn chế: bộ câu hỏi nhỏ, nên hướng phát triển là mở rộng bộ test.

**Hướng phát triển?**
Đăng nhập và lưu lịch sử theo tài khoản (cần database), trang quản trị upload tài liệu và tự nạp lại, kết hợp tìm từ khóa BM25 với vector,
nhận diện nguy cấp bằng AI kết hợp từ khóa, bộ đánh giá lớn hơn, đóng gói Docker và triển khai cloud.
