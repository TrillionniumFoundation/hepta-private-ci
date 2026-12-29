"""Actual forward, full-adjoint, finite-difference and multi-layer checks."""
import argparse
import json
import traceback
import torch
from tools.hcsn.direct_stem_20261227.upstream.config import HCSNConfig
from tools.hcsn.direct_stem_20261227.upstream.model import (
    HCSNStem, affine_coefficients, renewal_scan as reference_scan,
)
from .evidence import Evidence, PROTOCOL
from .scan import KEYS, renewal_scan
from .stem import LinearWorkStem


def flatten(items):
    return torch.cat([x.reshape(-1) for x in items])


def dispatch(values, mode):
    coefficients = dict(zip(KEYS, values[:5]))
    if mode in ("sequential", "parallel"):
        return reference_scan(coefficients, values[5:], mode)
    return renewal_scan(coefficients, values[5:], mode)


def qualify(evidence, device):
    p = evidence.report["protocol"]
    generator = torch.Generator().manual_seed(p["seed"])

    def random(shape, dtype):
        return torch.randn(shape, generator=generator, dtype=dtype).to(device)

    for dtype_name in p["qualification_dtypes"]:
        dtype = getattr(torch, dtype_name)
        atol, rtol = p["absolute_tolerance"][dtype_name], p["relative_tolerance"][dtype_name]
        for shape in p["qualification_shapes"]:
            batch, time, width = shape
            # All coefficient sequences are deliberately noncontiguous.
            base = [random((batch, width, time), dtype).transpose(1, 2) for _ in KEYS]
            base = [.4 + .5 * base[0].sigmoid(), .05 * base[1], .05 * base[2],
                    .3 + .6 * base[3].sigmoid(), .05 * base[4]]
            base += [random((batch, width), dtype) for _ in range(2)]
            weights = [random(shape, dtype) for _ in range(2)]
            results = {}
            for mode in ("sequential", "parallel", "tree", "manual"):
                values = [v.detach().clone().requires_grad_() for v in base]
                outputs = dispatch(values, mode)
                loss = sum((w * z).sum() + .1 * z.square().sum()
                           for w, z in zip(weights, outputs))
                gradients = torch.autograd.grad(loss, values)
                results[mode] = (flatten(outputs), flatten(gradients))
            for mode in ("parallel", "tree", "manual"):
                key = f"{dtype_name}_{batch}_{time}_{width}_{mode}"
                for index, suffix in enumerate(("states", "all_seven_gradients")):
                    evidence.compare(key + "_" + suffix, results[mode][index],
                                     results["sequential"][index], atol, rtol)

    dtype = torch.float64
    shape = (2, 19, 7)
    drive, time = random(shape, dtype), random(shape, dtype)
    initial = [random((2, 7), dtype).sigmoid() for _ in range(2)]
    weights = [random(shape, dtype) for _ in range(2)]
    physical = {}
    for mode in ("sequential", "manual"):
        values = [v.clone().requires_grad_() for v in (drive, time, *initial)]
        q = affine_coefficients(*values[:2], .05, 1.)
        f = reference_scan if mode == "sequential" else renewal_scan
        states = f(q, values[2:], mode)
        gradients = torch.autograd.grad(sum((s * w).sum() for s, w in zip(states, weights)), values)
        physical[mode] = flatten(gradients)
    evidence.compare("physical_channel_and_initial_gradients", physical["manual"],
                     physical["sequential"], 2e-11, 2e-10)

    base = [v.detach() for v in (drive, time, *initial)]
    direction = [random(v.shape, dtype) for v in base]
    length = flatten(direction).norm()
    direction = [v / length for v in direction]
    epsilon = p["finite_difference"]["epsilon"]
    losses = []
    for sign in (-1, 1):
        perturbed = [v + sign * epsilon * d for v, d in zip(base, direction)]
        q = affine_coefficients(*perturbed[:2], .05, 1.)
        states = reference_scan(q, perturbed[2:])
        losses.append(sum((s * w).sum() for s, w in zip(states, weights)))
    numerical = (losses[1] - losses[0]) / (2 * epsilon)
    analytic = (physical["manual"] * flatten(direction)).sum()
    evidence.compare("physical_directional_finite_difference", analytic.reshape(1),
                     numerical.reshape(1), p["finite_difference"]["absolute_tolerance"],
                     p["finite_difference"]["relative_tolerance"])

    spec = p["stem"]
    config = HCSNConfig(width=spec["width"], layers=spec["layers"],
                        input_dim=spec["input_dim"], heads={"activity": {"dim": spec["head_dim"], "kind": "ce"}})
    torch.manual_seed(p["seed"])
    baseline = HCSNStem(config, device=device, dtype=dtype)
    candidate = LinearWorkStem(config, device=device, dtype=dtype)
    candidate.load_state_dict(baseline.state_dict())
    inputs = random((spec["batch"], spec["time"], spec["input_dim"]), dtype)
    targets = random((spec["batch"], spec["time"], spec["head_dim"]), dtype)
    results = {}
    for label, model in (("sequential", baseline), ("manual", candidate)):
        x = inputs.clone().requires_grad_()
        result = model(x)
        objective = (result["heads"]["activity"] - targets).square().mean()
        objective = objective + .01 * result["hidden"].square().mean()
        objective = objective + .001 * sum(v.square().mean() for s in result["state"] for v in s)
        parameters = [x] + list(model.parameters())
        gradients = torch.autograd.grad(objective, parameters)
        outputs = [result["hidden"], result["heads"]["activity"]] + [v for s in result["state"] for v in s]
        results[label] = flatten(outputs), flatten(gradients)
    for index, label in enumerate(("complete_stem_outputs", "complete_stem_input_and_parameter_gradients")):
        evidence.compare(label, results["manual"][index], results["sequential"][index], 2e-11, 2e-10)

    with torch.no_grad():
        whole = candidate(inputs)
        state = None
        hidden, head = [], []
        for begin, end in ((0, 13), (13, 40), (40, spec["time"])):
            piece = candidate(inputs[:, begin:end], state)
            state = piece["state"]
            hidden.append(piece["hidden"])
            head.append(piece["heads"]["activity"])
        actual = flatten([torch.cat(hidden, 1), torch.cat(head, 1)] + [v for s in state for v in s])
        expected = flatten([whole["hidden"], whole["heads"]["activity"]] + [v for s in whole["state"] for v in s])
        evidence.compare("chunked_stem_continuation", actual, expected, 2e-11, 2e-10)

    # Unused output gradients are legitimately None; each separate loss must work.
    q = affine_coefficients(drive, time, .05, 1.)
    for used in (0, 1):
        outcomes = {}
        for mode in ("sequential", "manual"):
            values = [q[k].detach().requires_grad_() for k in KEYS]
            values += [v.detach().requires_grad_() for v in initial]
            outputs = dispatch(values, mode)
            grad = torch.autograd.grad(outputs[used].sum(), values, allow_unused=True)
            outcomes[mode] = flatten([torch.zeros_like(v) if g is None else g for v, g in zip(values, grad)])
        evidence.compare(f"one_output_{used}_adjoint", outcomes["manual"], outcomes["sequential"], 2e-11, 2e-10)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32 = False
    evidence = Evidence(args.output, args.device)
    error = None
    try:
        qualify(evidence, args.device)
    except Exception:
        error = traceback.format_exc()
    passed = evidence.finish(error)
    print(json.dumps({"status": evidence.report["status"], "checks": len(evidence.report["checks"]),
                      "failed": [x["name"] for x in evidence.report["checks"] if not x["passed"]], "error": error}))
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
