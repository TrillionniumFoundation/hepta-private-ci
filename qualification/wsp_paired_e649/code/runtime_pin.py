"""Freeze read-only shared package versions and relevant runtime implementation bytes."""
import hashlib
import importlib
import importlib.metadata as metadata
import json
from pathlib import Path
import platform
import sys

ROOT=Path(__file__).resolve().parents[1]
PINS={"mlx":"0.31.1","mlx-lm":"0.31.2","transformers":"5.5.4",
      "numpy":"2.4.2","safetensors":"0.7.0"}
MODULES=("mlx.core","mlx.nn.layers.normalization","mlx_lm.models.qwen3_5",
         "mlx_lm.models.qwen3_next","mlx_lm.generate","mlx_lm.utils",
         "mlx_lm.tokenizer_utils","transformers.tokenization_utils_base")
def sha(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def collect():
    versions={k:metadata.version(k) for k in PINS}
    if versions!=PINS:raise ValueError("Pinned public package version differs: "+repr(versions))
    files={}
    for name in MODULES:
        module=importlib.import_module(name)
        path=Path(module.__file__).resolve()
        files[str(path)]=sha(path)
    # Also bind every MLX core/Metal shared library used by this package installation.
    for name in ("mlx","mlx-metal"):
        d=metadata.distribution(name)
        for relative in d.files or ():
            if str(relative).endswith((".so",".dylib",".metallib")):
                p=Path(d.locate_file(relative)).resolve()
                if p.is_file():files[str(p)]=sha(p)
    return {"python":sys.version,"executable":sys.executable,"platform":platform.platform(),
            "versions":versions,"runtime_files":files,"system_packages_read_only":True}

def verify(record):
    versions={k:metadata.version(k) for k in record["versions"]}
    if versions!=record["versions"]:raise ValueError("Runtime package version changed")
    for name,digest in record["runtime_files"].items():
        if sha(name)!=digest:raise ValueError("Runtime implementation changed: "+name)

def main():
    record=collect();path=ROOT/"evidence/runtime_identity.json"
    if path.exists():
        if json.loads(path.read_text())!=record:raise ValueError("Existing runtime identity differs")
    else:path.write_text(json.dumps(record,indent=2)+"\n")
    print(json.dumps(record),flush=True)
if __name__=="__main__":main()

