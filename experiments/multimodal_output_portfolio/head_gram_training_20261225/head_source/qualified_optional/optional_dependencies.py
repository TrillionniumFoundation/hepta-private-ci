"""Admit the complete qualified observation source before any scientific import."""
import hashlib
import json
from pathlib import Path
import sys

UPSTREAM_SHA256 = "15f4a0e36d1e4a6bbcb37347dc45bc3ff505316bb2a82e765140e5a936e9c24d"
ROOT = Path(__file__).resolve().parent / "qualified_observation"
raw = (ROOT/"SOURCE_MANIFEST.json").read_bytes()
if hashlib.sha256(raw).hexdigest() != UPSTREAM_SHA256:
    raise ValueError("The qualified observation manifest differs")
for name, record in json.loads(raw)["files"].items():
    path = ROOT/name
    data = path.read_bytes()
    if (path.is_symlink() or not path.resolve().is_relative_to(ROOT)
            or {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} != record):
        raise ValueError("A qualified observation source member differs: "+name)
    if path.suffix == ".py" and path.parent == ROOT and path.stem in sys.modules:
        if Path(sys.modules[path.stem].__file__).resolve() != path.resolve():
            raise ValueError("An observation module namespace is already occupied")
sys.path.insert(0, str(ROOT))

from observation_dependencies import driver, q
import observation_bayes as bayes
import observation_graph as original_graph
import observation_terminal as terminal
from observation_contracts import (CAP, DELTA, ETA, FrozenChannel, FrozenPrior,
    MISSING, OFFSET, PRICE, ScoreSupport, SHAPES, TICKS, digest, frozen,
    observed_input, parameters)
from observation_ledger import Ledger

