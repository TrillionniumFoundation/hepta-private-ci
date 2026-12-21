import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

import numpy as np


SOURCE_COMMIT = "6bbb200946fc62dc32f817dbdbb80099738ac5ca"
SOURCE_PATH = "research/ndu_completion_20261219/joint_low_cost_training_20261221/model.py"
MODEL_SHA256 = "a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891"
EXPECTED = {
    "train": "912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5",
    "generator": "5bae5f9a1dcd4b8caf0aa53beb1e92b2308a798dcd771bcf06e44d501fe833ac",
    "actor": "60001b384fc77a3f03dd0178ccf31d37231353089f98b90d0b456fffa8a51c7f",
}
MODULES = ("risk.py", "torch_objective.py", "train_pilot.py", "test_torch_objective.py")


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def verified(path, expected):
    payload = path.read_bytes()
    if digest(payload) != expected:
        raise ValueError(f"Input digest mismatch: {path.name}")
    return payload


def package(arguments):
    if arguments.output.exists():
        raise ValueError("Output already exists; do not overwrite a frozen source")
    original = {name: verified(getattr(arguments, name), expected)
                for name, expected in EXPECTED.items()}
    model = subprocess.check_output([
        "git", "-C", str(arguments.repository), "show", f"{SOURCE_COMMIT}:{SOURCE_PATH}"])
    if digest(model) != MODEL_SHA256:
        raise ValueError("The pinned model source changed")
    with np.load(io.BytesIO(original["train"]), allow_pickle=False) as source:
        selected = {name: source[name][:512] for name in ("x", "target", "label", "id")}
    selected_stream = io.BytesIO()
    np.savez_compressed(selected_stream, **selected)
    files = {"data.npz": selected_stream.getvalue(), "generator.npz": original["generator"],
             "actor.npz": original["actor"], "model.py": model}
    here = Path(__file__).parent
    files.update({name: (here / name).read_bytes() for name in MODULES})
    protocol = (here / "TRAINING_PROTOCOL.md").read_bytes()
    manifest = {
        "schema": 1, "source_commit": SOURCE_COMMIT, "source_path": SOURCE_PATH,
        "identical_model_blob_at_research_head": "48d0160fee7c567fb0593591873050caa9832ff7",
        "original_input_sha256": EXPECTED, "training_protocol_sha256": digest(protocol),
        "selection": "first 512 training rows in original order; no validation or test input",
        "input_delivery": "explicit self-contained source bundle; not private-inputs-v1 qualification",
        "files": {name: {"sha256": digest(payload), "bytes": len(payload)}
                  for name, payload in files.items()},
    }
    files["INPUT_MANIFEST.json"] = json.dumps(manifest, indent=2, sort_keys=True).encode()
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, payload in files.items():
            entry = zipfile.ZipInfo(name, (2026, 12, 21, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o600 << 16
            bundle.writestr(entry, payload)
    encoded = base64.b64encode(archive.getvalue()).decode()
    source = RUNNER.replace("BUNDLE_PAYLOAD", encoded).replace("BUNDLE_DIGEST", digest(archive.getvalue()))
    payload = source.encode()
    if len(payload) > 262144:
        raise ValueError(f"Source exceeds the ordinary Colab profile: {len(payload)} bytes")
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_bytes(payload)
    arguments.output.chmod(0o600)
    manifest["cloud_source_sha256"] = digest(payload)
    manifest["cloud_source_bytes"] = len(payload)
    arguments.output.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"source": str(arguments.output), "sha256": digest(payload), "bytes": len(payload)}))


RUNNER = '''import base64
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import unittest
import zipfile

os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
payload = base64.b64decode("BUNDLE_PAYLOAD", validate=True)
if hashlib.sha256(payload).hexdigest() != "BUNDLE_DIGEST":
    raise ValueError("Bundle identity mismatch")
root = Path("pilot_source")
root.mkdir(exist_ok=False)
with zipfile.ZipFile(io.BytesIO(payload)) as archive:
    for name in archive.namelist():
        if Path(name).name != name:
            raise ValueError("Invalid bundle member")
        (root / name).write_bytes(archive.read(name))
manifest = json.loads((root / "INPUT_MANIFEST.json").read_text())
for name, record in manifest["files"].items():
    content = (root / name).read_bytes()
    if len(content) != record["bytes"] or hashlib.sha256(content).hexdigest() != record["sha256"]:
        raise ValueError("Pinned source or input changed")
sys.path.insert(0, str(root.resolve()))
import numpy as np
import torch
import train_pilot

suite = unittest.defaultTestLoader.discover(str(root), pattern="test_torch_objective.py")
qualification = unittest.TextTestRunner(verbosity=2).run(suite)
qualification_record = {"tests_run": qualification.testsRun, "successful": qualification.wasSuccessful(),
                        "failures": len(qualification.failures), "errors": len(qualification.errors)}
Path("QUALIFICATION.json").write_text(json.dumps(qualification_record, indent=2) + "\\n")
if not qualification.wasSuccessful():
    raise RuntimeError("Torch objective qualification failed; no training was started")
def arrays(name):
    with np.load(root / name, allow_pickle=False) as source:
        return {key: source[key] for key in source.files}
output = Path("training")
train_pilot.run(arrays("data.npz"), arrays("generator.npz"), arrays("actor.npz"), output)
result = json.loads((output / "RESULT.json").read_text())
result["input_manifest"] = manifest
result["qualification"] = qualification_record
Path("RESULT.json").write_text(json.dumps(result, indent=2) + "\\n")
with tarfile.open("pilot_artifacts.tar.gz", "w:gz") as archive:
    archive.add(output, arcname="training")
    archive.add("RESULT.json", arcname="RESULT.json")
    archive.add("QUALIFICATION.json", arcname="QUALIFICATION.json")
    archive.add(root / "INPUT_MANIFEST.json", arcname="INPUT_MANIFEST.json")
print(json.dumps({"completed": result["completed"], "fits": len(result["fits"]),
                  "device": result["device"], "torch_version": torch.__version__}), flush=True)
'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--generator", type=Path, required=True)
    parser.add_argument("--actor", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    package(parser.parse_args())
