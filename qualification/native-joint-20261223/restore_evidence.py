"""Restore fixed native-joint evidence and its original readers outside the repository."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
SOURCE_COMMIT = "8ff72549f6972c29fa4466e1b77be918ad353b83"
PREFIX = "experiments/multimodal_output_portfolio/native_joint_20261223/"
MAX_FILE_BYTES = 32 * 1024 * 1024
EXPECTED = {
    "cloud/local_fallback/experiment_bundle.zip": (3323615, "f32e7d62d28971fba119066149b1e1249309f231"),
    "cloud/local_fallback/root_distributions.json.gz": (659132, "3bc6f99f221add14b85347b33f2e1c2673d11635"),
    "cloud/local_fallback/training_counts.csv.gz": (2803966, "9b1d3660e6a17203e54327d710eb5f64e8246281"),
    "independent/full_local_fallback_audit/recomputed_per_seed.csv.gz": (1223139, "32efae5e84c5bec4baf8d45ebef2f63a0d459fda"),
    "independent/audit_experiment.py": (30056, "c6fe07702803cf2bcf724b04a93679769bf3f98b"),
    "independent/audit_experiment_tests.py": (11588, "4a25b68b3950a19f0d4dd3904494dc8946be6d29"),
    "independent/checker_freeze.json": (1962, "81ec1eee248f705af7bec25c8ddb577ff7c47a1a"),
    "cloud/experiment.py": (26713, "c3a4c37776c11aa0301f12d060cbe24ae5fb69a7"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=HERE.parents[1])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repository = args.repository.resolve(strict=True)
    output = args.output.resolve()
    if output == repository or repository in output.parents or output in repository.parents:
        parser.error("restore evidence in a fresh directory outside the source repository")
    if os.path.lexists(output):
        parser.error("restore output already exists")
    manifest_raw = (HERE / "EVIDENCE.json").read_bytes()
    if len(manifest_raw) > 65536:
        parser.error("bounded evidence manifest required")
    manifest = json.loads(manifest_raw)
    if (manifest["schema"] != "hepta.native-joint-main.archived-evidence.v1"
            or manifest["source_commit"] != SOURCE_COMMIT
            or manifest["source_tree"] != "eb4064795eddcdb421f1ead52548a6c0a87cdc96"
            or len(manifest["assets"]) != 4 or len(manifest["readers"]) != 4):
        parser.error("unexpected fixed original evidence manifest")
    rows = manifest["assets"] + manifest["readers"]
    if {row["source_path"] for row in rows} != {PREFIX + name for name in EXPECTED}:
        parser.error("exact four evidence files and four original reader inputs required")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0",
               GIT_TERMINAL_PROMPT="0")
    command = ["git", "--no-replace-objects", "-C", str(repository), "cat-file"]
    restored = []
    for row in rows:
        name = row["source_path"][len(PREFIX):]
        if ((row["bytes"], row["git_blob"]) != EXPECTED[name]
                or row["git_mode"] != "100644"
                or type(row["bytes"]) is not int or not 0 < row["bytes"] <= MAX_FILE_BYTES
                or type(row["sha256"]) is not str or len(row["sha256"]) != 64
                or any(c not in "0123456789abcdef" for c in row["sha256"])):
            parser.error("unexpected original file descriptor")
        specification = SOURCE_COMMIT + ":" + row["source_path"]
        size = subprocess.run(command + ["-s", specification], env=env,
                              capture_output=True, timeout=120, check=False)
        if size.returncode or size.stdout.strip() != str(row["bytes"]).encode():
            parser.error("complete original Git object is unavailable or has a different size")
        process = subprocess.run(command + ["blob", specification], env=env,
                                 capture_output=True, timeout=120, check=False)
        if process.returncode:
            parser.error("original Git blob is unavailable")
        data = process.stdout
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if (len(data), hashlib.sha256(data).hexdigest(), blob) != (
                row["bytes"], row["sha256"], row["git_blob"]):
            parser.error("complete original file identity differs")
        restored.append((row, data))
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    for row, data in restored:
        target = output / row["source_path"]
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with target.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    receipt = {"source_commit": SOURCE_COMMIT, "output": str(output), "files": rows,
               "experiment_runs": 0, "original_reader_runs": 0,
               "scientific_source_changes": False, "cloud_execution_validated": False}
    raw = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
    with (output / "RESTORE_RECEIPT.json").open("xb") as stream:
        stream.write(raw)
    print(raw.decode(), end="")


if __name__ == "__main__":
    main()
