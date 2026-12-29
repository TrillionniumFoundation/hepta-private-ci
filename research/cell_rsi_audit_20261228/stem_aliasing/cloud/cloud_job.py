"""Private-input, CPU-only execution of the exact source-bound diagnostic."""
import contextlib
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import runpy
import sys
import tarfile
import time
import traceback

BUNDLE_SHA256 = "97981fbfbec15595daf90ba9e0e07e3ecda016bffcb965e2bfd81bf6aeddbaaa"
work = Path.cwd().resolve()
started = datetime.now(timezone.utc).isoformat()
clock = time.perf_counter()
bundle = (Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]) / "source_bundle.tar.gz").read_bytes()
if hashlib.sha256(bundle).hexdigest() != BUNDLE_SHA256:
    raise ValueError("declared private source bundle differs")
source = work / "source"
source.mkdir(mode=0o700, exist_ok=False)
with tarfile.open(fileobj=io.BytesIO(bundle), mode="r:gz") as archive:
    members = archive.getmembers()
    if len(members) > 20 or sum(m.size for m in members) > 1 << 20:
        raise ValueError("unexpected source archive bounds")
    for item in members:
        name = Path(item.name)
        if not item.isfile() or name.is_absolute() or ".." in name.parts:
            raise ValueError("source archive must contain bounded relative regular files")
        target = source / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        body = archive.extractfile(item).read()
        with target.open("xb") as stream:
            stream.write(body)
manifest = json.loads((source / "source_manifest.json").read_text())
for name, row in manifest.items():
    body = (source / name).read_bytes()
    if len(body) != row["bytes"] or hashlib.sha256(body).hexdigest() != row["sha256"]:
        raise ValueError("source member identity differs: " + name)
(work / "source_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")

output = work / "colab_result.json"
output.write_text(json.dumps({"schema": "hepta.stem-aliasing.failed-before-result.v1",
                              "scientific_success": False}) + "\n")
code = source / "research/cell_rsi_audit_20261228/stem_aliasing/diagnostic.py"
rc = 0
with (work / "diagnostic_stdout.txt").open("w") as stdout, \
        (work / "diagnostic_stderr.txt").open("w") as stderr:
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            sys.argv = [str(code), "--backend", "torch", "--output", str(output)]
            runpy.run_path(str(code), run_name="__main__")
        except BaseException:
            traceback.print_exc()
            rc = 1

import numpy as np
import torch
environment = dict(schema="hepta.stem-aliasing.cloud-environment.v1",
    python=sys.version, python_executable=sys.executable, numpy=np.__version__,
    torch=torch.__version__, platform=platform.platform(), machine=platform.machine(),
    cpu_count=os.cpu_count(), requested_device="cpu", arithmetic_device="cpu",
    torch_threads=torch.get_num_threads(), affinity=sorted(os.sched_getaffinity(0)),
    cuda_runtime_version=torch.version.cuda, gpu_execution_claimed=False,
    OPENBLAS_NUM_THREADS=os.environ.get("OPENBLAS_NUM_THREADS"))
(work / "cloud_environment.json").write_text(json.dumps(environment, indent=2, sort_keys=True) + "\n")
artifacts = ["colab_result.json", "diagnostic_stdout.txt", "diagnostic_stderr.txt",
             "cloud_environment.json", "source_manifest.json"]
receipt = dict(schema="hepta.stem-aliasing.cloud-execution.v1", started_utc=started,
    finished_utc=datetime.now(timezone.utc).isoformat(), elapsed_seconds=time.perf_counter() - clock,
    exit_code=rc, source_bundle_sha256=BUNDLE_SHA256,
    source_manifest_sha256=hashlib.sha256((work / "source_manifest.json").read_bytes()).hexdigest(),
    artifacts={name:dict(bytes=(work/name).stat().st_size,
                        sha256=hashlib.sha256((work/name).read_bytes()).hexdigest()) for name in artifacts})
(work / "cloud_execution.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
print(json.dumps(receipt, sort_keys=True))
raise SystemExit(rc)
