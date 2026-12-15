"""Web app: FastAPI bọc quanh pipeline RAG. Chạy: python app.py  rồi mở http://localhost:8000
(nút Đăng nhập Google chỉ chạy khi mở bằng localhost, không phải 127.0.0.1)

Luồng: trình duyệt (static/index.html) --POST /api/chat--> app.py --> rag.ask_stream() --> Gemini + ChromaDB
Câu trả lời được gửi về từng mảnh (mỗi dòng là một JSON) để trình duyệt hiện chữ dần.
Đăng nhập (tùy chọn): lịch sử chat của mỗi người được lưu vào SQLite (db.py). Khách: lịch sử chỉ ở trình duyệt.
Có 2 cách đăng nhập: tên + mật khẩu, hoặc tài khoản Google (Google Identity Services, xem /api/google).
"""
import json
import os

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from pydantic import BaseModel, Field

import db
import rag
from config import GOOGLE_CLIENT_ID, HISTORY_TURNS

app = FastAPI(title="Chatbot tư vấn tâm lý học đường")
app.mount("/static", StaticFiles(directory="static"), name="static")
db.init()

ERROR_MESSAGE = "Hệ thống đang quá tải hoặc hết hạn mức, bạn thử lại sau ít phút nhé."


class Turn(BaseModel):
    q: str = Field(max_length=2000)
    a: str = Field(max_length=8000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = Field(default_factory=list, max_length=20)  # các lượt trước, trình duyệt giữ và gửi lại
    conversation_id: int | None = None  # đã đăng nhập: cuộc trò chuyện đang mở (None = cuộc mới)


class Account(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(min_length=6, max_length=100)


class GoogleLogin(BaseModel):
    credential: str = Field(min_length=1, max_length=4096)  # ID token (JWT) nút Google trả về cho trình duyệt


def current_user(request: Request):
    """(id, tên) của người đang đăng nhập, hoặc None nếu là khách."""
    return db.session_user(request.cookies.get("token"))


def require_user(request: Request):
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Bạn chưa đăng nhập.")
    return user


def logged_in(user) -> JSONResponse:
    """Tạo phiên mới, gửi mã phiên về trình duyệt qua cookie (httponly: JavaScript không đọc được)."""
    token = db.create_session(user[0])
    res = JSONResponse({"username": user[1]})
    res.set_cookie("token", token, httponly=True, samesite="lax", max_age=db.SESSION_DAYS * 24 * 3600)
    return res


def line(event: dict) -> str:
    return json.dumps(event, ensure_ascii=False) + "\n"


# ---------- Hỏi đáp ----------
@app.post("/api/chat")
def chat(req: ChatRequest, request: Request):
    """Nhận câu hỏi + lịch sử, trả về luồng sự kiện: {"type":"delta","text":...} ... {"type":"done","crisis":...}."""
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Câu hỏi đang trống.")
    history = [(t.q, t.a) for t in req.history][-HISTORY_TURNS:]
    user = current_user(request)
    if user and req.conversation_id and not db.owns_conversation(user[0], req.conversation_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện.")

    def events():
        parts, crisis, conversation_id = [], False, req.conversation_id
        try:
            for kind, payload in rag.ask_stream(question, history):
                if kind == "delta":
                    parts.append(payload)
                    yield line({"type": "delta", "text": payload})
                else:
                    crisis = payload["crisis"]
        except Exception as e:  # thường là hết hạn mức hoặc Google quá tải
            print(f"[LỖI] {type(e).__name__}: {str(e)[:300]}")
            yield line({"type": "error", "detail": ERROR_MESSAGE})
            return
        if user:  # đã đăng nhập thì lưu lượt hỏi-đáp này; câu đầu tiên tạo cuộc trò chuyện mới, lấy câu hỏi làm tiêu đề
            if not conversation_id:
                conversation_id = db.create_conversation(user[0], question[:60])
            db.add_message(user[0], conversation_id, question, "".join(parts).strip(), crisis)
        yield line({"type": "done", "crisis": crisis, "conversation_id": conversation_id})

    return StreamingResponse(events(), media_type="application/x-ndjson")


# ---------- Tài khoản ----------
@app.post("/api/register")
def register(acc: Account):
    user_id = db.create_user(acc.username, acc.password)
    if user_id is None:
        raise HTTPException(status_code=409, detail="Tên đăng nhập đã có người dùng.")
    return logged_in((user_id, acc.username))


@app.post("/api/login")
def login(acc: Account):
    user = db.login(acc.username, acc.password)
    if not user:
        raise HTTPException(status_code=401, detail="Sai tên đăng nhập hoặc mật khẩu.")
    return logged_in(user)


@app.post("/api/google")
def google_login(body: GoogleLogin):
    """Đăng nhập bằng Google: kiểm tra chữ ký ID token với khóa công khai của Google, rồi tìm/tạo tài khoản.

    Không tin email trình duyệt tự gửi: chỉ dùng thông tin nằm trong token đã kiểm tra (đúng Google ký,
    đúng Client ID của app này, chưa hết hạn). Người dùng được nhận diện bằng "sub" (mã cố định), không bằng email.
    """
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Chưa cấu hình đăng nhập Google (GOOGLE_CLIENT_ID trong .env).")
    try:
        # clock_skew: chấp nhận đồng hồ máy chạy lệch tới 10 phút so với Google (máy lệch giờ sẽ báo "Token used too early")
        info = id_token.verify_oauth2_token(body.credential, google_requests.Request(), GOOGLE_CLIENT_ID,
                                            clock_skew_in_seconds=600)
    except ValueError as e:
        print(f"[LỖI GOOGLE] {e}")  # lý do cụ thể hiện ở terminal, trình duyệt chỉ thấy câu chung
        raise HTTPException(status_code=401, detail="Đăng nhập Google không hợp lệ, bạn thử lại nhé.")
    if not info.get("email_verified"):
        raise HTTPException(status_code=401, detail="Email Google này chưa được xác minh.")
    return logged_in(db.google_user(info["sub"], info["email"]))


@app.get("/api/config")
def public_config():
    """Cấu hình trình duyệt cần biết. Client ID được phép công khai (không phải mật khẩu)."""
    return {"google_client_id": GOOGLE_CLIENT_ID}


@app.post("/api/logout")
def logout(request: Request):
    db.delete_session(request.cookies.get("token"))
    res = JSONResponse({"ok": True})
    res.delete_cookie("token")
    return res


@app.get("/api/me")
def me(request: Request):
    user = current_user(request)
    return {"username": user[1] if user else None}


# ---------- Lịch sử chat (chỉ khi đã đăng nhập) ----------
@app.get("/api/conversations")
def conversations(request: Request):
    return db.list_conversations(require_user(request)[0])


@app.get("/api/conversations/{conversation_id}/messages")
def conversation_messages(conversation_id: int, request: Request):
    return db.get_messages(require_user(request)[0], conversation_id)


@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: int, request: Request):
    db.delete_conversation(require_user(request)[0], conversation_id)
    return {"ok": True}


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    """Biểu tượng trên tab trình duyệt (trình duyệt tự hỏi /favicon.ico, trả về file SVG)."""
    return FileResponse("static/favicon.svg", media_type="image/svg+xml")


@app.get("/")
def index(request: Request):
    # Google chỉ chấp nhận địa chỉ đã khai (http://localhost:8000), mở bằng 127.0.0.1 sẽ bị lỗi origin_mismatch,
    # nên tự chuyển sang localhost.
    if request.url.hostname == "127.0.0.1":
        return RedirectResponse(str(request.url.replace(hostname="localhost")))
    return FileResponse("static/index.html")


if __name__ == "__main__":
    # Mặc định chỉ máy bạn truy cập được. Khi chạy trên server thật (Render...), nơi đó tự đặt biến PORT,
    # còn HOST=0.0.0.0 để nhận kết nối từ bên ngoài.
    host = os.getenv("HOST", "localhost")
    port = int(os.getenv("PORT", "8000"))
    print(f"\n>>> Mở trình duyệt: http://localhost:{port}\n")
    uvicorn.run(app, host=host, port=port)
