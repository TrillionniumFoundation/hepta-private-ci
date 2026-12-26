"""A short-context routing encoder comparison. No holdout labels enter this code."""

import base64
import json
import hashlib
import math
import sys
import time
import zlib
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F
from torch.optim.adam import adam

from abandonment import transmit, quotes_to_coordinates
from contract_table import coefficients, fast, physical, pair

ARMS = ["phase", "plain", "sigmoid", "lif", "gru", "attention", "conv"]
SEEDS = [3911, 3923, 3947]
N = 25
WIDTH = 32
RHO = 0.85
INPUT = "26b31f768c16fa70ee0ef45d0d945f59224b7c7ae3c80d12bf242572439e3eb8"


def lag(v):
    return torch.cat([torch.zeros_like(v[:, :1]), v[:, :-1]], 1)


def amount(drive, co, amt, with_phase, truth):
    voltage, rate = drive.chunk(2, -1)
    rho = RHO if with_phase else 0.0
    if truth:
        h, m = physical(voltage.double(), rate.double().tanh())
        v = torch.stack(pair(h, m), -1)
        msgs, _ = transmit(v, rho=rho)
        y = quotes_to_coordinates(msgs)
        out = y - 0.5 * lag(y) + 0.5
        return (2 * out.flatten(2) - 1).float()
    h, m = fast(voltage, rate.tanh(), co, amt)
    v = torch.stack(pair(h, m), -1)
    if with_phase:
        d = v * (2 * math.pi)
        a = lag(d)
        b = a + lag(a)
        shift = (
            torch.sin(d)
            + torch.sin(a + d)
            - torch.sin(a)
            + torch.sin(b + d)
            - torch.sin(b)
        )
        v = v + shift * (rho / (6 * math.pi)) * v.new_tensor([1.0, -1.0])
    return 2 * v.flatten(2) - 1


def spiking(x):
    voltage = 0.0
    result = []
    for term in x.unbind(1):
        val = voltage * 0.5 + term
        soft = torch.sigmoid(4 * (val - 0.35))
        fire = (val > 0.35).to(x.dtype) + (soft - soft.detach())
        result.append(fire)
        voltage = val * (1 - fire.detach())
    return 2 * torch.stack(result, 1) - 1


class Model(nn.Module):
    def __init__(self, arm, width, classes, tables):
        super().__init__()
        self.arm = arm
        self.word = nn.Embedding(width, WIDTH, padding_idx=0)
        self.head = nn.Sequential(
            nn.LayerNorm(2 * WIDTH), nn.Linear(2 * WIDTH, classes)
        )
        step = torch.arange(N)
        dist = step[:, None] - step[None, :]
        self.register_buffer("leak", 0.5 ** dist.clamp_min(0).float() * (dist >= 0))
        self.tables = tables
        if arm == "gru":
            self.cell = nn.GRU(WIDTH, WIDTH, batch_first=True)
        elif arm == "attention":
            freq = torch.exp(-torch.arange(0, WIDTH, 2) * (math.log(10000) / WIDTH))
            phase = step[:, None] * freq
            self.register_buffer(
                "positions", torch.stack([phase.sin(), phase.cos()], -1).flatten(1)
            )
            self.cell = nn.TransformerEncoderLayer(
                WIDTH,
                4,
                dim_feedforward=64,
                dropout=0.0,
                batch_first=True,
                activation="gelu",
            )
        elif arm == "conv":
            self.cell = nn.Conv1d(WIDTH, WIDTH, 3, padding=1)
        else:
            self.cell = nn.Linear(WIDTH, WIDTH)

    def forward(self, tokens, truth=False):
        valid = tokens != 0
        emb = self.word(tokens)
        if self.arm == "gru":
            y = self.cell(emb)[0]
        elif self.arm == "attention":
            y = self.cell(emb + self.positions, src_key_padding_mask=~valid)
        else:
            if self.arm == "conv":
                z = F.gelu(self.cell(emb.transpose(1, 2)).transpose(1, 2))
            else:
                d = self.cell(emb)
                if self.arm in ("phase", "plain"):
                    z = amount(d, *self.tables, self.arm == "phase", truth)
                elif self.arm == "sigmoid":
                    z = 2 * torch.sigmoid(2 * d) - 1
                else:
                    z = spiking(d)
            y = self.leak @ z
        mask = valid[:, :, None]
        avg = (y * mask).sum(1) / mask.sum(1)
        high = y.masked_fill(~mask, -torch.inf).amax(1)
        return self.head(torch.cat([avg, high], 1))


def digest(x):
    return hashlib.sha256(x.contiguous().cpu().numpy().tobytes()).hexdigest()


def clock(device):
    if device == "cuda":
        torch.cuda.synchronize()
    return time.perf_counter()


def matrix(rows, device):
    if not all(1 <= len(r) <= N for r in rows):
        raise ValueError("sequences")
    return torch.tensor([r + [0] * (N - len(r)) for r in rows], device=device)


def train(item, seed, arm, steps, device, tables, short):
    torch.manual_seed(seed)
    model = Model(arm, item["vocabulary"], item["classes"], tables).to(device)
    p = list(model.parameters())
    moments = [torch.zeros_like(a) for a in p]
    sq = [torch.zeros_like(a) for a in p]
    ts = [torch.tensor(0.0) for a in p]
    x = matrix(item["train"], device)
    y = torch.tensor(item["labels"], device=device)
    indices = torch.randint(
        len(y), (steps, 128), generator=torch.Generator().manual_seed(seed + 70)
    ).to(device)
    history = []
    start = clock(device)
    for step, j in enumerate(indices):
        model.zero_grad(set_to_none=True)
        scores = model(x[j])
        loss = F.cross_entropy(scores, y[j])
        loss.backward()
        with torch.no_grad():
            adam(
                p,
                [q.grad for q in p],
                moments,
                sq,
                [],
                ts,
                amsgrad=False,
                beta1=0.9,
                beta2=0.999,
                lr=0.004,
                weight_decay=0.0,
                eps=1e-8,
                maximize=False,
            )
        if step in (0, 63, steps - 1):
            history.append([step + 1, float(loss.detach())])
    elapsed = clock(device) - start
    model.eval()
    with torch.no_grad():
        query = matrix(item["queries"], device)
        if short:
            query = query[:24]
        start = clock(device)
        scores = model(query)
        observed = clock(device) - start
        assert bool(torch.isfinite(scores).all())
        top, ix = scores.topk(2, dim=1)
        result = dict(
            model=arm,
            seed=seed,
            train=elapsed,
            test=observed,
            history=history,
            stream=digest(indices),
            parameters=sum(t.numel() for t in p),
            first=ix[:, 0].tolist(),
            second=ix[:, 1].tolist(),
            raw=base64.b64encode(
                zlib.compress(scores.float().cpu().numpy().astype("<f4").tobytes(), 9)
            ).decode(),
        )
        if arm in ("phase", "plain"):
            start = clock(device)
            actual = model(query, True)
            physical_seconds = clock(device) - start
            result["physical"] = dict(
                seconds=physical_seconds,
                n=len(query),
                price_words=query.numel() * WIDTH,
                max_gap=float((scores - actual).abs().max()),
                changed=int((scores.argmax(-1) != actual.argmax(-1)).sum()),
            )
    return result


def experiment(payload, device, short=False):
    if hashlib.sha256(payload).hexdigest() != INPUT:
        raise ValueError("data")
    torch.set_num_threads(1)
    if device == "cuda":
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
    tables = tuple(v.to(device) for v in coefficients())
    trace = {}
    for mode, item in json.loads(payload).items():
        rows = []
        for j, seed in enumerate(SEEDS[:1] if short else SEEDS):
            arms = ARMS[2 * j :] + ARMS[: 2 * j]
            for arm in arms:
                q = train(item, seed, arm, 2 if short else 192, device, tables, short)
                rows.append(q)
                print(
                    mode, seed, arm, round(q["train"], 4), q.get("physical"), flush=True
                )
        trace[mode] = rows
    return dict(
        inputs=INPUT,
        device=device,
        torch=str(torch.__version__),
        steps=2 if short else 192,
        tables=[digest(a) for a in tables],
        records=trace,
    )


if __name__ == "__main__":
    result = experiment(Path(sys.argv[1]).read_bytes(), "cpu", True)
    Path(sys.argv[2]).write_text(
        json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n"
    )
