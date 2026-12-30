"""Small source-oracle and end-to-end graph qualification; no corpus training."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import torch
from torch.nn import functional as F

from model import IntegratedHX, PINS, ROOT, load_source, opposed_flow


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("qualification evidence must not be overwritten")
    started = time.perf_counter()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(30300)
    model = IntegratedHX(width=3)
    source = load_source("hx")
    opposed = load_source("opposed")
    bank = load_source("memory").from_tolerance(1e-5)
    rows = []

    def check(name, error, tolerance, **details):
        rows.append(dict(name=name, max_abs=float(error), tolerance=tolerance,
                         passed=bool(np.isfinite(error) and error <= tolerance), **details))

    grid = np.unique(np.r_[np.geomspace(.005, 1., 33), np.linspace(.005, 1., 33)])
    x = torch.tensor(grid, requires_grad=True)
    observed = model.hx(x)
    references = [source.features(source.kernel.BASE, float(v)) for v in grid]
    expected = np.stack([item["channels"] for item in references])
    expected_j = np.stack([item["channel_jacobian"][:, -1] for item in references])
    derivatives = torch.stack([torch.autograd.grad(observed[:, j].sum(), x,
        retain_graph=True)[0] for j in range(3)], dim=-1)
    check("full_hx_channels", np.max(np.abs(observed.detach().numpy()-expected)), 1e-10, points=len(grid))
    check("full_hx_distance_derivatives", np.max(np.abs(derivatives.detach().numpy()-expected_j)), 2e-9)
    check("channel_order", max(0., float((-observed).max().detach()),
        float((observed-1).max().detach()), float((observed[:, 1]-observed[:, 2]).max().detach())), 1e-13)

    rng = np.random.default_rng(30300)
    channel_array = rng.uniform(.01, .99, (1, 17, 3, 3))
    channel_array[0, :3, :, 2] = np.array([.25-1e-6, .25, .25+1e-6])[:, None]
    maximum = 0.
    wrong_polarity = 0.
    for initial in ((0., 0.), (0., 1.), (1., 0.), (1., 1.), (.3, .7)):
        z0, a0 = [torch.full((1, 3), v, dtype=torch.float64) for v in initial]
        values = torch.stack(opposed_flow(torch.tensor(channel_array), (z0, a0)), dim=-1)
        reference = np.zeros((17, 3, 3))
        for dim in range(3):
            state = np.asarray(initial)
            for t in range(17):
                step = opposed.frozen_step(state, channel_array[0, t, dim], .125)
                reference[t, dim] = step["value"]
                state = step["state"]
        maximum = max(maximum, float(np.abs(values.numpy()[0]-reference).max()))
        wrong = source.frozen_step(initial, channel_array[0, 0, 0], .125)["value"]
        wrong_polarity = max(wrong_polarity, float(np.max(np.abs(wrong-reference[0, 0]))))
    check("opposed_flow_vs_scalar", maximum, 2e-12, cases=255)
    rows.append(dict(name="wrong_polarity_control", difference=wrong_polarity,
                     passed=wrong_polarity > 1e-3))

    drive = rng.uniform(0, 1, (2, 19, 3))
    q0 = rng.uniform(-.2, .4, (2, 3, bank.size))
    memory, final = model.memory(torch.tensor(drive), torch.tensor(q0))
    reference = np.zeros_like(drive)
    final_reference = np.zeros_like(q0)
    for batch in range(2):
        for dim in range(3):
            state = q0[batch, dim].copy()
            for t in range(19):
                state = bank.step(state, .125, drive=float(drive[batch, t, dim]))
                reference[batch, t, dim] = bank.output(state)
            final_reference[batch, dim] = state
    check("theta_convolution_output", np.max(np.abs(memory.numpy()-reference)), 2e-12)
    check("theta_carried_modes", np.max(np.abs(final.numpy()-final_reference)), 2e-12,
          modes=bank.size, real_kernel_uniform_bound=bank.uniform_error_bound)

    preact = torch.randn(1, 5, 3, dtype=torch.float64, requires_grad=True)-1
    gradcheck = torch.autograd.gradcheck(lambda v: model.features_from_preact(v)["hidden"],
        (preact,), eps=1e-5, atol=2e-7, rtol=2e-5)
    rows.append(dict(name="input_to_all_features_gradcheck", passed=bool(gradcheck)))
    literal = b"An exact flow carries a real prefix into its future."
    tokens = torch.tensor([list(literal[:-1])], dtype=torch.long)
    labels = torch.tensor([list(literal[1:])], dtype=torch.long)
    cut = 19
    full = model(tokens)
    full_loss = F.cross_entropy(full["logits"][:, cut:].reshape(-1, 256), labels[:, cut:].reshape(-1))
    parameters = tuple(model.parameters())
    full_grad = torch.autograd.grad(full_loss, parameters)
    prefix = model(tokens[:, :cut])
    suffix = model(tokens[:, cut:], prefix["state"])
    split_loss = F.cross_entropy(suffix["logits"].reshape(-1, 256), labels[:, cut:].reshape(-1))
    gradients = torch.autograd.grad(split_loss, (prefix["preact"], *parameters))
    check("full_split_logits", float((full["logits"][:, cut:]-suffix["logits"]).abs().max().detach()), 2e-12)
    check("full_split_carried_states", max(float((v-w).abs().max().detach())
        for v, w in zip(full["state"], suffix["state"])), 2e-12)
    check("full_split_parameter_gradients", max(float((v-w).abs().max())
        for v, w in zip(full_grad, gradients[1:])), 2e-10)
    prefix_norm = float(gradients[0].square().sum())
    rows.append(dict(name="actual_prefix_preactivation_gradient", squared_l2=prefix_norm,
                     passed=bool(np.isfinite(prefix_norm) and prefix_norm > 0)))
    before = [v.detach().clone() for v in parameters]
    optimizer = torch.optim.SGD(model.parameters(), lr=.001)
    optimizer.zero_grad(set_to_none=True)
    updated = model(tokens)
    F.cross_entropy(updated["logits"].reshape(-1, 256), labels.reshape(-1)).backward()
    group_gradients = {name: float(parameter.grad.square().sum())
                       for name, parameter in model.named_parameters()}
    optimizer.step()
    changes = {name: float((parameter-old).detach().square().sum())
               for (name, parameter), old in zip(model.named_parameters(), before)}
    rows.append(dict(name="actual_end_to_end_parameter_update", gradient_squared_l2=group_gradients,
        change_squared_l2=changes, passed=all(np.isfinite(v) and v > 0
        for v in [*group_gradients.values(), *changes.values()])))
    report = dict(schema="hepta.integrated-hx-theta.qualification.v1", checks=rows,
        passed=all(item["passed"] for item in rows),
        environment=dict(python=platform.python_version(), torch=torch.__version__, numpy=np.__version__, device="cpu"),
        source_pins={name: dict(path=path, git_blob=blob) for name, (path, blob) in PINS.items()},
        own_sources={name: hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
                     for name in ("PROTOCOL.json", "model.py", "qualify.py")},
        elapsed_seconds=time.perf_counter()-started,
        literal_input_sha256=hashlib.sha256(literal).hexdigest(),
        limitations="Small numerical/graph qualification only. No natural-corpus training, semantic knowledge editing, uniform F64 proof or performance comparison executed here.")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(dict(passed=report["passed"], checks=len(rows), elapsed_seconds=report["elapsed_seconds"])))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
