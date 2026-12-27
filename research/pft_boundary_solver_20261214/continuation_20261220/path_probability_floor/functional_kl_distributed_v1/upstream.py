"""Import only the three unchanged complete-KL solver source files."""
import hashlib
import importlib.util
from pathlib import Path
import sys

SOURCE_COMMIT = "c1a2aeec7be66c5726191df978905799face5cf8"
THEORY_COMMIT = "fd732dfaf311a12fca02c0272725a0a71e3ba998"
DEPENDENCIES = (
    ("functional_kl", 7128, "a71528bf5bf5df1b42f5ed48f871f70c73996b367fce93a032ae928e6c546d01"),
    ("newton_cg", 9995, "d7614235d4ac757ee1562b576d01074ccd5f67e949d07a1e50a14b138f0dc4c7"),
    ("joint_solver", 36503, "eff79a6db246108692a68899355a60a2925be434bdb79424e715ed10b13425a7"),
)


def verify_dependencies():
    root = Path(__file__).resolve().parent.parent / "functional_kl_solver_v1"
    rows = []
    for name, size, expected in DEPENDENCIES:
        path = root / (name + ".py")
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        if len(raw) != size or actual != expected:
            raise ValueError("unchanged upstream dependency identity differs: " + name)
        rows.append({"module": name, "path": str(path), "bytes": len(raw), "sha256": actual})
    return rows


def load_solver():
    rows = verify_dependencies()
    created = []
    try:
        for row in rows:
            name, path = row["module"], Path(row["path"])
            if name in sys.modules:
                old = sys.modules[name]
                if old is None or Path(getattr(old, "__file__", "")).resolve() != path.resolve():
                    raise ValueError("upstream module name collision: " + name)
                continue
            spec = importlib.util.spec_from_file_location(name, path)
            if spec is None or spec.loader is None:
                raise ImportError("cannot load pinned upstream module: " + name)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            created.append(name)
            spec.loader.exec_module(module)
        verify_dependencies()
        return sys.modules["joint_solver"]
    except BaseException:
        for name in reversed(created):
            sys.modules.pop(name, None)
        raise
