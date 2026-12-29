"""Offline identity, extraction-boundary and author-disjointness checks. No text output."""
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ORDER_PIN = "6ba966cbe578bd9471e703a13afea09317a270a293147ed8a45d21e017fa5de7"
PRIOR_PIN = "dc05281c6ef3c33aded5e420e4027f2815df407b7ca57a3190a49f26cc5b26cf"
PD = "Public domain in the USA."


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def blob(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def qualify(raw):
    check(100_000 <= len(raw) <= 500_000, "file_size")
    try:
        raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise ValueError("not_utf8") from None
    def marker(tag):
        matches = list(re.finditer(rb"\*\*\* *" + tag + rb" OF (THIS |THE )?PROJECT GUTENBERG", raw, re.I))
        check(len(matches) == 1, tag.decode().lower() + "_count")
        m = matches[0]
        check(m.group(1) and (m.start() == 0 or raw[m.start()-1] == 10), "marker_format")
        newline = raw.find(b"\n", m.end())
        check(newline >= 0 and raw[m.end():newline].rstrip().endswith(b"***"), "marker_line")
        return m.start(), newline + 1
    _, start = marker(b"START")
    end, _ = marker(b"END")
    check(end - start >= 80_000, "body_size")
    return dict(body_start=start, body_end=end, body_bytes=end-start)


def pinned(name, digest):
    raw = (HERE / name).read_bytes()
    check(sha(raw) == digest, name + " SHA-256")
    return json.loads(raw)


def verify_meta(directory, b):
    n = b["gutenberg_id"]
    data = (directory / f"pg{n}.yaml").read_bytes()
    check(blob(data) == b["metadata_blob_sha1"], f"pg{n} metadata blob")
    lines = data.decode("utf8").splitlines()
    for key, value in (("  gutenberg", f"'{n}'"), ("language", "en"), ("rights", b["rights"])):
        check([s for s in lines if s.startswith(key + ":")] == [key + ": " + value],
              f"pg{n} metadata {key}")


def verify(book_dir, metadata_root=None):
    source_pin = "8d5b508dede99432bfcb7d464df2ca7247bafe4a8cc9cdc1b24d9555e71cc72e"
    excluded_pin = "86de0d14336db9791f16148886329eb5feace43e23708a4e2ad4f5ead6804111"
    years_pin = "76fcbf6272dcde3521e7700a93b0b4812894b72f33c8cf06186bb09c8925ac0e"
    source = pinned("SOURCES.json", source_pin)
    order = pinned("ORDER.json", ORDER_PIN)
    excluded = pinned("EXCLUSIONS.json", excluded_pin)
    years = pinned("YEARS.json", years_pin)
    prior = pinned("../causal_books_20261229/SOURCES.json", PRIOR_PIN)["books"]
    rows = source["books"]
    check(source["schema"] == "hepta.public-english-books.v1", "schema")
    check(source["scope"] == "source registration only", "scope")
    check(source["book_count"] == len(rows) == len(years) == 21, "count")
    check(len(excluded) == 6 and len(order) == 86, "screen")
    check(sorted(b["order"] for b in years + excluded) == list(range(1, 28)), "order coverage")
    check([b["order"] for b in years] == sorted(b["order"] for b in years), "order")
    for key in ("gutenberg_id", "author", "title", "file", "sha256", "blob_sha1"):
        values = [str(b[key]).casefold() for b in prior + rows]
        check(len(values) == len(set(values)) == 42, key + " overlap")
    for e in excluded:
        if e["reason"] == "file_size":
            check(e["bytes"] > 500_000, "exclusion size")
        else:
            check(e["reason"] == "metadata_rights" and e["rights"] == "CC BY-NC",
                  "exclusion rights")
        if metadata_root is not None:
            verify_meta(metadata_root, e)
    for b, y in zip(rows, years):
        n = b["gutenberg_id"]
        check(b["id"] == y["id"] == f"pg{n}" and b["file"] == f"pg{n}.txt", "name")
        check(y["reference"].startswith("https://"), "bibliographic source")
        check(order[y["order"]-1] == [b[k] for k in ("title", "author", "year")], "candidate")
        check(0 < b["year"] < 1920 and n != 11, "date/id")
        check(not re.search("carroll|dodgson", b["author"], re.I), "author")
        check(b["language"] == "en" and b["rights"] == PD and b["utf8"] is True, "language")
        check(b["catalog"] == f"https://www.gutenberg.org/ebooks/{n}", "catalogue ID")
        check(b["repo"].startswith("GITenberg/") and b["repo"].endswith(f"_{n}"), "repository")
        check(b["path"] in (f"{n}-0.txt", f"{n}.txt", f"{n}-8.txt"), "file path")
        check(re.fullmatch(r"[a-f0-9]{40}", b["commit"]), "commit")
        if metadata_root is not None:
            verify_meta(metadata_root, b)
        raw = (book_dir / b["file"]).read_bytes()
        check(b["bytes"] == len(raw), f"pg{n} bytes")
        check(b["blob_sha1"] == blob(raw) and b["sha256"] == sha(raw), f"pg{n} identity")
        check(all(b[k] == v for k, v in qualify(raw).items()), f"pg{n} boundaries")
    def stats(field):
        vals = [b[field] for b in rows]
        return {"total": sum(vals), "min": min(vals), "max": max(vals)}
    return dict(schema="hepta.public-english-reserve.verified.v1", sources_sha256=source_pin,
                prior_sources_sha256=PRIOR_PIN, candidate_order_sha256=ORDER_PIN,
                exclusions_sha256=excluded_pin, years_sha256=years_pin,
                verifier_sha256=sha(Path(__file__).read_bytes()),
                pg_order=[b["gutenberg_id"] for b in rows],
                authors=21, overlap_authors=0, raw_bytes=stats("bytes"),
                body_bytes=stats("body_bytes"), unique_marker_pairs=len(rows),
                github_blobs_sha256_utf8_verified=len(rows),
                accepted_metadata_verified=len(rows) if metadata_root else 0,
                excluded_metadata_verified=len(excluded) if metadata_root else 0,
                excluded_texts_reloaded=False, online_catalog_rechecked_by_script=False,
                scoring_or_fitting=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("book_dir", type=Path)
    ap.add_argument("--metadata-root", type=Path, help="All 27 candidate YAML files")
    args = ap.parse_args()
    try:
        print(json.dumps(verify(args.book_dir, args.metadata_root), indent=2))
    except (ValueError, OSError, KeyError) as error:
        raise SystemExit(f"source verification failed: {error}") from None
