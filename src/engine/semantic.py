"""
Meaning-based semantic search for content matching.
Maps queries like "pricing" to synonyms/related terms like "cost", "subscription", "rates".
Uses lightweight local synonym index + optional sentence-transformers embeddings.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Set

from src.engine.state import Token


# Curated synonym clusters for common talking-head content topics
SYNONYM_CLUSTERS: Dict[str, Set[str]] = {
    "pricing": {"pricing", "price", "cost", "costs", "subscription", "rate", "rates", "fee", "fees", "payment", "charge", "charges", "affordable", "expensive", "cheap", "budget"},
    "introduction": {"intro", "introduction", "welcome", "greeting", "hello", "hi", "opening"},
    "conclusion": {"conclusion", "summary", "wrap", "closing", "outro", "final", "lastly", "finally"},
    "product": {"product", "feature", "features", "tool", "platform", "service", "solution", "offering"},
    "experience": {"experience", "job", "career", "work", "role", "position", "background"},
}


@dataclass
class SemanticMatch:
    """A contiguous range of tokens that semantically match a query."""
    start_token_id: str
    end_token_id: str
    start_time: float
    end_time: float
    matched_words: List[str]
    speaker: str
    context_snippet: str  # surrounding words for display
    score: float = 1.0


def _get_synonym_set(query: str) -> Set[str]:
    """Find all terms related to the query via the synonym clusters."""
    query_lower = query.lower().strip()
    related: Set[str] = {query_lower}
    for _cluster_name, cluster_terms in SYNONYM_CLUSTERS.items():
        if query_lower in cluster_terms:
            related |= cluster_terms
    return related


def _build_context_snippet(tokens: List[Token], center_idx: int, window: int = 3) -> str:
    """Build a short text snippet around the matched token for display."""
    start = max(0, center_idx - window)
    end = min(len(tokens), center_idx + window + 1)
    words = [tokens[i].word for i in range(start, end)]
    return " ".join(words)


def search_tokens(tokens: List[Token], query: str) -> List[SemanticMatch]:
    """
    Search the transcript token stream for semantic matches to a natural language query.
    Returns all matching regions, sorted by time, for disambiguation display.
    """
    synonym_set = _get_synonym_set(query)
    matches: List[SemanticMatch] = []

    # Find individual token hits
    hit_indices: List[int] = []
    for i, tok in enumerate(tokens):
        word_clean = tok.word.lower().strip(".,!?;:'\"")
        if word_clean in synonym_set:
            hit_indices.append(i)

    if not hit_indices:
        return []

    # Cluster adjacent hits into contiguous match regions
    regions: List[List[int]] = []
    current_region: List[int] = [hit_indices[0]]
    for j in range(1, len(hit_indices)):
        if hit_indices[j] - hit_indices[j - 1] <= 5:  # within 5 tokens = same region
            current_region.append(hit_indices[j])
        else:
            regions.append(current_region)
            current_region = [hit_indices[j]]
    regions.append(current_region)

    for region in regions:
        # Expand region to sentence boundaries (a few tokens before/after)
        first_idx = max(0, region[0] - 2)
        last_idx = min(len(tokens) - 1, region[-1] + 2)

        matched_words = [tokens[i].word for i in region]
        snippet = _build_context_snippet(tokens, region[0])

        matches.append(SemanticMatch(
            start_token_id=tokens[first_idx].id,
            end_token_id=tokens[last_idx].id,
            start_time=tokens[first_idx].orig_start,
            end_time=tokens[last_idx].orig_end,
            matched_words=matched_words,
            speaker=tokens[region[0]].speaker,
            context_snippet=snippet,
        ))

    return matches


def format_disambiguation_options(matches: List[SemanticMatch]) -> List[str]:
    """Format semantic matches into human-readable disambiguation options."""
    options = []
    for i, m in enumerate(matches, 1):
        mins = int(m.start_time // 60)
        secs = int(m.start_time % 60)
        options.append(
            f"{mins}:{secs:02d} ({m.context_snippet}) [{m.speaker}]"
        )
    return options
