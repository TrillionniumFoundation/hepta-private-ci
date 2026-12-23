"""Restore the original reflected-comparison archive outside the source tree."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
SOURCE_PATH = "tools/hcsn/reflected_comparison_20261221/RAW_RESULTS.zip"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repository", type=Path, default=HERE.parents[1])
    args = parser.parse_args()
    repository = args.repository.resolve(strict=True)
    output = args.output.resolve()
    if output == repository or repository in output.parents:
        parser.error("restore evidence outside the source repository")
    manifest = json.loads((HERE / "EVIDENCE.json").read_bytes())
    if manifest["schema"] != "hepta.hcsn.reflected-comparison.archived-evidence.v1":
        parser.error("unsupported evidence manifest")
    revision = manifest["source_commit"]
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        parser.error("expected an exact source commit")
    row = manifest["archive"]
    if (row["filename"] != "RAW_RESULTS.zip" or row["source_path"] != SOURCE_PATH
            or row["git_mode"] != "100644"
            or type(row["bytes"]) is not int
            or not 0 < row["bytes"] <= MAX_ARCHIVE_BYTES):
        parser.error("unexpected original evidence descriptor")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    command = ["git", "--no-replace-objects", "-C", str(repository), "cat-file"]
    specification = revision + ":" + SOURCE_PATH
    size = subprocess.run(command + ["-s", specification], env=env,
                          capture_output=True, timeout=120, check=False)
    if size.returncode:
        parser.error("original Git objects unavailable; use a complete recovery repository at " + revision)
    if size.stdout.strip() != str(row["bytes"]).encode():
        parser.error("original archive size differs")
    process = subprocess.run(command + ["blob", specification], env=env,
                             capture_output=True, timeout=120, check=False)
    if process.returncode:
        parser.error("original Git archive unavailable")
    data = process.stdout
    blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if (len(data), hashlib.sha256(data).hexdigest(), blob) != (
            row["bytes"], row["sha256"], row["git_blob"]):
        parser.error("original archive identity differs")
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    with (output / row["filename"]).open("xb") as stream:
        stream.write(data)
    print(json.dumps({"source_commit": revision, "output": str(output),
                      "archive": row, "scientific_executions": 0}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
