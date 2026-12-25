"""Pinned reuse of the qualified 21-state physical graph and fixed preferences."""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent/"hepta_innovation_ndu_20261225"
REFERENCE_COMMIT = "65f366d8fdfb29cb6cbd56bc40bbb1cf555be9a5"
MANIFEST_SHA = "85564470abd8597232e4ef5f7cae4dd1a06f1ffd57855138290eb20834b876f4"
QUALIFICATION_SHA = "18b33bb5c07ca886bced27096776a7c853020d92042dce4d4badb6d4d4c81c9d"
RISK = HERE.parent/"recursive_training_20261224/risk_kernel.py"
RISK_SHA = "ca8bf68bbe87941f6e93cfeb463a2f6a8dbfbaf389bd0baf36e35c65c8113d39"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


receipt_path = REFERENCE/"results/qualification_v1/qualification.json"
if sha(REFERENCE/"SOURCE_MANIFEST.json") != MANIFEST_SHA or sha(receipt_path) != QUALIFICATION_SHA:
    raise RuntimeError("the qualified innovation source/receipt changed")
receipt = json.loads(receipt_path.read_bytes())
if receipt["status"] != "passed" or receipt["benchmark_rows_read"] != 0:
    raise RuntimeError("the innovation reference lacks its synthetic qualification")
REFERENCE_SOURCES = receipt["source_sha256"]
for name, digest in REFERENCE_SOURCES.items():
    if sha(REFERENCE/name) != digest:
        raise RuntimeError("qualified physical dependency changed: "+name)
sys.path.insert(0, str(REFERENCE))


def checked(name):
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != REFERENCE/(name+".py"):
        raise RuntimeError("conflicting qualified module origin: "+name)
    return module


dep = checked("innovation_dependencies")
old_core, old_objective = checked("innovation_core"), checked("innovation_objective")
old_adjoint, driver = checked("innovation_adjoint"), checked("innovation_driver")
physics, q, model, fixture, kernel = dep.core, dep.q, dep.model, dep.fixture, dep.kernel
if sha(RISK) != RISK_SHA:
    raise RuntimeError("frozen CE transfer primitive changed")
risk_spec = importlib.util.spec_from_file_location("hepta_conditional_risk_transfer_kernel", RISK)
risk = importlib.util.module_from_spec(risk_spec)
sys.modules[risk_spec.name] = risk
risk_spec.loader.exec_module(risk)


def source_identity():
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_bytes())
    result = {}
    for name, identity in manifest["files"].items():
        if sha(HERE/name) != identity["sha256"]:
            raise RuntimeError("conditional study source changed: "+name)
        result[name] = identity["sha256"]
    for name, digest in REFERENCE_SOURCES.items():
        if sha(REFERENCE/name) != digest:
            raise RuntimeError("innovation dependency changed after import: "+name)
        result[str(Path("../hepta_innovation_ndu_20261225")/name)] = digest
    result["../hepta_innovation_ndu_20261225/SOURCE_MANIFEST.json"] = MANIFEST_SHA
    result["../hepta_innovation_ndu_20261225/results/qualification_v1/qualification.json"] = QUALIFICATION_SHA
    if sha(RISK) != RISK_SHA:
        raise RuntimeError("CE transfer primitive changed after import")
    result["../recursive_training_20261224/risk_kernel.py"] = RISK_SHA
    return result
