"""Restore byte-identified source references into an extracted evidence copy.

Source code lives in the repository; the evidence archive carries results and
source references. This command does not fit models, call evaluators or contact
a remote service. Existing different files are rejected rather than replaced.
"""
import argparse
import hashlib
import json
from pathlib import Path


def contained(root, relative):
    part = Path(relative)
    if part.is_absolute() or ".." in part.parts:
        raise ValueError("A source reference must be a relative contained path")
    target = (root / part).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Source reference escapes the supplied root")
    return target


def main(args):
    evidence = args.evidence.resolve()
    repository = args.repository.resolve()
    manifest = json.loads((evidence / "CODE_REFERENCES.json").read_bytes())
    if manifest["schema"] != "hepta.hcsn.evidence-source-references.v1":
        raise ValueError("Unexpected source-reference schema")
    staged = []
    for row in manifest["files"]:
        source = contained(repository, row["repository_path"])
        target = contained(evidence, row["evidence_path"])
        raw = source.read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("Repository source identity differs: " + row["repository_path"])
        if target.exists() and target.read_bytes() != raw:
            raise ValueError("Existing evidence source differs: " + row["evidence_path"])
        staged.append((target, raw))
    created = 0
    for target, raw in staged:
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
        created += 1
    print(json.dumps({"verified_source_references": len(staged),
                      "new_source_copies": created,
                      "new_model_fits": 0, "new_native_forwards": 0}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--repository", required=True, type=Path)
    main(parser.parse_args())
