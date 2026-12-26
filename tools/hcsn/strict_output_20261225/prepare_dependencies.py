"""Reconstruct an isolated replay bundle from immutable Git objects.

No checkout, branch move or working-tree overwrite occurs. This is necessary
because main 583079ad removed the entire old paired_renewal directory.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

PREPROCESS = "59031e4f17081770275c27619b8ca7d8d5ef52ab"
BASELINE = "829c8f4e7397e323ebed94058566d423aaaa2a6f"
PAIRED = "tools/hcsn/paired_renewal_20261225/"
BASE_FILES = (
    "probability_write_20261225/polytope.py", "probability_write_20261225/probability_write.py",
    "conserved_write_20261225/conserved_write.py", "conserved_write_20261225/real_compare.py",
    "conserved_write_20261225/real_prepare.py", "paired_renewal_20261225/active/guarded_write.py",
    "paired_renewal_20261225/active/enroll_development.json",
    "paired_renewal_20261225/active/enroll_official.json")


def prepare(repository, output):
    repository = Path(repository).resolve(); output = Path(output).resolve()
    source_module = Path(__file__).resolve().parent
    if output == source_module or source_module in output.parents:
        raise ValueError("replay destination must be outside the source module")
    output.mkdir(parents=True, exist_ok=False)
    records = {}; preprocess = output/"preprocessing/paired"
    tree = subprocess.check_output(["git", "ls-tree", "-r", "-z", PREPROCESS, "--", PAIRED], cwd=repository)
    if not tree:
        raise ValueError("frozen preprocessing tree is unavailable")
    requests = []
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        header, path = entry.split(b"\t", 1); path = path.decode()
        if path.endswith((".py", ".json")):
            requests.append((PREPROCESS, path, preprocess/path[len(PAIRED):], header.split()[2].decode()))
    for relative in BASE_FILES:
        requests.append((BASELINE, "tools/hcsn/"+relative, output/"baseline/tools/hcsn"/relative, None))
    for pin, path, target, expected_blob in requests:
        raw = subprocess.check_output(["git", "show", pin+":"+path], cwd=repository)
        blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        if expected_blob is not None and blob != expected_blob:
            raise ValueError("Git blob differs: "+path)
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
        records[str(target.relative_to(output))] = dict(commit=pin, path=path, git_blob=blob,
            sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    pre_files = {str(Path(k).relative_to("preprocessing/paired")):v for k, v in records.items()
                 if k.startswith("preprocessing/paired/")}
    (preprocess/"source_manifest.json").write_text(json.dumps(dict(commit=PREPROCESS, files=pre_files), indent=2)+"\n")
    destination = output/"baseline/tools/hcsn/strict_output_20261225"
    shutil.copytree(source_module, destination,
                    ignore=shutil.ignore_patterns("__pycache__", "evidence", "*.pyc"))
    result = dict(preprocessing_pin=PREPROCESS, baseline_pin=BASELINE, files=records,
        preprocessing_root=str(preprocess), baseline_root=str(output/"baseline/tools/hcsn"),
        module_root=str(destination), source_worktree_changed=False)
    (output/"DEPENDENCIES.json").write_text(json.dumps(result, indent=2)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--git-repository", required=True)
    parser.add_argument("--out", required=True); args = parser.parse_args()
    result = prepare(args.git_repository, args.out)
    print(json.dumps({k:result[k] for k in ("preprocessing_root", "baseline_root", "module_root")}))
