"""Restore the two original router evidence archives outside the source checkout."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent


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
    if manifest["schema"] != "hepta.router.archived-evidence.v1":
        parser.error("unsupported evidence manifest")
    revision = manifest["source_commit"]
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        parser.error("expected an exact source commit")
    # Resolve all original bytes before creating the destination. A partial or
    # shallow clone must supply the recorded source objects; there is no fetch.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    restored = []
    names = set()
    for row in manifest["archives"]:
        name = row["filename"]
        if Path(name).name != name or name in {"", ".", ".."} or name in names:
            parser.error("invalid or duplicate archive filename")
        names.add(name)
        original = "qualification/dense-calibrated-router-results-20261201/" + name
        if row["source_path"] != original:
            parser.error("unexpected original evidence path")
        process = subprocess.run(
            ["git", "--no-replace-objects", "-C", str(repository),
             "cat-file", "blob", revision + ":" + original],
            env=env, capture_output=True, timeout=120, check=False,
        )
        if process.returncode:
            parser.error("original Git objects unavailable; use a complete recovery repository at " + revision)
        data = process.stdout
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if (len(data), hashlib.sha256(data).hexdigest(), blob) != (
            row["bytes"], row["sha256"], row["git_blob"],
        ):
            parser.error("original archive identity differs: " + name)
        restored.append((name, data, row))
    if len(restored) != 2:
        parser.error("the original publication requires both archives")
    output.mkdir(parents=True, exist_ok=False)
    for name, data, _ in restored:
        with (output / name).open("xb") as stream:
            stream.write(data)
    print(json.dumps({"source_commit": revision, "output": str(output),
                      "archives": [row for _, _, row in restored],
                      "native_executions": 0}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
