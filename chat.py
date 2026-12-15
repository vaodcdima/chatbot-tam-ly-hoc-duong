import sys
from rag import ask

sys.stdout.reconfigure(encoding="utf-8")
sys.stdin.reconfigure(encoding="utf-8")

print("CHATBOT TƯ VẤN TÂM LÝ HỌC ĐƯỜNG - gõ 'exit' để thoát")
history = []  # các lượt hỏi-đáp trước, để hiểu câu hỏi nối tiếp

while True:
    question = input("\nBạn: ").strip()
    if question.lower() == "exit":
        break
    if not question:
        continue
    try:
        answer = ask(question, history)["answer"]
    except Exception as e:
        answer = f"Đã xảy ra lỗi: {e}"
    print("\nBot:", answer)
    history.append((question, answer))
