"""Second moments of each LoRA module's inputs, C = E[x x^T].

On-disk format (one directory per data role, e.g. ``newtask``, ``guard_practice``, ``guard_practice_a``):

    <stats_root>/<role>/<module_key>.npz    arrays n (int), mean [in] (float64), second [in, in] (float64)
    <stats_root>/<role>/meta.json           free-form provenance (optional)

``Moments(dir)`` reads such a directory lazily; ``Moments({key: C})`` wraps in-memory arrays. Every operator in
:mod:`wsp_cl.operators` accepts either a ``Moments`` or a plain ``{key: C}`` mapping. Only numpy is needed.
Recording the moments on a real policy needs a forward pass of the policy (one forward pre-hook per adapted Linear
that accumulates x and x x^T in float64); that part depends on the policy stack and is not part of this package.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import numpy as np

from wsp_cl.lora import sort_keys


class StatsRoot:
    """A directory of roles, <root>/<role>/<key>.npz, as ``Moments`` per role (raw by default)."""

    def __init__(self, root: str | Path, *, raw: bool = True, cache: bool = False):
        self.root, self.raw, self.cache = Path(root), raw, cache
        self._roles: dict[str, "Moments"] = {}

    def __getitem__(self, role: str) -> "Moments":
        if role not in self._roles:
            self._roles[role] = Moments(self.root / role, raw=self.raw, cache=self.cache)
        return self._roles[role]

    def acts(self, role: str, key: str) -> dict[str, Any]:
        """{"n", "mean", "second"} of one module, the ACTS(role, key) accessor of the agent's kernel prelude."""
        return read_moment(self.root / role / f"{key}.npz")


def checked_second(C: Any, key: str = "?") -> np.ndarray:
    """C as a float64, finite, symmetrized square matrix."""
    C = np.asarray(C, np.float64)
    if C.ndim != 2 or C.shape[0] != C.shape[1]:
        raise ValueError(f"{key}: a second moment is square, got shape {C.shape}")
    if not np.isfinite(C).all():
        raise ValueError(f"{key}: non-finite second moment")
    return (C + C.T) / 2


def write_moment(path: str | Path, n: int, mean: np.ndarray, second: np.ndarray) -> None:
    """Write one module's statistics in the format above."""
    np.savez(path, n=np.int64(n), mean=np.asarray(mean, np.float64), second=np.asarray(second, np.float64))


def read_moment(path: str | Path) -> dict[str, Any]:
    """{"n", "mean", "second"} of one .npz file (no pickles)."""
    with np.load(path, allow_pickle=False) as z:
        return {"n": int(np.asarray(z["n"]).reshape(-1)[0]), "mean": np.array(z["mean"], np.float64),
                "second": np.array(z["second"], np.float64)}


class Moments(Mapping):
    """Second moments by module key, read lazily and cached.

    m[key] is C (float64, symmetrized); m.eigh(key) = (eigenvalues descending, clipped at 0; eigenvectors as columns);
    m.n(key), m.mean(key) are known for statistics read from a directory; m.provenance() is a small JSON record.
    cache=False keeps nothing in memory (a pi0.5 role holds about 4 GB of float64).
    raw=True returns the stored arrays as they are (no symmetrization), which bit-exact rebuilds of the submitted
    programs need. n: sample counts for in-memory statistics ({key: n} or one int for all keys)."""

    def __init__(self, source: str | Path | Mapping[str, Any], *, cache: bool = True, raw: bool = False,
                 n: int | Mapping[str, int] | None = None):
        self.cache = cache
        self.raw = raw
        self._second: dict[str, np.ndarray] = {}
        self._stats: dict[str, tuple[int, np.ndarray]] = {}
        self._eig: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        self._provenance: dict[str, Any] | None = None
        if isinstance(source, (str, Path)):
            self.root: Path | None = Path(os.path.abspath(source))
            if not self.root.is_dir():
                raise FileNotFoundError(f"activation statistics dir {self.root} does not exist")
            self._keys = sort_keys(p.name[: -len(".npz")] for p in self.root.glob("*.npz"))
            meta = self.root / "meta.json"
            self.meta = json.loads(meta.read_text()) if meta.exists() else {}
        else:
            self.root, self.meta = None, {}
            self._keys = sort_keys(source)
            for key in self._keys:
                C = np.asarray(source[key], np.float64)
                self._second[key] = C if raw else checked_second(C, key)
                if n is not None:
                    self._stats[key] = (int(n if isinstance(n, (int, np.integer)) else n[key]),
                                        np.zeros(C.shape[0]))
        self._keyset = set(self._keys)

    def __getitem__(self, key: str) -> np.ndarray:
        hit = self._second.get(key)
        if hit is not None:
            return hit
        if self.root is None or key not in self._keyset:
            raise KeyError(key)
        n, mean, C = self._load(key)
        if self.cache:
            self._second[key], self._stats[key] = C, (n, mean)
        return C

    def __iter__(self) -> Iterator[str]:
        return iter(self._keys)

    def __len__(self) -> int:
        return len(self._keys)

    def __contains__(self, key: object) -> bool:
        return key in self._keyset

    def _load(self, key: str) -> tuple[int, np.ndarray, np.ndarray]:
        z = read_moment(self.root / f"{key}.npz")
        C = z["second"] if self.raw else checked_second(z["second"], key)
        if z["mean"].shape != (C.shape[0],) or z["n"] <= 0:
            raise ValueError(f"{self.root / key}.npz: mean {z['mean'].shape}, n {z['n']} do not fit second {C.shape}")
        return z["n"], z["mean"], C

    def _stat(self, key: str) -> tuple[int, np.ndarray]:
        if key not in self._stats:
            if self.root is None:
                raise KeyError(f"{key}: n and mean are unknown (pass n= for in-memory statistics)")
            n, mean, C = self._load(key)
            if not self.cache:
                return n, mean
            self._second.setdefault(key, C)
            self._stats[key] = (n, mean)
        return self._stats[key]

    def n(self, key: str) -> int:
        return self._stat(key)[0]

    def mean(self, key: str) -> np.ndarray:
        return self._stat(key)[1]

    def eigh(self, key: str) -> tuple[np.ndarray, np.ndarray]:
        hit = self._eig.get(key)
        if hit is None:
            w, U = np.linalg.eigh(checked_second(self[key], key))
            hit = (np.clip(w[::-1], 0.0, None), np.ascontiguousarray(U[:, ::-1]))
            if self.cache:
                self._eig[key] = hit
        return hit

    def provenance(self) -> dict[str, Any]:
        if self._provenance is None:
            if self.root is None:
                self._provenance = {"path": None, "n_modules": len(self._keys)}
            else:
                h = hashlib.sha256()
                for key in self._keys:
                    h.update(f"{key}\0".encode())
                    h.update(hashlib.sha256((self.root / f"{key}.npz").read_bytes()).digest())
                self._provenance = {"path": str(self.root), "sha256": h.hexdigest(), "n_modules": len(self._keys)}
        return self._provenance


def as_moments(cov: Moments | str | Path | Mapping[str, Any], keys=None, name: str = "cov", *,
               raw: bool = False) -> Moments:
    """cov as Moments, checking that every key in keys has statistics."""
    m = cov if isinstance(cov, Moments) else Moments(cov, raw=raw)
    if keys is not None:
        missing = [k for k in keys if k not in m]
        if missing:
            raise KeyError(f"{name}: no statistics for {len(missing)} modules, e.g. {missing[:3]}")
    return m
