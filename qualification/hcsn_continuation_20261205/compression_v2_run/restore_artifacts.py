"""Restore the original raw arrays and all-node bounds without overwriting data."""
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def main():
    manifest = json.loads((HERE / "SPLIT_ARTIFACTS.json").read_text())
    for entry in manifest:
        target = HERE / entry["path"]
        chunks = []
        for part in entry["parts"]:
            data = (HERE / part["path"]).read_bytes()
            if len(data) != part["bytes"] or hashlib.sha256(data).hexdigest() != part["sha256"]:
                raise ArithmeticError("Part mismatch: " + part["path"])
            chunks.append(data)
        complete = b"".join(chunks)
        if len(complete) != entry["bytes"] or hashlib.sha256(complete).hexdigest() != entry["sha256"]:
            raise ArithmeticError("Whole artifact mismatch: " + entry["path"])
        if target.exists():
            if target.read_bytes() != complete:
                raise FileExistsError("Different existing artifact: " + entry["path"])
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(complete)
        print(entry["path"] + " " + entry["sha256"])


if __name__ == "__main__":
    main()
