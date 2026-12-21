"""Use the existing owner and exact arithmetic verbatim; no replacement owner."""
import hashlib
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[4]
sys.path.insert(0, str(WORKSPACE / "scripts"))
from hepta_cells import lifecycle
from hepta_cells.component_types import (
    Budget, CellError, ComponentIdentity, OwnerLimits, Partition, PendingExecution,
    RequestConflict, StepResult, _bounded_json, _hex, _token, digest,
)
if Path(lifecycle.__file__).resolve() != WORKSPACE / "scripts/hepta_cells/lifecycle.py":
    raise RuntimeError("original CellOwner source required")
CellOwner = lifecycle.CellOwner
EXACT_PATH = HERE.parent / "exact_gate.py"
EXACT_SHA256 = "4e34e706963340bd522d4084078597b4ed4ebb56bba4ef72d80881c7beb80749"
if hashlib.sha256(EXACT_PATH.read_bytes()).hexdigest() != EXACT_SHA256:
    raise RuntimeError("original exact_gate bytes changed")
spec = importlib.util.spec_from_file_location("_hepta_exact_promotion_v1", EXACT_PATH)
exact = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exact)
