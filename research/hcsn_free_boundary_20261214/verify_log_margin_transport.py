"""One finite transport certificate plus independent contact-coordinate checks."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys

import numpy as np
from scipy.integrate import solve_ivp

from log_margin_transport import certified_toy, rational, transport32

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[1] / "tools/hcsn/native_contact_20261213/tensor_kernel.py"
sys.path.insert(0, str(KERNEL.parent))

EXPECTED_KERNEL = "46299907b5e98541b8763048ef8c10fcb6e50cbe32c8e4f6444c1ba9ddc3b8d3"
BASE = [.08, .02, .27, 6.39, 61.68, .23, .035, 1.]
BUDGET = {"gradient_abs": 1e-10, "finest_coordinate_error": 5e-8,
          "omitted_boundary_drift_minimum_gap": 1e-4}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def coordinate_gradients():
    import torch
    from tensor_kernel import _model, _channels, asset_values
    old = torch.tensor(BASE, dtype=torch.float64, requires_grad=True)
    new = old.detach().clone()
    new[6] += .0001
    new.requires_grad_(True)
    before, after = _model(old), _model(new)
    assets = before[0].detach()*np.exp(.02)
    initial = torch.log(assets/before[0])
    final = initial+torch.log(before[0])-torch.log(after[0])
    weight = assets.new_tensor([.3, 1.])
    moved = _channels(after, final)[2:]
    old_grad, new_grad = torch.autograd.grad((moved*weight).sum(), (old, new), retain_graph=True)
    direct = asset_values(new, assets)[2:]
    direct_grad = torch.autograd.grad((direct*weight).sum(), new, retain_graph=True)[0]
    fixed_margin = torch.log(assets/after[0]).detach().requires_grad_(True)
    fixed = (_channels(after, fixed_margin)[2:]*weight).sum()
    fixed_grad, state_grad = torch.autograd.grad(fixed, (new, fixed_margin), retain_graph=True)
    boundary_grad = torch.autograd.grad(after[0], new)[0]
    chained = fixed_grad-state_grad*boundary_grad/after[0].detach()
    metrics = {
        "old_encoding_parameter_gradient_abs": float(old_grad.abs().max()),
        "transport_vs_fixedV_value_abs": float((moved-direct).detach().abs().max()),
        "transport_vs_fixedV_gradient_abs": float((new_grad-direct_grad).abs().max()),
        "complete_chain_vs_fixedV_gradient_abs": float((chained-direct_grad).abs().max()),
        "fixedx_vs_fixedV_gradient_norm": float(torch.linalg.vector_norm(fixed_grad-direct_grad)),
        "final_margin": float(final.detach()),
    }
    assert all(metrics[k] <= BUDGET["gradient_abs"] for k in metrics if k.endswith("abs"))
    assert metrics["fixedx_vs_fixedV_gradient_norm"] > .001
    return metrics


def coordinate_flows():
    import torch
    from tensor_kernel import _model, _channels
    model = _model(torch.tensor(BASE, dtype=torch.float64))
    duration, beta = .5, .004
    def velocity(x, recovery):
        with torch.no_grad():
            call, risk = _channels(model, torch.tensor(x, dtype=torch.float64))[2:].tolist()
        restoring = 1+.25*call/(1+call)
        return np.array([-restoring*(x-.05)-1.62*risk+recovery,
                         .03*(1.62*risk-recovery)], dtype=np.float64)
    def physical(t, state):
        return velocity(state[0]-beta*t*t, state[1])
    def relative(t, state):
        return velocity(*state)-np.array([2*beta*t, 0.])
    def frozen(t, state):
        return velocity(*state)
    initial = np.array([.01, 0.], dtype=np.float64)
    reference = solve_ivp(physical, (0., duration), initial, method="DOP853",
                          rtol=2e-11, atol=2e-13, dense_output=True)
    assert reference.success
    def rk4(rhs, steps):
        dt, state = duration/steps, initial.copy()
        values = [state.copy()]
        for n in range(steps):
            t = n*dt
            k1 = rhs(t, state)
            k2 = rhs(t+dt/2, state+dt*k1/2)
            k3 = rhs(t+dt/2, state+dt*k2/2)
            k4 = rhs(t+dt, state+dt*k3)
            state = state+dt*(k1+2*k2+2*k3+k4)/6
            values.append(state.copy())
        return np.stack(values)
    refinements = []
    for steps in (16, 32, 64):
        times = np.linspace(0., duration, steps+1)
        exactish = reference.sol(times).T
        exactish[:, 0] -= beta*times**2
        relative_values = rk4(relative, steps)
        absolute_values = rk4(physical, steps)
        absolute_values[:, 0] -= beta*times**2
        refinements.append({"steps": steps,
                            "relative_vs_DOP853_abs": float(np.max(np.abs(relative_values-exactish))),
                            "physical_vs_relative_RK4_abs": float(np.max(np.abs(absolute_values-relative_values)))})
    omitted_gap = float(abs(rk4(frozen, 64)[-1, 0]-relative_values[-1, 0]))
    assert refinements[-1]["relative_vs_DOP853_abs"] < BUDGET["finest_coordinate_error"]
    assert refinements[-1]["physical_vs_relative_RK4_abs"] < BUDGET["finest_coordinate_error"]
    assert omitted_gap > BUDGET["omitted_boundary_drift_minimum_gap"]
    return {"time_interval": [0., duration], "log_boundary_quadratic_coefficient": beta,
            "refinements": refinements, "omitted_boundary_drift_endpoint_gap": omitted_gap,
            "observed_margin_range": [float(relative_values[:, 0].min()), float(relative_values[:, 0].max())],
            "crossed_zero_in_computed_trajectory": bool(relative_values[:, 0].min() < 0 < relative_values[:, 0].max()),
            "scope": "CPU FP64 numerical coordinate evidence; DOP853 is not a certified exact solution",
            "global_trajectory_or_event_certificate": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--toy-only", action="store_true")
    args = parser.parse_args()
    assert digest(KERNEL) == EXPECTED_KERNEL
    state, common = np.float32(1e-12), np.float32(.001)
    stable, rounding = transport32(state, common, common)
    sequential = np.subtract(np.add(state, common, dtype=np.float32), common, dtype=np.float32)
    assert rational(stable) == rational(state) and rounding == 0 and sequential == 0
    result = {
        "status": "pass_toy_only_contact_unexecuted" if args.toy_only else "pass",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "runtime": {"python": platform.python_version(), "numpy": np.__version__, "device": "cpu"},
        "source_sha256": {name: digest(HERE/name) for name in
                          ("log_margin_transport.py", "verify_log_margin_transport.py", "LOG_MARGIN_PROTOCOL_ZH.md")},
        "kernel_sha256": digest(KERNEL), "budgets": BUDGET,
        "common_increment_cancellation": {"stored_x": float(state), "net_first_result": float(stable),
                                          "sequential_result": float(sequential)},
        "certified_quadratic_toys": [certified_toy(False), certified_toy(True)],
    }
    if not args.toy_only:
        import torch
        result["runtime"]["torch"] = torch.__version__
        result["static_reencoding_gradients"] = coordinate_gradients()
        result["contact_coordinate_flow"] = coordinate_flows()
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
