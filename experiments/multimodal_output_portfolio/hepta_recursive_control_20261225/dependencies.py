"""Read-only reuse of the qualified all8 QVI graph and its full dependency closure."""
import hashlib
import importlib
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent/"hepta_all_boundary_control_20261225"
REFERENCE_COMMIT = "47f47a91152ccacad4de113a776370326c1e2c13"
MANIFEST_SHA = "ed36700788d7ba1d9cd50acbbdae274f11f65abbe9bc934f545ca0da5a8ef154"
QUALIFICATION_SHA = "e3d61dd693b48f9d0e265c6c19815e465f89d0339ad7933f3f2fd66d1bab491a"
RECEIPT = REFERENCE/"results/qualification_v1/qualification.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


if sha(REFERENCE/"SOURCE_MANIFEST.json") != MANIFEST_SHA or sha(RECEIPT) != QUALIFICATION_SHA:
    raise RuntimeError("the frozen all8 reference manifest or qualification changed")
receipt = json.loads(RECEIPT.read_text())
if receipt.get("status") != "passed" or receipt.get("benchmark_rows_read") != 0:
    raise RuntimeError("the all8 physical graph lacks the admitted synthetic qualification")
REFERENCE_SOURCES = receipt["source_sha256"]
for name, digest in REFERENCE_SOURCES.items():
    if sha(REFERENCE/name) != digest:
        raise RuntimeError("changed frozen reference dependency: "+name)
sys.path.insert(0, str(REFERENCE))


def checked(name):
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != REFERENCE/(name+".py"):
        raise RuntimeError("conflicting loaded reference module: "+name)
    return module


core = checked("all_boundary_core")
uniform_adjoint = checked("all_boundary_adjoint")
inference = checked("all_boundary_inference")
base = checked("base_dependencies")
model, q, fixture = base.model, base.q, base.fixture


def source_identity():
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    result = {}
    for name, item in manifest["files"].items():
        actual = sha(HERE/name)
        if actual != item["sha256"]:
            raise RuntimeError("changed recursive-control source: "+name)
        result[name] = actual
    for name, digest in REFERENCE_SOURCES.items():
        relative = str(Path("../hepta_all_boundary_control_20261225")/name)
        if sha(REFERENCE/name) != digest:
            raise RuntimeError("reference dependency changed after import: "+name)
        result[relative] = digest
    result["../hepta_all_boundary_control_20261225/SOURCE_MANIFEST.json"] = MANIFEST_SHA
    result["../hepta_all_boundary_control_20261225/results/qualification_v1/qualification.json"] = QUALIFICATION_SHA
    return result
