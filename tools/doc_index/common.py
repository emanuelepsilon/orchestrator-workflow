from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    text: str
    metadata: dict[str, str | int | float]


def load_config(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def repo_relative(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT).as_posix()


def resolve_repo_path(path: str | Path) -> Path:
    path = Path(path)
    if path.is_absolute():
        return path
    return REPO_ROOT / path


def iter_source_files(config: dict[str, Any]) -> list[Path]:
    files: set[Path] = set()
    excludes = [pattern.replace("\\", "/") for pattern in config.get("exclude", [])]

    for pattern in config.get("include", []):
        for candidate in REPO_ROOT.glob(pattern):
            if not candidate.is_file():
                continue
            rel = repo_relative(candidate)
            if any(fnmatch.fnmatch(rel, excluded) for excluded in excludes):
                continue
            files.add(candidate)

    return sorted(files, key=lambda path: repo_relative(path))


def source_kind(path: Path) -> str:
    rel = repo_relative(path)
    suffix = path.suffix.lower()
    if rel.startswith(".codex/orchestrator/"):
        return "orchestrator"
    if rel.startswith("tests/"):
        return "test"
    if suffix == ".md":
        return "doc"
    if suffix in {".hpp", ".h"}:
        return "header"
    if suffix in {".cpp", ".cc", ".cxx"}:
        return "source"
    if suffix == ".json":
        return "json"
    if suffix == ".jsonl":
        return "json"
    return "source"


def module_name(path: Path) -> str:
    rel = repo_relative(path)
    parts = rel.split("/")
    if rel.startswith("tests/"):
        return "tests"
    if rel.startswith("projects/") or rel.startswith("presets/") or rel.startswith("config/"):
        return "project_data"
    if rel.startswith("apps/editor_cli/"):
        return "editor_cli"
    if rel.startswith("apps/editor/"):
        return "editor"
    if len(parts) >= 2 and parts[0] == "src":
        if parts[1] in {"core", "map", "assets", "placeables", "editor"}:
            return parts[1]
    if rel.startswith("docs/") or rel == "README.md" or rel.startswith(".codex/orchestrator/"):
        return "project_data"
    return "unknown"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def heading_for_text(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()[:160]
    return ""


def symbol_for_text(text: str) -> str:
    patterns = [
        r"\b(?:class|struct|enum\s+class|enum)\s+([A-Za-z_][A-Za-z0-9_]*)",
        r"\b([A-Za-z_][A-Za-z0-9_:<>]*)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(",
        r"\bvoid\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(match.lastindex or 1)[:160]
    return ""


def chunk_text(text: str, target_chars: int, overlap_chars: int) -> list[str]:
    paragraphs = re.split(r"\n\s*\n", text)
    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue

        if len(paragraph) > target_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            start = 0
            while start < len(paragraph):
                end = min(start + target_chars, len(paragraph))
                chunks.append(paragraph[start:end].strip())
                if end == len(paragraph):
                    break
                start = max(end - overlap_chars, start + 1)
            continue

        candidate = f"{current}\n\n{paragraph}".strip() if current else paragraph
        if len(candidate) > target_chars and current:
            chunks.append(current.strip())
            current = paragraph
        else:
            current = candidate

    if current:
        chunks.append(current.strip())

    return chunks


def build_chunks(files: Iterable[Path], config: dict[str, Any]) -> list[Chunk]:
    chunking = config.get("chunking", {})
    target_chars = int(chunking.get("target_chars", 1800))
    overlap_chars = int(chunking.get("overlap_chars", 220))
    last_indexed = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    chunks: list[Chunk] = []

    for path in files:
        if path.name == "seed_records.jsonl":
            chunks.extend(build_seed_record_chunks(path, target_chars, overlap_chars, last_indexed))
            continue

        text = read_text(path)
        rel = repo_relative(path)
        kind = source_kind(path)
        module = module_name(path)
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

        for index, chunk in enumerate(chunk_text(text, target_chars, overlap_chars)):
            symbol_or_heading = heading_for_text(chunk) if kind == "doc" else symbol_for_text(chunk)
            chunk_id = hashlib.sha256(f"{rel}:{index}:{content_hash}".encode("utf-8")).hexdigest()
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    text=chunk,
                    metadata={
                        "source_path": rel,
                        "source_kind": kind,
                        "module": module,
                        "symbol_or_heading": symbol_or_heading,
                        "chunk_index": index,
                        "content_hash": content_hash,
                        "last_indexed": last_indexed,
                    },
                )
            )

    return chunks


def build_seed_record_chunks(path: Path, target_chars: int, overlap_chars: int, last_indexed: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    rel = repo_relative(path)

    for line_number, line in enumerate(read_text(path).splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        record = json.loads(line)
        record_id = str(record["id"])
        module = str(record.get("module", "project_data"))
        title = str(record.get("title", record_id))
        content = str(record.get("content", ""))
        source_refs = record.get("source_refs", [])
        tags = record.get("tags", [])

        text_parts = [
            f"Record: {title}",
            f"Module: {module}",
            f"Tags: {', '.join(str(tag) for tag in tags)}" if tags else "",
            content,
            f"Source refs: {', '.join(str(ref) for ref in source_refs)}" if source_refs else "",
        ]
        text = "\n\n".join(part for part in text_parts if part)
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

        for index, chunk in enumerate(chunk_text(text, target_chars, overlap_chars)):
            chunk_id = hashlib.sha256(f"{rel}:{record_id}:{index}:{content_hash}".encode("utf-8")).hexdigest()
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    text=chunk,
                    metadata={
                        "source_path": f"{rel}#{record_id}",
                        "source_kind": "json",
                        "module": module,
                        "symbol_or_heading": title[:160],
                        "chunk_index": index,
                        "line_number": line_number,
                        "content_hash": content_hash,
                        "last_indexed": last_indexed,
                    },
                )
            )

    return chunks


class LocalSentenceTransformerEmbedder:
    def __init__(self, model_name: str) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise SystemExit(
                "Missing dependency: sentence-transformers. "
                "Install with `python -m pip install -r tools/doc_index/requirements.txt`."
            ) from exc

        self.model = SentenceTransformer(model_name)

    def embed(self, texts: list[str], batch_size: int) -> list[list[float]]:
        vectors = self.model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=len(texts) > batch_size,
        )
        return [vector.tolist() for vector in vectors]


def make_embedder(config: dict[str, Any]) -> LocalSentenceTransformerEmbedder:
    embedding_config = config.get("embedding", {})
    provider = embedding_config.get("provider", "local_sentence_transformer")
    if provider != "local_sentence_transformer":
        raise SystemExit(f"Unsupported embedding provider: {provider}")
    return LocalSentenceTransformerEmbedder(embedding_config.get("model", "sentence-transformers/all-MiniLM-L6-v2"))


def batch(items: list[Any], size: int) -> Iterable[list[Any]]:
    for start in range(0, len(items), size):
        yield items[start:start + size]


def default_config_path() -> Path:
    return Path(__file__).resolve().parent / "config.json"


def add_config_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--config",
        type=Path,
        default=default_config_path(),
        help="Path to the doc index config JSON.",
    )
