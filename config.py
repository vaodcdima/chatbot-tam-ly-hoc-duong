"""Cấu hình chung của dự án. Muốn đổi thông số thì chỉ sửa ở đây."""
import os

from dotenv import load_dotenv

load_dotenv()  # đọc GOOGLE_API_KEY (và GOOGLE_CLIENT_ID nếu có) từ file .env

# ===== Đăng nhập bằng Google =====
# Client ID lấy ở Google Cloud Console > APIs & Services > Credentials (xem HUONG_DAN.md). Để trống = ẩn nút Google.
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()

# ===== Thư mục =====
DATA_DIR = "data"          # PDF tài liệu tâm lý học đường
TEXT_DIR = "data_text"     # văn bản trích từ PDF (.md), có thể mở ra sửa tay
CHROMA_DIR = "chroma_db"   # vector database (tự tạo khi chạy ingest.py)
COLLECTION = "tamly"
DB_FILE = "chatbot.db"     # SQLite: tài khoản + lịch sử chat (tự tạo khi chạy app.py)

# ===== Model Gemini =====
EMBED_MODEL = "models/gemini-embedding-001"   # đổi model này thì phải chạy lại ingest.py (mỗi model có hạn mức riêng)
# Model chính, sau đó là các model dự phòng. Free tier chỉ cho ~20 lượt chat/ngày MỖI model nên nên để nhiều model
# (hết model này tự chuyển sang model kế tiếp). Danh sách model dùng được: python list_models.py
# Đã đo thời gian trả lời 1 câu: 3.1-flash-lite ~7s (nhanh nhất), 3.6-flash ~14s, 3.5-flash-lite ~15s.
LLM_MODELS = ["gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash",
              "gemini-3.5-flash", "gemini-3.5-flash-lite"]

# ===== Gửi embedding (free tier chỉ cho 100 lượt/phút, 1 đoạn = 1 lượt) =====
EMBED_BATCH = 80       # mỗi lô gửi 80 đoạn
EMBED_PAUSE = 62       # nghỉ 62 giây giữa các lô. Nếu dùng gói trả phí thì đặt 0

# ===== Đọc PDF =====
# True : trang nào có ảnh cũng nhờ Gemini đọc (đầy đủ nhưng chậm, tốn lượt gọi API: 1 trang = 1 lượt)
# False: chỉ nhờ Gemini đọc trang gần như không có chữ (scan/ảnh); trang có chữ + ảnh minh họa thì đọc chữ trực tiếp
OCR_ALL_IMAGE_PAGES = True

# ===== Chia đoạn (chunking) =====
CHUNK_SIZE = 700       # mỗi đoạn tối đa 700 ký tự
CHUNK_OVERLAP = 150    # 2 đoạn liền nhau chồng lên nhau 150 ký tự để không mất ý

# ===== Hỏi đáp =====
TOP_K = 5              # mỗi lần tìm lấy 5 đoạn liên quan nhất
MAX_DISTANCE = 0.33    # bỏ đoạn quá xa nghĩa (None = không lọc). Đã đo (gemini-embedding-001, 4 tài liệu):
                       # câu trong tài liệu 0.18-0.31, câu ngoài tài liệu 0.35-0.42.
                       # Đổi tài liệu hoặc EMBED_MODEL thì đo lại bằng demo.py
ANSWER_CACHE_SIZE = 200          # nhớ 200 câu trả lời gần nhất (chỉ cho câu hỏi chưa có lịch sử); 0 = tắt cache
HISTORY_TURNS = 3      # nhớ 3 lượt hỏi-đáp gần nhất

# ===== Tình huống nguy cấp =====
# Câu hỏi chứa một trong các cụm này (đã bỏ dấu, viết thường) thì KHÔNG tư vấn tiếp, chỉ hướng dẫn liên hệ hỗ trợ.
CRISIS_KEYWORDS = [
    "tu sat", "muon tu tu", "tu lam hai", "tu huy hoai", "muon chet", "khong muon song",
    "ket thuc cuoc song", "ket thuc tat ca", "chet quach", "chet di cho roi",
    "tu tay ket thuc", "cat tay", "rach tay", "uong thuoc ngu", "nhay lau", "treo co",
    "lam hai ban than", "khong con muon ton tai",
]

# Liên hệ hiển thị khi gặp tình huống nguy cấp. NHỚ điền thông tin phòng tư vấn của trường bạn.
SCHOOL_COUNSELING_CONTACT = "Phòng Công tác sinh viên / Phòng tư vấn tâm lý của trường (điền số điện thoại, email, vị trí phòng)"
