"""Read actual loaded sources without importing extra models or running kernels."""
from pathlib import Path
import sys

from .common import canonical, digest, read_file
from .contract import need, SOURCE_CAP
from .source_pins import PINS

OWN_FILES = (
    "__init__.py", "contract.py", "common.py", "source_pins.py", "sources.py",
    "private_inputs.py", "registry.py", "model_words.py", "evidence.py",
    "owner_query.py", "owner_validate.py", "owner_readback.py", "controller.py")
REQUIRED = (
    "durable_state_v1.budget_types", "durable_state_v1.durable_owner",
    "durable_state_v1.shared_budget", "joint_state_v1.joint_owner",
    "joint_real_forward_v1.joint_bridge", "durable_real_forward_v1.durable_bridge",
    "owner_bridge", "state_codec", "real_adapters", "model_store",
    "h36_p256_fixed_family_v1.inherited_work",
    "h36_is_quality_replay_v1.quality_contract")
MODEL_MODULES = ("text_models", "image_models", "speech_models",
                 "natural_text_frozen_hcsn.config", "natural_text_frozen_hcsn.model")


def sources(expected_generation, m, require_models=False):
    own, inherited = [], []
    root = Path(__file__).parent
    for name in OWN_FILES:
        raw = read_file(root / name, SOURCE_CAP, m, "source")
        own.append(dict(path=name, bytes=len(raw), sha256=digest(raw)))
    generation = digest(canonical(own))
    need(generation == expected_generation, "BANK_SOURCE_GENERATION")
    required = REQUIRED + (MODEL_MODULES if require_models else ())
    need(all(name in sys.modules for name in required), "BANK_SOURCE_MODULES")
    for name, (size, sha) in sorted(PINS.items()):
        module = sys.modules.get(name)
        if module is None:
            continue
        path = getattr(module, "__file__", None)
        need(type(path) is str, "LOADED_MODULE_SOURCE_PATH")
        read_file(path, size, m, "source", sha, size)
        inherited.append(dict(module=name, bytes=size, sha256=sha))
    row = dict(generation=generation, own=own, inherited=inherited)
    m.trace["source_passes"].append(row)
    return row
