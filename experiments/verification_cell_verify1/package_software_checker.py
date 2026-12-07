"""Freeze committed actual-checker source and the unchanged original readouts."""

import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import subprocess


def package(repository, frozen, output):
    repository, frozen, output = Path(repository).resolve(), Path(frozen).resolve(), Path(output).resolve()
    prefix = "experiments/verification_cell_verify1"
    paths = sorted((repository/prefix).glob("*.py"))
    tracked = set(subprocess.check_output(["git", "ls-files", prefix], cwd=repository, text=True).splitlines())
    if any(path.relative_to(repository).as_posix() not in tracked for path in paths):
        raise ValueError("all packaged source must already be committed")
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", prefix], cwd=repository, check=True, capture_output=True)
    protocol = json.loads((frozen/"PROTOCOL.json").read_text())
    checkpoint = repository/protocol["checkpoint_relative_path"]
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != protocol["checkpoint_sha256"]:
        raise ValueError("original frozen raw readouts changed")
    payload = {"experiments/__init__.py": ""}
    payload.update({path.relative_to(repository).as_posix(): path.read_text() for path in paths})
    payload.update({"frozen/PROTOCOL.json": (frozen/"PROTOCOL.json").read_text(),
                    "frozen/checkpoint.json": checkpoint.read_text()})
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    sha = hashlib.sha256(raw).hexdigest()
    encoded = base64.b64encode(gzip.compress(raw, mtime=0)).decode()
    entry = f'''import base64,gzip,hashlib,json,os,pathlib,sys,tempfile
os.environ["OMP_NUM_THREADS"]="4"
os.environ["OPENBLAS_NUM_THREADS"]="4"
os.environ["TOKENIZERS_PARALLELISM"]="false"
root=pathlib.Path(tempfile.mkdtemp(prefix="hepta-checker-cost-v1-",dir="/tmp"))
raw=gzip.decompress(base64.b64decode({encoded!r}))
if hashlib.sha256(raw).hexdigest()!={sha!r}: raise RuntimeError("sealed checker source mismatch")
for name,value in json.loads(raw).items():
    relative=pathlib.PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts: raise RuntimeError("invalid source path")
    target=root.joinpath(*relative.parts)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(value)
sys.path.insert(0,str(root))
from experiments.verification_cell_verify1.software_checker_cloud import run
run(root,pathlib.Path.cwd(),{sha!r})
'''
    compile(entry, "checker_cpu_v1_entry.py", "exec")
    if len(entry.encode()) > 256*1024:
        raise ValueError("declared router source envelope exceeded")
    output.mkdir(parents=True, exist_ok=False)
    (output/"checker_cpu_v1_entry.py").write_text(entry)
    manifest = dict(schema="hepta.exact-checker-cloud-capsule.v1",
        source_git_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip(),
        package_sha256=sha, entry_sha256=hashlib.sha256(entry.encode()).hexdigest(), entry_bytes=len(entry.encode()),
        files={name: hashlib.sha256(value.encode()).hexdigest() for name, value in payload.items()},
        protocol_sha256=hashlib.sha256((frozen/"PROTOCOL.json").read_bytes()).hexdigest(),
        checkpoint_sha256=protocol["checkpoint_sha256"], artifacts=protocol["artifacts"],
        actual_run="48 new Qwen feature forwards, at most 96 new isolated program checks, no fitting; 12 old source pairs",
        timeout_seconds=600, provider_status_semantics="transport completion only; inspect scientific result.status")
    (output/"manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2)+"\n")
    return {key: manifest[key] for key in ("source_git_commit", "package_sha256", "entry_sha256", "entry_bytes")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repository", "frozen", "output"):
        parser.add_argument(name)
    args = parser.parse_args()
    print(json.dumps(package(args.repository, args.frozen, args.output), sort_keys=True))
