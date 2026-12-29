"""Read-only reuse of the frozen physical adapter and admitted joint terminal."""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent/"weighted_hcsn_integration_20261225"
REFERENCE_COMMIT = "4ead9cb53ba7e1d31cb8491ae48a94ca1db3579b"
ADAPTER_MANIFEST_SHA = "57dce30f75764f6bfd7784260431de1e20f199db8b8d329c802af5952bdc86cd"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


if digest(REFERENCE/"SOURCE_MANIFEST.json") != ADAPTER_MANIFEST_SHA:
    raise RuntimeError("the original state-adapter execution manifest changed")
ADAPTER_SOURCES = json.loads((REFERENCE/"SOURCE_MANIFEST.json").read_bytes())["execution_files"]
for name, identity in ADAPTER_SOURCES.items():
    if digest(REFERENCE/name) != identity["sha256"]:
        raise RuntimeError("the frozen state/terminal integration source changed: "+name)

sys.path.insert(0, str(REFERENCE))
adapter_module = importlib.import_module("hcsn_weighted_adapter")
if Path(adapter_module.__file__).resolve() != REFERENCE/"hcsn_weighted_adapter.py":
    raise RuntimeError("a different physical adapter was already loaded")

CONDITIONAL = REFERENCE/"upstream/hepta_conditional_target_law_20261225"
sys.path.insert(0, str(CONDITIONAL))


def conditional(name):
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != CONDITIONAL/(name+".py"):
        raise RuntimeError("conflicting original conditional module: "+name)
    return module


dep = conditional("conditional_dependencies")
terminal = conditional("conditional_terminal")
target_law = conditional("target_law")
dep.source_identity()
q, physical, model, kernel = dep.q, dep.physics, dep.model, dep.kernel
original_actor_pullback = dep.old_objective.actor_pullback

driver_path = REFERENCE/"upstream/weighted_implicit_feedback_20261225/weighted_implicit_feedback.py"
spec = importlib.util.spec_from_file_location("hepta_weighted_control_driver", driver_path)
driver = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = driver
spec.loader.exec_module(driver)
adapter = adapter_module.HcsnWeightedAdapter(q, driver)


def source_identity():
    result = {"../weighted_hcsn_integration_20261225/SOURCE_MANIFEST.json": ADAPTER_MANIFEST_SHA}
    for name, identity in ADAPTER_SOURCES.items():
        if digest(REFERENCE/name) != identity["sha256"]:
            raise RuntimeError("frozen integration changed after import: "+name)
        result["../weighted_hcsn_integration_20261225/"+name] = identity["sha256"]
    return result
