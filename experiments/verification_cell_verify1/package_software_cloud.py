"""Freeze a private HeptaRuntime CPU source entry from exact local file bytes."""

import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import subprocess


def package(repository, output, version):
    repository, output = Path(repository).resolve(), Path(output).resolve()
    if version != 2:
        raise ValueError("this builder freezes the v2 failure-observable protocol")
    output.mkdir(parents=True, exist_ok=False)
    paths = sorted((repository/"experiments/verification_cell_verify1").glob("*.py"))
    payload = {"experiments/__init__.py": ""}
    payload.update({path.relative_to(repository).as_posix(): path.read_text() for path in paths})
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    sha = hashlib.sha256(raw).hexdigest()
    encoded = base64.b64encode(gzip.compress(raw, mtime=0)).decode()
    source = f'''import base64,gzip,hashlib,json,os,pathlib,sys,tempfile
os.environ["OMP_NUM_THREADS"]="4"
os.environ["OPENBLAS_NUM_THREADS"]="4"
os.environ["TOKENIZERS_PARALLELISM"]="false"
root=pathlib.Path(tempfile.mkdtemp(prefix="hepta-software-v2-",dir="/tmp"))
raw=gzip.decompress(base64.b64decode({encoded!r}))
if hashlib.sha256(raw).hexdigest()!={sha!r}: raise RuntimeError("source capsule mismatch")
for name,value in json.loads(raw).items():
    relative=pathlib.PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts: raise RuntimeError("invalid source path")
    target=root.joinpath(*relative.parts)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(value)
sys.path.insert(0,str(root))
from experiments.verification_cell_verify1.software_cloud import run
run(root,pathlib.Path.cwd(),{sha!r})
'''
    compile(source, "software_cpu_v2_entry.py", "exec")
    destination = output/"software_cpu_v2_entry.py"
    destination.write_text(source)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repository, check=True, capture_output=True, text=True).stdout.strip()
    manifest = dict(schema="hepta.software-cloud-capsule.v2", base_git_head=head, package_sha256=sha,
        entry_sha256=hashlib.sha256(source.encode()).hexdigest(), entry_bytes=len(source.encode()),
        files={name: hashlib.sha256(value.encode()).hexdigest() for name, value in payload.items()},
        virtual_package_initializers=["experiments/__init__.py"],
        storage="all model assets/source/intermediates under /tmp; provider output has only two declared artifacts",
        provider_exit_semantics="exit 0 means result transport; software_result.status independently reports COMPLETED or FAILED",
        artifacts=["software_result.json", "software_evidence.tar.gz"], device="cpu", dependency_pins={"transformers": "4.57.3", "huggingface-hub": "0.36.0"})
    (output/"manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2)+"\n")
    return {key: manifest[key] for key in ("package_sha256", "entry_sha256", "entry_bytes")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repository")
    parser.add_argument("output")
    parser.add_argument("--version", type=int, required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.repository, args.output, args.version), sort_keys=True))
