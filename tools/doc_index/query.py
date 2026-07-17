from __future__ import annotations

import argparse
import math
from typing import Any

from common import add_config_argument, load_config, make_embedder, resolve_repo_path


def score_from_distance(distance: float | None) -> float:
    if distance is None or math.isnan(distance):
        return 0.0
    return max(0.0, 1.0 - distance)


def rerank_boost(query: str, metadata: dict[str, Any]) -> float:
    query_lower = query.lower()
    boost = 0.0
    module = str(metadata.get("module", "")).lower()
    kind = str(metadata.get("source_kind", "")).lower()
    path = str(metadata.get("source_path", "")).lower()

    if module and module in query_lower:
        boost += 0.04
    if path.startswith("tools/doc_index/seed_records.jsonl"):
        boost += 0.10
    if kind == "header":
        boost += 0.03
    if kind == "test":
        boost += 0.015
    if "api" in query_lower and ("editorapi" in path or "api" in path):
        boost += 0.05
    if kind == "source":
        boost -= 0.01

    return boost


def excerpt(document: str, limit: int) -> str:
    compact = " ".join(document.split())
    if len(compact) <= limit:
        return compact
    return compact[: max(0, limit - 3)].rstrip() + "..."


def main() -> int:
    parser = argparse.ArgumentParser(description="Query the local Chroma AI documentation index.")
    add_config_argument(parser)
    parser.add_argument("query", help="Natural-language query.")
    parser.add_argument("--top-k", type=int, default=6, help="Number of results to print.")
    parser.add_argument("--excerpt-chars", type=int, default=700, help="Maximum excerpt length per result.")
    args = parser.parse_args()

    config = load_config(args.config)

    try:
        import chromadb
    except ImportError as exc:
        raise SystemExit(
            "Missing dependency: chromadb. "
            "Install with `python -m pip install -r tools/doc_index/requirements.txt`."
        ) from exc

    persist_directory = resolve_repo_path(config["persist_directory"])
    client = chromadb.PersistentClient(path=str(persist_directory))
    collection = client.get_collection(config["collection_name"])

    embedding_config = config.get("embedding", {})
    batch_size = int(embedding_config.get("batch_size", 32))
    embedder = make_embedder(config)
    query_embedding = embedder.embed([args.query], batch_size=batch_size)[0]

    raw = collection.query(
        query_embeddings=[query_embedding],
        n_results=max(args.top_k * 3, args.top_k),
        include=["documents", "metadatas", "distances"],
    )

    rows: list[tuple[float, dict[str, Any], str]] = []
    documents = raw.get("documents", [[]])[0]
    metadatas = raw.get("metadatas", [[]])[0]
    distances = raw.get("distances", [[]])[0]
    for document, metadata, distance in zip(documents, metadatas, distances):
        base_score = score_from_distance(distance)
        rows.append((base_score + rerank_boost(args.query, metadata), metadata, document))

    rows.sort(key=lambda row: row[0], reverse=True)

    for rank, (score, metadata, document) in enumerate(rows[: args.top_k], start=1):
        symbol = metadata.get("symbol_or_heading") or "-"
        print(f"{rank}. score={score:.3f} {metadata.get('source_path')}#{metadata.get('chunk_index')}")
        print(f"   kind={metadata.get('source_kind')} module={metadata.get('module')} symbol={symbol}")
        print(f"   {excerpt(document, args.excerpt_chars)}")
        print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
