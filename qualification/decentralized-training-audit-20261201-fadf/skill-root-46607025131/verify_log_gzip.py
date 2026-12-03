"""Read only: verify the exact gzip container and its complete original job log."""

import gzip
import hashlib
import json
from pathlib import Path


def git_blob(raw):
    header = b"blob " + str(len(raw)).encode("ascii") + b"\0"
    return hashlib.sha1(header + raw, usedforsecurity=False).hexdigest()


def main():
    container = Path(__file__).with_name("FULL_JOB.log.gz").read_bytes()
    if len(container) != 142861:
        raise ValueError("unexpected original log container length")
    if git_blob(container) != "355d0b7c9f6d86e988794ee118941b29090213d9":
        raise ValueError("original log container Git identity differs")
    raw = gzip.decompress(container)
    if len(raw) != 142828 or git_blob(raw) != "2fe6251dc64700d2c122359990721a3bd3f0723b":
        raise ValueError("original decoded job log bytes differ")
    print(json.dumps({
        "status": "original_log_bytes_verified",
        "raw_bytes": len(raw),
        "raw_git_blob": git_blob(raw),
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "gzip_bytes": len(container),
        "gzip_sha256": hashlib.sha256(container).hexdigest(),
        "new_native_tests_or_model_execution": False,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
