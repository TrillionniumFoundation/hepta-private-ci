"""Admit unchanged reference helpers before importing their scientific closure."""
import importlib
import importlib.metadata
from pathlib import Path
import platform
import sys
from replay_inputs import HERE, identity, pins

HELPERS = {
    "native_compare_support.py": "30c32ea876de0ba57f07cb1c0d347bee033d72ba0ba09acc9ddf4f3ecf48eb09",
    "compare_all_boundary_control.py": "ec750ab46600581141e95edc9d88c2daab53388387c950e334615874ace55aaa",
    "export_all_boundary_control.py": "6e6fb6586e08731394d8d343c55d9345944b346515bd5a09a8f3152f97392ece",
}
ENVIRONMENT = {"python": "3.12.16", "numpy": "2.3.5", "pillow": "13.0.0"}


def admit(study):
    actual = {"python": platform.python_version(),
              **{name: importlib.metadata.version(name) for name in ("numpy", "pillow")}}
    if actual != ENVIRONMENT:
        raise ValueError("Prospectively fixed comparison environment differs")
    folder = HERE.parent/"native_parity_v1"
    for name, digest in HELPERS.items():
        if identity((folder/name).read_bytes())["sha256"] != digest:
            raise ValueError("Unchanged reference helper differs: "+name)
    if any(Path(name).stem in sys.modules for name in HELPERS):
        raise ValueError("Fresh helper module namespace required")
    sys.path.insert(0, str(folder))
    support = importlib.import_module("native_compare_support")
    comparison = importlib.import_module("compare_all_boundary_control")
    if (Path(support.__file__).resolve() != folder/"native_compare_support.py"
            or Path(comparison.__file__).resolve() != folder/"compare_all_boundary_control.py"):
        raise ValueError("Reference helper module origin differs")
    modules = support.source_admission(study.resolve())
    if modules[-1] != pins()["reference_source_manifest_sha256"]:
        raise ValueError("Original all8 scientific manifest differs")
    return support, comparison.Checks, modules, actual


def unchanged(study, expected_source_identity):
    if study.source_identity() != expected_source_identity:
        raise ValueError("Original scientific closure changed during comparison")
    for name, digest in HELPERS.items():
        if identity((HERE.parent/"native_parity_v1"/name).read_bytes())["sha256"] != digest:
            raise ValueError("Original helper changed during comparison")
