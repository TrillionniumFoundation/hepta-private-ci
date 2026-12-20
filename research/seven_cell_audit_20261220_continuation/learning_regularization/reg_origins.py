"""Exact project-module origins for the frozen execution closure."""

import hashlib
import sys
from pathlib import Path

REL = Path("research/seven_cell_audit_20261220_continuation/learning_regularization")
BASE = Path("research/seven_cell_audit_20261220_continuation/learning_method")
CAL = Path("research/seven_cell_audit_20261219/calibrated_fresh/calibration_core.py")


def module_map(files):
    result = {}
    for name in sorted(files):
        path = Path(name)
        if path.suffix != ".py":
            continue
        for package in ("hepta_cells", "hepta_pred1"):
            if path.parent == Path("scripts") / package:
                module = (
                    package if path.stem == "__init__" else package + "." + path.stem
                )
                result[module] = name
    for directory in (BASE, REL):
        for name in sorted(files):
            path = Path(name)
            if path.parent == directory and path.suffix == ".py":
                result[path.stem] = name
    result["calibration_core"] = str(CAL)
    result["__main__"] = str(REL / "run.py")
    return result


def project_name(name, mapping):
    return name in mapping or name.split(".")[0] in ("hepta_cells", "hepta_pred1")


def validate_imports(root, manifest):
    source = Path(root).resolve() / "source"
    expected = module_map(manifest["files"])
    if manifest["modules"] != expected:
        raise ValueError("source module-to-file registry differs")
    rows = {}
    for name, module in sorted(sys.modules.items()):
        value = getattr(module, "__file__", None)
        path = Path(value).resolve() if value else None
        inside = path is not None and path.is_relative_to(source)
        if not inside and not project_name(name, expected):
            continue
        if name not in expected or path != source / expected[name]:
            raise ValueError("foreign or unknown project module origin: " + name)
        spec = getattr(module, "__spec__", None)
        if spec is not None and Path(spec.origin).resolve() != path:
            raise ValueError("project loader and file origins differ: " + name)
        raw = path.read_bytes()
        row = manifest["files"][expected[name]]
        digest = hashlib.sha256(raw).hexdigest()
        if len(raw) != row["bytes"] or digest != row["sha256"]:
            raise ValueError("actually imported source differs: " + name)
        rows[name] = {"path": expected[name], "sha256": digest}
    return rows
