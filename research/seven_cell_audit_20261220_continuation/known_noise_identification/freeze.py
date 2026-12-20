"""Copy published sources into a closed capsule; generates no study data."""

import argparse
import hashlib
import json
import re
from pathlib import Path

OWN_FILES = (
    "run.py",
    "freeze.py",
    "study_io.py",
    "data.py",
    "correction.py",
    "native_bridge.py",
    "fit.py",
    "stages.py",
    "reporting.py",
    "evaluate.py",
    "verify_fixture.py",
    "protocol.json",
    "METHOD_CONTRACT_ZH.md",
    "README.md",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--publication-commit", required=True)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.publication_commit):
        raise ValueError("full published commit label required")
    here, repo, output = (
        Path(__file__).resolve().parent,
        args.repo.resolve(),
        args.output.resolve(),
    )
    if output == here or here in output.parents or output.exists():
        raise ValueError("exclusive output outside source")
    actual = {p.name for p in here.iterdir() if p.suffix in (".py", ".json", ".md")}
    if actual != set(OWN_FILES):
        raise ValueError("complete own-source closure differs")
    protocol = json.loads((here / "protocol.json").read_bytes())
    inputs = {name: here / name for name in OWN_FILES}
    inputs.update(
        {
            name: repo / row["repo_path"]
            for name, row in protocol["dependencies"].items()
        }
    )
    captured = {}
    for name, path in inputs.items():
        path = path.resolve()
        if not path.is_relative_to(repo):
            raise ValueError("source origin outside designated repository")
        raw = path.read_bytes()
        pin = hashlib.sha256(raw).hexdigest()
        if (
            name in protocol["dependencies"]
            and pin != protocol["dependencies"][name]["sha256"]
        ):
            raise ValueError("pinned transport dependency changed")
        captured[name] = (raw, pin, str(path.relative_to(repo)))
    output.mkdir(parents=True, exist_ok=False)
    source = output / "source"
    source.mkdir()
    records = {}
    for name, (raw, pin, origin) in captured.items():
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
        records[name] = {"sha256": pin, "bytes": len(raw), "repo_path": origin}
    for name, path in inputs.items():
        if path.read_bytes() != captured[name][0]:
            raise ValueError("source changed while constructing capsule")
    manifest = {
        "schema": "hepta.known-noise.source-capsule.v1",
        "publication_commit": args.publication_commit,
        "publication_note": "commit label supplied by publisher; publisher independently verifies Git bytes",
        "files": records,
        "new_training_rows": 0,
        "new_evaluation_rows": 0,
    }
    raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    with (output / "SOURCE_MANIFEST.json").open("xb") as stream:
        stream.write(raw)
    print(
        json.dumps(
            {
                "manifest": str(output / "SOURCE_MANIFEST.json"),
                "source_pin": hashlib.sha256(raw).hexdigest(),
                "files": len(records),
                "study_data_generated": False,
            }
        )
    )


if __name__ == "__main__":
    main()
