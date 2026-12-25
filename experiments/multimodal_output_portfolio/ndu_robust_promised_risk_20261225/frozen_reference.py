"""Reuse exact nominal validators and the unchanged bounded NDU kernel."""
import hashlib
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DEPENDENCIES = {
    "weighted_implicit_feedback.py": "12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd",
    "risk_contracts_9733331d.py": "8c68dbe629264fc6c592e4cf23d5a62f952a46f5ed758e2d5f5da648c24d8965",
}


def load(name, module_name):
    path = HERE/"upstream"/name
    if hashlib.sha256(path.read_bytes()).hexdigest() != DEPENDENCIES[name]:
        raise ValueError("Frozen dependency changed: "+name)
    if module_name in sys.modules:
        raise ValueError("Fresh private dependency namespace required")
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


contracts = load("risk_contracts_9733331d.py", "hepta_robust_contracts_8c68dbe6")
driver = load("weighted_implicit_feedback.py", "hepta_robust_weighted_12ac94ca")
