from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from tools._shared import err


TRACKING_QUERY_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid"}


def _normalized_title(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def _normalized_url(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""

    parsed = urlsplit(raw)
    if not parsed.scheme or not parsed.netloc:
        return raw.rstrip("/").casefold()

    query = [
        (key, val)
        for key, val in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.casefold().startswith("utm_") and key.casefold() not in TRACKING_QUERY_KEYS
    ]
    normalized_path = parsed.path.rstrip("/")
    return urlunsplit((
        parsed.scheme.casefold(),
        parsed.netloc.casefold(),
        normalized_path,
        urlencode(sorted(query)),
        "",
    ))


def deduplicate_results(
    items: list[dict[str, Any]] | None = None,
    match_by: str = "url_or_title",
) -> dict[str, Any]:
    """Keep the first research item for each normalized URL/title key."""
    try:
        items = items or []
        mode = str(match_by or "url_or_title").strip().casefold()
        if mode not in {"url", "title", "url_or_title"}:
            raise ValueError("match_by must be one of: url, title, url_or_title")

        unique_items: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        seen_titles: set[str] = set()

        for index, item in enumerate(items):
            if not isinstance(item, dict):
                raise TypeError(f"items[{index}] must be an object")

            normalized_url = _normalized_url(item.get("url"))
            normalized_title = _normalized_title(item.get("title"))

            duplicate = False
            if mode == "url":
                duplicate = bool(normalized_url and normalized_url in seen_urls)
            elif mode == "title":
                duplicate = bool(normalized_title and normalized_title in seen_titles)
            else:
                duplicate = bool(
                    (normalized_url and normalized_url in seen_urls)
                    or (normalized_title and normalized_title in seen_titles)
                )

            if duplicate:
                continue

            unique_items.append(dict(item))
            if normalized_url:
                seen_urls.add(normalized_url)
            if normalized_title:
                seen_titles.add(normalized_title)

        original_count = len(items)
        unique_count = len(unique_items)
        return {
            "tool": "deduplicate_results",
            "match_by": mode,
            "items": unique_items,
            "original_count": original_count,
            "unique_count": unique_count,
            "duplicate_count": original_count - unique_count,
        }
    except Exception as exc:
        return err("deduplicate_results", exc)
