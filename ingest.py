"""Nạp tài liệu: PDF -> văn bản (.md) -> chia đoạn -> embedding -> lưu ChromaDB.

Chạy: python ingest.py
- PDF mới trong data/ sẽ được trích ra data_text/<tên>.md.
  Trang có ảnh (hoặc gần như không có chữ) thì nhờ Gemini đọc cả chữ trong ảnh.
- Có thể mở file .md để sửa tay rồi chạy lại: file .md đã có sẽ không bị ghi đè.
- Sau khi chạy, mở chunks.txt để xem các đoạn đã chia.
"""
import os
import re
import sys
import base64
import shutil
import time

import chromadb
import pymupdf
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from config import (DATA_DIR, TEXT_DIR, CHROMA_DIR, COLLECTION, EMBED_MODEL, CHUNK_SIZE, CHUNK_OVERLAP,
                    OCR_ALL_IMAGE_PAGES, EMBED_BATCH, EMBED_PAUSE)
from llm import invoke_llm

sys.stdout.reconfigure(encoding="utf-8")

OCR_PROMPT = """Đây là một trang trong tài liệu tâm lý học đường (cẩm nang hỗ trợ sinh viên, stress học tập, kỹ năng quản lý cảm xúc...).
Hãy chép lại TOÀN BỘ nội dung của trang thành văn bản tiếng Việt, theo thứ tự từ trên xuống:
- Chép chính xác từng chữ, kể cả chữ nằm trong hình ảnh.
- Bảng biểu: chuyển thành bảng Markdown.
- Hình minh họa, sơ đồ: mô tả ngắn ý nghĩa của hình, dạng [Hình: ...]. Logo, hình trang trí thì bỏ qua.
- Không thêm thông tin không có trong trang, không bình luận."""


# ---------- 1. PDF -> văn bản ----------
def read_page_with_gemini(page) -> str:
    """Chụp trang PDF thành ảnh rồi nhờ Gemini chép lại nội dung."""
    image = base64.b64encode(page.get_pixmap(dpi=150).tobytes("png")).decode()
    message = HumanMessage(content=[
        {"type": "text", "text": OCR_PROMPT},
        {"type": "image_url", "image_url": f"data:image/png;base64,{image}"},
    ])
    return invoke_llm([message]).text.strip()


def read_page_with_retry(page, text: str) -> str:
    """Gemini đọc trang; lỗi (quá tải, hết hạn mức/phút) thì chờ rồi thử lại, hết cách thì dùng chữ có sẵn."""
    for attempt in range(3):
        try:
            return read_page_with_gemini(page)
        except Exception as e:
            print(f"       lỗi ({type(e).__name__}), chờ 30 giây rồi thử lại ({attempt + 1}/3)...")
            time.sleep(30)
    print("       không đọc được bằng Gemini -> dùng chữ có sẵn của trang")
    return text


def pdf_to_markdown(pdf_path: str) -> str:
    parts = []
    for i, page in enumerate(pymupdf.open(pdf_path)):
        text = page.get_text().strip()
        needs_gemini = len(text) < 300 or (OCR_ALL_IMAGE_PAGES and page.get_images())
        if needs_gemini:
            text = read_page_with_retry(page, text)
            print(f"     trang {i + 1}: có ảnh/ít chữ -> Gemini đọc")
        else:
            print(f"     trang {i + 1}: đọc trực tiếp")
        parts.append(f"<!-- page: {i + 1} -->\n{text}")  # đánh dấu số trang để trích dẫn nguồn
    return "\n\n".join(parts)


def extract_new_pdfs():
    os.makedirs(TEXT_DIR, exist_ok=True)
    for name in sorted(os.listdir(DATA_DIR)):
        md_path = os.path.join(TEXT_DIR, name[:-4] + ".md")
        if not name.lower().endswith(".pdf") or os.path.exists(md_path):
            continue
        print(f"   - Trích xuất {name}...")
        markdown = pdf_to_markdown(os.path.join(DATA_DIR, name))  # xong hết mới ghi file, lỗi giữa chừng không để lại file rỗng
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(markdown)


# ---------- 2. Đọc văn bản, chia đoạn ----------
def clean_text(text: str) -> str:
    text = re.sub(r"[ \t\xa0]+", " ", text)                   # nhiều dấu cách -> 1
    text = re.sub(r"^\s*\d{1,3}\s*$", "", text, flags=re.M)  # dòng chỉ có số trang
    text = re.sub(r"^.*\.{6,}.*$", "", text, flags=re.M)     # dòng mục lục ("Tên mục ......... 12"), chỉ gây nhiễu khi tìm kiếm
    text = re.sub(r"\n\s*\n+", "\n\n", text)                 # nhiều dòng trống -> 1
    return text.strip()


def load_pages():
    """Đọc các file .md, mỗi trang thành 1 Document kèm tên tài liệu và số trang."""
    pages = []
    for name in sorted(os.listdir(TEXT_DIR)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(TEXT_DIR, name), encoding="utf-8") as f:
            parts = re.split(r"<!-- page: (\d+) -->", f.read())
        # parts = ["", "1", "nội dung trang 1", "2", "nội dung trang 2", ...]
        for page_no, text in zip(parts[1::2], parts[2::2]):
            pages.append(Document(page_content=clean_text(text),
                                  metadata={"source": name[:-3] + ".pdf", "page": int(page_no)}))
    return pages


def split_pages(pages):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\nChương ", "\nĐiều ", "\nBước ", "\n\n", "\n", ". ", " "],  # ưu tiên cắt ở ranh giới ý
    )
    chunks = [c for c in splitter.split_documents(pages) if len(c.page_content) >= 30]  # bỏ đoạn vụn
    for i, c in enumerate(chunks):
        c.metadata["chunk_id"] = i
    return chunks


# ---------- 3. Embedding + lưu ChromaDB ----------
def embed_all(chunks):
    """Tạo vector cho mọi đoạn TRƯỚC khi đụng đến kho cũ: lỗi giữa chừng thì kho đang dùng vẫn còn nguyên."""
    embeddings = GoogleGenerativeAIEmbeddings(model=EMBED_MODEL)
    vectors = []
    # Free tier giới hạn số lượt embedding mỗi phút (1 đoạn = 1 lượt) nên gửi từng lô rồi nghỉ
    for start in range(0, len(chunks), EMBED_BATCH):
        texts = [c.page_content for c in chunks[start:start + EMBED_BATCH]]
        for attempt in range(5):
            try:
                vectors += embeddings.embed_documents(texts)
                break
            except Exception as e:
                if "PerDay" in str(e):  # hết hạn mức NGÀY: chờ vài chục giây không giúp được gì
                    sys.exit("Hết hạn mức embedding trong NGÀY của free tier. Kho cũ vẫn còn nguyên. "
                             "Chạy lại sau khi hạn mức reset (xem 'retry in ...' trong lỗi), hoặc đổi EMBED_MODEL.")
                if attempt == 4:
                    raise
                print(f"   lỗi ({type(e).__name__}), chờ 40 giây rồi thử lại ({attempt + 1}/5)...")
                time.sleep(40)
        print(f"   đã tạo vector {len(vectors)}/{len(chunks)} đoạn")
        if len(vectors) < len(chunks):
            time.sleep(EMBED_PAUSE)
    return vectors


def save_to_chroma(chunks, vectors):
    shutil.rmtree(CHROMA_DIR, ignore_errors=True)  # xóa dữ liệu cũ để nạp lại từ đầu
    collection = chromadb.PersistentClient(CHROMA_DIR).create_collection(
        COLLECTION, metadata={"hnsw:space": "cosine"})
    collection.add(
        ids=[str(c.metadata["chunk_id"]) for c in chunks],
        embeddings=vectors,
        documents=[c.page_content for c in chunks],
        metadatas=[c.metadata for c in chunks],
    )


def save_preview(chunks):
    with open("chunks.txt", "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(f"===== Đoạn {c.metadata['chunk_id']} | trang {c.metadata['page']} | {len(c.page_content)} ký tự\n")
            f.write(c.page_content + "\n\n")


if __name__ == "__main__":
    print("1) Trích xuất PDF mới...")
    extract_new_pdfs()

    print("2) Chia đoạn...")
    pages = load_pages()
    chunks = split_pages(pages)
    print(f"   {len(pages)} trang -> {len(chunks)} đoạn")
    if not chunks:
        sys.exit("Chưa có tài liệu nào! Hãy bỏ PDF tâm lý học đường vào thư mục data/ rồi chạy lại.")

    print("3) Embedding + lưu vào ChromaDB...")
    vectors = embed_all(chunks)
    save_to_chroma(chunks, vectors)
    save_preview(chunks)
    print("XONG! Xem các đoạn đã chia trong chunks.txt")
