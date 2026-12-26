"""Cross-check the hard oracle, rootwise probabilities and full content derivatives."""

import json

import adjoint
import numpy as np
import recursive_value as rv
import torch
from build_inputs import batch, fit
from losses import continuous
from process import Process
from verify_training import fixture

import flow


def check():
    torch.set_num_threads(1)
    raw = fixture(48)
    raw["actor"][:3] = raw["actor"][6]
    law = rv.history(raw, rv.thresholds(raw))
    b = batch(raw, fit(raw), "A")
    model = Process("H", 17)
    u, _ = adjoint.forward_table(model, b)
    hard = rv.estimate(law, u)
    ref, plan = rv.solve(hard)
    _, r = rv.adjoint(law, hard, plan)
    w, test = flow.apply(law, u, 0.0, 0.0)
    np.testing.assert_allclose(w, r, atol=1e-14, rtol=1e-12)
    if abs(test["soft"] - ref) > 1e-12:
        raise ArithmeticError("hard policy")
    rng = np.random.default_rng(777)
    oracle = []
    for _ in range(25):
        case = rng.uniform(-0.06, 0.23, u.shape)
        t = rv.estimate(law, case)
        value, plan = rv.solve(t)
        _, a = rv.adjoint(law, t, plan)
        b0, report = flow.apply(law, case, 0.0, 0.0)
        np.testing.assert_allclose(a, b0, atol=1e-14, rtol=1e-12)
        oracle.append(abs(value - report["soft"]))
    assert max(oracle) < 1e-12
    result = {}

    def flatten():
        return torch.cat([v.grad.flatten() for v in model.parameters()])

    for mode, (temperature, floor) in flow.MODES.items():
        weights, report = flow.apply(law, u, temperature, floor)
        model.zero_grad(set_to_none=True)
        active = adjoint.replay(model, b, "E", weights, u, chunk=17)
        reverse = flatten()
        model.zero_grad(set_to_none=True)
        ut, _ = continuous(model, b)
        ut.retain_grad()
        scalar = flow.direct(law, ut, temperature, floor)
        (-scalar).backward()
        dense = flatten()
        gap = float((dense - reverse).abs().max())
        weightgap = float((torch.from_numpy(weights) + ut.grad).abs().max())
        if (
            gap > 1e-13
            or weightgap > 1e-13
            or abs(float(scalar.detach()) - report["soft"]) > 1e-13
            or active["states_by_path"] != [len(u)] * 5
            or (dense.abs().max() == 0)
        ):
            raise ArithmeticError("adjoint")
        result[mode] = {
            "dense_max": float(dense.abs().max()),
            "gap": gap,
            "weight_gap": weightgap,
            "supplement": report,
            "replay": active["replay_deviation"],
        }
    return {"hard": max(oracle), "oracle_checks": len(oracle), "results": result}


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, indent=2, allow_nan=False))
