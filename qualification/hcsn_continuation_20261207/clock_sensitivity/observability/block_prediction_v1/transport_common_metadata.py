"""Lossless transport only: keep the original gzip and every tar member byte."""
import gzip
import hashlib
import json
import lzma
import os
from pathlib import Path
import time

ROOT = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/functional_K20_common_protection_complete_v1")


def write(path, raw):
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise IOError("short create-only transport write")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    began, cpu = time.perf_counter(), time.process_time()
    original_path = ROOT / "METADATA.tar.gz"
    if original_path.is_symlink():
        raise ValueError("regular original metadata archive required")
    original = original_path.read_bytes()
    original_sha = hashlib.sha256(original).hexdigest()
    if len(original) != 4882621 or original_sha != "b8577e37dd93419dde747308bd02e948b1beb0b7ddc446a0e0bf50ca7dc3174b":
        raise ValueError("exact original complete metadata gzip required")
    tar = gzip.decompress(original)
    encoded = lzma.compress(tar, format=lzma.FORMAT_XZ, preset=6)
    path = ROOT / "METADATA_TRANSPORT_v1.tar.xz"
    write(path, encoded)
    observed = path.read_bytes()
    if observed != encoded or lzma.decompress(observed) != tar:
        raise ValueError("entire original tar byte stream must roundtrip exactly")
    receipt = {"schema": "hepta.common-protection-lossless-metadata-transport.v1",
        "original_gzip_bytes": len(original), "original_gzip_sha256": original_sha,
        "original_tar_bytes": len(tar), "original_tar_sha256": hashlib.sha256(tar).hexdigest(),
        "transport_path": str(path), "transport_bytes": len(observed), "transport_sha256": hashlib.sha256(observed).hexdigest(),
        "all_original_tar_bytes_equal": True, "new_transport_identity_not_original_gzip_bytes": True,
        "original_gzip_retained": True, "NumPy_imported": False, "numerical_work": 0,
        "wall_seconds_before_receipt": time.perf_counter() - began, "CPU_seconds_before_receipt": time.process_time() - cpu}
    write(ROOT / "METADATA_TRANSPORT_v1.json", (json.dumps(receipt, indent=2) + "\n").encode())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({**receipt, "wall_seconds_including_receipt_and_fsync": time.perf_counter() - began,
        "CPU_seconds_including_receipt_and_fsync": time.process_time() - cpu}))


if __name__ == "__main__":
    main()
