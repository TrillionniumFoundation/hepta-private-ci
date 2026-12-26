"""Admit the complete unchanged Optional source closure before importing it."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent / "qualified_optional"
PIN = "a6f58cfcfa6cae7a6663eb0673320ed436f2b0d6927337d4ccb8229fec7859ba"
raw = (ROOT / "SOURCE_MANIFEST.json").read_bytes()
if hashlib.sha256(raw).hexdigest() != PIN:
    raise ValueError("The immutable Optional source manifest differs")
for name, expected in json.loads(raw)["files"].items():
    path = ROOT / name
    data = path.read_bytes()
    if (path.is_symlink() or not path.resolve().is_relative_to(ROOT)
            or {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} != expected):
        raise ValueError("A frozen Optional member differs: " + name)
    if path.parent == ROOT and path.suffix == ".py" and path.stem in sys.modules:
        if Path(sys.modules[path.stem].__file__).resolve() != path.resolve():
            raise ValueError("Occupied frozen module namespace: " + path.stem)
sys.path.insert(0, str(ROOT))
from optional_dependencies import (DELTA, ETA, FrozenChannel, FrozenPrior, Ledger,
    MISSING, OFFSET, PRICE, SHAPES, ScoreSupport, TICKS, bayes, digest, driver,
    frozen, observed_input, parameters, q, terminal)
import optional_parent as parent_api
from observation_objective import pooled
from observation_store import Store
