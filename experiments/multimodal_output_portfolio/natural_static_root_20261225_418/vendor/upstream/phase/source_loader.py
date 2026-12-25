"""Load the unchanged, identity-checked fixed-H phase reference."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

SOURCE_REF = "17568f4011b1947a3731dbc764689244b6ef0ac5"
FILES = {
    "fixed_upper_cost_20261222/fixed_upper.py":
        "7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3",
    "fixed_upper_phase_20261222/phase.py":
        "7d275ca50c91f4e42291e4e054ec260c218c1afb223a1efe756faf95c3e0dc00",
    "fixed_upper_phase_network_20261222/network.py":
        "bf34cde28e1350e6a30cc4b24cfa3ba1f8d418f29ec6be223c89bb87260b0b0f",
}


def load_reference(root):
    root = Path(root).resolve()
    manifest = json.loads((Path(__file__).with_name("SOURCE_MANIFEST.json")).read_text())
    if manifest["source_ref"] != SOURCE_REF or set(manifest["files"]) != set(FILES):
        raise ValueError("Phase source manifest does not match the fixed main snapshot")
    for relative, digest in FILES.items():
        raw = (root / relative).read_bytes()
        if (hashlib.sha256(raw).hexdigest() != digest
                or len(raw) != manifest["files"][relative]["bytes"]
                or digest != manifest["files"][relative]["sha256"]):
            raise ValueError("Phase source identity differs: " + relative)
    names = ("fixed_upper", "phase", "ndu_bridge_pinned_phase_network")
    old_modules = {name: sys.modules.get(name) for name in names}
    old_path = sys.path[:]
    try:
        for name, relative in zip(names, FILES):
            spec = importlib.util.spec_from_file_location(name, root / relative)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
        result = module
    finally:
        sys.path[:] = old_path
        for name, old in old_modules.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old
    return result
