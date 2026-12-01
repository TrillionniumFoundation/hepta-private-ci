"""Independent NumPy/SciPy forward replay of published HypoLoop FNO checkpoints.

This does not rerun the LLM planner or train any checkpoint. The forward is a
literal independent implementation of PDEBench FNO1d @ 4ff3e3a4aa1561721b5571fa3a048a0a463e0568.
It evaluates all released E examples and reports preservation drift separately.
"""
from pathlib import Path
import csv
import hashlib
import json
import struct
import time
import numpy as np
from scipy.fft import rfft, irfft
from scipy.special import erf

HERE = Path(__file__).resolve().parent
ROOT = HERE / "hypoloop_assets/HypoLoop"
OUT = HERE / "reproduction/hypoloop_burgers"


def read_safe(path):
    raw = path.read_bytes()
    n = struct.unpack("<Q", raw[:8])[0]
    if not 0 < n < len(raw) - 8:
        raise ValueError("Invalid safetensors header extent")
    header = json.loads(raw[8:8+n])
    complex_names = json.loads(header.get("__metadata__", {}).get("complex_keys", "[]"))
    state = {}
    for name, entry in header.items():
        if name == "__metadata__":
            continue
        if entry["dtype"] != "F32":
            raise ValueError("This replay supports F32 source entries only")
        lo, hi = entry["data_offsets"]
        shape = entry["shape"]
        if not (0 <= lo <= hi <= len(raw)-8-n) or hi-lo != int(np.prod(shape))*4:
            raise ValueError("Invalid tensor extent")
        x = np.frombuffer(raw, dtype="<f4", count=(hi-lo)//4, offset=8+n+lo).reshape(shape).copy()
        if not np.isfinite(x).all():
            raise ValueError("Nonfinite source parameter")
        if name in complex_names:
            assert x.shape[-1] == 2
            x = x[..., 0] + 1j*x[..., 1]
        state[name] = x
    return state, hashlib.sha256(raw).hexdigest()


def gelu(x):
    return 0.5*x*(1+erf(x/np.sqrt(np.float32(2.0))))


def forward(w, x, grid, return_features=False):
    x = np.asarray(x, np.float32)
    g = np.broadcast_to(grid[None, :, None], (*x.shape[:2], 1))
    h = np.concatenate((x, g), axis=-1) @ w["fc0.weight"].T + w["fc0.bias"]
    h = np.pad(h.transpose(0, 2, 1), ((0, 0), (0, 0), (0, 2)))
    for k in range(4):
        spectrum = rfft(h, axis=-1)
        out = np.zeros((h.shape[0], 20, h.shape[-1]//2+1), np.complex64)
        out[..., :12] = np.einsum("bix,iox->box", spectrum[..., :12], w[f"conv{k}.weights1"])
        spectral = irfft(out, n=h.shape[-1], axis=-1)
        pointwise = np.einsum("oi,bix->box", w[f"w{k}.weight"][..., 0], h) + w[f"w{k}.bias"][None, :, None]
        h = spectral + pointwise
        if k < 3:
            h = gelu(h)
    h = h[..., :-2].transpose(0, 2, 1)
    h = gelu(h @ w["fc1.weight"].T + w["fc1.bias"])
    if return_features:
        return h
    return (h @ w["fc2.weight"].T + w["fc2.bias"])[..., 0]


def rel_per_row(pred, target):
    return np.linalg.norm(pred-target, axis=1)/np.maximum(np.linalg.norm(target, axis=1), 1e-12)


def bootstrap_gain(fixed, dynamic, seed=20261201):
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(fixed), size=(10000, len(fixed)))
    f, d = fixed[indices].mean(axis=1), dynamic[indices].mean(axis=1)
    return np.quantile(100*(f-d)/f, [0.025, 0.975]).tolist()

