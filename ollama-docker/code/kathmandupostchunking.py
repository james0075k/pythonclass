import json
import re
from pathlib import Path

import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter
from ollama import Client


EMBED_MODEL = "nomic-embed-text"
ANSWER_MODEL = "llama3.2"
OLLAMA_HOST = "http://localhost:11434"
COLLECTION_NAME = "kathmandu_post_chunks_demo"
TOP_K = 4


def resolve_data_file() -> Path:
    script_path = Path(__file__).resolve()
    candidates = [
        script_path.parent / "kathmandu_post_trending_articles.json",
        script_path.parents[2] / "kathmandu_post_trending_articles.json",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("kathmandu_post_trending_articles.json not found.")


def load_articles(file_path: Path) -> list[dict]:
    text = file_path.read_text(encoding="utf-8", errors="replace").strip()
    if not text:
        return []

    # Supports JSON array and JSONL in the same file.
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return [a for a in parsed if isinstance(a, dict)]
        if isinstance(parsed, dict):
            return [parsed]
    except json.JSONDecodeError:
        pass

    articles = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
            if isinstance(item, dict):
                articles.append(item)
        except json.JSONDecodeError:
            continue
    return dedupe_articles(articles)


def dedupe_articles(articles: list[dict]) -> list[dict]:
    unique = []
    seen = set()
    for article in articles:
        content = (article.get("content") or "").strip()
        title = (article.get("title") or "").strip()
        url = (article.get("url") or "").strip()
        key = (url, title, content)
        if key in seen:
            continue
        seen.add(key)
        unique.append(article)
    return unique


def available_model_names(remote_client: Client) -> set[str]:
    names: set[str] = set()
    try:
        response = remote_client.list()
    except Exception:
        return names

    for model in response.get("models", []):
        name = model.get("name", "")
        model_id = model.get("model", "")
        if name:
            names.add(name.lower())
            names.add(name.lower().split(":")[0])
        if model_id:
            names.add(model_id.lower())
            names.add(model_id.lower().split(":")[0])
    return names


def pick_answer_model(remote_client: Client) -> str | None:
    names = available_model_names(remote_client)
    if not names:
        return None
    requested = ANSWER_MODEL.lower()
    if requested in names or requested.split(":")[0] in names:
        return ANSWER_MODEL

    candidates = ["llama3.2", "llama3.1", "llama3", "qwen2.5", "mistral"]
    for model in candidates:
        if model in names:
            return model
    return None


def dedupe_query_results(docs: list[str], metas: list[dict]) -> tuple[list[str], list[dict]]:
    unique_docs: list[str] = []
    unique_metas: list[dict] = []
    seen = set()
    for doc, meta in zip(docs, metas):
        m = meta or {}
        key = ((m.get("url") or "").strip(), (doc or "").strip())
        if key in seen:
            continue
        seen.add(key)
        unique_docs.append(doc)
        unique_metas.append(m)
    return unique_docs, unique_metas


def build_index(collection, remote_client: Client, articles: list[dict]) -> int:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=50,
        chunk_overlap=0,
        separators=["\n\n", "\n", " ", ""],
    )

    total_chunks = 0
    for article_idx, article in enumerate(articles):
        content = (article.get("content") or "").strip()
        if not content:
            continue

        title = (article.get("title") or "Untitled").strip()
        tag = (article.get("tag") or "").strip()
        url = (article.get("url") or "").strip()

        chunks = [c.strip() for c in splitter.split_text(content) if c.strip()]
        for chunk_idx, text_chunk in enumerate(chunks):
            response = remote_client.embed(
                model=EMBED_MODEL,
                input=f"search_document: {text_chunk}",
            )
            collection.upsert(
                ids=[f"article_{article_idx}_chunk_{chunk_idx}"],
                embeddings=[response["embeddings"][0]],
                documents=[text_chunk],
                metadatas=[
                    {
                        "title": title,
                        "tag": tag,
                        "url": url,
                        "article_index": article_idx,
                        "chunk_index": chunk_idx,
                    }
                ],
            )
            total_chunks += 1
    return total_chunks


def extractive_fallback_answer(question: str, docs: list[str]) -> str:
    if not docs:
        return "I could not find that in the provided context."

    q_tokens = set(re.findall(r"[a-z0-9]+", question.lower()))
    best_doc = docs[0]
    best_score = -1
    for doc in docs:
        d_tokens = re.findall(r"[a-z0-9]+", doc.lower())
        score = sum(1 for token in d_tokens if token in q_tokens)
        if score > best_score:
            best_score = score
            best_doc = doc
    return f"Based on retrieved context: {best_doc}"


def answer_from_context(remote_client: Client, question: str, context: str, answer_model: str | None) -> str:
    if not answer_model:
        return ""

    prompt = f"""You are a helpful assistant.
Answer only using the provided context.
If the answer is not in the context, say: "I could not find that in the provided context."

Context:
{context}

Question: {question}
Answer:"""
    try:
        response = remote_client.generate(model=answer_model, prompt=prompt)
        return response.get("response", "").strip()
    except Exception:
        return ""


def main() -> None:
    data_file = resolve_data_file()
    articles = load_articles(data_file)
    if not articles:
        print("No articles found in input file.")
        return

    print(f"Loaded {len(articles)} articles from: {data_file}")

    client = chromadb.Client()
    remote_client = Client(host=OLLAMA_HOST)
    answer_model = pick_answer_model(remote_client)
    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    print("Chunking and embedding Kathmandu Post articles...")
    total_chunks = build_index(collection, remote_client, articles)
    print(f"Indexed {total_chunks} chunks into collection: {COLLECTION_NAME}")
    if answer_model:
        print(f"Answer model in use: {answer_model}")
    else:
        print("No Ollama chat model found. Using extractive fallback answer mode.")
        print("To enable generated answers: ollama pull llama3.2")

    print("\nAsk questions related to Kathmandu Post context.")
    print("Type 'exit' to stop.\n")

    while True:
        query = input("Question: ").strip()
        if not query:
            continue
        if query.lower() in {"exit", "quit"}:
            print("Exiting.")
            break

        query_embed = remote_client.embed(model=EMBED_MODEL, input=f"query: {query}")["embeddings"][0]
        results = collection.query(query_embeddings=[query_embed], n_results=TOP_K)

        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        docs, metas = dedupe_query_results(docs, metas)
        if not docs:
            print("No relevant context found.\n")
            continue

        context = "\n".join(docs)
        answer = answer_from_context(remote_client, query, context, answer_model)
        if not answer:
            answer = extractive_fallback_answer(query, docs)

        print("\nAnswer:")
        print(answer)
        print("\nTop source chunks:")
        for i, (doc, meta) in enumerate(zip(docs, metas), start=1):
            title = (meta or {}).get("title", "Untitled")
            url = (meta or {}).get("url", "")
            print(f"{i}. {title}")
            if url:
                print(f"   {url}")
            print(f"   {doc}\n")


if __name__ == "__main__":
    main()
