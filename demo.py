"""Demo: nhìn tận mắt từng bước chatbot hoạt động. Chạy: python demo.py
(hoặc: python demo.py "Em bị stress vì sắp thi, phải làm sao?")

Dùng để học và để trình bày khi bảo vệ. Cần đã chạy ingest.py (có dữ liệu trong chroma_db).
"""
import math
import sys

from llm import invoke_llm
from rag import db, embeddings, is_crisis, rewrite_query, search, build_answer_messages

sys.stdout.reconfigure(encoding="utf-8")


def title(text):
    print(f"\n{'=' * 70}\n{text}\n{'=' * 70}")


def cosine(a, b):
    """Độ giống nhau của 2 vector: 1 = cùng hướng (giống nghĩa), 0 = không liên quan."""
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


question = " ".join(sys.argv[1:]) or "Em bị stress vì sắp thi cuối kỳ, phải làm sao?"
print("Câu hỏi của sinh viên:", question)

# ---------------------------------------------------------------
title("BƯỚC 0 - Kiểm tra tình huống nguy cấp (từ khóa, không gọi API)")
print("Nguy cấp?", is_crisis(question))

# ---------------------------------------------------------------
title("BƯỚC 1 - Tài liệu trong kho (kết quả của ingest.py: chia đoạn)")
stored = db.get(limit=1, include=["documents", "metadatas"])
if not stored["ids"]:
    sys.exit("Kho trống! Bỏ PDF vào data/ rồi chạy: python ingest.py")
print(f"Tổng số đoạn trong kho: {db._collection.count()}")
print("Ví dụ 1 đoạn:", stored["metadatas"][0])
print(stored["documents"][0][:300], "...")

# ---------------------------------------------------------------
title("BƯỚC 2 - Embedding: biến chữ thành vector (gọi API embedding của Gemini)")
vec = embeddings.embed_query(question)
print(f"Câu hỏi -> vector gồm {len(vec)} con số.")
print("5 số đầu:", [round(x, 4) for x in vec[:5]], "...")
print("\nVector đo 'ý nghĩa'. Hai câu giống nghĩa thì vector gần nhau (cosine cao):")
pairs = [
    ("Em rất căng thẳng vì kỳ thi", "Mình lo lắng và áp lực khi đi thi"),
    ("Em rất căng thẳng vì kỳ thi", "Hôm nay trời nắng đẹp, đi ăn kem"),
]
for a, b in pairs:
    print(f"  cosine = {cosine(embeddings.embed_query(a), embeddings.embed_query(b)):.3f} | {a!r} vs {b!r}")

# ---------------------------------------------------------------
title("BƯỚC 3 - Viết lại câu hỏi (gọi API chat của Gemini)")
search_query = rewrite_query(question, [])
print("Câu tìm kiếm:", search_query)

# ---------------------------------------------------------------
title("BƯỚC 4 - Retrieval: tìm đoạn tài liệu gần nghĩa nhất trong ChromaDB")
print("Khoảng cách (distance) càng NHỎ = càng giống. distance = 1 - cosine.")
for doc, dist in db.similarity_search_with_score(search_query, k=5):
    print(f"  distance={dist:.3f} | {doc.metadata['source']} trang {doc.metadata['page']} | "
          f"{doc.page_content[:70]!r}...")
docs = search(question, search_query)
print(f"-> Sau khi gộp tìm bằng câu gốc + câu viết lại: {len(docs)} đoạn được chọn.")

# ---------------------------------------------------------------
title("BƯỚC 5 - Ghép prompt: đây chính là thứ GỬI cho Gemini")
messages = build_answer_messages(question, [], docs)
prompt_text = messages[0].content
print(prompt_text[:1500] + ("\n... (còn tiếp)" if len(prompt_text) > 1500 else ""))
print(f"\n(Tổng độ dài prompt: {len(prompt_text)} ký tự)")

# ---------------------------------------------------------------
title("BƯỚC 6 - Generation: Gemini trả lời dựa trên prompt trên")
print(invoke_llm(messages).text.strip())
