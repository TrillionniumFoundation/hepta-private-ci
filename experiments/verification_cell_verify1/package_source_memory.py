"""Package committed code and the single frozen risk-and-cost protocol."""

import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import subprocess


def package(repository, frozen, output):
    repository, frozen, output = map(lambda p: Path(p).resolve(), (repository, frozen, output))
    prefix = "experiments/verification_cell_verify1"
    paths = sorted((repository/prefix).glob("*.py"))
    tracked = set(subprocess.run(["git", "ls-files", prefix], cwd=repository, check=True,
        capture_output=True, text=True).stdout.splitlines())
    if any(path.relative_to(repository).as_posix() not in tracked for path in paths):
        raise ValueError("all execution code must be committed before packaging")
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", prefix], cwd=repository,
                   check=True, capture_output=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repository, capture_output=True,
                          text=True, check=True).stdout.strip()
    from .model_protocol import file_sha
    from .source_memory_experiment import read_frozen
    protocol, _, _ = read_frozen(frozen, file_sha(frozen/"PROTOCOL.json"))
    if protocol["source_git_commit"] != head:
        raise ValueError("package source commit differs from the pre-generation protocol")
    if protocol["source_sha256"] != {path.name: file_sha(path) for path in paths}:
        raise ValueError("protocol does not pin every executable Python source")
    payload = {"experiments/__init__.py": ""}
    payload.update({path.relative_to(repository).as_posix(): path.read_text() for path in paths})
    payload.update({"frozen/"+path.name: path.read_text() for path in sorted(frozen.iterdir()) if path.is_file()})
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    sha = hashlib.sha256(raw).hexdigest()
    encoded = base64.b64encode(gzip.compress(raw, mtime=0)).decode()
    entry = f'''import base64,gzip,hashlib,json,os,pathlib,sys,tempfile
os.environ["OMP_NUM_THREADS"]="1"
os.environ["OPENBLAS_NUM_THREADS"]="1"
root=pathlib.Path(tempfile.mkdtemp(prefix="hepta-source-memory-v1-",dir="/tmp"))
raw=gzip.decompress(base64.b64decode({encoded!r}))
if hashlib.sha256(raw).hexdigest()!={sha!r}: raise RuntimeError("source-memory capsule bytes changed")
for name,value in json.loads(raw).items():
    relative=pathlib.PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts: raise RuntimeError("invalid source capsule path")
    target=root.joinpath(*relative.parts)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(value)
sys.path.insert(0,str(root))
from experiments.verification_cell_verify1.source_memory_cloud import run
run(root,pathlib.Path.cwd(),{sha!r})
'''
    compile(entry, "source_memory_cpu_v1_entry.py", "exec")
    output.mkdir(parents=True, exist_ok=False)
    (output/"source_memory_cpu_v1_entry.py").write_text(entry)
    manifest = dict(schema="hepta.source-memory-cloud-capsule.v1", source_git_commit=head,
        package_sha256=sha, entry_sha256=hashlib.sha256(entry.encode()).hexdigest(), entry_bytes=len(entry.encode()),
        files={name: hashlib.sha256(value.encode()).hexdigest() for name, value in payload.items()},
        protocol_sha256=file_sha(frozen/"PROTOCOL.json"), checkpoint_sha256=file_sha(frozen/"CHECKPOINT.json"),
        provider_exit_semantics="transport completion only; inspect both actual scientific component results",
        artifacts=["source_memory_result.json", "source_memory_evidence.tar.gz"], device="cpu",
        evidence="1472 original/alpha program executions plus up to 1152 actual checker calls; 180 new parameter groups and 4 exposed edge groups",
        planned_neural_forwards=0, fitting_permitted=False, source_roster_reused_without_outcomes=True,
        adoption_status="NO_ADOPTION")
    (output/"manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2)+"\n")
    return {key: manifest[key] for key in ("package_sha256", "entry_sha256", "entry_bytes", "source_git_commit")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repository", "frozen", "output"):
        parser.add_argument("--"+name, required=True)
    arguments = parser.parse_args()
    print(json.dumps(package(arguments.repository, arguments.frozen, arguments.output), sort_keys=True))
