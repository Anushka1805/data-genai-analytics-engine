import os
from pathlib import Path
import numpy as np
from google import genai
from src.etl_warehouse import run_etl
from src.analytics_report import generate_report

BASE_DIR = Path(__file__).resolve().parent.parent
PLAYBOOK_FILE = BASE_DIR / "data" / "ops_playbook.txt"
REPORT_FILE = BASE_DIR / "reports" / "summary_report.md"


def chunk_text(text: str, size: int = 350, overlap: int = 50) -> list[str]:
    text = " ".join(text.split())
    chunks = []
    step = max(1, size - overlap)
    for i in range(0, len(text), step):
        part = text[i : i + size].strip()
        if part:
            chunks.append(part)
        if i + size >= len(text):
            break
    return chunks


def cosine_similarity(a: list[float], b: list[float]) -> float:
    va = np.array(a, dtype=np.float32)
    vb = np.array(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    return 0.0 if denom == 0.0 else float(np.dot(va, vb) / denom)


def answer_with_rag(question: str, top_k: int = 3) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Please set GEMINI_API_KEY first.")

    client = genai.Client(api_key=api_key)

    sources = [
        ("ops_playbook.txt", PLAYBOOK_FILE.read_text(encoding="utf-8")),
        ("summary_report.md", REPORT_FILE.read_text(encoding="utf-8")),
    ]

    kb_items: list[dict] = []
    for src_name, content in sources:
        for idx, ch in enumerate(chunk_text(content)):
            emb = client.models.embed_content(
                model="gemini-embedding-001",
                contents=ch,
            ).embeddings[0].values
            kb_items.append({"source": src_name, "chunk": idx, "text": ch, "emb": emb})

    q_emb = client.models.embed_content(
        model="gemini-embedding-001",
        contents=question,
    ).embeddings[0].values

    ranked = sorted(
        kb_items,
        key=lambda item: cosine_similarity(q_emb, item["emb"]),
        reverse=True,
    )[:top_k]

    context_block = "\n\n".join(
        f"[{item['source']} | chunk {item['chunk']}]\n{item['text']}" for item in ranked
    )

    prompt = f"""Answer the user's question using ONLY the context below. Cite the source in brackets when stating facts. If the context does not contain the answer, say you don't know.

Context:
{context_block}

Question: {question}
"""
    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return resp.text or "No answer returned."


if __name__ == "__main__":
    run_etl()
    generate_report()
    q = "Which region had an SLA breach and what is the SLA target?"
    print("\nQuestion:", q)
    print("\nAnswer:\n", answer_with_rag(q))
