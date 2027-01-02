"""Named immutable fixture loading; references have a separate post-seal loader."""
import importlib.util
from pathlib import Path
import sys
from .q_contract import ROW_IDS, POINT_IDS, BATCH_IDS


def load_exact(name, path):
    if name in sys.modules:
        raise ValueError("FIXTURE_MODULE_ALREADY_LOADED")
    spec = importlib.util.spec_from_file_location(name, Path(path))
    if spec is None or spec.loader is None:
        raise ValueError("FIXTURE_MODULE_SPEC")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def fixtures(bundle, clock, state):
    from fixed_law_head_multimodal_optimizer_v1 import contract
    from unsmoothed_head_probability_bridge_v1.row import QuantizedRow
    from . import batch_fixtures
    root = Path(bundle) / "parent_source" / "qualification_design"
    row = load_exact("head_bridge_row_fixtures_v1", root / "bridge_fixtures_v1.py")
    point = load_exact("head_bridge_point_fixtures_v1", root / "point_fixtures_v1.py")
    cases = []
    for module, expected in ((row, ROW_IDS), (point, POINT_IDS), (batch_fixtures, BATCH_IDS)):
        clock.check()
        state["fixture_factory_attempts"] += 1
        values = module.cases()
        state["fixture_factory_returns"] += 1
        if type(values) is not tuple or tuple(c.name for c in values) != expected:
            raise ValueError("EXACT_FROZEN_CASE_SET")
        cases.extend(values)
    registry = {row.BridgeCase: "BridgeCase", point.PointCase: "PointCase",
        batch_fixtures.BatchCase: "BatchCase", QuantizedRow: "QuantizedRow",
        contract.Problem: "Problem", contract.Modality: "Modality",
        contract.JointLogLeaf: "JointLogLeaf", contract.ChanceNode: "ChanceNode",
        contract.PaidSupport: "PaidSupport"}
    return tuple(cases), (row, point, batch_fixtures), registry
