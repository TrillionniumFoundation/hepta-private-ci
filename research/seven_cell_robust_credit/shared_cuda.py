"""Independent subset maximization. The generated run file starts with A_ONLY."""
from hashlib import sha256
import json
from pathlib import Path
import time

import numpy as np

K = (0, 1, 2, 3, 4, 8, 16, 32, 64, 128, 256, 4096)


def extra():
    # Include negative and zero entries as well as both directions. These are
    # synthetic tests of the shared-budget optimum, not more datasets.
    rng = np.random.default_rng(307185)
    sets = []
    for j in range(128):
        rows = []
        for g in range(16):
            n = int(rng.integers(1, 129))
            p, q, z, _ = rng.multinomial(n, [0.2, 0.2, 0.2, 0.4]).tolist()
            rows.append([16*(p-q)+n*(1-2*((g+j)%2)), p, z])
        sets.append(rows)
    return sets


def run(real):
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("requires CUDA")
    t = time.perf_counter()
    ks = torch.tensor(K, device="cuda", dtype=torch.int64)
    cases = real+extra()
    values = []
    for rows in cases:
        if not rows:
            values.append(torch.zeros_like(ks))
            continue
        data = torch.tensor(rows, device="cuda", dtype=torch.int64)
        masks = torch.arange(1<<len(rows), device="cuda", dtype=torch.int64)
        pattern = (masks[:, None]>>torch.arange(len(rows), device="cuda")) & 1
        raw, p, z = (pattern[:, :, None]*data[None, :, :]).sum(1).T[:, :, None]
        # Attack the favorable rows first, then neutral disagreements.
        damage = 32*torch.minimum(p, ks)+16*torch.minimum(z, torch.clamp(ks-p, min=0))
        values.append((raw-damage).max(0).values)
    result = torch.stack(values)
    if not result.is_cuda or tuple(result.shape) != (384, 12):
        raise ValueError("output")
    np.save("optima.npy", result.cpu().numpy().astype("<i8"), allow_pickle=False)
    print(json.dumps(dict(device=torch.cuda.get_device_name(), torch=str(torch.__version__),
                          shape=list(result.shape), seconds=time.perf_counter()-t,
                          peak_bytes=torch.cuda.max_memory_allocated(),
                          sha256=sha256(Path("optima.npy").read_bytes()).hexdigest()), sort_keys=True))


if __name__ == "__main__":
    run(A_ONLY)
