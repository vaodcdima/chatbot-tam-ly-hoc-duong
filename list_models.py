"""Liệt kê các model Gemini mà API key của bạn dùng được. Chạy: python list_models.py"""
from dotenv import load_dotenv
from google import genai

load_dotenv()
models = list(genai.Client().models.list())  # tự đọc GOOGLE_API_KEY từ .env; chỉ gọi API 1 lần

print("=== Model dùng để CHAT (sinh câu trả lời) ===")
for m in models:
    if "generateContent" in (m.supported_actions or []):
        print("  ", m.name)

print("\n=== Model dùng để EMBEDDING ===")
for m in models:
    if "embedContent" in (m.supported_actions or []):
        print("  ", m.name)
