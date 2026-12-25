"""The generated script prepends only TRAIN (the quantized A segments)."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch


def run(train):
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required")
    start = time.perf_counter()
    names = sorted(train)
    lengths = np.array([len(train[k]) for k in names], dtype=np.int64)
    padded = np.zeros((len(names), max(lengths)), dtype="float64")
    for j, name in enumerate(names):
        padded[j, :lengths[j]] = np.array(train[name]) / (1 << 24)
    y = torch.as_tensor(padded, device="cuda", dtype=torch.float64)
    sizes = torch.as_tensor(lengths, device="cuda")
    m = torch.arange(32, 993, dtype=torch.float64, device="cuda")
    a = (m[None, :]/1024).repeat(len(names), 1).requires_grad_()
    x = y[:, :1]
    loss = torch.zeros_like(a)
    for t in range(1, y.shape[1]):
        valid = (t < sizes[:, None])
        u = y[:, t:t+1]
        loss = loss + torch.where(valid, 0.5*(x-u).square(), 0.)
        x = torch.where(valid, a*x+(1-a)*u, x)
    avg = loss/(sizes[:, None]-1)
    derivative, = torch.autograd.grad(avg.sum(), a)
    eta_grad = derivative*a*(1-a)
    matrix = torch.stack([avg, eta_grad], dim=2).detach().cpu().numpy().astype("<f8")
    if not np.isfinite(matrix).all() or matrix.shape != (10, 961, 2):
        raise ArithmeticError("invalid output")
    np.save("derivatives.npy", matrix, allow_pickle=False)
    print(json.dumps(dict(device=torch.cuda.get_device_name(), torch=str(torch.__version__),
                          peak_bytes=torch.cuda.max_memory_allocated(),
                          seconds=time.perf_counter()-start, shape=list(matrix.shape), order=names,
                          sha256=hashlib.sha256(Path("derivatives.npy").read_bytes()).hexdigest()),
                     sort_keys=True))


if __name__ == "__main__":
    run(TRAIN)
