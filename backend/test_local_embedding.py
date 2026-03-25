from sentence_transformers import SentenceTransformer

def main():
    model = SentenceTransformer("all-MiniLM-L6-v2")

    text = "This is a test chunk for my RAG application."
    vector = model.encode(text).tolist()

    print("Local embedding generated successfully")
    print("Vector length:", len(vector))
    print("First 5 values:", vector[:5])

if __name__ == "__main__":
    main()
