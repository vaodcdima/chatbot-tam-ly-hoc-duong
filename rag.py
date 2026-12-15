"""Bộ não của chatbot (RAG). Hàm chính: ask_stream(câu_hỏi, lịch_sử) (trả lời hiện dần) và ask(...) (chờ trọn câu).

Các bước khi sinh viên hỏi:
  0. Kiểm tra nguy cấp   - có dấu hiệu tự làm hại bản thân thì dừng, chỉ hướng dẫn liên hệ hỗ trợ.
  1. Viết lại câu hỏi    - (chỉ với câu nối tiếp) nhờ Gemini đổi câu thành câu tìm kiếm rõ ràng.
  2. Tìm tài liệu        - đổi câu hỏi thành vector, tìm các đoạn tài liệu gần nghĩa nhất trong ChromaDB.
  3. Trả lời             - gửi (câu hỏi + các đoạn tài liệu) cho Gemini, bắt trả lời CHỈ dựa trên đó.
Giải thích chi tiết: xem TONG_QUAN_DU_AN.pdf
"""
import re
import unicodedata
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from config import (CHROMA_DIR, COLLECTION, EMBED_MODEL, TOP_K, MAX_DISTANCE,
                    HISTORY_TURNS, ANSWER_CACHE_SIZE, CRISIS_KEYWORDS, SCHOOL_COUNSELING_CONTACT)
from llm import invoke_llm, stream_llm

# ---------- Các câu trả lời cố định ----------
NO_INFO = ("Xin lỗi, mình không tìm thấy thông tin này trong tài liệu tâm lý học đường hiện có. "
           "Bạn có thể trao đổi trực tiếp với cán bộ tư vấn của trường để được hỗ trợ tốt hơn.")

CRISIS_ANSWER = f"""Mình rất lo lắng khi nghe bạn chia sẻ điều này, và mình muốn bạn được an toàn ngay lúc này.
Mình không thể tư vấn thêm trong tình huống này, nhưng bạn không phải đối mặt một mình:

- Nếu bạn đang gặp nguy hiểm hoặc sắp làm hại bản thân: gọi cấp cứu 115 ngay, hoặc nhờ người ở gần bạn ở lại bên cạnh.
- Hãy nói chuyện ngay với người thân, bạn bè đáng tin cậy hoặc thầy cô.
- Liên hệ cán bộ tư vấn của trường: {SCHOOL_COUNSELING_CONTACT}
- Nếu bạn dưới 18 tuổi: Tổng đài quốc gia bảo vệ trẻ em 111 (miễn phí, 24/7).

Bạn rất quan trọng, và luôn có người sẵn sàng lắng nghe bạn."""

# ---------- Kho vector (ChromaDB) + API embedding của Gemini ----------
embeddings = GoogleGenerativeAIEmbeddings(model=EMBED_MODEL)
db = Chroma(collection_name=COLLECTION, embedding_function=embeddings, persist_directory=CHROMA_DIR)
_pool = ThreadPoolExecutor(max_workers=4)  # chạy song song việc tìm tài liệu với việc chờ Gemini viết lại câu hỏi

# ---------- Prompt (lời dặn gửi cho Gemini) ----------
REWRITE_PROMPT = ChatPromptTemplate.from_template("""Viết lại CÂU HỎI thành một câu tìm kiếm đầy đủ, tiếng Việt có dấu:
- Chuyển cách nói đời thường thành từ khóa tâm lý (ví dụ "em stress quá" -> "stress căng thẳng áp lực học tập cách giảm",
  "sợ thi" -> "lo âu căng thẳng thi cử", "bạn cùng phòng ghét em" -> "mâu thuẫn bạn bè cách giải quyết xung đột").
- Mở rộng viết tắt (SV -> sinh viên, KTX -> ký túc xá, HK -> học kỳ).
- Nếu câu hỏi nối tiếp LỊCH SỬ (ví dụ "còn khi gần thi thì sao?"), thay bằng chủ đề cụ thể.
- Thêm vài từ đồng nghĩa.
Chỉ trả về câu tìm kiếm.

LỊCH SỬ:
{history}

CÂU HỎI: {question}""")

ANSWER_PROMPT = ChatPromptTemplate.from_template("""Bạn là trợ lý hỗ trợ tâm lý học đường cho sinh viên, giọng văn ấm áp, đồng cảm, không phán xét.

QUY TẮC:
1. Chỉ dùng thông tin trong NGỮ CẢNH. Được tổng hợp nhiều đoạn, nhưng TUYỆT ĐỐI không dùng kiến thức bên ngoài
   và không bịa. Mỗi lời khuyên đưa ra phải có cơ sở trong ngữ cảnh. Nếu ngữ cảnh không nói về chủ đề của câu hỏi
   (kể cả khi câu hỏi là về tâm lý), không được tự đưa lời khuyên chung chung: áp dụng quy tắc 6.
2. Hiểu cả câu hỏi viết tắt, không dấu, văn nói. Nếu LỊCH SỬ HỘI THOẠI là "(chưa có)": mở đầu bằng một câu ghi nhận
   cảm xúc của bạn sinh viên. Nếu đã có lịch sử: KHÔNG chào lại, KHÔNG lặp lại câu đồng cảm, đi thẳng vào nội dung.
3. Đưa lời khuyên thực tế, dễ làm, dạng gạch đầu dòng. NGẮN GỌN: tối đa 4 ý, cả câu trả lời khoảng 150 từ.
   KHÔNG chẩn đoán bệnh, KHÔNG kê thuốc, KHÔNG khẳng định bạn bị trầm cảm/rối loạn nào.
4. Nếu ngữ cảnh chỉ có một phần thông tin: trả lời phần có và nói rõ phần nào không có.
5. Nếu là câu chào hỏi/cảm ơn: trả lời thân thiện và giới thiệu bạn có thể giúp về áp lực học tập, căng thẳng thi cử,
   thích nghi môi trường mới, mâu thuẫn bạn bè, quản lý thời gian.
6. Nếu ngữ cảnh không liên quan đến câu hỏi: trả lời đúng câu "{no_info}"
7. Nếu vấn đề có vẻ nặng hoặc kéo dài, nhẹ nhàng khuyên bạn gặp cán bộ tư vấn/chuyên gia tâm lý.

LỊCH SỬ HỘI THOẠI:
{history}

NGỮ CẢNH:
{context}

CÂU HỎI: {question}""")


# ---------- Bước 0: kiểm tra nguy cấp ----------
def strip_accents(text: str) -> str:
    """'Tự tử' -> 'tu tu' (để bắt cả người gõ không dấu)."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def is_crisis(question: str) -> bool:
    """Phát hiện dấu hiệu nguy cấp bằng từ khóa (không dùng AI để chắc chắn và nhanh)."""
    plain = strip_accents(question)
    text = re.sub(r"\s+", " ", plain)
    if any(k in text for k in CRISIS_KEYWORDS):
        return True
    # "tự tử" bỏ dấu trùng với "từ từ" nên xét riêng: có dấu thì khớp đúng "tự tử",
    # gõ không dấu thì chỉ tính khi cả câu không có dấu nào
    lowered = question.lower()
    return "tự tử" in lowered or ("tu tu" in text and plain == lowered)


# ---------- Bước 1 + 2: viết lại câu hỏi, tìm tài liệu ----------
def format_history(history) -> str:
    recent = history[-HISTORY_TURNS:]
    return "\n".join(f"Người dùng: {q}\nTrợ lý: {a}" for q, a in recent) or "(chưa có)"


def rewrite_query(question: str, history) -> str:
    messages = REWRITE_PROMPT.format_messages(history=format_history(history), question=question)
    return invoke_llm(messages).text.strip()


def search_one(query: str):
    """Các đoạn gần nghĩa nhất với một câu tìm kiếm (bỏ đoạn quá xa nghĩa)."""
    return [doc for doc, distance in db.similarity_search_with_score(query, k=TOP_K)
            if MAX_DISTANCE is None or distance <= MAX_DISTANCE]


def merge(*doc_lists):
    """Gộp kết quả của nhiều lần tìm, bỏ đoạn trùng, sắp theo thứ tự trong tài liệu."""
    found = {doc.metadata["chunk_id"]: doc for docs in doc_lists for doc in docs}
    return [found[i] for i in sorted(found)]


def search(question: str, search_query: str):
    """Tìm bằng cả câu gốc và câu đã viết lại (câu trùng chỉ tìm 1 lần để đỡ tốn 1 lượt embedding)."""
    return merge(*(search_one(q) for q in dict.fromkeys((question, search_query)) if q))


# ---------- Bước 3: ghép prompt, gọi Gemini trả lời ----------
def build_answer_messages(question: str, history, docs):
    context = "\n\n---\n\n".join(d.page_content for d in docs) or "(không tìm được đoạn tài liệu nào liên quan)"
    return ANSWER_PROMPT.format_messages(
        history=format_history(history), context=context, question=question, no_info=NO_INFO)


def prepare(question: str, history):
    """Bước 1-3: viết lại câu hỏi (nếu cần), tìm tài liệu, trả về prompt sẵn sàng gửi Gemini."""
    if not history:  # câu đầu tiên đã đủ rõ nên bỏ bước viết lại, tiết kiệm 1 lượt gọi Gemini
        docs = search_one(question)
    else:
        # Câu nối tiếp: tìm bằng câu gốc NGAY trong lúc chờ Gemini viết lại câu hỏi (đỡ phải chờ nối đuôi nhau)
        original = _pool.submit(search_one, question)
        search_query = rewrite_query(question, history)
        rewritten = search_one(search_query) if search_query and search_query != question else []
        docs = merge(original.result(), rewritten)
    return build_answer_messages(question, history, docs)


# ---------- Cache: cùng một câu hỏi (chưa có lịch sử) thì trả lời ngay, không tốn lượt gọi API ----------
_cache = OrderedDict()


def _cache_key(question: str, history):
    return None if history or not ANSWER_CACHE_SIZE else " ".join(question.lower().split())


def _cache_get(key):
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]


def _cache_put(key, answer: str) -> None:
    if key is not None and answer:
        _cache[key] = answer
        if len(_cache) > ANSWER_CACHE_SIZE:
            _cache.popitem(last=False)


# ---------- Hàm chính ----------
def ask_stream(question: str, history=None):
    """Trả lời từng mảnh chữ để giao diện hiện dần (người dùng thấy chữ đầu tiên sau ~2-4 giây).
    history: danh sách (câu hỏi, câu trả lời) của các lượt trước.
    Phát ra các cặp ("delta", đoạn_chữ) rồi cuối cùng ("done", {"crisis": bool})."""
    history = history or []
    if is_crisis(question):
        yield "delta", CRISIS_ANSWER
        yield "done", {"crisis": True}
        return
    key = _cache_key(question, history)
    cached = _cache_get(key)
    if cached:
        yield "delta", cached
        yield "done", {"crisis": False}
        return

    parts = []
    for text in stream_llm(prepare(question, history)):
        parts.append(text)
        yield "delta", text
    _cache_put(key, "".join(parts).strip())
    yield "done", {"crisis": False}


def ask(question: str, history=None) -> dict:
    """Như ask_stream() nhưng chờ trọn câu trả lời (dùng cho chat.py và test_rag.py). Trả về {answer, crisis}."""
    parts, crisis = [], False
    for kind, payload in ask_stream(question, history):
        if kind == "delta":
            parts.append(payload)
        else:
            crisis = payload["crisis"]
    return {"answer": "".join(parts).strip(), "crisis": crisis}
