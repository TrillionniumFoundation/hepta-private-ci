"""Synthetic finite-population validation on one CUDA worker. No dataset inputs."""
import hashlib
import json
import time

import numpy as np
import torch

SEED, REPS = 731957, 32768
MODES = ("finite", "exact", "fixed")
CASES = ("balanced", "loss", "edge", "saving", "rare")
DEVICE = "cuda"


def pool(n, case):
    k, win, lose = {
        "balanced": (n//2, 17, -17), "loss": (15*n//16-1, 1, -15),
        "edge": (9*n//16, 17, -17), "saving": (n, 1, -15),
        "rare": (15*n//16, 1, -15)}[case]
    return [win]*k + [lose]*(n-k)


def evaluate(x, threshold):
    _, n = x.shape
    remaining = torch.arange(n, 0, -1, device=x.device)
    cumulative = x.cumsum(1)
    accept = cumulative > 17*(remaining-1)
    retain = cumulative <= -17*(remaining-1)
    prior = cumulative-x
    ceiling = torch.minimum(-prior, 17*remaining)
    d = 4*(17*remaining+ceiling)
    v = x*remaining-ceiling
    capitals = {}
    for mode, base, delta in (("finite", d, v), ("fixed", torch.full_like(x, 68), x)):
        capital = torch.zeros_like(x, dtype=torch.float64)
        for j in (1, 2, 3, 4):
            fraction = (base+j*delta).double()/base.clamp_min(1)
            capital += torch.where(base <= 0, 1., fraction).cumprod(1)
        capitals[mode] = capital >= 4*threshold
    capitals["exact"] = torch.zeros_like(accept)
    results = {}
    for mode in MODES:
        flags = (accept | capitals[mode]) & ~retain
        t = (flags | retain).to(torch.int32).argmax(1, keepdim=True)
        go = flags.gather(1, t)
        results[mode] = torch.where(go, t+1, -t-1).flatten()
    return torch.stack([results[m] for m in MODES], 1)


def main():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required")
    torch.manual_seed(SEED)
    started = time.monotonic()
    report = {"device": torch.cuda.get_device_name(), "torch": str(torch.__version__),
              "seed": SEED, "reps": REPS, "rows": {}}
    audit = {}
    for n in (64, 256):
        for case in CASES:
            population = torch.tensor(pool(n, case), device=DEVICE)
            keys = torch.rand((REPS, n), device=DEVICE, dtype=torch.float64)
            ordered, perm = keys.sort(1)
            if torch.any(ordered[:, 1:] == ordered[:, :-1]).item():
                raise RuntimeError("random key collision")
            x = population[perm]
            tag = f"{n}_{case}"
            audit[tag] = x[:64].cpu().numpy().astype("i1")
            for h in (20, 92160):
                output = evaluate(x, h).cpu().numpy()
                if np.any(output == 0) or np.any(np.abs(output) > n):
                    raise RuntimeError("invalid stopping time")
                label = f"{tag}_{h}"
                audit[label] = output[:64].astype("<i2")
                rows = {}
                for j, mode in enumerate(MODES):
                    t = output[:, j]
                    rows[mode] = [[k, int(((t > 0) & (t <= k)).sum()),
                                   int(np.minimum(abs(t), k).sum())] for k in (n//4, n//2, n)]
                report["rows"][label] = rows
    np.savez_compressed("finite_samples.npz", **audit)
    torch.cuda.synchronize()
    report["seconds"] = round(time.monotonic()-started, 4)
    report["peak"] = torch.cuda.max_memory_allocated()
    with open("finite_samples.npz","rb") as f:
        report["sample_hash"] = hashlib.sha256(f.read()).hexdigest()
    print(json.dumps(report, sort_keys=True, separators=(",",":")))


if __name__ == "__main__":
    main()
