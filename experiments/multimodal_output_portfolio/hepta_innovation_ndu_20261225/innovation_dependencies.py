"""Exact, read-only reuse of qualified all8 QVI physics and finite CE kernel."""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent/"hepta_all_boundary_control_20261225"
REFERENCE_COMMIT = "47f47a91152ccacad4de113a776370326c1e2c13"
MANIFEST_SHA = "ed36700788d7ba1d9cd50acbbdae274f11f65abbe9bc934f545ca0da5a8ef154"
QUALIFICATION_SHA = "e3d61dd693b48f9d0e265c6c19815e465f89d0339ad7933f3f2fd66d1bab491a"
KERNEL = HERE.parent/"hepta_recursive_control_20261225/recursive_kernel.py"
KERNEL_SHA = "b11a6627a62e6fcd2f10f70f4cb2eec4337b28185d8ddfb2fc9f2b094380839d"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


receipt_path = REFERENCE/"results/qualification_v1/qualification.json"
if sha(REFERENCE/"SOURCE_MANIFEST.json") != MANIFEST_SHA or sha(receipt_path) != QUALIFICATION_SHA:
    raise RuntimeError("the exact qualified all8 dependency changed")
receipt = json.loads(receipt_path.read_bytes())
if receipt["status"] != "passed" or receipt["benchmark_rows_read"] != 0:
    raise RuntimeError("the all8 reference lacks its admitted synthetic qualification")
REFERENCE_SOURCES = receipt["source_sha256"]
for name, digest in REFERENCE_SOURCES.items():
    if sha(REFERENCE/name) != digest:
        raise RuntimeError("frozen all8 reference source differs: "+name)
sys.path.insert(0, str(REFERENCE))


def checked(name):
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != REFERENCE/(name+".py"):
        raise RuntimeError("conflicting qualified module origin: "+name)
    return module


core = checked("all_boundary_core")
base = checked("base_dependencies")
q, model, fixture = base.q, base.model, base.fixture
if sha(KERNEL) != KERNEL_SHA:
    raise RuntimeError("frozen finite CE kernel changed")
kernel_spec = importlib.util.spec_from_file_location("hepta_innovation_ce_kernel", KERNEL)
kernel = importlib.util.module_from_spec(kernel_spec)
kernel_spec.loader.exec_module(kernel)


def source_identity():
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_bytes())
    result = {}
    for name, identity in manifest["files"].items():
        if sha(HERE/name) != identity["sha256"]:
            raise RuntimeError("innovation study source changed: "+name)
        result[name] = identity["sha256"]
    for name, digest in REFERENCE_SOURCES.items():
        if sha(REFERENCE/name) != digest:
            raise RuntimeError("all8 dependency changed after import: "+name)
        result[str(Path("../hepta_all_boundary_control_20261225")/name)] = digest
    result["../hepta_all_boundary_control_20261225/SOURCE_MANIFEST.json"] = MANIFEST_SHA
    result["../hepta_all_boundary_control_20261225/results/qualification_v1/qualification.json"] = QUALIFICATION_SHA
    if sha(KERNEL) != KERNEL_SHA:
        raise RuntimeError("finite CE kernel changed after import")
    result["../hepta_recursive_control_20261225/recursive_kernel.py"] = KERNEL_SHA
    return result
