from __future__ import annotations

import argparse
from pathlib import Path

from common import add_config_argument, batch, build_chunks, iter_source_files, load_config, make_embedder, resolve_repo_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the local Chroma AI documentation index.")
    add_config_argument(parser)
    parser.add_argument(
        "--keep-existing",
        action="store_true",
        help="Do not delete the existing Chroma collection before indexing.",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    files = iter_source_files(config)
    chunks = build_chunks(files, config)

    if not chunks:
        raise SystemExit("No source files matched the doc index config.")

    try:
        import chromadb
    except ImportError as exc:
        raise SystemExit(
            "Missing dependency: chromadb. "
            "Install with `python -m pip install -r tools/doc_index/requirements.txt`."
        ) from exc

    persist_directory = resolve_repo_path(config["persist_directory"])
    persist_directory.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(persist_directory))
    collection_name = config["collection_name"]
    if not args.keep_existing:
        try:
            client.delete_collection(collection_name)
        except Exception:
            pass

    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )

    embedding_config = config.get("embedding", {})
    batch_size = int(embedding_config.get("batch_size", 32))
    embedder = make_embedder(config)

    for chunk_batch in batch(chunks, batch_size):
        documents = [chunk.text for chunk in chunk_batch]
        embeddings = embedder.embed(documents, batch_size=batch_size)
        collection.upsert(
            ids=[chunk.chunk_id for chunk in chunk_batch],
            documents=documents,
            embeddings=embeddings,
            metadatas=[chunk.metadata for chunk in chunk_batch],
        )

    print(f"Indexed {len(chunks)} chunks from {len(files)} files into {Path(config['persist_directory']).as_posix()}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
