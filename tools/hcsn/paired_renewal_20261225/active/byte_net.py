"""A causal next-byte panel with 25k parameters and zero state at each 64-step chunk."""

import copy
import hashlib
import json
import math
from pathlib import Path
import random
import time
import torch
import torch.nn as nn
import torch.nn.functional as F
from paired import speed, propagate, RHO, CURVE, kernel

FULL = "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"
PREFIX = "5ae4212bb0bb1ec1fdb726e993f206a5cadc972350e69579e18565c0d70d0d75"
METHODS = ["pair", "flat", "restart", "lif", "gru", "attention"]
SEEDS = [113, 227, 349]


def check(text):
    if hashlib.sha256(text).hexdigest() != PREFIX or max(text) >= 128:
        raise ValueError("text")
    return text


def raw(path):
    whole = Path(path).read_bytes()
    if hashlib.sha256(whole).hexdigest() != FULL:
        raise ValueError("archive")
    return check(whole[:327683])


def split(text, device):
    a = torch.tensor(list(check(text)), device=device, dtype=torch.long)
    train, val, test = a.split([262145, 32769, 32769])

    def panel(x):
        return x[:-1].reshape(-1, 64), x[1:].reshape(-1, 64)

    return train, panel(val), panel(test)


class Net(nn.Module):
    def __init__(self, name):
        super().__init__()
        self.name = name
        self.input = nn.Embedding(128, 32 if name == "attention" else 48)
        if name == "attention":
            self.pos = nn.Parameter(0.04 * torch.randn(1, 64, 32))
            self.model = nn.TransformerEncoderLayer(
                32, 4, 160, dropout=0.0, activation="gelu", batch_first=True
            )
            self.register_buffer(
                "mask", torch.triu(torch.ones(64, 64, dtype=torch.bool), 1)
            )
            width = 32
        elif name == "gru":
            self.model = nn.GRU(48, 46, batch_first=True)
            width = 46
        elif name == "lif":
            self.one = nn.Linear(48, 76)
            self.two = nn.Linear(76, 76)
            width = 76
        elif name in ["pair", "flat", "restart"]:
            self.one = nn.Linear(48, 48)
            self.two = nn.Linear(96, 48)
            self.register_buffer(
                "table", torch.tensor(CURVE["pieces"], dtype=torch.float32)
            )
            self.register_buffer("filter", kernel(64, self.table))
            width = 96
        else:
            raise ValueError(name)
        self.head = nn.Linear(width, 128)

    @staticmethod
    def fire(u):
        out = []
        m = torch.zeros_like(u[:, 0])
        for item in u.unbind(1):
            m = 0.75 * m + item
            s = torch.sigmoid(5 * (m - 0.5))
            z = (m >= 0.5).to(m) + (s - s.detach())
            out.append(z)
            m = m - 0.5 * z
        return torch.stack(out, 1)

    def wires(self, x):
        v = speed(x, self.table)
        if self.name == "restart":
            d = (RHO / (2 * math.pi)) * torch.sin(2 * math.pi * v)
            return self.filter @ (2 * torch.cat((v + d, v - d), -1) - 1)
        return propagate(v, rho=0 if self.name == "flat" else RHO, filt=self.filter)[0]

    def features(self, x):
        e = self.input(x)
        if self.name == "attention":
            return self.model(e + self.pos, src_mask=self.mask)
        if self.name == "gru":
            return self.model(e)[0]
        if self.name == "lif":
            return self.fire(self.two(self.fire(self.one(e))))
        return self.wires(self.two(self.wires(self.one(e))))

    def forward(self, x):
        return self.head(self.features(x))


@torch.inference_mode()
def assess(net, panel):
    net.eval()
    x, y = panel
    out = torch.cat([net(batch) for batch in x.split(64)])
    loss = F.cross_entropy(out.flatten(0, 1), y.flatten(), reduction="none") / math.log(
        2
    )
    if not torch.isfinite(loss).all():
        raise ArithmeticError("nonfinite")
    return dict(
        bpb=float(loss.double().mean()),
        correct=int((out.argmax(-1) == y).sum()),
        n=y.numel(),
        blocks=loss.unflatten(0, (-1, 512)).double().mean(1).tolist(),
    )


@torch.inference_mode()
def causal(net, panel):
    net.eval()
    x = panel[0][:16]
    v = x.clone()
    v[:, 32:] = (v[:, 32:] + 13) % 128
    first, second = net(x), net(v)
    err = float((first[:, :32] - second[:, :32]).abs().max())
    effect = float((first[:, 32:] - second[:, 32:]).abs().max())
    if err > 1e-5 or not effect > 1e-7:
        raise ArithmeticError((err, effect))
    return [err, effect]


def sync(device):
    if device == "cuda":
        torch.cuda.synchronize()
    return time.perf_counter()


def fit(name, seed, train, val, test, steps, interval, device):
    torch.manual_seed(seed)
    net = Net(name).to(device)
    before = causal(net, val)
    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
    start = sync(device)
    cpu = time.process_time()
    opt = torch.optim.AdamW(net.parameters(), lr=0.003, weight_decay=0.01)
    positions = torch.randint(
        len(train) - 64,
        (steps, 16),
        generator=torch.Generator().manual_seed(seed + 3900),
    ).to(device)
    offsets = torch.arange(64, device=device)
    hist = []
    best = math.inf
    for index, row in enumerate(positions, 1):
        net.train()
        ids = row[:, None] + offsets
        opt.zero_grad(set_to_none=True)
        logits = net(train[ids])
        loss = F.cross_entropy(logits.flatten(0, 1), train[ids + 1].flatten())
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        opt.step()
        if index % interval == 0:
            score = assess(net, val)["bpb"]
            if score < best:
                best = score
                chosen = copy.deepcopy(net.state_dict())
                which = index
            hist.append([index, score, sync(device) - start])
    net.load_state_dict(chosen)
    wall = sync(device) - start
    consumed = time.process_time() - cpu
    peak = torch.cuda.max_memory_allocated() if device == "cuda" else None
    if abs(assess(net, val)["bpb"] - best) > 1.0e-5:
        raise ValueError("replay")
    return dict(
        seed=seed,
        method=name,
        parameters=sum(p.numel() for p in net.parameters()),
        steps=steps,
        history=hist,
        best=which,
        validation=best,
        wall=wall,
        process=consumed,
        peak_bytes=peak,
        test=assess(net, test),
        causal_before=before,
        causal_after=causal(net, test),
        index_digest=hashlib.sha256(positions.cpu().numpy().tobytes()).hexdigest(),
    )


def run(text, device, steps=300, seeds=SEEDS, methods=METHODS, interval=50):
    torch.set_num_threads(1)
    if device == "cuda":
        if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name():
            raise ValueError("T4 required")
        u = torch.arange(65, dtype=torch.float32, device=device)
        if not u.is_cuda or (u @ u).item() != 89440:
            raise ArithmeticError("device proof")
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
    t = sync(device)
    train, val, test = split(text, device)
    meta = dict(
        device=device,
        gpu=torch.cuda.get_device_name() if device == "cuda" else None,
        torch=str(torch.__version__),
        text=PREFIX,
        load=sync(device) - t,
        records=[],
    )
    t = sync(device)
    for name in methods:
        warm = tuple(a[:8] for a in val)
        fit(name, 53, train, warm, warm, 1, 1, device)
    meta["warmup"] = sync(device) - t
    for seed in seeds:
        order = list(methods)
        random.Random(seed + 348).shuffle(order)
        for method in order:
            r = fit(method, seed, train, val, test, steps, interval, device)
            meta["records"].append(r)
            print(
                seed,
                method,
                round(r["validation"], 4),
                round(r["test"]["bpb"], 4),
                round(r["wall"], 3),
                flush=True,
            )
            Path("byte_" + device + ".json").write_text(
                json.dumps(meta, allow_nan=False, separators=(",", ":")) + "\n"
            )
    return meta
