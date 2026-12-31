"""One fixed R11 financial basis construction; no fitting or kernel editing.

Stored binary64 outputs define deterministic readout coefficients. They are
not an exact financial-pricing error enclosure or the new network's true risk.
"""
import hashlib
import importlib.util
from pathlib import Path

import numpy as np

KERNEL_PATH = Path(__file__).resolve().parents[1] / "calibrated_operator_r11_20261031/numerics/kernel.py"
KERNEL_SHA256 = "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6"
PARAMETERS = (0.08, 0.02, 0.23, 0.6, 0.27, 0.01, 1., 6.39, 61.68)
LOG_DISTANCES = (0.125, 0.5)
COUNT_NAMES = ("financial_basis_build_calls", "financial_basis_build_completed",
               "financial_kernel_import_calls", "financial_kernel_import_completed",
               "financial_FullHX_calls", "financial_FullHX_completed",
               "financial_equity_calls", "financial_equity_completed",
               "financial_first_hit_calls", "financial_first_hit_completed")


def build_basis(counts=None):
    counts = {} if counts is None else counts
    for name in COUNT_NAMES:
        counts.setdefault(name, 0)
    counts["financial_basis_build_calls"] += 1
    raw = KERNEL_PATH.read_bytes()
    if hashlib.sha256(raw).hexdigest() != KERNEL_SHA256:
        raise ValueError("frozen R11 source identity mismatch")
    counts["financial_kernel_import_calls"] += 1
    spec = importlib.util.spec_from_file_location("hcsn_closed_loop_fixed_r11", KERNEL_PATH)
    kernel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kernel)
    counts["financial_kernel_import_completed"] += 1
    if not np.array_equal(kernel.BASE, np.asarray(PARAMETERS)):
        raise ValueError("declared financial parameters differ from frozen R11 BASE")
    theta = [kernel.Dual(x, np.zeros(1, dtype=np.float64)) for x in PARAMETERS]
    counts["financial_FullHX_calls"] += 1
    financial = kernel.FullHX(theta)
    counts["financial_FullHX_completed"] += 1
    boundary = float(financial.b.v)
    if not np.isfinite(boundary) or boundary <= 0:
        raise ArithmeticError("invalid fixed financial boundary")
    equities, risks, calls = [], [], []
    for distance in LOG_DISTANCES:
        x = kernel.Dual(distance, np.zeros(1, dtype=np.float64))
        counts["financial_equity_calls"] += 1
        equity = float(financial.equity(x).v)
        counts["financial_equity_completed"] += 1
        counts["financial_first_hit_calls"] += 1
        risk = float(financial.first_hit(x, financial.m)[0].v)
        counts["financial_first_hit_completed"] += 1
        if not np.isfinite(equity) or equity < 0 or not np.isfinite(risk) or not 0 <= risk <= 1:
            raise ArithmeticError("fixed financial outputs violate the readout domain")
        equities.append(equity)
        risks.append(risk)
        calls.append(equity/(boundary+equity))
    c = np.asarray([[calls[0], risks[0]], [calls[1], risks[1]], [0., 1.]], dtype=np.float64)
    if not np.isfinite(c).all() or np.min(c) < 0 or np.max(c) > 1:
        raise ArithmeticError("invalid stored readout; no clipping is performed")
    record = {"kernel_sha256": KERNEL_SHA256, "financial_parameters": list(PARAMETERS),
              "log_distances": list(LOG_DISTANCES), "boundary": boundary,
              "equity": equities, "first_hit_F": risks,
              "call_normalization": "E/(boundary+E)", "readout": c.tolist(),
              "readout_hex": [[float(x).hex() for x in row] for row in c],
              "readout_raw_array_sha256": hashlib.sha256(c.tobytes()).hexdigest(),
              "recovery_readout": [0., 1.], "log_margin_readout": [0.125, 0.5, 0.],
              "scope": "stored-number fixed R11 features; no pricing envelope, fit or new closed-loop risk claim"}
    counts["financial_basis_build_completed"] += 1
    return c, record
