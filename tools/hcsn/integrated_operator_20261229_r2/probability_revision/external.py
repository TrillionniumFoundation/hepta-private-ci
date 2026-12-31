"""One frozen external public-domain book; never used by model selection."""
import hashlib
import json
from pathlib import Path
import re

URL = "https://www.gutenberg.org/cache/epub/55/pg55.txt"
CATALOG = "https://www.gutenberg.org/ebooks/55"


def parse(raw):
    if not 10_000 <= len(raw) <= 2_000_000:
        raise ValueError("unexpected external edition size")
    raw.decode("utf-8-sig", errors="strict")
    pattern = rb"(?m)^\*\*\* (START|END) OF (?:THE|THIS) PROJECT GUTENBERG EBOOK .*?\*\*\*[ \t]*\r?$"
    markers = list(re.finditer(pattern, raw))
    if len(markers) != 2 or [v.group(1) for v in markers] != [b"START", b"END"]:
        raise ValueError("exactly one ordered external Gutenberg marker pair required")
    if b"WONDERFUL WIZARD OF OZ" not in markers[0].group().upper():
        raise ValueError("external title does not match the frozen edition")
    start, end = markers[0].end(), markers[1].start()
    body = raw[start:end]
    return body, dict(source_url=URL, catalog_url=CATALOG,
        title="The Wonderful Wizard of Oz", author="L. Frank Baum", ebook_number=55,
        catalog_copyright="Public domain in the USA", raw_bytes=len(raw),
        raw_sha256=hashlib.sha256(raw).hexdigest(), body_offset=start, body_end=end,
        body_bytes=len(body), body_sha256=hashlib.sha256(body).hexdigest(),
        target_bytes=len(body)-1, normalization="none; retain front matter inside the two markers",
        role="external diagnostic only; never train or select", historical_unseen_claimed=False)


def load(path, manifest_path):
    body, observed = parse(Path(path).read_bytes())
    expected = json.loads(Path(manifest_path).read_text())
    for key, value in observed.items():
        if expected.get(key) != value:
            raise ValueError("external source identity changed: "+key)
    return body, observed
