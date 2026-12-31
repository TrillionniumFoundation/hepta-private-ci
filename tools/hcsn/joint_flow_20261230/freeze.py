"""Create source hashes after independent review; no scientific imports."""

import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-id", required=True)
    arguments = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    directory = Path(__file__).resolve().parent
    research = root/"research/hcsn_joint_execution_20261230/joint_flow"
    binding = json.loads((research/"SOURCE_BINDING.json").read_text())
    interval = root/binding["reused_interval"]["path"]
    digest = hashlib.sha256(interval.read_bytes()).hexdigest()
    if digest != binding["reused_interval"]["sha256"]:
        raise RuntimeError("reused interval dependency differs from the reviewed source")
    paths = [path for parent in (directory, research) for path in parent.iterdir()
             if path.is_file() and path.suffix in (".py", ".json", ".md")
             and path.name != "SOURCE_FREEZE.json"]
    paths.append(interval)
    files = {}
    for path in sorted(paths):
        raw = path.read_bytes()
        files[str(path.relative_to(root))] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    manifest = {"schema": "hcsn_joint9_source_freeze_v1", "frozen": True,
                "review_id": arguments.review_id, "files": files,
                "scientific_execution_observed": False,
                "policy": "execute only this source after publication; source edits require a new freeze"}
    target = directory/"SOURCE_FREEZE.json"
    with target.open("x", encoding="utf-8") as file:
        json.dump(manifest, file, indent=2, sort_keys=True)
        file.write("\n")
    print(json.dumps({"source_freeze_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                      "files": len(files), "scientific_code_executed": False}))


if __name__ == "__main__":
    main()
