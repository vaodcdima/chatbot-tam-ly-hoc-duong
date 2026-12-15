"""Gọi Gemini chat, có danh sách model dự phòng. Dùng chung cho rag.py (trả lời) và ingest.py (đọc ảnh).

Free tier giới hạn số lượt chat MỖI NGÀY cho MỖI model, nên khi một model hết lượt:
- đánh dấu "đã hết" và bỏ qua nó từ các lần gọi sau (không mất thời gian thử lại),
- chuyển sang model kế tiếp trong LLM_MODELS.
"""
from langchain_google_genai import ChatGoogleGenerativeAI

from config import LLM_MODELS

_models = [(name, ChatGoogleGenerativeAI(model=name, max_retries=1, timeout=90)) for name in LLM_MODELS]
_exhausted = set()


def _handle_error(name: str, error: Exception) -> None:
    if "PerDay" in str(error):
        _exhausted.add(name)
        print(f"[llm] {name} đã hết hạn mức ngày, chuyển sang model dự phòng")
    else:  # lỗi tạm thời (quá tải 503, hết lượt theo phút...): chuyển model cho lần này
        print(f"[llm] {name} lỗi tạm thời ({type(error).__name__}), thử model kế tiếp")


def invoke_llm(messages):
    """Gửi prompt, chờ có trọn câu trả lời. Trả về message (dùng .text để lấy chữ)."""
    last_error = None
    for name, model in _models:
        if name in _exhausted:
            continue
        try:
            return model.invoke(messages)
        except Exception as e:
            _handle_error(name, e)
            last_error = e
    raise last_error or RuntimeError("Tất cả model đều đã hết hạn mức hôm nay.")


def stream_llm(messages):
    """Gửi prompt, nhận câu trả lời từng mảnh chữ (để hiện dần cho người dùng thấy ngay).
    Lỗi xảy ra trước khi nhận mảnh đầu tiên thì thử model kế tiếp."""
    last_error = None
    for name, model in _models:
        if name in _exhausted:
            continue
        started = False
        try:
            for chunk in model.stream(messages):
                if chunk.text:
                    started = True
                    yield chunk.text
            return
        except Exception as e:
            if started:  # đã gửi một phần cho người dùng thì không đổi model giữa chừng
                raise
            _handle_error(name, e)
            last_error = e
    raise last_error or RuntimeError("Tất cả model đều đã hết hạn mức hôm nay.")
