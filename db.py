"""Lưu tài khoản và lịch sử chat vào SQLite (1 file chatbot.db, có sẵn trong Python, không cần cài thêm).

Bảng users:         id, username, password_hash, created_at, google_id
                    (tài khoản Google: password_hash rỗng, google_id = mã "sub" Google cấp, không bao giờ đổi)
Bảng sessions:      token, user_id, created_at               (phiên đăng nhập, mã lưu trong cookie)
Bảng conversations: id, user_id, title, created_at          (mỗi cuộc trò chuyện = 1 dòng, hiện ở cột lịch sử)
Bảng messages:      id, user_id, conversation_id, question, answer, crisis, created_at
"""
import hashlib
import hmac
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta

from config import DB_FILE

SESSION_DAYS = 30  # đăng nhập được giữ 30 ngày, sau đó phải đăng nhập lại (app.py dùng cho thời hạn cookie)


def connect():
    con = sqlite3.connect(DB_FILE)
    con.row_factory = sqlite3.Row  # đọc cột theo tên: row["username"]
    return con


def init():
    """Tạo bảng nếu chưa có (gọi một lần khi khởi động app.py)."""
    with closing(connect()) as con, con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at    TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS conversations (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL REFERENCES users(id),
                title      TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token      TEXT PRIMARY KEY,
                user_id    INTEGER NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS messages (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id         INTEGER NOT NULL REFERENCES users(id),
                conversation_id INTEGER REFERENCES conversations(id),
                question        TEXT NOT NULL,
                answer          TEXT NOT NULL,
                crisis          INTEGER NOT NULL DEFAULT 0,
                created_at      TEXT NOT NULL
            );
        """)
        # Thêm cột google_id cho DB cũ (tạo trước khi có đăng nhập Google). Có rồi thì SQLite báo lỗi, bỏ qua.
        try:
            con.execute("ALTER TABLE users ADD COLUMN google_id TEXT")
        except sqlite3.OperationalError:
            pass
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_google_id ON users(google_id)")
        # Chỉ mục giúp tìm nhanh lịch sử của từng người / từng cuộc trò chuyện khi dữ liệu nhiều lên
        con.execute("CREATE INDEX IF NOT EXISTS conversations_user ON conversations(user_id)")
        con.execute("CREATE INDEX IF NOT EXISTS messages_conversation ON messages(conversation_id)")
        # Dọn các phiên đăng nhập đã hết hạn
        con.execute("DELETE FROM sessions WHERE created_at < ?", (session_cutoff(),))


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def session_cutoff() -> str:
    """Phiên tạo trước thời điểm này là đã hết hạn."""
    return (datetime.now() - timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")


# ---------- Mật khẩu: chỉ lưu bản băm, không lưu mật khẩu thật ----------
def hash_password(password: str, salt: str = None) -> str:
    """Băm bằng PBKDF2-SHA256 với salt ngẫu nhiên. Kết quả dạng 'salt$mã_băm'."""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
    return f"{salt}${digest}"


def check_password(password: str, stored: str) -> bool:
    salt = stored.split("$")[0]
    return hmac.compare_digest(hash_password(password, salt), stored)


# ---------- Tài khoản ----------
def create_user(username: str, password: str):
    """Trả về id người dùng mới, hoặc None nếu tên đăng nhập đã có."""
    try:
        with closing(connect()) as con, con:
            cur = con.execute("INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                              (username, hash_password(password), now()))
            return cur.lastrowid
    except sqlite3.IntegrityError:
        return None


def login(username: str, password: str):
    """Trả về (id, username) nếu đúng tài khoản và mật khẩu, sai thì None."""
    with closing(connect()) as con:
        row = con.execute("SELECT id, username, password_hash FROM users WHERE username = ?", (username,)).fetchone()
    # password_hash rỗng = tài khoản tạo bằng Google, chỉ đăng nhập được qua nút Google
    if row and row["password_hash"] and check_password(password, row["password_hash"]):
        return row["id"], row["username"]
    return None


def google_user(google_id: str, email: str):
    """Trả về (id, username) của tài khoản gắn với mã Google này; chưa có thì tạo mới.

    Tên đăng nhập lấy từ phần trước @ của email (chỉ giữ chữ không dấu, số, _); trùng thì thêm số: an, an2, an3...
    """
    with closing(connect()) as con, con:
        row = con.execute("SELECT id, username FROM users WHERE google_id = ?", (google_id,)).fetchone()
        if row:
            return row["id"], row["username"]
        base = "".join(c for c in email.split("@")[0] if c.isascii() and (c.isalnum() or c == "_"))[:25]
        base = base if len(base) >= 3 else "user"
        name, i = base, 1
        while con.execute("SELECT 1 FROM users WHERE username = ?", (name,)).fetchone():
            i += 1
            name = f"{base}{i}"
        cur = con.execute("INSERT INTO users (username, password_hash, google_id, created_at) VALUES (?, '', ?, ?)",
                          (name, google_id, now()))
        return cur.lastrowid, name


# ---------- Phiên đăng nhập (lưu trong DB nên khởi động lại server vẫn còn đăng nhập) ----------
def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    with closing(connect()) as con, con:
        con.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, user_id, now()))
    return token


def session_user(token: str):
    """(id, username) của phiên, hoặc None nếu không có phiên này hoặc phiên đã hết hạn."""
    if not token:
        return None
    with closing(connect()) as con:
        row = con.execute("SELECT users.id, users.username FROM sessions JOIN users ON users.id = sessions.user_id "
                          "WHERE sessions.token = ? AND sessions.created_at >= ?", (token, session_cutoff())).fetchone()
    return (row["id"], row["username"]) if row else None


def delete_session(token: str) -> None:
    with closing(connect()) as con, con:
        con.execute("DELETE FROM sessions WHERE token = ?", (token,))


# ---------- Cuộc trò chuyện ----------
def create_conversation(user_id: int, title: str) -> int:
    with closing(connect()) as con, con:
        return con.execute("INSERT INTO conversations (user_id, title, created_at) VALUES (?, ?, ?)",
                           (user_id, title, now())).lastrowid


def list_conversations(user_id: int) -> list:
    """Các cuộc trò chuyện của người dùng, mới nhất lên đầu."""
    with closing(connect()) as con:
        rows = con.execute("SELECT id, title, created_at FROM conversations WHERE user_id = ? ORDER BY created_at DESC, id DESC",
                           (user_id,)).fetchall()
    return [dict(r) for r in rows]


def owns_conversation(user_id: int, conversation_id: int) -> bool:
    """Chặn người này xem/xóa cuộc trò chuyện của người khác."""
    with closing(connect()) as con:
        return con.execute("SELECT 1 FROM conversations WHERE id = ? AND user_id = ?",
                           (conversation_id, user_id)).fetchone() is not None


def delete_conversation(user_id: int, conversation_id: int) -> None:
    with closing(connect()) as con, con:
        con.execute("DELETE FROM messages WHERE conversation_id = ? AND user_id = ?", (conversation_id, user_id))
        con.execute("DELETE FROM conversations WHERE id = ? AND user_id = ?", (conversation_id, user_id))


# ---------- Tin nhắn ----------
def add_message(user_id: int, conversation_id: int, question: str, answer: str, crisis: bool) -> None:
    with closing(connect()) as con, con:
        con.execute("INSERT INTO messages (user_id, conversation_id, question, answer, crisis, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)", (user_id, conversation_id, question, answer, int(crisis), now()))


def get_messages(user_id: int, conversation_id: int) -> list:
    with closing(connect()) as con:
        rows = con.execute("SELECT question, answer, crisis, created_at FROM messages "
                           "WHERE user_id = ? AND conversation_id = ? ORDER BY id",
                           (user_id, conversation_id)).fetchall()
    return [dict(r) for r in rows]
