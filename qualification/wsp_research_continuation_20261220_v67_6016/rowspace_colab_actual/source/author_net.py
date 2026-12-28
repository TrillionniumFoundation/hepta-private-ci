"""A tiny MLP held as plain numpy arrays: the object the LLM writes.

Layers are stored as ``W[l]`` with shape ``[out, in]`` and ``b[l]`` with shape ``[out]``.
Hidden layers use ``act`` (relu or tanh); the last layer is linear (logits for
classification, the prediction itself for regression).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

ACTS = {
    "relu": lambda z: np.maximum(z, 0.0),
    "tanh": np.tanh,
    "sigmoid": lambda z: 1.0 / (1.0 + np.exp(-np.clip(z, -60, 60))),
}


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


@dataclass
class MLP:
    W: list[np.ndarray]
    b: list[np.ndarray]
    act: str = "relu"
    # human-readable meaning of hidden units: units[l][u] = "text"
    units: list[dict[int, str]] = field(default_factory=list)

    @property
    def sizes(self) -> list[int]:
        return [self.W[0].shape[1]] + [w.shape[0] for w in self.W]

    @property
    def n_params(self) -> int:
        return int(sum(w.size + b.size for w, b in zip(self.W, self.b)))

    def validate(self, n_in: int, n_out: int, max_hidden: int = 64, max_layers: int = 3) -> None:
        if self.act not in ACTS:
            raise ValueError(f"unknown activation {self.act!r}; use one of {sorted(ACTS)}")
        if len(self.W) != len(self.b) or not self.W:
            raise ValueError("W and b must be non-empty lists of equal length")
        if len(self.W) - 1 > max_layers:
            raise ValueError(f"at most {max_layers} hidden layers")
        prev = n_in
        for i, (w, b) in enumerate(zip(self.W, self.b)):
            if w.ndim != 2 or w.shape[1] != prev:
                raise ValueError(f"W[{i}] has shape {w.shape}, expected [*, {prev}]")
            if b.shape != (w.shape[0],):
                raise ValueError(f"b[{i}] has shape {b.shape}, expected ({w.shape[0]},)")
            if i < len(self.W) - 1 and w.shape[0] > max_hidden:
                raise ValueError(f"hidden layer {i} has {w.shape[0]} units (max {max_hidden})")
            if not (np.isfinite(w).all() and np.isfinite(b).all()):
                raise ValueError(f"layer {i} contains NaN/inf")
            prev = w.shape[0]
        if prev != n_out:
            raise ValueError(f"output layer has {prev} units, expected {n_out}")

    def hidden(self, X: np.ndarray) -> list[np.ndarray]:
        """Activations of every hidden layer."""
        f = ACTS[self.act]
        h, out = np.asarray(X, dtype=np.float64), []
        for w, b in zip(self.W[:-1], self.b[:-1]):
            h = f(h @ w.T + b)
            out.append(h)
        return out

    def forward(self, X: np.ndarray) -> np.ndarray:
        hs = self.hidden(X)
        h = hs[-1] if hs else np.asarray(X, dtype=np.float64)
        return h @ self.W[-1].T + self.b[-1]

    # ---- persistence -------------------------------------------------------
    def to_npz_dict(self, prefix: str = "") -> dict[str, np.ndarray]:
        d: dict[str, np.ndarray] = {}
        for i, (w, b) in enumerate(zip(self.W, self.b)):
            d[f"{prefix}W{i}"] = w.astype(np.float64)
            d[f"{prefix}b{i}"] = b.astype(np.float64)
        return d

    def meta(self) -> dict:
        return {"act": self.act, "units": [{str(k): v for k, v in layer.items()} for layer in self.units]}

    def save(self, path: str | Path) -> None:
        path = Path(path)
        np.savez(path, **self.to_npz_dict(), meta=np.array(json.dumps(self.meta())))

    @classmethod
    def from_npz(cls, data, prefix: str = "", meta: dict | None = None) -> "MLP":
        W, b, i = [], [], 0
        while f"{prefix}W{i}" in data:
            W.append(np.asarray(data[f"{prefix}W{i}"], dtype=np.float64))
            b.append(np.asarray(data[f"{prefix}b{i}"], dtype=np.float64))
            i += 1
        if meta is None:
            meta = json.loads(str(data["meta"])) if "meta" in data else {}
        units = [{int(k): v for k, v in layer.items()} for layer in meta.get("units", [])]
        return cls(W=W, b=b, act=meta.get("act", "relu"), units=units)

    @classmethod
    def load(cls, path: str | Path) -> "MLP":
        with np.load(path, allow_pickle=False) as data:
            return cls.from_npz({k: data[k] for k in data.files})
