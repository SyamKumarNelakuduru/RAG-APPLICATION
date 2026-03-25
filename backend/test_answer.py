from gemini_service import generate_answer

chunks = [
    {
        "filename": "sample.docx",
        "chunk_index": 0,
        "chunk_text": "Diabetes treatment includes healthy food, exercise, regular monitoring, and medication when needed."
    },
    {
        "filename": "sample.docx",
        "chunk_index": 1,
        "chunk_text": "Patients should follow doctor advice and maintain blood sugar levels."
    }
]

query = "What is the treatment for diabetes?"

answer = generate_answer(query, chunks)
print(answer)