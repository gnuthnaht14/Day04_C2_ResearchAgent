from __future__ import annotations

import ipaddress
from typing import Any
from urllib.parse import urlsplit

import requests

from tools._shared import err


MAX_URLS = 10
DEFAULT_TIMEOUT_SECONDS = 5
MAX_TIMEOUT_SECONDS = 30


def _validated_public_url(value: Any) -> str:
    url = str(value or "").strip()
    parsed = urlsplit(url)
    if parsed.scheme.casefold() not in {"http", "https"} or not parsed.hostname:
        raise ValueError("URL must use http or https and include a hostname")

    hostname = parsed.hostname.casefold()
    if hostname == "localhost" or hostname.endswith(".local"):
        raise ValueError("Local URLs are not allowed")

    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise ValueError("Private or non-public IP URLs are not allowed")
    return url


def check_urls(
    urls: list[str] | None = None,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Check URL reachability without downloading response bodies."""
    try:
        urls = urls or []
        if not isinstance(urls, list):
            raise TypeError("urls must be an array")
        if len(urls) > MAX_URLS:
            raise ValueError(f"A maximum of {MAX_URLS} URLs can be checked per call")

        timeout = max(1, min(int(timeout_seconds or DEFAULT_TIMEOUT_SECONDS), MAX_TIMEOUT_SECONDS))
        results: list[dict[str, Any]] = []

        for raw_url in urls:
            requested_url = str(raw_url or "").strip()
            try:
                url = _validated_public_url(requested_url)
                with requests.get(
                    url,
                    allow_redirects=True,
                    stream=True,
                    timeout=timeout,
                    headers={"User-Agent": "AI20k-Research-Agent-Link-Checker/1.0"},
                ) as response:
                    status_code = response.status_code
                    results.append({
                        "url": requested_url,
                        "reachable": 200 <= status_code < 400,
                        "status_code": status_code,
                        "final_url": response.url,
                        "content_type": (response.headers.get("content-type") or "").split(";", 1)[0],
                    })
            except Exception as exc:
                results.append({
                    "url": requested_url,
                    "reachable": False,
                    "status_code": None,
                    "final_url": None,
                    "content_type": "",
                    "error": type(exc).__name__,
                    "message": str(exc),
                })

        reachable_count = sum(1 for item in results if item["reachable"])
        return {
            "tool": "check_urls",
            "items": results,
            "checked_count": len(results),
            "reachable_count": reachable_count,
            "unreachable_count": len(results) - reachable_count,
        }
    except Exception as exc:
        return err("check_urls", exc)
