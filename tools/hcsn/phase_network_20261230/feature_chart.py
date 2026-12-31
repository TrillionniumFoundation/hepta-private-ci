"""Seven-coordinate interface for the complete coupled variational ODE."""

import importlib.util
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
_NETWORK_SPEC = importlib.util.spec_from_file_location("feature_chart_phase_network", HERE / "model.py")
NETWORK = importlib.util.module_from_spec(_NETWORK_SPEC)
_NETWORK_SPEC.loader.exec_module(NETWORK)
FEATURE_SOURCE = HERE.parent / "feature_gauge_20261230/gauge.py"
_FEATURE_SPEC = importlib.util.spec_from_file_location("phase_feature_coordinates", FEATURE_SOURCE)
FEATURE = importlib.util.module_from_spec(_FEATURE_SPEC)
_FEATURE_SPEC.loader.exec_module(FEATURE)
SELECTED = np.array([0, 1, 2, 3, 4, 5, 7])


class FeaturePhaseNetwork:
    """Insert the fixed coupon coordinate and pull back the actual ODE Jacobian.

    Both coordinate systems use the same fixed maturity. The insertion is a
    constant affine map, so the full parameter sensitivities select the same
    seven columns per layer. Input and initial-state sensitivities are retained.
    """

    def __init__(self, *, coupon_ref=6.39, **network_options):
        self.network = NETWORK.PhaseNetwork(**network_options)
        self.chart = FEATURE.FeatureChart(self.network.chart.m_ref, coupon_ref)

    def _expand(self, eta):
        theta = self.chart.to_theta(eta)
        eta = np.asarray(eta, dtype=float)
        if eta.shape != (2, 7):
            raise ValueError("Expected two layers with seven feature coordinates")
        expanded = np.empty((2, 8))
        expanded[:, SELECTED] = eta
        expanded[:, 6] = self.chart.coupon_ref * self.chart.m_ref
        if theta.shape != (2, 9):
            raise ValueError("Invalid canonical parameter shape")
        return expanded

    def _pullback_result(self, result):
        sensitivities = result.get("sensitivities")
        if sensitivities is not None:
            indices = np.r_[SELECTED, 8 + SELECTED, np.arange(16, sensitivities.shape[-1])]
            result["sensitivities"] = sensitivities[:, :, indices]
        if "gradient" in result:
            result["gradient"] = result["gradient"][:, SELECTED]
        return result

    def forward(self, eta, inputs, **options):
        return self._pullback_result(self.network.forward(self._expand(eta), inputs, **options))

    def loss(self, eta, inputs, target, **options):
        if np.iscomplexobj(target):
            raise ValueError("Targets must be real; complex values are not discarded")
        return self._pullback_result(self.network.loss(self._expand(eta), inputs, target, **options))
