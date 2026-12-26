"""Frozen synthetic qualification and cost only; no optimizer or real labels."""
import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from smooth_receiver import SmoothNoisyFlow, project_c1
from causal_network import base_module
from vectorized_torch_smooth import TorchSmoothFlow
from speech_models import make_model

THETA = np.array([.5, .7, .0004, 2.], dtype=np.float64)
TABLE = ROOT/"reference/liquidity_field_table_v1.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compare(actual, expected, absolute, relative=0.):
    a, b = np.asarray(actual, dtype=float), np.asarray(expected, dtype=float)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("finite matching qualification arrays required")
    difference, budget = np.abs(a-b), absolute+relative*np.abs(b)
    return {"pass": bool(np.all(difference <= budget)), "max_absolute_error": float(difference.max()),
            "maximum_budget_fraction": float(np.max(difference/budget))}


class NumpyReference(SmoothNoisyFlow):
    def __init__(self, weights, mode):
        super().__init__(2*np.asarray(weights, dtype=np.float64))
        self.mode = mode
        z = np.array([.1], dtype=np.float64)
        prepared = self.base.boundary(z, THETA[:3])[0]
        values = base_module.field.channels_numpy(prepared, np.array([.05]))[0]
        self.k0, self.r0 = 1+.25*values[1]/(1+values[1]), values[2]
        epsilon = 1e-28
        self.rx = float(base_module.field.channels_numpy(prepared, np.array([.05+epsilon*1j]))[0, 2].imag/epsilon)
        perturbed = self.base.boundary(z.astype(complex)+epsilon*1j, THETA[:3])[0]
        self.rz = float(base_module.field.channels_numpy(perturbed, np.array([.05]))[0, 2].imag/epsilon)

    def rhs(self, state, theta, drive=0.):
        if self.mode == "financial":
            return super().rhs(state, theta, drive)
        state, theta = self.validate(state, theta)
        x, h, z, w = (state[..., index::4] for index in range(4))
        risk = self.r0+self.rx*(x-.05)+self.rz*(z-.1)
        if not np.isfinite(risk).all() or np.any(risk < 0) or np.any(risk > 1):
            raise ValueError("linearized reference risk left the declared admission interval")
        bz = self.base.boundary(z, theta[:3])[1]
        _, received, decoded = self.wire(state, theta)
        dz = .7*(2*x-z)
        dx = -self.k0*(x-.05)-1.62*risk+h+drive+.5*(decoded@self.graph.T)-bz*dz+base_module.restoring(x)
        return np.stack((dx, .03*(1.62*risk-h), dz, 1.4*(received-w)), -1).reshape(state.shape)


def numpy_rollout(physical, weights, drive, steps, mode):
    cells = physical.shape[1]
    flow = NumpyReference(weights, mode)
    flat = physical.reshape(len(physical), 4*cells).copy()
    flat[..., 0::4] -= flow.base.boundary(flat[..., 2::4], THETA[:3])[0]["b"]
    for _ in range(steps):
        flat = flow.step(flat, THETA, drive=drive)[0]
    observed = flat.copy()
    observed[..., 0::4] += flow.base.boundary(flat[..., 2::4], THETA[:3])[0]["b"]
    observed = observed.reshape(physical.shape)
    target, scales = np.array([0., .1, 0., 0.]), np.array([1., .3, .2, .1])
    loss = float(.5*np.sum(scales*(observed-target)**2)/len(physical))
    return flat.reshape(physical.shape), observed, loss


def torch_rollout(flow, physical, weights, drive, steps):
    state = flow.from_physical(physical)
    for _ in range(steps):
        state = flow.step(state, weights, drive)
    observed = flow.as_physical(state)
    target, scales = physical.new_tensor([0., .1, 0., 0.]), physical.new_tensor([1., .3, .2, .1])
    loss = .5*(scales*(observed-target).square()).sum()/len(physical)
    return state, observed, loss


def qualify_case(case, mode, protocol):
    began = time.perf_counter()
    margin, weights, drive = [np.array(case[key], dtype=np.float64) for key in ("margin_state", "weights", "drive")]
    cells, steps = margin.shape[1], case["steps"]
    reference = NumpyReference(weights, mode)
    physical = margin.copy()
    physical[..., 0] += reference.base.boundary(margin[..., 2], THETA[:3])[0]["b"]
    expected_state, expected_observed, expected_loss = numpy_rollout(physical, weights, drive, steps, mode)
    flow = TorchSmoothFlow(TABLE, mode)
    tensors = [torch.tensor(value, dtype=torch.float64, requires_grad=True) for value in (physical, weights, drive)]
    state, observed, loss = torch_rollout(flow, *tensors, steps)
    gradients = torch.autograd.grad(loss, tensors)
    value_tolerance = protocol["value_absolute_tolerance"]
    checks = {"actual_ssprk_state": compare(state.detach().numpy(), expected_state, value_tolerance),
              "physical_observation": compare(observed.detach().numpy(), expected_observed, value_tolerance),
              "scalar_loss": compare(float(loss.detach()), expected_loss, value_tolerance)}
    gradient_records = {}
    for label, index in (("initial_physical", 0), ("full_physical_W", 1), ("drive", 2)):
        base = [physical, weights, drive]
        estimate = np.empty_like(base[index])
        for coordinate in np.ndindex(base[index].shape):
            upper, lower = [x.copy() for x in base], [x.copy() for x in base]
            upper[index][coordinate] += protocol["finite_difference_step"]
            lower[index][coordinate] -= protocol["finite_difference_step"]
            estimate[coordinate] = (numpy_rollout(*upper, steps, mode)[2]-numpy_rollout(*lower, steps, mode)[2])/(2*protocol["finite_difference_step"])
        actual = gradients[index].detach().numpy()
        checks[label] = compare(actual, estimate, protocol["gradient_absolute_tolerance"], protocol["gradient_relative_tolerance"])
        gradient_records[label] = {"torch": actual.tolist(), "numpy_complete_primal_central": estimate.tolist()}
    diagnostics = flow.diagnostics(require_valid=True)
    return {"name": case["name"], "mode": mode, "pass": all(row["pass"] for row in checks.values()),
            "checks": checks, "expected_state": expected_state.tolist(), "actual_state": state.detach().tolist(),
            "expected_loss": expected_loss, "actual_loss": float(loss.detach()), "gradients": gradient_records,
            "diagnostics": diagnostics, "seconds": time.perf_counter()-began}


def receiver_check(protocol):
    flow = TorchSmoothFlow(TABLE)
    ref = NumpyReference(np.zeros((1, 1)), "financial")
    lower, upper = [float(ref.boundary_differentials(np.array([z]), THETA)[0][0]) for z in (-2., .6)]
    width = .001*(upper-lower)
    values = np.array([lower-10, lower, lower+width/2, lower+width, (lower+upper)/2,
                       upper-width, upper-width/2, upper, upper+10])
    projected, slope, _ = project_c1(values, lower, upper)
    expected, expected_p, _ = ref.inverse_smooth(projected, np.array(.0004))
    p = torch.tensor(projected, dtype=torch.float64, requires_grad=True)
    custom, plain = flow.inverse_custom(p), flow.inverse_plain(p)
    dc = torch.autograd.grad(custom.sum(), p)[0]
    dp = torch.autograd.grad(plain.sum(), p)[0]
    y = torch.tensor(values, dtype=torch.float64, requires_grad=True)
    c = flow._constants(y)
    py = flow._project(y, c["lower"], c["upper"])
    dpy = torch.autograd.grad(py.sum(), y)[0]
    tolerance = protocol["inverse_gradient_absolute_tolerance"]
    checks = {"custom_value_vs_numpy_actual_six": compare(custom.detach().numpy(), expected, 2e-12),
              "plain_value_vs_numpy_actual_six": compare(plain.detach().numpy(), expected, 2e-12),
              "custom_vs_plain_first_gradient": compare(dc.detach().numpy(), dp.detach().numpy(), tolerance),
              "custom_vs_numpy_actual_first_gradient": compare(dc.detach().numpy(), expected_p, tolerance),
              "projection_value": compare(py.detach().numpy(), projected, 2e-12),
              "projection_C1_gradient": compare(dpy.detach().numpy(), slope, 2e-12)}
    return {"pass": all(row["pass"] for row in checks.values()), "checks": checks,
            "projected": projected.tolist(), "custom_first_gradient": dc.tolist(),
            "native_first_gradient": dp.tolist(), "numpy_first_gradient": expected_p.tolist(),
            "higher_order_gradient_support": False}


def anchor_and_edges(protocol):
    weights = torch.tensor([[.12, -.06], [.04, .08]], dtype=torch.float64)
    drive = torch.tensor([[.02, -.03]], dtype=torch.float64)
    full, linear = TorchSmoothFlow(TABLE), TorchSmoothFlow(TABLE, "linearized")
    initial = full.initial_state(1, 2).requires_grad_()
    f = full.rhs(initial, weights, drive)
    g = linear.rhs(initial, weights, drive)
    jf = torch.autograd.functional.jacobian(lambda y: full.rhs(y, weights, drive), initial)
    jg = torch.autograd.functional.jacobian(lambda y: linear.rhs(y, weights, drive), initial)
    anchor = {"rhs": compare(f.detach().numpy(), g.detach().numpy(), 2e-12),
              "complete_state_jacobian": compare(jf.detach().numpy(), jg.detach().numpy(), 2e-11)}
    margin = np.array([0., .4, -2., -1.8, .2, .8, .6, .45])
    reference = NumpyReference(weights.numpy(), "financial")
    expected, actual_a, _, _ = reference.step(margin, THETA, drive=drive.numpy()[0], derivatives=True)
    test = torch.tensor(margin.reshape(1, 2, 4), requires_grad=True)
    flow = TorchSmoothFlow(TABLE)
    observed = flow.step(test, weights, drive)
    jacobian = torch.autograd.functional.jacobian(lambda y: flow.step(y, weights, drive), test).reshape(8, 8)
    edge = {"state": compare(observed.detach().numpy().ravel(), expected, 2e-12),
            "initial_margin_jacobian": compare(jacobian.detach().numpy(), actual_a, 2e-10)}
    return {"pass": all(item["pass"] for item in list(anchor.values())+list(edge.values())),
            "anchor_financial_linearized": anchor, "contact_and_projection_endpoint_case": edge,
            "edge_guard": flow.diagnostics(require_valid=True)}


def benchmark(mode, spec):
    began = time.perf_counter()
    flow = TorchSmoothFlow(TABLE, mode)
    generator = torch.Generator().manual_seed(spec["seed"])
    base = flow.initial_physical(spec["batch"], spec["cells"])
    weights = .3*torch.tanh(torch.randn(spec["cells"], spec["cells"], generator=generator, dtype=torch.float64))/spec["cells"]
    drives = .04*torch.tanh(torch.randn(spec["batch"], spec["frames"], spec["cells"], generator=generator, dtype=torch.float64))
    records = []
    for repetition in range(spec["warmups"]+spec["repeats"]):
        flow.reset_diagnostics()
        start = time.perf_counter()
        initial, w, d = [value.detach().clone().requires_grad_() for value in (base, weights, drives)]
        state = flow.from_physical(initial)
        observations = []
        for frame in range(spec["frames"]):
            for _ in range(spec["substeps"]):
                state = flow.step(state, w, d[:, frame])
            observations.append(flow.as_physical(state))
        final = torch.stack(observations, dim=1)
        loss = final.square().mean()
        gradients = torch.autograd.grad(loss, (initial, w, d))
        if not all(torch.isfinite(gradient).all().item() for gradient in gradients):
            raise ValueError("nonfinite benchmark gradient")
        guard = flow.diagnostics(require_valid=True)
        records.append({"warmup": repetition < spec["warmups"], "seconds": time.perf_counter()-start,
                        "loss": float(loss.detach()), "gradient_norms": [float(g.norm()) for g in gradients],
                        "diagnostics": guard, "process_peak_rss_bytes_cumulative": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024})
        del initial, w, d, state, final, loss, gradients, observations
        gc.collect()
    return {"mode": mode, "pass": True, "specification": spec, "runs": records,
            "total_seconds": time.perf_counter()-began, "optimizer_updates": 0,
            "scope": "Complete actual96-step forward, first backward, physical chains, all-stage guards and finite-gradient checks; no training or classification quality."}


def model_check(protocol):
    rows = []
    for name, expected in protocol["parameter_counts"].items():
        torch.manual_seed(protocol["dummy_model_seed"])
        model = make_model(name, TABLE, protocol["benchmark"]["substeps"]).to(dtype=torch.float64)
        features = torch.randn(2, 6, 16, dtype=torch.float64, requires_grad=True)
        outputs, _ = model(features)
        outputs.square().mean().backward()
        parameters = list(model.parameters())
        count = sum(parameter.numel() for parameter in parameters)
        valid = (count == expected and torch.isfinite(outputs).all().item()
                 and torch.isfinite(features.grad).all().item()
                 and all(p.grad is not None and torch.isfinite(p.grad).all().item() for p in parameters))
        rows.append({"name": name, "parameters": count, "expected": expected, "pass": bool(valid),
                     "guard": model.validate_execution(), "optimizer_updates": 0})
        del model, features, outputs, parameters
        gc.collect()
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(args.protocol.read_text())
    for path, digest in protocol["source_sha256"].items():
        if sha(ROOT/path) != digest:
            raise ValueError("frozen qualification source mismatch: "+path)
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    began, partial = time.perf_counter(), {}
    def checkpoint(name, value):
        partial[name] = value
        with (args.output_dir/"progress.jsonl").open("a") as stream:
            stream.write(json.dumps({"name": name, "value": value}, allow_nan=False)+"\n")
            stream.flush()
        print(json.dumps({"completed": name, "seconds": time.perf_counter()-began}), flush=True)
        if time.perf_counter()-began > protocol["cooperative_seconds"]:
            raise TimeoutError("frozen synthetic qualification budget")
    try:
        checkpoint("receiver", receiver_check(protocol))
        checkpoint("anchor_and_edges", anchor_and_edges(protocol))
        cases = []
        for case in protocol["cases"]:
            for mode in case["modes"]:
                row = qualify_case(case, mode, protocol)
                cases.append(row)
                checkpoint(case["name"]+"_"+mode, row)
        checkpoint("model_blocks", model_check(protocol))
        for mode in ("financial", "linearized"):
            checkpoint("benchmark_"+mode, benchmark(mode, protocol["benchmark"]))
        checks = {"receiver": partial["receiver"]["pass"], "anchor_and_edges": partial["anchor_and_edges"]["pass"],
                  "all_full_gradients": all(row["pass"] for row in cases),
                  "all_model_blocks": all(row["pass"] for row in partial["model_blocks"]),
                  "both_benchmarks": all(partial["benchmark_"+mode]["pass"] for mode in ("financial", "linearized"))}
        result = {"pass": all(checks.values()), "complete": True, "checks": checks, "results": partial}
    except Exception as error:
        result = {"pass": False, "complete": False, "error_type": type(error).__name__,
                  "error": str(error), "traceback": traceback.format_exc(), "partial": partial}
    result.update(schema="hcsn-vectorized-torch-smooth-qualification-v1", protocol_sha256=sha(args.protocol),
                  source_sha256=protocol["source_sha256"], seconds=time.perf_counter()-began,
                  process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                  runtime={"python": platform.python_version(), "numpy": np.__version__, "torch": torch.__version__,
                           "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads()},
                  optimizer_updates=0, real_dataset_opened=False,
                  scope="Synthetic actual-operator qualification and cost, not training quality or model superiority.")
    with (args.output_dir/"summary.json").open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key: result.get(key) for key in ("pass", "complete", "checks", "seconds", "error")}), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
