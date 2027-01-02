"""Restore exact original dependencies, add three new sources and freeze once."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import shutil
import tarfile

ENTRY = "research/ndu_portfolio_continuation_20261229/analytic_speech_readout_20270101"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--basis", required=True)
    parser.add_argument("--basis-pins", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    basis, output = Path(args.basis), Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    repo = output/"science_repo"
    repo.mkdir()
    pins = json.loads(Path(args.basis_pins).read_text())["training_snapshot"]
    files = []
    for item in pins["files"]:
        raw = (basis/item["path"]).read_bytes()
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("original pinned dependency mismatch: "+item["path"])
        files.append((item["path"], raw))
    for name in ("readout_math.py", "readout_runtime.py", "run_readout.py"):
        files.append((ENTRY+"/"+name, (Path(__file__).parent/name).read_bytes()))
    rows = []
    for name, raw in sorted(files):
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
        path = repo/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        rows.append(dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    freeze = dict(schema="hepta.analytic-speech-readout-source.v1", files=rows,
        basis_source_commit=pins["source_commit"], entry=ENTRY+"/run_readout.py",
        scientific_seconds=450, tree_seconds=540, external_seconds=600,
        automatic_scientific_retry=False)
    raw = (json.dumps(freeze, sort_keys=True, indent=2)+"\n").encode()
    (output/"SOURCE_FREEZE.json").write_bytes(raw)
    with tarfile.open(output/"SOURCE.tar.gz", "w:gz") as archive:
        archive.add(repo, arcname="science_repo")
        archive.add(output/"SOURCE_FREEZE.json", arcname="SOURCE_FREEZE.json")
    print(json.dumps(dict(source_files=len(rows), source_bytes=sum(x["bytes"] for x in rows),
        freeze_sha256=hashlib.sha256(raw).hexdigest(), output=str(output)), sort_keys=True))


if __name__ == "__main__":
    main()
