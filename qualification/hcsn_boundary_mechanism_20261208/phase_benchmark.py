"""Finite PenDigits mechanism study; no production model is modified.

The exact-event phase model, its leaky ablation, a surrogate LIF, a small
Transformer and an MLP share the declared split/epochs/selection budget.
The fixed HCSN price table is reused; this is not a new He--Xiong solver.
"""

import copy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import time
import traceback
import urllib.request
import zipfile

START = time.perf_counter()
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

torch.set_num_threads(1)
ROOT = Path(os.environ.get("HCSN_RESULT_DIR", "."))
ROOT.mkdir(parents=True, exist_ok=True)
PIN = "494689d10dde0883f9140b9ed6c42f1c97833fac"
MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
DATA_URL = "https://archive.ics.uci.edu/static/public/81/pen%2Bbased%2Brecognition%2Bof%2Bhandwritten%2Bdigits.zip"
MODEL_URL = f"https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/{PIN}/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.bin"
SEEDS = [812081, 812083, 812089]
EPOCHS = 60
ARMS = ["phase", "leaky", "surrogate_lif", "transformer", "mlp"]
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def sync():
    if DEVICE.type == "cuda":
        torch.cuda.synchronize()


def fetch(url):
    with urllib.request.urlopen(url, timeout=90) as response:
        return response.read()


def phase_step(v, z, drive, dt=0.2):
    decay = math.exp(-dt)
    free = drive + (v - drive) * decay
    hit = free >= 0.5
    # Both torch.where branches must have finite derivatives.
    numerator = torch.where(hit, drive - v, torch.ones_like(v))
    denominator = torch.where(hit, drive - 0.5, torch.ones_like(v))
    remainder = dt - torch.log(numerator / denominator)
    after = -drive * torch.expm1(-remainder)
    v = torch.where(hit, after, free)
    z = z * decay + hit.to(z.dtype) * torch.exp(-remainder)
    phase = (2 * v).clamp(0, 1)
    bump = torch.exp(4 - 1 / (phase * (1 - phase)).clamp_min(1e-7))
    return v, z, z + phase + 0.2 * bump, hit


class SurrogateSpike(torch.autograd.Function):
    @staticmethod
    def forward(ctx, margin):
        ctx.save_for_backward(margin)
        return (margin >= 0).to(margin.dtype)

    @staticmethod
    def backward(ctx, grad):
        (margin,) = ctx.saved_tensors
        s = torch.sigmoid(10 * margin)
        return grad * 10 * s * (1 - s)


class CellModel(nn.Module):
    def __init__(self, kind, table):
        super().__init__()
        self.kind = kind
        self.embedding = nn.Linear(2, 24)
        self.gains = nn.Parameter(torch.full((2, 24), 0.5))
        self.head = nn.Linear(48, 10)
        self.register_buffer("table", torch.as_tensor(table, dtype=torch.float32))

    def features(self, x):
        loc = torch.sigmoid(self.embedding(x)) * 1024
        ix = loc.long().clamp(max=1023)
        fraction = loc - ix
        pair = self.table[ix] + fraction.unsqueeze(-1) * (self.table[ix + 1] - self.table[ix])
        gains = F.softplus(self.gains)
        signal = gains[1] * pair[..., 1] - gains[0] * pair[..., 0]
        drives = 0.15 + 1.7 * torch.sigmoid(signal)
        v = torch.zeros_like(drives[:, 0])
        z = torch.zeros_like(v)
        outputs = []
        for drive in drives.unbind(1):
            if self.kind == "leaky":
                z = z * math.exp(-0.2) + 2 * drive * (-math.expm1(-0.2))
                output = z
            elif self.kind == "phase":
                v, z, output, _ = phase_step(v, z, drive)
            else:
                free = drive + (v - drive) * math.exp(-0.2)
                spike = SurrogateSpike.apply(free - 0.5)
                v = free * (1 - spike)
                z = z * math.exp(-0.2) + spike
                output = z
            outputs.append(output)
        sequence = torch.stack(outputs, 1)
        return torch.cat((sequence.mean(1), sequence[:, -1]), 1)

    def forward(self, x):
        return self.head(self.features(x))


class TinyTransformer(nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = nn.Linear(2, 8)
        self.layer = nn.TransformerEncoderLayer(8, 2, 8, dropout=0, batch_first=True)
        positions = torch.arange(8)[:, None] / (10000 ** (torch.arange(4)[None, :] / 4))
        self.register_buffer("position", torch.cat((positions.sin(), positions.cos()), 1))
        self.head = nn.Linear(16, 10)

    def forward(self, x):
        h = self.layer(self.embedding(x) + self.position)
        return self.head(torch.cat((h.mean(1), h[:, -1]), 1))


def load_data(raw):
    archive = zipfile.ZipFile(io.BytesIO(raw))
    arrays = []
    for name in ["pendigits.tra", "pendigits.tes"]:
        key = next(p for p in archive.namelist() if p.endswith(name))
        arrays.append(np.loadtxt(io.BytesIO(archive.read(key)), delimiter=",", dtype=np.float32))
    train, test = arrays
    rng = np.random.default_rng(812080)
    fit, validation = [], []
    for label in range(10):
        indices = np.flatnonzero(train[:, -1] == label)
        rng.shuffle(indices)
        n = int(len(indices) * 0.2)
        validation.extend(indices[:n])
        fit.extend(indices[n:])
    fit, validation = np.array(sorted(fit)), np.array(sorted(validation))
    mean = train[fit, :16].reshape(-1, 2).mean(0)
    sd = train[fit, :16].reshape(-1, 2).std(0)
    def convert(a):
        x = (a[:, :16].reshape(-1, 8, 2) - mean) / sd
        return torch.tensor(x, device=DEVICE), torch.tensor(a[:, -1], dtype=torch.long, device=DEVICE)
    return convert(train[fit]), convert(train[validation]), convert(test), train, test, fit, validation


def gradient_and_identity():
    rng = np.random.default_rng(812079)
    d = torch.tensor(rng.uniform(0.15, 1.85, (7, 64, 4)), dtype=torch.float64, requires_grad=True)
    v = torch.zeros_like(d[:, 0]); z = torch.zeros_like(v); q = torch.zeros_like(v)
    maximum = 0.; hits = 0; objective = 0.
    for drive in d.unbind(1):
        v, z, y, hit = phase_step(v, z, drive)
        q = q * math.exp(-0.2) + 2 * drive * (-math.expm1(-0.2))
        maximum = max(maximum, float((z + 2 * v - q).abs().max().detach()))
        hits += int(hit.sum()); objective = objective + y.square().mean()
    gradient = torch.autograd.grad(objective, d)[0]
    def loss(values):
        a = torch.zeros_like(values[:, 0]); b = torch.zeros_like(a); total = 0.
        for drive in values.unbind(1):
            a, b, out, _ = phase_step(a, b, drive)
            total = total + out.square().mean()
        return float(total)
    errors = []
    for flat in rng.choice(d.numel(), 24, replace=False):
        plus = d.detach().clone(); minus = plus.clone()
        plus.view(-1)[flat] += 1e-6; minus.view(-1)[flat] -= 1e-6
        finite = (loss(plus) - loss(minus)) / 2e-6
        errors.append(abs(finite - float(gradient.view(-1)[flat])))
    assert maximum < 1e-12 and max(errors) < 2e-7
    return {"identity_max_abs": maximum, "threshold_crossings": hits, "gradient_coordinates": 24, "gradient_max_abs_error": max(errors)}


def fit_network(kind, seed, table, train, validation):
    torch.manual_seed(seed)
    if kind == "transformer":
        model = TinyTransformer()
    elif kind == "mlp":
        model = nn.Sequential(nn.Flatten(), nn.Linear(16, 22), nn.Tanh(), nn.Linear(22, 10))
    else:
        model = CellModel(kind, table)
    model = model.to(DEVICE)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.003, weight_decay=0.0001)
    generator = torch.Generator(device=DEVICE).manual_seed(seed + 1000)
    history = []; best = math.inf; selected = None; selected_epoch = 0
    sync(); started = time.perf_counter()
    for epoch in range(EPOCHS + 1):
        if epoch:
            model.train()
            order = torch.randperm(len(train[0]), generator=generator, device=DEVICE)
            for idx in order.split(512):
                optimizer.zero_grad(set_to_none=True)
                loss = F.cross_entropy(model(train[0][idx]), train[1][idx])
                loss.backward(); optimizer.step()
        if epoch % 10 == 0:
            model.eval()
            with torch.no_grad():
                logits = model(validation[0]); ce = float(F.cross_entropy(logits, validation[1]))
                accuracy = float((logits.argmax(1) == validation[1]).float().mean())
            history.append({"epoch": epoch, "validation_ce": ce, "validation_accuracy": accuracy})
            if ce < best:
                best = ce; selected = copy.deepcopy(model.state_dict()); selected_epoch = epoch
    sync(); elapsed = time.perf_counter() - started
    model.load_state_dict(selected); model.eval()
    return model, {"arm": kind, "seed": seed, "parameters": sum(p.numel() for p in model.parameters()), "fit_and_selection_seconds": elapsed, "selected_epoch": selected_epoch, "history": history}


def ridge_and_lbfgs(seed, kind, table, train, validation, test):
    torch.manual_seed(seed)
    model = CellModel(kind, table).to(DEVICE).eval()
    sync(); start = time.perf_counter()
    with torch.no_grad():
        features = [model.features(x).cpu().double().numpy() for x, _ in [train, validation, test]]
    sync(); extraction = time.perf_counter() - start
    targets = [np.eye(10)[y.cpu().numpy()] for _, y in [train, validation, test]]
    mean = features[0].mean(0); sd = features[0].std(0).clip(1e-7)
    x = [np.column_stack(((a - mean) / sd, np.ones(len(a)))) for a in features]
    n, d = x[0].shape
    records = []; weights = []
    start = time.perf_counter()
    for penalty in [1e-6, 1e-4, 1e-2, 1.0]:
        reg = np.eye(d) * math.sqrt(n * penalty); reg[-1, -1] = 0
        w = np.linalg.lstsq(np.vstack((x[0], reg)), np.vstack((targets[0], np.zeros((d, 10)))), rcond=None)[0]
        weights.append(w)
        records.append({"lambda": penalty, "validation_mse": float(np.mean(np.sum((x[1] @ w - targets[1]) ** 2, 1)))})
    solve_seconds = time.perf_counter() - start
    choice = min(range(4), key=lambda i: records[i]["validation_mse"])
    direct = weights[choice]; penalty = records[choice]["lambda"]
    a = torch.tensor(x[0]); target = torch.tensor(targets[0]); w = torch.zeros((d, 10), dtype=torch.float64, requires_grad=True)
    optimizer = torch.optim.LBFGS([w], lr=1, max_iter=1500, max_eval=3000, tolerance_grad=1e-10, tolerance_change=1e-13, history_size=50, line_search_fn="strong_wolfe")
    calls = 0
    def closure():
        nonlocal calls
        optimizer.zero_grad(); objective = ((a @ w - target) ** 2).sum() / n + penalty * (w[:-1] ** 2).sum()
        objective.backward(); calls += 1; return objective
    start = time.perf_counter(); optimizer.step(closure); gradient_seconds = time.perf_counter() - start
    iterative = w.detach().numpy()
    def objective(weight):
        return float(np.sum((x[0] @ weight - targets[0]) ** 2) / n + penalty * np.sum(weight[:-1] ** 2))
    def score(weight):
        return float(np.mean((x[2] @ weight).argmax(1) == targets[2].argmax(1)))
    result = {"seed": seed, "arm": kind, "feature_extraction_all_splits_seconds": extraction, "direct_four_lambda_selection_seconds": solve_seconds, "lbfgs_one_selected_lambda_seconds": gradient_seconds, "lbfgs_objective_evaluations": calls, "direct_objective": objective(direct), "lbfgs_objective": objective(iterative), "direct_test_accuracy": score(direct), "lbfgs_test_accuracy": score(iterative), "test_prediction_max_abs": float(np.max(np.abs(x[2] @ (direct - iterative)))), "lambda_candidates": records, "selected_lambda": penalty}
    result["objective_gap"] = result["lbfgs_objective"] - result["direct_objective"]
    return result


def checkpoint_ablation(raw, all_rows):
    values = np.frombuffer(raw[8:], dtype="<f4").copy(); offset = 0
    def take(shape):
        nonlocal offset
        n = math.prod(shape); value = values[offset:offset+n].reshape(shape); offset += n
        return torch.tensor(value, device=DEVICE)
    mean = take((2,)); sd = take((2,)); table = take((1025, 2)); embedding = take((24, 2)); bias = take((24,)); gains = F.softplus(take((2, 24))); head = take((10, 48)); intercept = take((10,))
    assert offset == len(values)
    x = (torch.tensor(all_rows[:, :16].reshape(-1, 8, 2), device=DEVICE) - mean) / sd
    p = x @ embedding.T + bias; location = torch.sigmoid(p) * 1024; ix = location.long().clamp(max=1023); fraction = (location - ix).unsqueeze(-1)
    pair = table[ix] + fraction * (table[ix+1] - table[ix]); drives = 0.15 + 1.7 * torch.sigmoid(gains[1] * pair[..., 1] - gains[0] * pair[..., 0])
    v = torch.zeros_like(drives[:, 0]); z = torch.zeros_like(v); q = torch.zeros_like(v)
    full = []; no_bump = []; lifted = []; spike_count = torch.zeros(len(x), dtype=torch.int64, device=DEVICE)
    for drive in drives.unbind(1):
        v, z, y, hit = phase_step(v, z, drive); q = q * math.exp(-0.2) + 2 * drive * (-math.expm1(-0.2))
        phase = (2*v).clamp(0, 1); shape = torch.exp(4 - 1/(phase*(1-phase)).clamp_min(1e-7))
        full.append(y); no_bump.append(q); lifted.append(q + .2 * shape); spike_count += hit.sum(1)
    def logits(sequence):
        h = torch.stack(sequence, 1); features = torch.cat((h.mean(1), h[:, -1]), 1)
        return features @ head.T + intercept
    original = logits(full); plain = logits(no_bump); lift = logits(lifted)
    target = torch.tensor(all_rows[:, -1], device=DEVICE)
    return {"scope": "retrospective existing checkpoint ablation, original train and test concatenated; not a new generalization result", "rows": len(x), "full_accuracy": float((original.argmax(1)==target).float().mean()), "no_bump_accuracy": float((plain.argmax(1)==target).float().mean()), "changed_decisions_without_bump": int((original.argmax(1)!=plain.argmax(1)).sum()), "no_bump_logit_max_abs": float((original-plain).abs().max()), "algebraic_lift_logit_max_abs": float((original-lift).abs().max()), "algebraic_lift_changed_decisions": int((original.argmax(1)!=lift.argmax(1)).sum()), "spikes": int(spike_count.sum())}


def main():
    if DEVICE.type != "cuda":
        raise RuntimeError("This cloud protocol requires an observed CUDA GPU")
    probe_input = torch.arange(1, 17, dtype=torch.float32, device=DEVICE).reshape(4, 4)
    probe_output = probe_input @ probe_input.T
    sync()
    expected_probe = np.arange(1, 17, dtype=np.float32).reshape(4, 4)
    expected_probe = expected_probe @ expected_probe.T
    observed_probe = probe_output.cpu().numpy()
    if not np.array_equal(observed_probe, expected_probe):
        raise RuntimeError("Observed CUDA matrix arithmetic failed the exact integer check")
    cuda_probe = {"device": str(probe_output.device), "gpu": torch.cuda.get_device_name(), "product": observed_probe.tolist(), "exact_match": True}
    downloaded = time.perf_counter(); data_raw = fetch(DATA_URL); model_raw = fetch(MODEL_URL)
    assert hashlib.sha256(model_raw).hexdigest() == MODEL_SHA
    assert model_raw[:8] == b"HCSNPD01" and len(model_raw) == 10664
    download_seconds = time.perf_counter() - downloaded
    table = np.frombuffer(model_raw[8:], dtype="<f4")[4:2054].reshape(1025, 2).copy()
    train, validation, test, raw_train, raw_test, fit, valid = load_data(data_raw)
    result = {"schema": "hcsn-phase-mechanism-v1", "main_pin": PIN, "model_sha256": MODEL_SHA, "dataset_sha256": hashlib.sha256(data_raw).hexdigest(), "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "seeds": SEEDS, "epochs": EPOCHS, "device": str(DEVICE), "gpu": torch.cuda.get_device_name() if DEVICE.type == "cuda" else None, "torch": torch.__version__, "numpy": np.__version__, "download_seconds": download_seconds, "split_sizes": [len(train[0]), len(validation[0]), len(test[0])], "train_split_sha256": hashlib.sha256(fit.tobytes()).hexdigest(), "validation_split_sha256": hashlib.sha256(valid.tobytes()).hexdigest(), "analytic_checks": gradient_and_identity(), "architecture_results": [], "frozen_head_results": []}
    result["cuda_arithmetic_probe"] = cuda_probe
    if DEVICE.type != "cuda":
        raise RuntimeError("This cloud protocol requires an observed CUDA GPU")
    selected = []; state_arrays = {}
    for seed in SEEDS:
        for arm in ARMS:
            model, row = fit_network(arm, seed, table, train, validation)
            selected.append((model, row))
            for key, tensor in model.state_dict().items():
                state_arrays[f"s{seed}_{arm}_{key}"] = tensor.detach().cpu().numpy()
            print(json.dumps({"progress": "candidate_fitted", **row}), flush=True)
    # All joint-training candidate selections are fixed before test evaluation.
    np.savez_compressed(ROOT / "selected_models.npz", **state_arrays)
    result["selected_models_sha256"] = hashlib.sha256((ROOT / "selected_models.npz").read_bytes()).hexdigest()
    predictions = {"target": test[1].cpu().numpy()}
    for model, row in selected:
        sync(); t = time.perf_counter()
        with torch.no_grad():
            logits = model(test[0]); row["test_accuracy"] = float((logits.argmax(1)==test[1]).float().mean()); row["test_ce"] = float(F.cross_entropy(logits, test[1]))
        sync(); row["test_inference_seconds"] = time.perf_counter() - t
        predictions[f"s{row['seed']}_{row['arm']}"] = logits.cpu().numpy(); result["architecture_results"].append(row)
    np.savez_compressed(ROOT / "test_predictions.npz", **predictions)
    for seed in SEEDS:
        for arm in ["phase", "leaky"]:
            result["frozen_head_results"].append(ridge_and_lbfgs(seed, arm, table, train, validation, test))
    with torch.no_grad():
        result["existing_checkpoint_ablation"] = checkpoint_ablation(model_raw, np.vstack((raw_train, raw_test)))
    result["total_process_seconds"] = time.perf_counter() - START
    (ROOT / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": "completed", "result_sha256": hashlib.sha256((ROOT / 'RESULT.json').read_bytes()).hexdigest(), "total_process_seconds": result['total_process_seconds']}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        (ROOT / "FAILURE.json").write_text(json.dumps({"error": str(error), "traceback": traceback.format_exc(), "elapsed_seconds": time.perf_counter()-START}, indent=2) + "\n")
        raise
