"""Run the predeclared CPU Spoken Arabic Digit study for one seed."""
import time
START = time.perf_counter()

import argparse
import hashlib
import inspect
import io
import json
import os
from pathlib import Path
import platform
import resource
import tempfile
import urllib.request
import zipfile

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np
import scipy
import torch
from torch import nn
from torch.nn import functional as F

import hepta_spiking.network as original
import hepta_spiking.pricing as pricing
import torch_fv


UCI = "https://archive.ics.uci.edu/static/public/195/spoken%2Barabic%2Bdigit.zip"
BATCH, WIDTH, FRAMES, STEPS, RIDGE = 24, 6, 8, 48, .001
ARMS = ("original", "finite_volume", "gru", "attention")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_inputs(root):
    start = time.perf_counter()
    root.mkdir(parents=True, exist_ok=True)
    archive = root / "spoken_arabic_digit.zip"
    if not archive.exists():
        request = urllib.request.Request(UCI, headers={"User-Agent": "HCSN-UCI-research/1"})
        with urllib.request.urlopen(request, timeout=180) as src:
            data = src.read(40_000_001)
        if len(data) > 40_000_000:
            raise ValueError("unexpected UCI archive size")
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as temp:
            temp.write(data)
        os.replace(temp.name, archive)
    data = archive.read_bytes()
    outputs = []
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for base, expected in (("Train_Arabic_Digit.txt", 6600), ("Test_Arabic_Digit.txt", 2200)):
            matches = [name for name in zf.namelist() if Path(name).name == base]
            if len(matches) != 1:
                raise ValueError(f"unexpected UCI members for {base}: {matches}")
            content = zf.read(matches[0])
            records = []
            frames = []
            spans = []
            for line in content.splitlines() + [b""]:
                if line.strip():
                    values = list(map(float, line.split()))
                    if len(values) != 13 or not np.isfinite(values).all():
                        raise ValueError(f"unexpected MFCC vector in {base}")
                    frames.append(values)
                elif frames:
                    seq = np.asarray(frames, dtype=np.float64)
                    spans.append(len(seq))
                    positions = np.linspace(0, len(seq) - 1, FRAMES)
                    left = positions.astype(int)
                    right = np.minimum(left + 1, len(seq) - 1)
                    u = (positions - left)[:, None]
                    records.append((1-u)*seq[left] + u*seq[right])
                    frames = []
            if len(records) != expected:
                raise ValueError(f"{base}: found {len(records)} blocks, expected {expected}")
            files[base] = {"sha256": sha(content), "rows": expected, "min_frames": min(spans), "max_frames": max(spans)}
            x = np.stack(records)
            y = np.repeat(np.arange(10), expected // 10)
            outputs.append((x, torch.from_numpy(y)))
    (x, labels), (held, targets) = outputs
    mean = x.mean(axis=(0, 1))
    scale = np.maximum(x.std(axis=(0, 1)), 1e-6)
    train = torch.from_numpy(((x - mean) / scale).astype(np.float32))
    test = torch.from_numpy(((held - mean) / scale).astype(np.float32))
    return train, labels, test, targets, {"source": UCI, "archive_sha256": sha(data), "files": files,
        "corpus_seconds": time.perf_counter() - start, "normalization_mean": mean.tolist(),
        "normalization_scale": scale.tolist(), "actor_ids": "split documented disjoint; row-level speaker IDs unavailable"}


class GRU(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.GRU(13, WIDTH, num_layers=2)
        self.head = nn.Linear(WIDTH, 10)

    def forward(self, frames):
        values, _ = self.encoder(frames)
        return self.head(values[-1])


class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.input = nn.Linear(13, WIDTH)
        self.position = nn.Parameter(torch.zeros(FRAMES, 1, WIDTH))
        self.blocks = nn.ModuleList(nn.TransformerEncoderLayer(WIDTH, 1, WIDTH * 2, dropout=0.0,
                                                               activation="gelu") for _ in range(2))
        self.head = nn.Linear(WIDTH, 10)

    def forward(self, frames):
        state = self.input(frames) + self.position
        for block in self.blocks:
            state = block(state)
        return self.head(state[-1])


def make_model(name, seed):
    torch.manual_seed(seed)
    opts = dict(layers=2, atoms=4, dt=.25, dtype=torch.float32)
    if name == "original":
        return original.HeptaContinuousSpikingNetwork(13, WIDTH, 10, **opts)
    if name == "finite_volume":
        return torch_fv.FiniteVolumeHeptaNetwork(13, WIDTH, 10, **opts)
    return GRU() if name == "gru" else Attention()


def logits(model, x, physical):
    result = model(x.transpose(0, 1).contiguous())
    return result[0][-1] if physical else result


def save_weights(model, name, directory):
    path = directory / (name + ".pt")
    torch.save(model.state_dict(), path)
    return sha(path.read_bytes())


def scores(logit, y, name, directory):
    if logit.shape != (2200, 10) or not torch.isfinite(logit).all():
        raise ValueError("invalid held logits")
    pred = logit.argmax(dim=-1)
    correct = pred == y
    output = directory / (name + "_held.npz")
    np.savez_compressed(output, logits=logit.numpy(), label=y.numpy(), predicted=pred.numpy())
    return {"accuracy": correct.double().mean().item(), "nll": F.cross_entropy(logit.double(), y).item(),
            "per_class_correct": [int(correct[y == digit].sum()) for digit in range(10)],
            "prediction_sha256": sha(output.read_bytes())}


def train_network(model, physical, x, labels, indices, trace):
    opt = torch.optim.Adam(model.parameters(), lr=.01)
    model.train()
    for step, ids in enumerate(indices):
        start = time.perf_counter()
        opt.zero_grad(set_to_none=True)
        loss = F.cross_entropy(logits(model, x[ids], physical), labels[ids])
        if not torch.isfinite(loss):
            raise FloatingPointError(f"nonfinite loss on step {step}")
        loss.backward()
        if not all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters()):
            raise FloatingPointError(f"nonfinite or missing gradient on step {step}")
        opt.step()
        trace.append({"step": step + 1, "cross_entropy": loss.item(), "seconds": time.perf_counter() - start})
    model.eval()


@torch.no_grad()
def capture(encoder, x):
    # Replace the last affine map by identity. The physical state transition and inputs of the head are untouched.
    return torch.cat([logits(encoder, batch, True) for batch in x.split(48)], dim=0).double()


def standardize(train):
    mean = train.mean(0)
    scale = train.std(0, unbiased=False).clamp_min(1e-6)
    return mean, scale


def design(raw, norm):
    mean, scale = norm
    normed = (raw - mean) / scale
    return torch.cat([normed, raw.new_ones((len(raw), 1))], dim=1)


def quadratic(x, w, y):
    # Mean across observations of squared Euclidean distance to the ten-component target.
    return ((x @ w - y)**2).sum(-1).mean() + RIDGE * (w[:-1]**2).sum()


def fit_head(raw, labels, solver):
    start = time.perf_counter()
    norm = standardize(raw)
    x = design(raw, norm)
    y = F.one_hot(labels, 10).double()
    trace = []
    if solver == "ridge":
        penalty = torch.eye(x.shape[1], dtype=torch.float64) * RIDGE
        penalty[-1, -1] = 0
        w = torch.linalg.solve(x.T @ x / len(x) + penalty, x.T @ y / len(x))
    else:
        w = torch.zeros((x.shape[1], 10), dtype=torch.float64, requires_grad=True)
        opt = torch.optim.Adam([w], lr=.01)
        for step, (xb, yb) in enumerate(zip(x.split(BATCH), y.split(BATCH))):
            tick = time.perf_counter()
            opt.zero_grad(set_to_none=True)
            loss = quadratic(xb, w, yb)
            loss.backward()
            opt.step()
            trace.append({"step": step + 1, "quadratic": loss.item(), "seconds": time.perf_counter() - tick})
        w = w.detach()
    if not torch.isfinite(w).all():
        raise FloatingPointError("nonfinite head")
    fit_seconds = time.perf_counter() - start
    return w, norm, {"fit_seconds": fit_seconds, "train_quadratic": quadratic(x, w, y).item(),
                     "trainable_parameters": w.numel(), "trace": trace}


def run(args):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    path = args.output
    path.mkdir(parents=True, exist_ok=False)
    modules = {"network": original, "pricing": pricing, "fv_transport": torch_fv}
    sources = {}
    for name, module in modules.items():
        content = Path(inspect.getfile(module)).read_bytes()
        sources[name] = {"sha256": sha(content), "git_blob": hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()}
    if sources["network"]["git_blob"] != "c665014b834c968bdfad53c93b301998ac78615f" or sources["pricing"]["git_blob"] != "c407196927e11ff15553b10728513c19506ff678":
        raise ValueError("original network source disagrees with #7284")
    protocol = Path(__file__).with_name("PROTOCOL.md").read_bytes()
    if sha(protocol) != "8cb869f3128679f3935e00540bcd9f42c2835f78b8321886c286846c50fd99d8":
        raise ValueError("preregistered protocol hash changed")
    sources["study"] = sha(Path(__file__).read_bytes())
    sources["protocol"] = sha(protocol)
    x, y, held, targets, dataset = read_inputs(args.data_dir)
    rng = np.random.default_rng(args.seed + 10000)
    ids = rng.integers(0, len(y), size=(STEPS, BATCH), dtype=np.int64)
    np.save(path / "training_ids.npy", ids)
    ids = torch.from_numpy(ids)
    data_order = {"unique_rows": len(ids.unique()), "total": ids.numel(), "sha256": sha((path / "training_ids.npy").read_bytes())}
    records = {}
    models = {}
    start_state = None
    for name in ARMS:
        row = records[name] = {"status": "RUNNING", "trace": []}
        tic = time.perf_counter()
        model = make_model(name, args.seed)
        if name == "original":
            start_state = {key: value.detach().clone() for key, value in model.state_dict().items()}
        elif name == "finite_volume":
            model.load_state_dict(start_state, strict=True)
        row["construct_seconds"] = time.perf_counter() - tic
        row["trainable_parameters"] = sum(v.numel() for v in model.parameters())
        tic = time.perf_counter()
        try:
            train_network(model, name in ARMS[:2], x, y, ids, row["trace"])
            row["fit_seconds"] = time.perf_counter() - tic
            tic = time.perf_counter()
            row["weights_sha256"] = save_weights(model, name, path)
            row["seal_seconds"] = time.perf_counter() - tic
            row["status"] = "SEALED"
            models[name] = model
        except (FloatingPointError, RuntimeError) as error:
            row.update(status="FIT_FAILED", error=str(error), fit_seconds=time.perf_counter() - tic)
        save_json(path / "fitting.json", records)
        print(f"fit {name} {row['status']} {row['fit_seconds']:.3f}s", flush=True)

    tic = time.perf_counter()
    frozen = make_model("original", args.seed)
    frozen.load_state_dict(start_state, strict=True)
    frozen.head = nn.Identity()
    frozen.eval().requires_grad_(False)
    frozen_weights = save_weights(frozen, "frozen_encoder", path)
    unique, inverse = torch.unique(ids.flatten(), sorted=True, return_inverse=True)
    raw = capture(frozen, x[unique])[inverse]
    capture_seconds = time.perf_counter() - tic
    tic = time.perf_counter()
    raw_mfcc = x[ids.flatten()].flatten(start_dim=1).double()
    raw_mfcc_seconds = time.perf_counter() - tic
    readouts = {}
    for name, value, cap in (("frozen_ridge", raw, capture_seconds), ("frozen_adam", raw, capture_seconds),
                             ("mfcc_ridge", raw_mfcc, raw_mfcc_seconds)):
        w, norm, row = fit_head(value, y[ids.flatten()], "adam" if name == "frozen_adam" else "ridge")
        readouts[name] = w, norm
        row.update(status="SEALED", train_capture_seconds=cap, frozen_encoder_sha256=frozen_weights if name.startswith("frozen_") else None)
        tic = time.perf_counter()
        file = path / (name + ".npz")
        np.savez(file, weight=w.numpy(), mean=norm[0].numpy(), scale=norm[1].numpy())
        row["weights_sha256"] = sha(file.read_bytes())
        row["seal_seconds"] = time.perf_counter() - tic
        records[name] = row
    save_json(path / "pre_held_seal.json", records)

    with torch.no_grad():
        for name, model in models.items():
            tic = time.perf_counter()
            full = torch.cat([logits(model, batch, name in ARMS[:2]) for batch in held.split(48)])
            records[name].update(scores(full, targets, name, path))
            records[name].update(status="COMPLETE", eval_seconds=time.perf_counter() - tic)
        tic = time.perf_counter()
        held_features = capture(frozen, held)
        held_capture = time.perf_counter() - tic
        tic = time.perf_counter()
        held_mfcc = held.flatten(start_dim=1).double()
        held_mfcc_capture = time.perf_counter() - tic
        for name, (w, norm) in readouts.items():
            physical = name.startswith("frozen_")
            tic = time.perf_counter()
            full = design(held_features if physical else held_mfcc, norm) @ w
            records[name].update(scores(full, targets, name, path))
            records[name].update(status="COMPLETE", eval_seconds=time.perf_counter() - tic,
                                 eval_capture_seconds=held_capture if physical else held_mfcc_capture)
    for row in records.values():
        charged = [row.get(key, 0) for key in ("construct_seconds", "fit_seconds", "train_capture_seconds",
                                              "seal_seconds", "eval_capture_seconds", "eval_seconds")]
        row["charged_arm_seconds_excluding_corpus_and_interpreter"] = sum(charged)
        row["charged_with_corpus_seconds"] = sum(charged) + dataset["corpus_seconds"]
    report = {"seed": args.seed, "dataset": dataset, "source_hashes": sources, "optimization": data_order,
              "environment": {"python": platform.python_version(), "torch": str(torch.__version__),
                              "numpy": np.__version__, "scipy": scipy.__version__, "host": platform.platform(),
                              "threads": torch.get_num_threads(), "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
              "end_to_end_process_seconds_since_python_entry": time.perf_counter()-START, "arms": records}
    save_json(path / "result.json", report)
    print(json.dumps({k: [v["status"], v.get("accuracy"), v.get("nll")] for k, v in records.items()}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", choices=(71, 137, 263), type=int, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
