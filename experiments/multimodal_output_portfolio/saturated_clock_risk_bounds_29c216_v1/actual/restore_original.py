"""Restore retained original bytes; does not execute experiment code."""
import argparse
import gzip
import hashlib
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).with_name("risk_bounds_first_v1.original.zip.gz")
    packed = source.read_bytes()
    if len(packed) != 1250651 or hashlib.sha256(packed).hexdigest() != "b679298e1efeb07918234dbef6dee21c336886e0888c5c2ac553caf3c5b1b4d0":
        raise ValueError("Retained transport identity differs")
    with gzip.open(source, "rb") as stream:
        raw = stream.read(7286966)
    if len(raw) != 7286965 or hashlib.sha256(raw).hexdigest() != "4cdc951b6756738617ac595233ddf50fe71f8788f2da228e38952513e2c71a4d":
        raise ValueError("Retained original identity differs")
    with args.output.open("xb") as stream:
        stream.write(raw)
    if args.output.read_bytes() != raw:
        raise IOError("Original restore readback differs")
    print("Restored exact original ZIP; no experiment executed.")


if __name__ == "__main__":
    main()
