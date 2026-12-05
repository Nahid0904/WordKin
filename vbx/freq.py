"""Optional word-frequency lookup (pip install wordfreq). Returns None if unavailable."""
from __future__ import annotations

from functools import lru_cache
from typing import Optional

try:
    from wordfreq import zipf_frequency  # type: ignore
    AVAILABLE = True
except Exception:  # noqa: BLE001
    zipf_frequency = None
    AVAILABLE = False


@lru_cache(maxsize=100_000)
def zipf(word: str) -> Optional[float]:
    if not AVAILABLE:
        return None
    try:
        z = zipf_frequency(word.lower(), "en")
        return z if z > 0 else None
    except Exception:  # noqa: BLE001
        return None
