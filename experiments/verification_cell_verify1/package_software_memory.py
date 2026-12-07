"""Freeze committed source plus original feedback and selected calibration."""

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
    tracked = set(subprocess.run(["git", "ls-files", prefix], cwd=repository, check=True,
        capture_output=True, text=True).stdout.splitlines())
    if any(path.relative_to(repository).as_posix() not in tracked for path in paths):
        raise ValueError("execution source must be committed before packaging")
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", prefix], cwd=repository, check=True, capture_output=True)
    payload = {"experiments/__init__.py": ""}
    payload.update({path.relative_to(repository).as_posix(): path.read_text() for path in paths})
    payload.update({"frozen/"+path.name: path.read_text() for path in sorted(frozen.iterdir()) if path.is_file()})
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    sha = hashlib.sha256(raw).hexdigest()
    encoded = base64.b64encode(gzip.compress(raw, mtime=0)).decode()
    entry = f'''import base64,gzip,hashlib,json,os,pathlib,sys,tempfile
os.environ["OMP_NUM_THREADS"]="4"
os.environ["OPENBLAS_NUM_THREADS"]="4"
root=pathlib.Path(tempfile.mkdtemp(prefix="hepta-memory-mixed-v1-",dir="/tmp"))
raw=gzip.decompress(base64.b64decode({encoded!r}))
if hashlib.sha256(raw).hexdigest()!={sha!r}: raise RuntimeError("sealed memory source capsule mismatch")
for name,value in json.loads(raw).items():
    relative=pathlib.PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts: raise RuntimeError("invalid source path")
    target=root.joinpath(*relative.parts)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(value)
sys.path.insert(0,str(root))
from experiments.verification_cell_verify1.software_memory_cloud import run
run(root,pathlib.Path.cwd(),{sha!r})
'''
    compile(entry, "memory_cpu_v1_entry.py", "exec")
    output.mkdir(parents=True, exist_ok=False)
    (output/"memory_cpu_v1_entry.py").write_text(entry)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repository, check=True, capture_output=True, text=True).stdout.strip()
    manifest = dict(schema="hepta.mixed-memory-cloud-capsule.v1", source_git_commit=head,
        package_sha256=sha, entry_sha256=hashlib.sha256(entry.encode()).hexdigest(), entry_bytes=len(entry.encode()),
        files={name: hashlib.sha256(value.encode()).hexdigest() for name, value in payload.items()},
        protocol_sha256=hashlib.sha256((frozen/"PROTOCOL.json").read_bytes()).hexdigest(),
        checkpoint_sha256=hashlib.sha256((frozen/"CHECKPOINT.json").read_bytes()).hexdigest(),
        provider_exit_semantics="transport completion only; inspect memory_result status and measurement_status",
        artifacts=["memory_result.json", "memory_evidence.tar.gz"], device="cpu",
        new_evidence="1104 real program executions in 552 paired decisions, 180 new source groups plus 4 exposed edge groups; zero neural forwards")
    (output/"manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2)+"\n")
    return {key: manifest[key] for key in ("package_sha256", "entry_sha256", "entry_bytes", "source_git_commit")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repository", "frozen", "output"):
        parser.add_argument(name)
    args = parser.parse_args()
    print(json.dumps(package(args.repository, args.frozen, args.output), sort_keys=True))
