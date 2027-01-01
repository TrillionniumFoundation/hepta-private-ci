"""Exact-source, whole-chapter protocol for the bounded natural-text branch."""
import hashlib
import re
from pathlib import Path

import numpy as np

SOURCE_URL = "https://www.gutenberg.org/cache/epub/11/pg11.txt"
CATALOG_URL = "https://www.gutenberg.org/ebooks/11"
ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")
SPLITS = {"train": tuple(range(1, 9)), "validation": (9, 10), "test": (11, 12)}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_book(path, expected_sha256):
    """Never downloads, guesses an archive, or silently accepts a changed edition."""
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("a frozen exact source SHA256 is mandatory")
    raw = Path(path).read_bytes()
    if not 100_000 <= len(raw) <= 1_000_000 or sha256(raw) != expected_sha256:
        raise ValueError("source length or frozen SHA256 mismatch")
    raw.decode("utf-8-sig", errors="strict")
    starts = list(re.finditer(rb"(?m)^CHAPTER ([IVXLCDM]+)\.[ \t]*\r?$", raw))
    if tuple(m.group(1).decode("ascii") for m in starts) != ROMAN:
        raise ValueError("expected exactly twelve standalone chapter headings")
    footer = re.search(rb"(?m)^\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK .*\*\*\*[ \t]*\r?$", raw)
    if footer is None or footer.start() <= starts[-1].end():
        raise ValueError("unambiguous Project Gutenberg footer required")
    chapters, records = {}, []
    for i, match in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else footer.start()
        data = raw[match.start():end]
        if len(data) < 2_000:
            raise ValueError("unexpectedly short natural chapter")
        chapters[i + 1] = np.frombuffer(data, dtype=np.uint8).copy()
        records.append(dict(chapter=i + 1, offset=match.start(), end=end,
                            bytes=len(data), sha256=sha256(data)))
    manifest = dict(schema="hepta.natural-text-chapters.v1", source_url=SOURCE_URL,
        catalog_url=CATALOG_URL, title="Alice's Adventures in Wonderland",
        author="Lewis Carroll", work_publication_year=1865,
        catalog_copyright_statement="Public domain in the USA",
        catalog_last_update="2025-06-26", original_bytes=len(raw),
        original_sha256=expected_sha256, tokenizer="identity UTF-8 byte IDs 0..255",
        normalization="none", chapters=records,
        splits={name: list(ids) for name, ids in SPLITS.items()},
        split_unit="whole ordered chapter; within-book generalization only",
        header_footer_and_contents_excluded=True,
        unique_nonoverlapping_chapter_ranges=True,
        repeated_phrases_within_book_not_deduplicated=True,
        original_E64_recovered=False, natural_modalities=["text"])
    return chapters, manifest


def sample_batch(chapters, ids, rng, batch, length):
    """Uniform valid token offsets; a window never crosses a chapter boundary."""
    available = np.array([len(chapters[i]) - length for i in ids], dtype=np.int64)
    if np.any(available < 1):
        raise ValueError("sequence length exceeds a training chapter")
    draws = rng.integers(int(available.sum()), size=batch)
    ends = available.cumsum()
    slots = np.searchsorted(ends, draws, side="right")
    offsets = draws - np.concatenate(([0], ends[:-1]))[slots]
    windows = np.stack([chapters[ids[int(slot)]][int(start):int(start) + length + 1]
                        for slot, start in zip(slots, offsets)])
    return windows[:, :-1].astype(np.int64), windows[:, 1:].astype(np.int64)


def evaluation_batches(chapters, ids, batch, length):
    """Each held-out next-byte target occurs once; reset state per chunk."""
    full, tails = [], []
    for chapter in ids:
        values = chapters[chapter]
        for start in range(0, len(values) - 1, length):
            row = values[start:min(start + length + 1, len(values))].astype(np.int64)
            (full if len(row) == length + 1 else tails).append(row)
    for start in range(0, len(full), batch):
        values = np.stack(full[start:start + batch])
        yield values[:, :-1], values[:, 1:]
    for row in tails:
        yield row[None, :-1], row[None, 1:]


def fit_bigram(chapters, smoothing=0.1):
    counts = np.full((256, 256), smoothing, dtype=np.float64)
    for chapter in SPLITS["train"]:
        values = chapters[chapter].astype(np.int64)
        np.add.at(counts, (values[:-1], values[1:]), 1)
    return counts / counts.sum(axis=1, keepdims=True)


def bigram_metrics(chapters, ids, probabilities):
    total, count = 0., 0
    for chapter in ids:
        values = chapters[chapter].astype(np.int64)
        total -= float(np.log(probabilities[values[:-1], values[1:]]).sum())
        count += len(values) - 1
    return dict(nll_nats_per_byte=total / count, bits_per_byte=total / count / np.log(2),
                target_bytes=count, train_smoothing=0.1)
