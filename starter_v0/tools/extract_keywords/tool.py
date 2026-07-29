from __future__ import annotations

import re
from collections import Counter
from typing import Any


def extract_keywords(text: str, top_n: int = 5) -> dict[str, Any]:
    if not text or not text.strip():
        return {"keywords": [], "count": 0, "top_n_requested": top_n}

    # Extract words (English & Vietnamese unicode)
    words = re.findall(r"\b[a-zA-ZÀ-ỹ]{3,}\b", text.lower())

    # Common stop words filtering
    stop_words = {
        "the", "and", "is", "in", "it", "of", "to", "for", "with", "on", "that", "this",
        "are", "was", "be", "as", "at", "by", "an", "have", "from", "or", "not",
        "which", "but", "more", "can", "will", "has", "all", "about", "who", "they",
        "bài", "viết", "của", "cho", "với", "trong", "được", "người", "những", "thì", "khi"
    }

    filtered = [w for w in words if w not in stop_words]
    counts = Counter(filtered)
    most_common = [word for word, _ in counts.most_common(top_n)]

    return {
        "keywords": most_common,
        "count": len(most_common),
        "top_n_requested": top_n,
    }
