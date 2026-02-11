import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter
from ollama import Client

# 1. Setup ChromaDB + Ollama
client = chromadb.Client()
remote_client = Client(host="http://localhost:11434")
collection = client.get_or_create_collection(name="chunking_langchain_demo")

# 2. Raw text
raw_text = """
Ramesh is a software engineer from Nepal who currently earns around $600 monthly working on AI projects.

He enjoys hiking in the Himalayas and often shares his experiences with friends.

His favorite programming language is Python, and he spends weekends contributing to open-source projects.

Recently, he started learning about machine learning and artificial intelligence, which he finds fascinating.

Ramesh believes that technology can help solve many of Nepal's challenges, especially in education and healthcare.

He is also passionate about teaching and regularly mentors students online.

In his free time, Ramesh likes to read books about history and science.

He dreams of building a tech startup that will create jobs for young people in his country.
"""
# 3. Split text into chunks using LangChain splitter
# This mirrors the manual chunking demo but uses RecursiveCharacterTextSplitter.
splitter = RecursiveCharacterTextSplitter(
    chunk_size=120,
    chunk_overlap=20,
    separators=["\n\n", "\n", " ", ""],
)

chunks = [c.strip() for c in splitter.split_text(raw_text) if c.strip()]

print(f"Text split into {len(chunks)} chunks:")
for idx, c in enumerate(chunks):
    print(f"Chunk {idx}: '{c}'\n")

# 4. Embed and add to DB using Ollama nomic-embed-text
print("Embedding chunks...")
for i, text_chunk in enumerate(chunks):
    response = remote_client.embed(model="nomic-embed-text", input=f"search_document: {text_chunk}")
    collection.upsert(
        ids=[f"chunk_{i}"],
        embeddings=[response["embeddings"][0]],
        documents=[text_chunk],
        metadatas=[{"chunk": i}],
    )

# 5. Interactive user query loop
print("\nAsk questions related to the context.")
print("Type 'exit' to stop.\n")

while True:
    query = input("Question: ").strip()
    if not query:
        continue
    if query.lower() in {"exit", "quit"}:
        print("Exiting.")
        break

    query_embed = remote_client.embed(model="nomic-embed-text", input=f"query: {query}")["embeddings"][0]
    results = collection.query(query_embeddings=[query_embed], n_results=2)
    matched_chunks = results["documents"][0]

    if not matched_chunks:
        print("No relevant context found.\n")
        continue

    full_context = "\n".join(matched_chunks)
    print(f"\nRelevant Context:\n{full_context}")
    print(f"\nBest Match:\n{matched_chunks[0]}\n")
