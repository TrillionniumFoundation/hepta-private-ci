"""Quantize only the received q signal in held model inference. Never edit the fitted weights."""
from pathlib import Path
import os
import time

import numpy as np
import torch
from av_data import dump, digest
from boundary_fit import fast, SEEDS, RISKS, saved, read_fit, restore
from boundary_model import PRECISION, restart_log
from bounded_risk import PRIMARY, ce
from exchange import D, value, prepare, delivery
from filtered_data import load
from resource_opt import require


@torch.inference_mode()
def study(model, inputs, w, width=128):
    sums = {key: np.zeros(15) for key in ("full", *PRECISION)}
    peak = {key: np.zeros(8) for key in sums}
    normal = 0.
    for j in range(0, len(w), width):
        sl = slice(j, j+width)
        batch = {k: v[sl] for k, v in inputs.items()}
        x = batch["x"].to(D)
        normal += w[sl] @ batch["risk"].mean(1).numpy()
        obs = ((x-model.center)/model.std).clamp(-8., 8.)
        drive = torch.nn.functional.linear(obs, model.encoder.weight, model.encoder.bias)
        q = fast.logflow(drive)
        first, carry = fast.run(drive[:, :5])
        last, _ = fast.run(drive[:, 5:], state=carry)
        require(torch.equal(torch.cat((first, last), 1), q), "stream")
        formula = restart_log.transmit(drive)
        for label in sums:
            model.encoder.precision = None if label == "full" else label
            received = q if label == "full" else q.to(PRECISION[label]).double()
            require(torch.equal(model.encoder(obs), received), "wire")
            recovered, _ = fast.run(received, "read")
            order, z, physical, start = model(batch["x"], "exchange", True)
            prob, draft = delivery(batch, z, physical, start, order)
            criterion, y, loss, check = value(model, batch, "exchange", "risk", True)
            require(torch.equal(order, check), "ledger")
            if label == "full":
                original, raw, base, reward = order, draft, prob, y
            change = (order != original).double()
            contact = (order-original).abs()
            metrics = torch.stack((criterion.mean(1), y.mean(1), *loss.mean(1).unbind(1),
                     change.mean((1, 2)), change.amax((1, 2)), contact.sum((1, 2)),
                     (draft-raw).abs().mean((1, 2)), (prob-base).abs().mean(1),
                     (y-reward).abs().mean(1), (received-q).square().mean((1, 2)),
                     (drive-recovered).square().mean((1, 2)), change.sum((1, 2))), 1)
            sums[label] += w[sl] @ metrics.numpy()
            errors = (q-formula, received-q, recovered-drive, order-original, draft-raw, prob-base, y-reward, drive)
            peak[label] = np.maximum(peak[label], [float(v.abs().max()) for v in errors])
    model.encoder.precision = None
    names = ("bounded", "reward", "text", "image", "energy", "motion", "fraction", "path_fraction",
             "order_l1", "physical_l1", "prob_l1", "absolute_return", "code_mse", "inverse_mse", "per_path")
    highs = ("formula", "message", "inverted", "order", "physical", "probability", "reward", "drive")
    out = {}
    for key, v in sums.items():
        out[key] = dict(metrics=dict(zip(names, v)), maximum=dict(zip(highs, peak[key])), ce=ce(v[0], normal, PRIMARY))
    require(out["full"]["maximum"]["inverted"] < 1.e-8, "inversion")
    return out, float(normal)


def run(root):
    torch.set_num_threads(1)
    clock = time.monotonic()
    base, fit = saved(), read_fit()
    data = load(root, "dev")
    inputs = prepare(data, base["design"])
    table = {}
    for risk in RISKS:
        for seed in SEEDS:
            name = f"q_{risk}_{seed}"
            model = restore(root, name, base, fit)
            table[name], normal = study(model, inputs, data["w"])
            print(name, [row["maximum"]["inverted"] for row in table[name].values()], flush=True)
    names = ("boundary_precision.py", "boundary_model.py", "boundary-fits.json", "boundary_fit.py",
             "exchange.py", "spoken-dev-panel.json")
    return dict(n=len(data["x"]), stage="dev", results=table, preference=normal,
                sources={k: digest(k) for k in names}, seconds=time.monotonic()-clock)


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("boundary-precision.json"), run(Path(os.environ["GRID_ROOT"])))
