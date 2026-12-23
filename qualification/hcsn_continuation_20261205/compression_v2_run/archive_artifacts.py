"""Retain large original bytes as hash-verified parts; no scientific rerun."""
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
LIMIT = 512_000
CHUNK = 400_000


def main():
    if (HERE / "SPLIT_ARTIFACTS.json").exists():
        raise FileExistsError("Artifact publication already recorded")
    sources = [p for p in sorted(HERE.rglob("*"))
               if p.is_file() and p.stat().st_size > LIMIT and "parts" not in p.parts]
    entries = []
    known = {}
    for path in sources:
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if sha not in known:
            directory = HERE / "parts" / sha
            directory.mkdir(parents=True, exist_ok=False)
            parts = []
            for index, offset in enumerate(range(0, len(raw), CHUNK)):
                piece = raw[offset:offset + CHUNK]
                target = directory / f"{index:04d}.part"
                with target.open("xb") as stream:
                    stream.write(piece)
                parts.append({"path": str(target.relative_to(HERE)), "bytes": len(piece),
                              "sha256": hashlib.sha256(piece).hexdigest()})
            known[sha] = parts
        entries.append({"path": str(path.relative_to(HERE)), "bytes": len(raw),
                        "sha256": sha, "parts": known[sha]})
    with (HERE / "SPLIT_ARTIFACTS.json").open("x") as stream:
        json.dump(entries, stream, indent=2)
        stream.write("\n")
    with (HERE / ".gitignore").open("x") as stream:
        stream.write("# Raw originals are retained byte-for-byte in the declared parts.\n")
        for entry in entries:
            stream.write("/" + entry["path"] + "\n")
        stream.write("__pycache__/\n")
        for name in ("producer_stdout.log", "producer_stderr.log",
                     "verifier_stdout.log", "verifier_stderr.log"):
            stream.write("!" + name + "\n")
    manifest = []
    for path in sorted(HERE.rglob("*")):
        if path.is_file():
            manifest.append({"path": str(path.relative_to(HERE)), "bytes": path.stat().st_size,
                             "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    with (HERE / "DELIVERY_MANIFEST.json").open("x") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"split_original_paths": len(entries), "unique_large_originals": len(known),
                      "files_in_delivery_manifest": len(manifest)}))


if __name__ == "__main__":
    main()
