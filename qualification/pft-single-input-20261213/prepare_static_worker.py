"""Freeze the R2 source and exact R1 training-only observations into one worker.

The complete NPZ is preserved byte-for-byte. Its size exceeds the currently
installed Colab source budget; the generator reports that constraint explicitly.
No calibration/test hidden-state artifact is accepted as a fitting input.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import zlib


SOURCE_FILES = (
    "field.py", "live.py", "static_head.py", "static_live.py",
    "STATIC_HEAD_PROTOCOL.md",
)
R1_FILES = {
    "fresh_training.npz": (
        "fresh_training.npz", 862163,
        "7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82"),
    "r1_results.json": (
        "results.json", 186583,
        "cf436a6768d6327909137b4fbe057e758f3499bb7c194cace1b6e3883c04efd9"),
    "r1_selection.json": (
        "selection.json", 22857,
        "d0c4cec7ffabe9b287824fd7cd83c37756ff2aed2a568d428735f95f19f4cee7"),
    "r1_task.json": (
        "task.json", 17403,
        "a1104fd2fa118af1c457d97798077f72163ed327e5b8404ecab1f587da32c4a1"),
}
COLAB_SOURCE_MAX = 262144
KAGGLE_SOURCE_MAX = 2 * 1024 * 1024
ARTIFACTS = ["static_results.json", "static_selection.json", "submitted_source.json"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r1-artifact-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest-output", type=Path)
    parser.add_argument("--expected-protocol-sha256")
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    files = {}
    for name in SOURCE_FILES:
        data = (here / name).read_bytes()
        if name.endswith(".py"):
            compile(data, name, "exec")
        files[name] = data
    if args.expected_protocol_sha256:
        if digest(files["STATIC_HEAD_PROTOCOL.md"]) != args.expected_protocol_sha256:
            raise RuntimeError("Static-head protocol hash differs from the frozen value")
    for name, (original, size, expected) in R1_FILES.items():
        data = (args.r1_artifact_root / original).read_bytes()
        if len(data) != size or digest(data) != expected:
            raise RuntimeError("R1 artifact identity mismatch: " + original)
        files[name] = data
    payload = {
        "schema": "hepta.pft.static-worker.bundle.v1",
        "entrypoint": "static_live.py",
        "files": {
            name: {"bytes": len(data), "sha256": digest(data),
                   "data_base64": base64.b64encode(data).decode("ascii")}
            for name, data in files.items()
        },
        "fitting_input": "fresh_training.npz",
        "replay_metadata": ["r1_results.json", "r1_selection.json", "r1_task.json"],
    }
    content = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    encoded = base64.b64encode(zlib.compress(content, 9)).decode("ascii")
    template = '''import os,sys,json,zlib,base64,hashlib,tempfile,subprocess,runpy,traceback
from pathlib import Path
SOURCE_B64 = __PAYLOAD__
SOURCE_SHA = __DIGEST__
def digest(data):
    return hashlib.sha256(data).hexdigest()
try:
    os.environ["USE_TF"] = "0"
    os.environ["USE_FLAX"] = "0"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    initial_cwd = Path.cwd()
    content = zlib.decompress(base64.b64decode(SOURCE_B64, validate=True))
    if digest(content) != SOURCE_SHA:
        raise RuntimeError("Static worker payload hash mismatch")
    payload = json.loads(content)
    if payload["schema"] != "hepta.pft.static-worker.bundle.v1":
        raise RuntimeError("Static worker payload schema mismatch")
    root = Path(tempfile.mkdtemp(prefix="pft-static-source-"))
    for name,item in payload["files"].items():
        if Path(name).name != name:
            raise RuntimeError("Unexpected staged file name")
        data = base64.b64decode(item["data_base64"], validate=True)
        if len(data) != item["bytes"] or digest(data) != item["sha256"]:
            raise RuntimeError("Staged input hash mismatch: " + name)
        path = root / name
        path.write_bytes(data)
        path.chmod(0o444)
    submitted = {
        "archive_sha256": SOURCE_SHA,
        "worker_source_sha256": digest(Path(__file__).read_bytes()),
        "files": {name:item["sha256"] for name,item in payload["files"].items()},
        "file_bytes": {name:item["bytes"] for name,item in payload["files"].items()},
        "fitting_input": payload["fitting_input"],
        "replay_metadata": payload["replay_metadata"],
        "entrypoint": payload["entrypoint"],
    }
    Path("submitted_source.json").write_text(json.dumps(submitted, indent=2) + "\\n")
    packages = ["transformers==4.57.3", "tokenizers==0.22.1", "safetensors>=0.4.3",
                "threadpoolctl>=3.2", "librosa>=0.10.2"]
    install = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *packages],
                             text=True, capture_output=True, timeout=360)
    if install.returncode:
        raise RuntimeError("Dependency install failed: " + install.stderr[-3000:])
    sys.path.insert(0, str(root))
    runpy.run_path(str(root / payload["entrypoint"]), run_name="__main__")
    if Path.cwd() != initial_cwd:
        raise RuntimeError("Static worker changed provider artifact directory")
    for name,item in payload["files"].items():
        if digest((root / name).read_bytes()) != item["sha256"]:
            raise RuntimeError("Staged source or input changed during execution: " + name)
except Exception:
    Path("failure.json").write_text(json.dumps({"traceback": traceback.format_exc()}, indent=2) + "\\n")
    raise
'''
    worker = template.replace("__PAYLOAD__", repr(encoded)).replace(
        "__DIGEST__", repr(digest(content))).encode()
    compile(worker, str(args.output), "exec")
    manifest = {
        "schema": "hepta.pft.static-worker.freeze.v1",
        "worker": args.output.name,
        "worker_bytes": len(worker),
        "worker_sha256": digest(worker),
        "payload_sha256": digest(content),
        "files": {name: {"bytes": len(data), "sha256": digest(data)}
                  for name, data in files.items()},
        "declared_artifacts": ARTIFACTS,
        "optional_failure_artifact": "failure.json",
        "provider_contract": {
            "colab": {
                "source_fits": len(worker) <= COLAB_SOURCE_MAX,
                "source_max_bytes": COLAB_SOURCE_MAX,
                "timeout_max_seconds": 600,
                "network": "provider_default",
                "private_input_manifest_supported": False,
            },
            "kaggle": {
                "source_fits": len(worker) <= KAGGLE_SOURCE_MAX,
                "source_max_bytes": KAGGLE_SOURCE_MAX,
                "requested_timeout_seconds": 2400,
                "internet_required": True,
            },
        },
    }
    if len(worker) > KAGGLE_SOURCE_MAX:
        raise RuntimeError("Self-contained worker exceeds the installed Kaggle source limit")
    args.output.write_bytes(worker)
    manifest_path = args.manifest_output or args.output.with_suffix(".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"worker": str(args.output), "manifest": str(manifest_path),
                      "bytes": len(worker), "sha256": digest(worker),
                      "payload_sha256": digest(content),
                      "colab_source_fits": len(worker) <= COLAB_SOURCE_MAX,
                      "kaggle_source_fits": True}))


if __name__ == "__main__":
    main()
