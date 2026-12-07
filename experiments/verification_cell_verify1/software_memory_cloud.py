"""Kaggle CPU transport for an actual program-only mixed-memory study."""

import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import time
import traceback


def run(root, output, package_sha):
    root, output = Path(root), Path(output)
    began = time.perf_counter()
    result = dict(schema="hepta.mixed-memory-cloud-result.v1", status="STARTED", package_sha256=package_sha,
                  python=platform.python_version(), actual_model_forwards=0, device="cpu")
    try:
        if importlib.metadata.version("numpy") != "2.1.3":
            installed = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "numpy==2.1.3"],
                capture_output=True, text=True, timeout=180)
            (root/"dependency_install.json").write_text(json.dumps(dict(returncode=installed.returncode,
                stdout=installed.stdout, stderr=installed.stderr), sort_keys=True)+"\n")
            if installed.returncode:
                raise RuntimeError("pinned numerical dependency did not install")
        import numpy
        if numpy.__version__ != "2.1.3" or importlib.metadata.version("numpy") != "2.1.3":
            raise ValueError("loaded and installed NumPy disagree with the frozen version")
        result["dependencies"] = dict(numpy=numpy.__version__)
        from .model_protocol import file_sha
        from .software_memory_evaluate import run as execute
        measured = execute(root/"frozen", file_sha(root/"frozen/PROTOCOL.json"), root/"confirmation")
        result.update(status=measured["status"], measurement_status=measured.get("measurement_status"), result=measured)
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        result.update(wall_seconds=time.perf_counter()-began, transport_status="RESULT_WRITTEN")
        (output/"memory_result.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
        with tarfile.open(output/"memory_evidence.tar.gz", "w:gz") as archive:
            for path in sorted(root.rglob("*")):
                if path.is_file() and "__pycache__" not in path.relative_to(root).parts:
                    archive.add(path, arcname=path.relative_to(root).as_posix())
        print(json.dumps(dict(phase="memory_artifacts_finished", status=result["status"],
            measurement_status=result.get("measurement_status"), actual_model_forwards=0,
            wall_seconds=result["wall_seconds"], error=result.get("error"))), flush=True)
    return result
