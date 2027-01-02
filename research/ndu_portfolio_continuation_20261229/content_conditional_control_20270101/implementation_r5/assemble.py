"""Assemble exact historical dependencies plus this increment; never execute science."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import shutil

REL = Path("research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/implementation_r5")


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    repo, out = Path(a.repo).resolve(strict=True), Path(a.output).resolve()
    if out.exists():
        raise ValueError("new independent candidate directory required")
    source = repo / REL
    basis = json.loads((source/"BASIS_PINS.json").read_text())
    members = {}
    for row in basis["files"]:
        raw = (repo / row["source"]).read_bytes()
        if pin(raw) != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError("historical source differs: "+row["source"])
        members[row["destination"]] = raw
    for file in sorted(source.iterdir()):
        if file.suffix == ".py" or file.name in ("INPUT_SPEC.json", "BASIS_PINS.json", "PROTOCOL_ZH.md"):
            if file.suffix == ".py":
                ast.parse(file.read_text(), filename=file.name)
            members[str(REL/file.name)] = file.read_bytes()
    files = {name: pin(raw) for name, raw in sorted(members.items())}
    body = dict(schema="hepta.content-dominance-source.v1", basis_commit=basis["commit"], files=files)
    source_generation = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    body["source_generation"] = source_generation
    out.mkdir(mode=0o700)
    for name, raw in members.items():
        target = out/name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.write_bytes(raw)
    freeze = (json.dumps(body, sort_keys=True, indent=2)+"\n").encode()
    (out/"SOURCE_FREEZE.json").write_bytes(freeze)
    print(json.dumps(dict(source_generation=source_generation, freeze=pin(freeze),
                          files=len(files), bytes=sum(r["bytes"] for r in files.values()))))


if __name__ == "__main__":
    main()

