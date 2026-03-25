from services.embedding_service import generate_embedding, generate_embeddings


def main() -> None:
    single_text = "This is a sample document chunk for local embedding testing."
    batch_texts = [
        "This is the first batch text.",
        "This is the second batch text.",
    ]

    single_vector = generate_embedding(single_text)
    batch_vectors = generate_embeddings(batch_texts)

    print("Single vector length:", len(single_vector))
    print("Single vector first 5 values:", single_vector[:5])

    print("Batch vector count:", len(batch_vectors))
    print("Batch vector[0] length:", len(batch_vectors[0]))
    print("Batch vector[0] first 5 values:", batch_vectors[0][:5])


if __name__ == "__main__":
    main()
