"""
Audit script for local Chroma vector database.
"""
import json
import os
from collections import Counter
from datetime import datetime

import chromadb

PERSIST_DIR = r".codex\doc_index\chroma"
COLLECTION_NAME = "ai_docs"

def main():
    client = chromadb.PersistentClient(path=PERSIST_DIR)

    # 1. Collection existence
    try:
        coll = client.get_collection(name=COLLECTION_NAME)
    except Exception as e:
        print(f"ERROR getting collection '{COLLECTION_NAME}': {e}")
        print("Available collections:", client.list_collections())
        return

    print("=" * 60)
    print("CHROMA DB AUDIT REPORT")
    print("=" * 60)
    print(f"Persist directory : {PERSIST_DIR}")
    print(f"Collection name   : {coll.name}")
    print(f"Collection metadata: {json.dumps(coll.metadata, indent=2) if coll.metadata else 'None'}")
    print()

    # 2. Count
    count = coll.count()
    print(f"Total documents/chunks: {count}")
    print()

    # 3. Sample IDs, metadata, module breakdown
    BATCH = 5000
    all_ids = []
    all_metas = []
    for offset in range(0, count, BATCH):
        batch = coll.get(
            limit=min(BATCH, count - offset),
            offset=offset,
            include=["metadatas"]
        )
        all_ids.extend(batch["ids"])
        all_metas.extend(batch["metadatas"])

    print(f"Retrieved metadata for {len(all_ids)} items.")
    print()

    # Sample IDs (first 20)
    print("Sample document IDs (first 20):")
    for i, doc_id in enumerate(all_ids[:20], 1):
        print(f"  {i:2}. {doc_id}")
    print()

    # Metadata fields sample
    print("Sample metadata fields (first 5 records):")
    for i, meta in enumerate(all_metas[:5], 1):
        print(f"  {i}. {json.dumps(meta, indent=4)}")
    print()

    # Unique metadata keys
    all_keys = set()
    for meta in all_metas:
        if meta:
            all_keys.update(meta.keys())
    print(f"All metadata keys found ({len(all_keys)}): {sorted(all_keys)}")
    print()

    # Modules represented
    module_counter = Counter()
    for meta in all_metas:
        if meta and "module" in meta:
            module_counter[meta["module"]] += 1
    print("Modules represented and chunk counts:")
    for mod, cnt in module_counter.most_common():
        print(f"  {mod}: {cnt}")
    print()

    # Latest last_indexed timestamp
    last_indexed_vals = []
    for meta in all_metas:
        if meta and "last_indexed" in meta:
            try:
                last_indexed_vals.append(datetime.fromisoformat(meta["last_indexed"]))
            except Exception:
                pass
    if last_indexed_vals:
        latest = max(last_indexed_vals)
        print(f"Latest last_indexed timestamp: {latest.isoformat()}")
    else:
        print("No last_indexed timestamps found.")
    print()

    # 4. Representative queries
    queries = [
        "How does EditorApi dispatch JSON commands?",
        "What is the streaming transport contract?",
        "How do placeable commands work?"
    ]

    print("QUERY RESULTS")
    print("-" * 60)
    for q in queries:
        print(f"\nQuery: {q}")
        try:
            results = coll.query(
                query_texts=[q],
                n_results=5,
                include=["metadatas", "distances"]
            )
            ids = results["ids"][0]
            metas = results["metadatas"][0]
            dists = results["distances"][0]
            for rank, (doc_id, meta, dist) in enumerate(zip(ids, metas, dists), 1):
                source = meta.get("source_path", meta.get("source", "N/A")) if meta else "N/A"
                print(f"  {rank}. ID={doc_id} | score={dist:.4f} | source={source}")
        except Exception as e:
            print(f"  ERROR during query: {e}")
    print()

    # 5. Gap analysis: compare against config include patterns
    print("GAP ANALYSIS")
    print("-" * 60)

    # Check for obvious source_path coverage
    source_counter = Counter()
    for meta in all_metas:
        if meta:
            sp = meta.get("source_path", meta.get("source", "UNKNOWN"))
            source_counter[sp] += 1

    # Heuristic: see if any expected high-level dirs are missing from source paths (Example)
    expected_roots = [
        "README.md",
        "docs",
        "tools/doc_index",
        ".codex/orchestrator",
        "src",
        "apps/",
        "tests",
        "projects/default",
        "presets",
        "config"
    ]
    found_roots = set()
    for sp in source_counter:
        for root in expected_roots:
            if sp.startswith(root) or sp == root:
                found_roots.add(root)
    missing_roots = [r for r in expected_roots if r not in found_roots]

    print(f"Expected root paths: {expected_roots}")
    print(f"Found root paths   : {sorted(found_roots)}")
    if missing_roots:
        print(f"MISSING root paths : {missing_roots}")
    else:
        print("All expected root paths are represented.")
    print()

    # List top sources by chunk count
    print("Top 15 sources by chunk count:")
    for sp, cnt in source_counter.most_common(15):
        print(f"  {cnt:4} | {sp}")
    print()

    # Check for source_kind distribution
    kind_counter = Counter()
    for meta in all_metas:
        if meta and "source_kind" in meta:
            kind_counter[meta["source_kind"]] += 1
    print("Source kind distribution:")
    for kind, cnt in kind_counter.most_common():
        print(f"  {kind}: {cnt}")
    print()

    print("End of report.")

if __name__ == "__main__":
    main()
