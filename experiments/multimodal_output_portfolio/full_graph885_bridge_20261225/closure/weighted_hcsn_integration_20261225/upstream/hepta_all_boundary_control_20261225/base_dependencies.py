"""Explicit frozen dependency closure; no legacy profile is mutated."""
import hashlib
import importlib
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent.parent/"hepta_controlled_training_20261225"
DEPENDENCIES = {
    "physics.py": "f5383bedf26d75b5e4b2848be289c97413d1f5ce157c1af829c83f3bbaba0739",
    "controlled_qvi.py": "d422a03643e7a9c51b66a6fd6e859ca985e8009a2572917872dd18c89beaa980",
    "controlled_objective.py": "acaafa3ed111df820f25f35366ea4d32c63bd618fee12825ed5a7695ef0fbf97",
    "controlled_inference.py": "0e1e987b10d03d1823f03e690054135bb985045e87845dcf9c72f6e0cda74e32",
    "controlled_validation.py": "d91e2fc4c80fa8b667af89616e69e10b74f8968cd66d36dc8323e2fe0ee01261",
    "training_checkpoint.py": "5e2765a2f96cc5e2792094cb99d74133a5ef36108bcb2cded92e370dbc48dc64",
    "study_data.py": "7187d99713b9916a592d39a39a12855d8ce76ad960c7130de2ac3e7dfbbebb36",
    "static_training.py": "8756db0dce370bf2137ba0784547a7d45703fed5cdf0286ae57b059fffaef959",
    "qualification_support.py": "254c859c60345994c166fd051061ca05c2b003a2e411057c9e671222930cf60c"}
for name, expected in DEPENDENCIES.items():
    if hashlib.sha256((BASE/name).read_bytes()).hexdigest() != expected:
        raise RuntimeError("all-boundary control requires frozen dependency "+name)
sys.path.insert(0, str(BASE))


def checked(name):
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != BASE/(name+".py"):
        raise RuntimeError("conflicting loaded scientific module: "+name)
    return module


model = checked("controlled_qvi")
objective = checked("controlled_objective")
runtime = checked("controlled_inference")
validation = checked("controlled_validation")
adam = checked("training_checkpoint")
data = checked("study_data")
static = checked("static_training")
fixture = checked("qualification_support")
q = checked("physics").q
if q is not model.q:
    raise RuntimeError("mismatched physical kernel instances")
