"""Declared finite-time instances; the longer horizon is not a cycle theorem."""

import importlib.util
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location("phase_adjoint_cases_model", HERE / "model.py")
M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(M)
REFERENCE = HERE.parent / "phase_network_20261230/PERIODIC_TRAINING.json"
SCALES = M.FC.NETWORK.SCALES[M.FC.SELECTED]


def build_case(name, *, tolerance_factor=1.):
    options = {"rtol": 5e-11 * tolerance_factor, "atol": 5e-13 * tolerance_factor}
    if name == "short_nondefault_chart":
        adapter = M.FC.FeaturePhaseNetwork(maturity=.9, coupon_ref=7.1,
                                           segment_duration=.33, **options)
        eta = adapter.chart.from_theta(np.tile(M.FC.NETWORK.HX.BASE, (2, 1)))
        eta += SCALES * np.array([[.04, -.02, .03, -.02, .01, .03, .01],
                                 [-.03, .02, -.01, .03, -.02, .01, -.02]])
        return {"name": name, "adapter": adapter, "eta": eta,
                "inputs": np.array([.31, -.48, .62, -.17]),
                "initial": np.array([[.11, -.025], [-.09, .035]]),
                "target": np.array([[.12, .015], [-.08, .07], [.04, -.02], [.10, .03]]),
                "scope": "Nondefault fixed maturity/coupon, nonzero segment inputs and a hand-written target."}
    prior = json.loads(REFERENCE.read_text())
    if name not in ("original_period", "three_reference_periods"):
        raise ValueError("Unknown qualification case")
    adapter = M.FC.FeaturePhaseNetwork(segment_duration=prior["segment_duration"], **options)
    adapter.network.gains = np.array(prior["gains"])
    eta, initial = np.array(prior["baseline_eta"]), np.array(prior["initial_state"])
    if name == "original_period":
        inputs, target = np.array(prior["inputs"]), np.array(prior["target"])
        scope = "The saved single-reference-period instance, with the same initial state, gains, coordinates, input and target."
    else:
        inputs = np.array([.12, -.08, .04, -.10, .06, .09, -.05, .03, -.07, .11, -.04, .02])
        target = np.tile(np.array(prior["target"]), (3, 1))
        scope = "Three saved reference periods in duration, driven by twelve fixed inputs; no periodic-orbit claim for this forced trajectory."
    return {"name": name, "adapter": adapter, "eta": eta, "inputs": inputs,
            "initial": initial, "target": target, "scope": scope}
