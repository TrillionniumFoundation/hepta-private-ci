"""Verify the exact existing research owner before importing its extension."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys


SOURCE_COMMIT = "b98332e42a15986c576b7adbdaf6bd53a10c4d65"


def verify_source(source_root=None):
    manifest_path = Path(__file__).resolve().parents[1] / "cell-role-identifiability" / "EXECUTION_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text())
    if manifest["source_commit"] != SOURCE_COMMIT:
        raise ValueError("source manifest belongs to another pinned owner")
    if source_root is None:
        spec = importlib.util.find_spec("hepta_cells")
        if spec is None or spec.origin is None:
            raise ValueError("put the verified source scripts directory on PYTHONPATH")
        source_root = Path(spec.origin).resolve().parents[2]
    root = Path(source_root).resolve()
    expected = {entry["path"]: entry["sha256"] for entry in manifest["source_files"]}
    actual = {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for package in ("hepta_cells", "hepta_pred1")
        for path in (root / "scripts" / package).rglob("*.py")
    }
    if actual != expected:
        raise ValueError("owner source bytes or source file inventory differ from the fixed pin")
    for name, module in tuple(sys.modules.items()):
        if name.split(".")[0] in ("hepta_cells", "hepta_pred1"):
            location = getattr(module, "__file__", None)
            if location is None or not Path(location).resolve().is_relative_to(root):
                raise ValueError("an already imported owner module has a different source root")
    return {"commit": SOURCE_COMMIT, "files": len(actual), "root": str(root)}
