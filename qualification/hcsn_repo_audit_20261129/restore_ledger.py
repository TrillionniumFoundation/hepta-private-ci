"""Restore the exact all-tip HCSN blob ledger from the frozen prior archive and delta."""
import argparse
import csv
import gzip
import hashlib
import heapq
import io
from pathlib import Path
import struct
import zipfile
import zlib


PRIOR_ZIP = "5a13661e43000d019a83114c233fbe1961241456f9db2fd53c9106b1a7c1172c"
PRIOR_MEMBER = "audit_frontier/whole-history/blobs.tsv.gz"
PRIOR_MEMBER_SHA = "521dcfa86d2f027ba6d86fdc834398a71e42d675b8463e1ecba79de14772a7fd"
SELECTOR_SHA = "29325df6ac8a7d8d1eb3c01f7d280ac55c09e071b720b65bea0c912d0b90cd6b"
EVIDENCE_ZIP = "ac851a1b946cc96c26636f27d91c7c1431a702493dac453be68a848f373883d8"
LEDGER_SHA = "7f6b548b044f778dc46091a239a90b5675c9c13955770d5be3b4ef389e0b7ffe"
GZIP_SHA = "f762e3fac3b10750dcbfccce0d01d90ff04621af2c3c616d78e49051afd2ad6b"
GIT_BLOB = "e970adc6017e60d10e9303d41771ec2542fc36ec"


def check(actual, expected, name):
    if actual != expected:
        raise ValueError(f"{name} failed verification: {actual!r}")


def verify_file(path, expected):
    with path.open("rb") as source:
        hasher = hashlib.sha256()
        for block in iter(lambda: source.read(1024 * 1024), b""):
            hasher.update(block)
    check(hasher.hexdigest(), expected, path.name)


def recover_prior(archive_path, selector_path):
    verify_file(archive_path, PRIOR_ZIP)
    verify_file(selector_path, SELECTOR_SHA)
    selector = zlib.decompress(selector_path.read_bytes())
    check(len(selector), (387462 + 7) // 8, "selection length")
    with zipfile.ZipFile(archive_path) as archive:
        member = archive.read(PRIOR_MEMBER)
    check(hashlib.sha256(member).hexdigest(), PRIOR_MEMBER_SHA, PRIOR_MEMBER)
    rows = []
    with gzip.GzipFile(fileobj=io.BytesIO(member)) as source:
        for index, line in enumerate(source):
            if selector[index // 8] & (1 << (index % 8)):
                prefix, _origin = line.rsplit(b"\t", 1)
                rows.append(prefix + b"\n")
    check(index + 1, 387462, "count of prior rows")
    check(len(rows), 236471, "count of selected prior rows")
    return rows


def load_fresh(evidence):
    verify_file(evidence, EVIDENCE_ZIP)
    with zipfile.ZipFile(evidence) as archive:
        data = archive.read("fresh_payloads.tsv").decode()
    rows = []
    for row in csv.DictReader(io.StringIO(data), delimiter="\t"):
        fields = [row[name] for name in ("git_blob", "bytes", "sha256", "nul_free", "marker")]
        rows.append(("\t".join(fields) + "\n").encode("ascii"))
    check(len(rows), 1054, "fresh rows")
    return sorted(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    here = Path(__file__).resolve().parent
    parser.add_argument("previous", type=Path, help="The pinned HCSN_Free_Boundary_Evidence.zip (v6)")
    parser.add_argument("output", type=Path, help="An unused destination .tsv.gz path")
    parser.add_argument("--selector", type=Path, default=here / "previous_payload_selection.z")
    parser.add_argument("--evidence", type=Path, default=here / "snapshot_evidence.zip")
    args = parser.parse_args()
    prior = recover_prior(args.previous, args.selector)
    fresh = load_fresh(args.evidence)
    ledger = b"".join(heapq.merge(prior, fresh))
    check(ledger.count(b"\n"), 237525, "output rows")
    check(hashlib.sha256(ledger).hexdigest(), LEDGER_SHA, "canonical ledger")
    # Fix the gzip metadata, including the OS byte, across Python versions.
    encoder = zlib.compressobj(9, zlib.DEFLATED, -15)
    deflated = encoder.compress(ledger) + encoder.flush()
    footer = struct.pack("<II", zlib.crc32(ledger) & 0xFFFFFFFF, len(ledger) & 0xFFFFFFFF)
    compressed = bytes.fromhex("1f8b0800000000000203") + deflated + footer
    check(hashlib.sha256(compressed).hexdigest(), GZIP_SHA, "compressed ledger")
    git_header = b"blob " + str(len(compressed)).encode("ascii") + b"\0"
    check(hashlib.sha1(git_header + compressed).hexdigest(), GIT_BLOB, "Git blob")
    with args.output.open("xb") as dest:
        dest.write(compressed)
    print(f"237525 object rows. {len(compressed)} gzip bytes. SHA-256 {GZIP_SHA}. Git {GIT_BLOB}.")


if __name__ == "__main__":
    main()
