"""Standard-library-only exact inherited-source bootstrap; no experiment launch."""
from pathlib import Path
import hashlib
import json
import sys

R1 = "a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4"
PATHS = ("source", "dependencies/h2", "dependencies/paired/source",
         "dependencies/paired/dependencies/lower/source", "dependencies/paired/dependencies/shared",
         "dependencies/paired/dependencies/direct", "dependencies/paired/dependencies/base/runner",
         "dependencies/paired/dependencies/base/research", "dependencies/paired/dependencies/base/core",
         "dependencies/paired/dependencies/base/vendor")


def configure(inherited_root):
    root = Path(inherited_root).resolve(strict=True)
    raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != R1:
        raise ValueError("Exact inherited R1 manifest")
    mf = json.loads(raw)
    for name, item in mf["files"].items():
        q = Path(name)
        if q.is_absolute() or ".." in q.parts:
            raise ValueError("Safe relative source member")
        data = (root / q).read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("Source mismatch: " + name)
    modules = {}
    for directory in PATHS:
        for name in sorted(mf["files"]):
            q = Path(name)
            if str(q.parent) == directory and q.suffix == ".py":
                modules.setdefault(q.stem, root / q)
    for name, expected in modules.items():
        old = sys.modules.get(name)
        if old is not None and Path(getattr(old, "__file__", "")).resolve() != expected.resolve():
            raise ValueError("Already imported incompatible module: " + name)
    for directory in reversed(PATHS):
        sys.path.insert(0, str(root / directory))
    # Our entry directory wins only for new, uniquely named files.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.dont_write_bytecode = True
    return {"source_manifest_sha256": R1, "members": len(mf["files"]),
            "candidate_imported_by_bootstrap": False,
            "environment_private_inputs_or_native_session_admitted": False}
