"""Byte-admitted unchanged full400, implicit NDU and finite joint-law types."""
import hashlib
import importlib.util
from pathlib import Path
import sys

PINS = {
    "qvi_batch.py": "40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca",
    "weighted_implicit_feedback.py": "12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd",
    "joint_numerics.py": "f8b8dcf71d8284e4d591fbbb58b1d2ab39143da2fb783e0e327592a99c4dc209",
    "joint_types.py": "bc00613ed1fee93d9131ef974be986bd3473ea346f734a803b932b70b80928cb",
}


def load(filename, name):
    path = Path(__file__).resolve().parent / "upstream" / filename
    if hashlib.sha256(path.read_bytes()).hexdigest() != PINS[filename]:
        raise ValueError("Frozen dependency differs: " + filename)
    if name in sys.modules:
        found = sys.modules[name]
        if Path(found.__file__).resolve() != path:
            raise ValueError("Frozen dependency namespace collision: " + name)
        return found
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        del sys.modules[name]
        raise
    return module


q = load("qvi_batch.py", "_hepta_observation400_qvi_40bb9a")
driver = load("weighted_implicit_feedback.py", "_hepta_observation400_weighted_12ac94")
numerics = load("joint_numerics.py", "joint_numerics")
joint = load("joint_types.py", "_hepta_observation400_joint_bc0061")
