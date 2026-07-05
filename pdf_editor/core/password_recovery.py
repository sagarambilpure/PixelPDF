"""Multi-process PDF password recovery engine.

This module is intentionally free of Qt imports so that worker processes
(spawned via ``ProcessPoolExecutor``) stay lightweight. It only helps recover
the password of a PDF **you own** but have forgotten.

The public surface used by the Qt controller:
  * ``build_generator(config)``   -> lazy iterator of candidate passwords
  * ``estimate_total(config)``    -> best-effort candidate count (or None)
  * ``chunked(iterable, size)``   -> batches for distribution to workers
  * ``_init_worker`` / ``_try_batch`` -> ProcessPool initializer + task
"""
from __future__ import annotations

import itertools
import string
from typing import Iterable, Iterator, List, Optional, Sequence, Tuple

import fitz

# Character-set building blocks used by the UI.
CHARSETS = {
    "digits": string.digits,
    "lower": string.ascii_lowercase,
    "upper": string.ascii_uppercase,
    "symbols": "!@#$%^&*()-_=+[]{};:,.<>?/|~`",
    "space": " ",
}

# Small built-in list tried first (very common / weak passwords).
COMMON_PASSWORDS = [
    "1234", "12345", "123456", "1234567", "12345678", "123456789", "1234567890",
    "password", "password1", "pass", "admin", "qwerty", "letmein", "welcome",
    "0000", "1111", "abc123", "iloveyou", "111111", "000000", "root", "user",
    "changeme", "secret", "master", "dragon", "monkey", "login", "guest",
]


# --------------------------------------------------------------------------- #
# Candidate generation
# --------------------------------------------------------------------------- #
def build_charset(flags: dict, custom: str = "") -> str:
    chars = ""
    for key, enabled in flags.items():
        if enabled and key in CHARSETS:
            chars += CHARSETS[key]
    chars += custom or ""
    # De-duplicate while preserving order.
    seen = set()
    result = []
    for ch in chars:
        if ch not in seen:
            seen.add(ch)
            result.append(ch)
    return "".join(result)


def gen_wordlist(path: str) -> Iterator[str]:
    with open(path, "r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            pw = line.rstrip("\r\n")
            if pw:
                yield pw


def gen_charset(charset: str, min_len: int, max_len: int,
                prefix: str = "", suffix: str = "") -> Iterator[str]:
    if not charset:
        return
    min_len = max(0, min_len)
    max_len = max(min_len, max_len)
    for length in range(min_len, max_len + 1):
        if length == 0:
            yield prefix + suffix
            continue
        for combo in itertools.product(charset, repeat=length):
            yield prefix + "".join(combo) + suffix


def build_generator(config: dict) -> Iterator[str]:
    """Build a lazy password iterator from a UI ``config`` dict."""
    mode = config.get("mode", "charset")

    if config.get("try_common", False):
        yield from COMMON_PASSWORDS

    if mode == "wordlist":
        yield from gen_wordlist(config["wordlist"])
    else:  # 'charset' covers numeric / custom charset / mask (prefix+suffix)
        charset = config.get("charset") or CHARSETS["digits"]
        yield from gen_charset(
            charset,
            int(config.get("min_len", 1)),
            int(config.get("max_len", 4)),
            config.get("prefix", ""),
            config.get("suffix", ""),
        )


def estimate_total(config: dict) -> Optional[int]:
    """Best-effort total candidate count. Returns None for unbounded/unknown."""
    total = 0
    if config.get("try_common", False):
        total += len(COMMON_PASSWORDS)
    mode = config.get("mode", "charset")
    if mode == "wordlist":
        try:
            with open(config["wordlist"], "r", encoding="utf-8", errors="ignore") as handle:
                total += sum(1 for line in handle if line.rstrip("\r\n"))
        except OSError:
            return None
        return total
    charset = config.get("charset") or CHARSETS["digits"]
    size = len(charset)
    if size == 0:
        return total
    for length in range(int(config.get("min_len", 1)), int(config.get("max_len", 4)) + 1):
        if length == 0:
            total += 1
        else:
            total += size ** length
        if total > 10 ** 18:  # effectively unbounded for display purposes
            return None
    return total


def chunked(iterable: Iterable[str], size: int) -> Iterator[List[str]]:
    iterator = iter(iterable)
    while True:
        batch = list(itertools.islice(iterator, size))
        if not batch:
            return
        yield batch


# --------------------------------------------------------------------------- #
# Worker-process functions (must be top-level & picklable)
# --------------------------------------------------------------------------- #
_WORKER_DOC: Optional["fitz.Document"] = None


def _init_worker(pdf_path: str) -> None:
    global _WORKER_DOC
    try:
        _WORKER_DOC = fitz.open(pdf_path)
    except Exception:
        _WORKER_DOC = None


def _sample_candidates(passwords: Sequence[str], upto: int, limit: int = 8):
    """Return up to ``limit`` evenly-spaced candidates from the first ``upto``
    tried, so the UI can show a live stream of what's being checked."""
    upto = max(1, min(upto, len(passwords)))
    if upto <= limit:
        return list(passwords[:upto])
    step = upto / float(limit)
    return [passwords[min(upto - 1, int(i * step))] for i in range(limit)]


def _try_batch(passwords: Sequence[str]) -> Tuple[Optional[str], int, list]:
    """Try each password against the worker's document.

    Returns (found_password_or_None, number_tried, sampled_candidates) where the
    samples are a handful of the actual passwords tried in this batch.
    """
    doc = _WORKER_DOC
    if not passwords:
        return (None, 0, [])
    if doc is None:
        return (None, len(passwords), _sample_candidates(passwords, len(passwords)))
    for index, pw in enumerate(passwords):
        try:
            if doc.authenticate(pw):
                return (pw, index + 1, _sample_candidates(passwords, index + 1) + [pw])
        except Exception:
            continue
    return (None, len(passwords), _sample_candidates(passwords, len(passwords)))
