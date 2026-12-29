"""Offline validation for the frozen book-source register. Never prints book excerpts."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
SOURCE_SHA256 = "dc05281c6ef3c33aded5e420e4027f2815df407b7ca57a3190a49f26cc5b26cf"
ORDER = [46, 74, 113, 120, 121, 123, 209, 244, 352, 408, 767, 289, 2781, 558,
         1524, 95, 434, 770, 1695, 2641, 4517]
RIGHTS = "Public domain in the USA."


def check(test, message):
    if not test:
        raise ValueError(message)


def git_blob(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def load_register(path):
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == SOURCE_SHA256, "registration digest")
    register = json.loads(raw)
    rows = register["books"]
    check(register["schema"] == "hepta.public-english-books.v1", "schema")
    check(register["scope"] == "source registration only", "scope")
    check(register["book_count"] == len(rows) == len(ORDER), "count")
    check([r["gutenberg_id"] for r in rows] == ORDER and 11 not in ORDER, "order")
    for field in ("author", "title", "id", "file", "catalog", "repo", "commit",
                  "sha256", "blob_sha1", "metadata_blob_sha1"):
        check(len({r[field].casefold() for r in rows}) == len(rows), field)
    for b in rows:
        n = b["gutenberg_id"]
        check(b["id"] == f"pg{n}" and b["file"] == f"pg{n}.txt", f"pg{n} basename")
        check(b["catalog"] == f"https://www.gutenberg.org/ebooks/{n}", f"pg{n} URL")
        check(re.fullmatch(rf"GITenberg/[A-Za-z0-9._-]+_{n}", b["repo"]), f"pg{n} repo")
        check(b["path"] in (f"{n}-0.txt", f"{n}.txt", f"{n}-8.txt"), f"pg{n} path")
        check(not re.search("carroll|dodgson", b["author"], re.I), f"pg{n} author")
        check(0 < b["year"] < 1920, f"pg{n} date")
        check(b["language"] == "en" and b["rights"] == RIGHTS, f"pg{n} catalogue")
        check(40_000 <= b["bytes"] < 500_000 and b["utf8"] is True, f"pg{n} format")
        for field in ("commit", "blob_sha1", "metadata_blob_sha1", "sha256"):
            length = 64 if field == "sha256" else 40
            check(re.fullmatch("[0-9a-f]{%d}" % length, b[field]), f"pg{n} {field}")
    return rows


def validate_book(b, data):
    key = b["id"]
    check(len(data) == b["bytes"], f"{key} length")
    check(git_blob(data) == b["blob_sha1"], f"{key} Git blob")
    check(hashlib.sha256(data).hexdigest() == b["sha256"], f"{key} SHA-256")
    data.decode("utf-8", errors="strict")


def validate_metadata(b, data):
    key = b["id"]
    check(git_blob(data) == b["metadata_blob_sha1"], f"{key} metadata blob")
    lines = data.decode("utf-8", errors="strict").splitlines()
    for required in ("language: en", f"rights: {RIGHTS}", f"  gutenberg: '{b['gutenberg_id']}'"):
        check(lines.count(required) == 1, f"{key} metadata field")


def verify(book_dir, metadata_dir=None):
    rows = load_register(HERE / "SOURCES.json")
    for b in rows:
        validate_book(b, (book_dir / b["file"]).read_bytes())
        if metadata_dir is not None:
            validate_metadata(b, (metadata_dir / (b["id"] + ".yaml")).read_bytes())
    sizes = [b["bytes"] for b in rows]
    return {
        "schema": "hepta.public-english-books.verified.v1",
        "sources_sha256": SOURCE_SHA256,
        "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "order": ORDER,
        "authors": len({b["author"] for b in rows}),
        "books_length_git_blob_sha1_sha256_utf8_verified": len(rows),
        "metadata_git_blob_sha1_id_en_us_pd_verified": len(rows) if metadata_dir else 0,
        "bytes": {"total": sum(sizes), "min": min(sizes), "max": max(sizes)},
        "online_catalog_checked_by_verifier": False,
        "model_or_loss_evaluation": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book_dir", type=Path, help="Directory containing pg<ID>.txt")
    parser.add_argument("--metadata-root", type=Path, help="Directory containing pg<ID>.yaml")
    args = parser.parse_args()
    try:
        receipt = verify(args.book_dir, args.metadata_root)
    except (OSError, ValueError, KeyError) as error:
        print(f"source verification failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
