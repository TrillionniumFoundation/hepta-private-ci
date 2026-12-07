"""Real-model pair confirmation with complete success or failure transport."""

import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import time
import traceback
from types import SimpleNamespace


PINS = {"torch": "2.11.0+cpu", "numpy": "2.1.3", "transformers": "4.57.3",
        "tokenizers": "0.22.2", "safetensors": "0.8.0", "huggingface-hub": "0.36.0"}


def run(root, output, package_sha):
    root, output = Path(root), Path(output)
    started = time.perf_counter()
    result = dict(schema="hepta.selected-software-cloud-result.v1", status="STARTED",
        package_sha256=package_sha, python=platform.python_version(), device="cpu")
    try:
        if importlib.metadata.version("torch") != PINS["torch"]:
            raise ValueError("the original CPU Torch wheel is required; no silent backend replacement")
        installed = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet"]+
            [key+"=="+value for key, value in PINS.items() if key != "torch"],
            capture_output=True, text=True, timeout=300)
        (root/"dependency_install.json").write_text(json.dumps(dict(returncode=installed.returncode,
            stdout=installed.stdout, stderr=installed.stderr), sort_keys=True))
        if installed.returncode:
            raise RuntimeError("pinned inference dependencies did not install")
        import numpy
        import torch
        if numpy.__version__ != PINS["numpy"] or torch.__version__ != PINS["torch"]:
            raise ValueError("loaded numerical modules differ from their installed metadata")
        observed = {key: importlib.metadata.version(key) for key in PINS}
        if observed != PINS:
            raise ValueError("actual dependency versions differ from the original encoded feature basis")
        result["dependencies"] = observed
        from .model_protocol import file_sha
        from .prepare_models import prepare
        manifest, manifest_sha = prepare(root/"assets")
        result["asset_manifest_sha256"] = manifest_sha
        print(json.dumps(dict(phase="pair_actual_assets_ready", dependencies=observed,
            manifest_sha256=manifest_sha)), flush=True)
        from .software_pair_evaluate import run as execute
        protocol, checkpoint = root/"frozen/PROTOCOL.json", root/"frozen/checkpoint.json"
        measured = execute(SimpleNamespace(protocol=protocol, protocol_sha=file_sha(protocol),
            checkpoint=checkpoint, checkpoint_sha=file_sha(checkpoint), assets=manifest,
            assets_sha=manifest_sha, output=root/"confirmation"))
        result.update(status=measured["status"], measurement_status=measured.get("measurement_status"), result=measured)
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        result.update(wall_seconds=time.perf_counter()-started, transport_status="RESULT_WRITTEN")
        (output/"pair_result.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
        with tarfile.open(output/"pair_evidence.tar.gz", "w:gz") as archive:
            for path in sorted(root.rglob("*")):
                relative = path.relative_to(root)
                if path.is_file() and "__pycache__" not in relative.parts and (
                        "assets" not in relative.parts or path.name == "manifest.json"):
                    archive.add(path, arcname=relative.as_posix())
        print(json.dumps(dict(phase="pair_artifacts_finished", status=result["status"],
            measurement_status=result.get("measurement_status"), error=result.get("error"),
            wall_seconds=result["wall_seconds"])), flush=True)
    # Normal process return permits the provider's result manifest. It never
    # changes a failed scientific result into success.
    return result
