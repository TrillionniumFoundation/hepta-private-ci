"""Bundle source bytes for an independent CPU verification; do not execute them."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
originals = {name: (root/name).read_text() for name in ("head_objective.py", "verify_head.py")}
identities = {name: {"bytes": len(text.encode()), "sha256": hashlib.sha256(text.encode()).hexdigest()}
              for name, text in originals.items()}
runner = (root/"run_cloud_check.py").read_text()
bundle = "import hashlib\nSOURCE_ORIGINALS=" + repr(originals) + "\nMODULE_HASHES=" + repr(identities)
bundle += "\nRUNNER_SOURCE=" + repr(runner)
bundle += "\nassert hashlib.sha256(RUNNER_SOURCE.encode()).hexdigest()==" + repr(hashlib.sha256(runner.encode()).hexdigest())
bundle += "\nexec(compile(RUNNER_SOURCE,'frozen_ndu_head_cpu_check.py','exec'))\n"
(root/"cloud_check_bundle.py").write_text(bundle)
names = ("head_objective.py", "verify_head.py", "run_cloud_check.py", "build_check_bundle.py", "cloud_check_bundle.py")
manifest = {"schema": "hepta.ndu.head-check-source-freeze.v2", "executed": False,
    "foundation_models_loaded": 0, "real_labels_read": False, "requested_accelerator": "cpu",
    "verification_thresholds": {"head_central_difference_absolute": 2e-3, "paired_autograd_absolute": 3e-6},
    "artifacts": ["ndu_head_tensor_v2/"+name for name in ("SOURCE_ORIGINALS.json", "SOURCE_MANIFEST.json",
        "HEAD_CHECK_RESULT.json", "RUN_MANIFEST.json", "stdout.log", "stderr.log")],
    "files": [{"name": name, "bytes": (root/name).stat().st_size,
               "sha256": hashlib.sha256((root/name).read_bytes()).hexdigest()} for name in names]}
(root/"HEAD_SOURCE_FREEZE.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)+"\n")
print(json.dumps({"files": len(names), "bundle_bytes": len(bundle.encode()), "bundle_sha256": hashlib.sha256(bundle.encode()).hexdigest()}))
