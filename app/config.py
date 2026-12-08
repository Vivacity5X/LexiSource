"""Local application paths and source manifest."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = PROJECT_ROOT / "corpus"
STORAGE_DIR = PROJECT_ROOT / "storage"
DATABASE_PATH = STORAGE_DIR / "legal_research.sqlite3"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
# In-sample calibration on the Day 1 gold set; adjust only with held-out review.
DEFAULT_MIN_SEMANTIC_SIMILARITY = 0.5536797693846374


@dataclass(frozen=True)
class Source:
    id: str
    relative_path: str
    title: str
    document_type: str
    source_version: str


SOURCES = (
    Source(
        "dpdp_act_2023",
        "corpus/acts/dpdp act 2023.pdf",
        "Digital Personal Data Protection Act, 2023",
        "act",
        "2023 enactment PDF",
    ),
    Source(
        "it_act_2000",
        "corpus/acts/it_act_2000_updated.pdf",
        "Information Technology Act, 2000",
        "act",
        "Supplied PDF; metadata creation date 2018-11-05, version currency not established",
    ),
    Source(
        "dpdp_rules_2025",
        "corpus/rules/DPDP_Rules_2025_English_only.pdf",
        "Digital Personal Data Protection Rules, 2025",
        "rules",
        "2025 Gazette PDF",
    ),
    Source(
        "it_intermediary_rules",
        "corpus/rules/IT intermediary.pdf",
        "Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules",
        "rules",
        "PDF states updated as at 2026-02-10 and includes a 2026-02-26 corrigendum",
    ),
)

SOURCE_BY_ID = {source.id: source for source in SOURCES}
