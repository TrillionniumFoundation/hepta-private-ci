"""LoRA adapter I/O and low-rank linear algebra for weight-space programming.

An edit is a PEFT LoRA adapter dir: adapter_model.safetensors (F32), adapter_config.json, the policy-side files
copied from the source adapter ("like_dir"), and wsp_edit.json (provenance of the edit). This module reads and
writes such dirs and does the linear algebra of LoRA deltas without forming large dense matrices:

    config, factors = load_adapter(dir)          factors[key] = (A [r, in], B [out, r], scale), float64
    delta_w(A, B, scale)                         dense scale * B @ A (small modules and tests only)
    U, s, Vt = lora_svd(A, B, scale)             thin SVD of Delta-W: QR of B and A^T, then the SVD of the r x r core
    singular_values, frob_norm, inner, difference, from_svd, numerical_rank    the same small-matrix route
    save_adapter(factors, dst, like_dir, edit_meta)   PEFT dir + wsp_edit.json; returns dst
    zero_adapter(like)                           all-zero update
    footprint(edit, base), format_footprint      per module ||dW' - dW||_F / ||dW||_F, ranks, totals
    toy_shapes(), write_toy_adapter(dst)         pi0.5-like adapter dirs at toy sizes, for tests
    python -m wsp_cl.lora info DIR | footprint EDIT --base DIR

Conventions:
- module key = the LoRA target module's name without PEFT's "base_model.model." prefix, e.g.
  "model.paligemma_with_expert.gemma_expert.model.layers.12.mlp.down_proj" or "model.action_out_proj";
- Delta-W of a module is [out, in] (torch Linear layout, y = x W^T): A = lora_A.weight [r, in], B = lora_B.weight
  [out, r], Delta-W = scale * B @ A;
- load_adapter returns PEFT's scale per module (lora_alpha / r, or lora_alpha / sqrt(r) with rsLoRA; rank_pattern and
  alpha_pattern are honoured as peft 0.21.2 matches them). Edited factors are pairs (A, B) with scale 1
  (Delta-W = B @ A); pair() folds a triple's scale into B. Ranks may differ between modules and may be 0 (no update);
- save_adapter writes scale-1 adapters (lora_alpha = r). Its default layout "pad" zero-pads every module to one rank
  R = max(r of like_dir, largest module rank), so an edit of rank <= r(like_dir) has exactly the source adapter's
  tensor names and shapes (a drop-in for PEFT load_adapter / hot-swap). Layout "pattern" instead uses
  r = lora_alpha = largest rank plus rank_pattern / alpha_pattern for the others;
- every module's factor rank, and the stored rank, is at most MAX_RANK (default 64, env WSP_MAX_RANK);
- only the standard library, numpy and safetensors' numpy API are imported (no torch).

Optional guard: paths listed in the environment variable WSP_READONLY_ROOTS (os.pathsep-separated) are never written
by save_adapter / write_toy_adapter.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import struct
import time
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import numpy as np

WEIGHTS = "adapter_model.safetensors"
CONFIG = "adapter_config.json"
EDIT_META = "wsp_edit.json"
PREFIX = "base_model.model."
LORA_A, LORA_B = ".lora_A.weight", ".lora_B.weight"
# like_dir files that are not copied: weights and config are rewritten; manifests describe like_dir, not the edit.
NOT_COPIED = frozenset({WEIGHTS, CONFIG, EDIT_META, "README.md"})
RESERVED_META = ("base_adapter", "operator", "params", "rank", "sha256", "module_ranks", "layout", "like_dir",
                 "created", "code", "numpy", "threads")
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")

RANK_RTOL = 1e-10  # singular values <= RANK_RTOL * the largest count as zero (exact float64 algebra on given factors)
CHANGE_RTOL = 1e-5  # differences <= CHANGE_RTOL * the update's largest singular value are F32 storage noise, not edits
MAX_RANK = int(os.environ.get("WSP_MAX_RANK", "64"))  # largest LoRA rank of any module and of a saved file

Pair = tuple[np.ndarray, np.ndarray]


class Factors(dict):
    """dict module_key -> (A, B, scale) or (A, B). load_adapter sets .source = {"path", "sha256"} of the dir it read,
    which operators copy into their params as provenance."""

    source: dict[str, str] | None = None


# ----------------------------------------------------------------------------------------------- keys and files


def sort_keys(keys: Iterable[str]) -> list[str]:
    """Module keys in natural order (layers.2 before layers.10)."""
    return sorted(keys, key=lambda k: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", k)])


def module_kind(key: str) -> str:
    """Last name component: q_proj, ..., down_proj, time_mlp_in, time_mlp_out, action_in_proj, action_out_proj."""
    return key.rsplit(".", 1)[-1]


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def read_header(path: str | Path) -> tuple[dict[str, dict], dict[str, str]]:
    """(tensors {name: {dtype, shape, data_offsets}}, metadata) of a safetensors file, without reading tensor data."""
    with open(path, "rb") as f:
        (n,) = struct.unpack("<Q", f.read(8))
        header = json.loads(f.read(n))
    meta = header.pop("__metadata__", None) or {}
    return header, meta


def _module_keys(names: Iterable[str], where: Any) -> list[str]:
    keys: dict[str, set[str]] = {}
    bad = []
    for name in names:
        for suffix, tag in ((LORA_A, "A"), (LORA_B, "B")):
            if name.startswith(PREFIX) and name.endswith(suffix):
                keys.setdefault(name[len(PREFIX) : -len(suffix)], set()).add(tag)
                break
        else:
            bad.append(name)
    if bad:
        raise ValueError(f"{where}: tensors that are not plain LoRA factors, e.g. {bad[:3]}")
    half = [k for k, tags in keys.items() if tags != {"A", "B"}]
    if half:
        raise ValueError(f"{where}: modules with only one of lora_A / lora_B, e.g. {half[:3]}")
    return sort_keys(keys)


def module_shapes(like: str | Path | Mapping[str, tuple]) -> dict[str, tuple[int, int, int]]:
    """{module key: (out, in, r)} of an adapter dir (from the safetensors header only) or of factors."""
    if isinstance(like, (str, Path)):
        tensors, _ = read_header(Path(like) / WEIGHTS)
        out = {}
        for key in _module_keys(tensors, like):
            (r, n), (m, r2) = tensors[PREFIX + key + LORA_A]["shape"], tensors[PREFIX + key + LORA_B]["shape"]
            if r != r2:
                raise ValueError(f"{like}: {key} has lora_A rank {r} but lora_B rank {r2}")
            out[key] = (m, n, r)
        return out
    return {k: (np.shape(like[k][1])[0], np.shape(like[k][0])[1], np.shape(like[k][0])[0]) for k in sort_keys(like)}


def read_edit_meta(path: str | Path) -> dict:
    return json.loads((Path(path) / EDIT_META).read_text())


def _readonly_roots() -> list[str]:
    return [os.path.realpath(p) for p in os.environ.get("WSP_READONLY_ROOTS", "").split(os.pathsep) if p]


def refuse_read_only(path: str | Path) -> None:
    """Raise PermissionError if path is one of WSP_READONLY_ROOTS or inside one (e.g. a shared checkpoint store)."""
    p = os.path.realpath(path)
    for ro in _readonly_roots():
        if p == ro or p.startswith(ro.rstrip(os.sep) + os.sep):
            raise PermissionError(f"{path} is inside {ro}, which is listed in WSP_READONLY_ROOTS")


def blas_threads() -> dict[str, str | None]:
    """The BLAS thread settings of this process. OpenBLAS results (eigh, solve, matmul) are bit-reproducible for a
    fixed thread count but differ between counts, so a rebuild compares sha256 only under the same settings."""
    return {k: os.environ.get(k) for k in THREAD_VARS}


def _code_versions_on_disk() -> dict[str, str | None]:
    here = Path(__file__).resolve().parent
    return {name: sha256_file(here / name) if (here / name).exists() else None for name in ("lora.py", "operators.py")}


_CODE_AT_IMPORT = _code_versions_on_disk()


def code_versions() -> dict[str, str | None]:
    """sha256 of this library's source files as they were when this process imported it, recorded in every
    wsp_edit.json (the files on disk may change later while the process runs)."""
    return dict(_CODE_AT_IMPORT)


def jsonable(obj: Any) -> Any:
    """obj with numpy scalars and arrays, tuples and paths turned into JSON types; non-finite floats become strings."""
    if isinstance(obj, Mapping):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set, frozenset)):
        return [jsonable(v) for v in (sorted(obj) if isinstance(obj, (set, frozenset)) else obj)]
    if isinstance(obj, np.ndarray):
        return jsonable(obj.tolist())
    if isinstance(obj, np.generic):
        return jsonable(obj.item())
    if isinstance(obj, float) and not math.isfinite(obj):
        return str(obj)
    if isinstance(obj, Path):
        return str(obj)
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    raise TypeError(f"not JSON-able: {type(obj).__name__}")


# ----------------------------------------------------------------------------------------------- reading


def check_plain_lora(config: Mapping[str, Any], where: Any = "adapter") -> None:
    """Refuse adapters whose Delta-W is not scale * B @ A on the targeted Linear weights."""
    problems = []
    if config.get("peft_type") != "LORA":
        problems.append(f"peft_type {config.get('peft_type')}")
    for flag in ("use_dora", "lora_bias", "fan_in_fan_out", "use_qalora", "use_bdlora"):
        if config.get(flag):
            problems.append(flag)
    if config.get("bias", "none") != "none":
        problems.append(f"bias {config.get('bias')}")
    # peft 0.21.2 variants whose forward is not x -> x + scale * B A x on the original base weight: aLoRA (applied
    # only after invocation tokens), KaSA (rewrites the base weight, diagonal between A and B), MonteCLoRA (sampling),
    # Arrow (routing)
    for field in ("modules_to_save", "target_parameters", "trainable_token_indices", "layer_replication",
                  "alora_invocation_tokens", "kasa_config", "monteclora_config", "arrow_config"):
        if config.get(field):
            problems.append(field)
    # initialisations that rewrite the base weight (W_res = W - B0 A0) unless converted when saved
    init = config.get("init_lora_weights", True)
    if isinstance(init, str) and init.lower().startswith(("pissa", "olora", "loftq", "corda", "lora_ga")):
        problems.append(f"init_lora_weights {init}")
    if problems:
        raise ValueError(f"{where}: not a plain LoRA adapter ({', '.join(problems)})")


def _pattern_value(patterns: Mapping[str, Any], key: str) -> Any:
    """peft 0.21.2's get_pattern_key: the first pattern p with re.match(rf"(.*\\.)?({p})$", key)."""
    for p in patterns:
        if re.match(rf"(.*\.)?({p})$", key):
            return patterns[p]
    return None


def module_scale(config: Mapping[str, Any], key: str, r: int) -> float:
    """PEFT's scaling of module key: lora_alpha / r (rsLoRA: / sqrt(r)), with rank_pattern / alpha_pattern."""
    rr = _pattern_value(config.get("rank_pattern") or {}, key)
    alpha = _pattern_value(config.get("alpha_pattern") or {}, key)
    rr = config["r"] if rr is None else rr
    alpha = config["lora_alpha"] if alpha is None else alpha
    if rr != r:
        raise ValueError(f"{key}: tensors have rank {r} but adapter_config.json says {rr}")
    return float(alpha / math.sqrt(rr) if config.get("use_rslora") else alpha / rr)


def load_adapter(path: str | Path) -> tuple[dict, Factors]:
    """(adapter_config, factors) of a PEFT LoRA dir: factors[module_key] = (A [r, in], B [out, r], scale), float64
    copies of the stored tensors (F32 -> float64 is exact). factors.source = {"path", "sha256"} of the weights file."""
    from safetensors.numpy import load_file  # numpy backend: no torch needed

    path = Path(path)
    config = json.loads((path / CONFIG).read_text())
    check_plain_lora(config, path)
    tensors = load_file(str(path / WEIGHTS))
    factors = Factors()
    for key in _module_keys(tensors, path):
        A, B = tensors[PREFIX + key + LORA_A], tensors[PREFIX + key + LORA_B]
        if A.ndim != 2 or B.ndim != 2 or A.shape[0] != B.shape[1]:
            raise ValueError(f"{path}: {key} has lora_A {A.shape} and lora_B {B.shape}")
        factors[key] = (A.astype(np.float64), B.astype(np.float64), module_scale(config, key, A.shape[0]))
    # absolute: the record goes into wsp_edit.json and must not depend on the cwd
    factors.source = {"path": os.path.abspath(path), "sha256": sha256_file(path / WEIGHTS)}
    return config, factors


# ----------------------------------------------------------------------------------------------- linear algebra


def pair(f: tuple) -> Pair:
    """(A, B) float64 copies with Delta-W = B @ A, from a pair or from a triple (A, B, scale) (scale folded into B)."""
    if len(f) == 3:
        A, B, scale = f
    elif len(f) == 2:
        (A, B), scale = f, 1.0
    else:
        raise ValueError(f"a factor is (A, B) or (A, B, scale), not {len(f)} items")
    A, B = np.array(A, dtype=np.float64), np.array(B, dtype=np.float64)
    if A.ndim != 2 or B.ndim != 2 or A.shape[0] != B.shape[1]:
        raise ValueError(f"factor shapes A {A.shape}, B {B.shape} do not chain")
    if scale != 1.0:
        B *= scale
    return A, B


def pairs(factors: Mapping[str, tuple]) -> dict[str, Pair]:
    """{key: (A, B)} (scale 1, float64 copies) in natural key order."""
    return {k: pair(factors[k]) for k in sort_keys(factors)}


def delta_w(A: np.ndarray, B: np.ndarray, scale: float = 1.0) -> np.ndarray:
    """Dense Delta-W = scale * B @ A, [out, in], float64."""
    return scale * (np.asarray(B, np.float64) @ np.asarray(A, np.float64))


def lora_svd(A: np.ndarray, B: np.ndarray, scale: float = 1.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Thin SVD of Delta-W = scale * B @ A without forming it: B = Qb Rb, A^T = Qa Ra, SVD of the small core
    scale * Rb Ra^T = Uc diag(s) Vc^T, so Delta-W = (Qb Uc) diag(s) (Qa Vc)^T. Returns (U [out, q], s [q] descending,
    Vt [q, in]) with q = min(r, out, in); some s may be 0."""
    A, B = np.asarray(A, np.float64), np.asarray(B, np.float64)
    (m, r), (r2, n) = B.shape, A.shape
    if r != r2:
        raise ValueError(f"lora_B {B.shape} and lora_A {A.shape} do not chain")
    if r == 0 or m == 0 or n == 0:
        return np.zeros((m, 0)), np.zeros(0), np.zeros((0, n))
    Qb, Rb = np.linalg.qr(B)
    Qa, Ra = np.linalg.qr(A.T)
    Uc, s, Vct = np.linalg.svd(scale * (Rb @ Ra.T), full_matrices=False)
    return Qb @ Uc, s, Vct @ Qa.T


def singular_values(A: np.ndarray, B: np.ndarray, scale: float = 1.0) -> np.ndarray:
    """Singular values of Delta-W = scale * B @ A (descending), from the QR cores only."""
    A, B = np.asarray(A, np.float64), np.asarray(B, np.float64)
    if A.shape[0] == 0 or A.shape[1] == 0 or B.shape[0] == 0:
        return np.zeros(0)
    return np.linalg.svd(scale * (np.linalg.qr(B, mode="r") @ np.linalg.qr(A.T, mode="r").T), compute_uv=False)


def numerical_rank(s: np.ndarray, rtol: float = RANK_RTOL, ref: float | None = None) -> int:
    """Number of singular values above rtol * ref (ref: the largest of s)."""
    s = np.asarray(s, np.float64)
    if s.size == 0:
        return 0
    ref = float(s.max()) if ref is None else float(ref)
    return int(np.count_nonzero(s > rtol * ref)) if ref > 0 else 0


def from_svd(U: np.ndarray, s: np.ndarray, Vt: np.ndarray) -> Pair:
    """Balanced LoRA factors of U diag(s) Vt: A = sqrt(s) Vt, B = U sqrt(s)."""
    root = np.sqrt(np.asarray(s, np.float64))
    return root[:, None] * Vt, U * root[None, :]


def frob_norm(A: np.ndarray, B: np.ndarray) -> float:
    """||B @ A||_F from the QR cores (no dense product)."""
    A, B = np.asarray(A, np.float64), np.asarray(B, np.float64)
    if A.shape[0] == 0 or A.shape[1] == 0 or B.shape[0] == 0:
        return 0.0
    return float(np.linalg.norm(np.linalg.qr(B, mode="r") @ np.linalg.qr(A.T, mode="r").T))


def inner(A1: np.ndarray, B1: np.ndarray, A2: np.ndarray, B2: np.ndarray) -> float:
    """<B1 A1, B2 A2>_F = tr((B1^T B2)(A2 A1^T)), from r1 x r2 matrices."""
    return float(np.sum((B1.T @ B2) * (A1 @ A2.T)))


def difference(new: Pair, old: Pair) -> Pair:
    """Factors of B_new A_new - B_old A_old (rank r_new + r_old, stacked)."""
    return np.vstack([new[0], old[0]]), np.hstack([new[1], -old[1]])


# ----------------------------------------------------------------------------------------------- writing


def zero_adapter(like: str | Path | Mapping[str, tuple]) -> dict[str, Pair]:
    """Rank-0 (all-zero) factors for every module of like (a dir or factors); save_adapter stores them as zeros,
    whose actions must equal the base policy's bit for bit (an instrument check)."""
    return {k: (np.zeros((0, n)), np.zeros((m, 0))) for k, (m, n, _) in module_shapes(like).items()}


def save_adapter(
    factors: Mapping[str, tuple],
    dst_dir: str | Path,
    like_dir: str | Path,
    edit_meta: Mapping[str, Any] | None = None,
    *,
    layout: str = "pad",
    rank: int | None = None,
) -> Path:
    """Write factors {module_key: (A' [r_m, in], B' [out, r_m])} (or triples, scale folded) as a new PEFT LoRA dir
    dst_dir (must not exist) bound to like_dir's base, and return it.

    - factors must have exactly like_dir's module keys and in / out sizes; ranks r_m may differ and may be 0, but no
      r_m (factor rank, before padding) and no stored rank may exceed MAX_RANK: larger edits are
      refused with ValueError, never truncated;
    - adapter_model.safetensors: F32, like_dir's tensor names and safetensors metadata;
    - layout "pad" (default): every module zero-padded to R = max(like_dir's r, largest r_m), or to rank if given;
      adapter_config.json: r = lora_alpha = R, no patterns. "pattern": r = lora_alpha = R = largest r_m (or rank),
      rank_pattern / alpha_pattern (re.escape'd module keys) for the others, rank-0 modules stored as rank-1 zeros.
      Either way every module's scale is 1 and rsLoRA / DoRA are off; the rest of like_dir's config (base model,
      target_modules) is kept;
    - every other file of like_dir (config.json, processors, train_config.json) is copied, except README.md and
      wsp_edit.json;
    - wsp_edit.json: {"base_adapter", "operator", "params", "rank": R, "sha256" of the weights file}
      from edit_meta (which needs "operator"; base_adapter defaults to None, params to {}), plus module_ranks (r_m
      before padding), layout, like_dir, created, code (sha256 of lora.py / operators.py), numpy version, threads
      (BLAS thread variables) and any other keys of edit_meta.
    The dir is built next to dst_dir and renamed into place, so a dst_dir that exists is complete."""
    from safetensors.numpy import save_file

    if edit_meta is None or not edit_meta.get("operator"):
        raise ValueError("every adapter written here needs edit_meta with at least 'operator'")
    clash = sorted(set(edit_meta) & set(RESERVED_META[3:]))
    if clash:
        raise ValueError(f"edit_meta keys {clash} are written by save_adapter itself")
    if layout not in ("pad", "pattern"):
        raise ValueError(f"layout {layout!r} is not 'pad' or 'pattern'")
    dst, like_dir = Path(dst_dir), Path(like_dir)
    refuse_read_only(dst)
    if dst.exists():
        raise FileExistsError(dst)
    like_cfg = json.loads((like_dir / CONFIG).read_text())
    check_plain_lora(like_cfg, like_dir)
    like_tensors, like_meta = read_header(like_dir / WEIGHTS)
    shapes = module_shapes(like_dir)
    if set(factors) != set(shapes):
        missing, extra = sorted(set(shapes) - set(factors)), sorted(set(factors) - set(shapes))
        raise ValueError(f"factor keys differ from {like_dir}: missing {missing[:3]} ({len(missing)}), "
                         f"unknown {extra[:3]} ({len(extra)})")

    edit = {}
    for key, (m, n, _) in shapes.items():
        A, B = pair(factors[key])
        if A.shape[1] != n or B.shape[0] != m:
            raise ValueError(f"{key}: Delta-W is [{B.shape[0]}, {A.shape[1]}], like_dir has [{m}, {n}]")
        edit[key] = (A, B)
    ranks = {k: int(A.shape[0]) for k, (A, _) in edit.items()}
    top = max(ranks.values(), default=0)
    if top > MAX_RANK:
        over = [k for k, r in ranks.items() if r > MAX_RANK]
        raise ValueError(f"{len(over)} modules have rank above the cap {MAX_RANK}, up to {top}, e.g. "
                         f"{over[:3]}")
    if rank is not None and rank < max(top, 1):
        raise ValueError(f"rank {rank} is below the largest module rank {top}")
    if layout == "pad":
        R = rank if rank is not None else max(top, max((r for _, _, r in shapes.values()), default=1), 1)
        stored = dict.fromkeys(edit, R)
    else:
        R = rank if rank is not None else max(top, 1)
        stored = {k: max(r, 1) for k, r in ranks.items()}
    if R > MAX_RANK:
        raise ValueError(f"stored rank {R} is above the cap {MAX_RANK}")

    tensors = {}
    for key, (A, B) in edit.items():
        r, rs = ranks[key], stored[key]
        A32 = np.zeros((rs, A.shape[1]), np.float32)
        B32 = np.zeros((B.shape[0], rs), np.float32)
        A32[:r], B32[:, :r] = A, B
        if not (np.isfinite(A32).all() and np.isfinite(B32).all()):
            raise ValueError(f"{key}: non-finite factor entries (in F32)")
        tensors[PREFIX + key + LORA_A], tensors[PREFIX + key + LORA_B] = A32, B32
    if set(tensors) != set(like_tensors):
        raise AssertionError("tensor names differ from like_dir")

    config = dict(like_cfg)
    patterns = {re.escape(k): rs for k, rs in stored.items() if rs != R}
    config.update(r=R, lora_alpha=R, rank_pattern=patterns, alpha_pattern=dict(patterns), use_rslora=False,
                  use_dora=False, inference_mode=True)

    tmp = dst.with_name(f".{dst.name}.tmp-{os.getpid()}-{time.time_ns()}")
    tmp.mkdir(parents=True)
    try:
        for f in sorted(like_dir.iterdir()):
            if f.is_file() and f.name not in NOT_COPIED:
                shutil.copy2(f, tmp / f.name)
        (tmp / CONFIG).write_text(json.dumps(config, indent=2, sort_keys=True) + "\n")
        save_file(tensors, str(tmp / WEIGHTS), metadata=like_meta or {"format": "pt"})
        meta = {
            "base_adapter": None if edit_meta.get("base_adapter") is None else str(edit_meta["base_adapter"]),
            "operator": str(edit_meta["operator"]),
            "params": jsonable(edit_meta.get("params") or {}),
            "rank": R,
            "sha256": sha256_file(tmp / WEIGHTS),
            "module_ranks": ranks,
            "layout": layout,
            "like_dir": os.path.abspath(like_dir),
            "created": time.strftime("%Y-%m-%d %H:%M:%S %z"),
            "code": code_versions(),
            "numpy": np.__version__,
            "threads": blas_threads(),
        }
        meta.update(jsonable({k: v for k, v in edit_meta.items() if k not in RESERVED_META}))
        (tmp / EDIT_META).write_text(json.dumps(meta, indent=1, allow_nan=False) + "\n")
        os.rename(tmp, dst)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return dst


# ----------------------------------------------------------------------------------------------- toy adapters

PI05_TARGET_MODULES = (r"(.*\.gemma_expert\..*\.(self_attn\.(q|k|v|o)_proj|mlp\.(gate|up|down)_proj)"
                    r"|model\.(action_in_proj|action_out_proj|time_mlp_in|time_mlp_out))")
EXPERT = "model.paligemma_with_expert.gemma_expert.model.layers."


def toy_shapes(layers: int = 18, width: int = 8, heads: int = 16, kv: int = 4, mlp: int = 24, action: int = 4
               ) -> dict[str, tuple[int, int]]:
    """{module key: (out, in)} with pi0.5's LoRA module names (130 for 18 layers) at toy sizes (pi0.5 action expert:
    width 1024, heads 2048, kv 256, mlp 4096, action 32)."""
    shapes = {}
    for i in range(layers):
        shapes.update({
            f"{EXPERT}{i}.self_attn.q_proj": (heads, width), f"{EXPERT}{i}.self_attn.k_proj": (kv, width),
            f"{EXPERT}{i}.self_attn.v_proj": (kv, width), f"{EXPERT}{i}.self_attn.o_proj": (width, heads),
            f"{EXPERT}{i}.mlp.gate_proj": (mlp, width), f"{EXPERT}{i}.mlp.up_proj": (mlp, width),
            f"{EXPERT}{i}.mlp.down_proj": (width, mlp),
        })
    shapes.update({"model.time_mlp_in": (width, width), "model.time_mlp_out": (width, width),
                   "model.action_in_proj": (width, action), "model.action_out_proj": (action, width)})
    return shapes


def write_toy_adapter(dst: str | Path, shapes: Mapping[str, tuple[int, int]] | None = None, *, r: int = 4,
                      lora_alpha: float | None = None, seed: int = 0, base: str = "/nonexistent/toy_base") -> Path:
    """A PEFT LoRA dir laid out like a pi0.5 LoRA (config with the target regex, F32 factors with metadata format=pt, config.json,
    a processor file, train_config.json and README.md) with random factors at toy sizes, for tests."""
    from safetensors.numpy import save_file

    dst = Path(dst)
    refuse_read_only(dst)
    dst.mkdir(parents=True)
    rng = np.random.default_rng(seed)
    shapes = toy_shapes() if shapes is None else shapes
    tensors = {}
    for key in sort_keys(shapes):
        m, n = shapes[key]
        tensors[PREFIX + key + LORA_A] = rng.standard_normal((r, n)).astype(np.float32)
        tensors[PREFIX + key + LORA_B] = (rng.standard_normal((m, r)) / 4).astype(np.float32)
    save_file(tensors, str(dst / WEIGHTS), metadata={"format": "pt"})
    config = {"peft_type": "LORA", "r": r, "lora_alpha": r if lora_alpha is None else lora_alpha,
              "target_modules": PI05_TARGET_MODULES, "base_model_name_or_path": base, "bias": "none", "use_dora": False,
              "use_rslora": False, "rank_pattern": {}, "alpha_pattern": {}, "modules_to_save": None,
              "fan_in_fan_out": False, "inference_mode": True, "lora_dropout": 0.0, "init_lora_weights": True,
              "task_type": None, "layers_to_transform": None, "layers_pattern": None}
    (dst / CONFIG).write_text(json.dumps(config, indent=2, sort_keys=True) + "\n")
    (dst / "config.json").write_text(json.dumps({"type": "toy"}) + "\n")
    (dst / "policy_preprocessor.json").write_text("{}\n")
    (dst / "train_config.json").write_text("{}\n")
    (dst / "README.md").write_text("toy adapter\n")
    return dst


# ----------------------------------------------------------------------------------------------- footprint


def _as_factors(x: str | Path | Mapping[str, tuple]) -> Mapping[str, tuple]:
    return load_adapter(x)[1] if isinstance(x, (str, Path)) else x


def footprint(edit: str | Path | Mapping[str, tuple], base: str | Path | Mapping[str, tuple]) -> dict:
    """How far edit moved from base, per module and in total, from factors only (no dense matrices).

    modules[key]: norm_base = ||dW||_F, norm_edit = ||dW'||_F, norm_diff = ||dW' - dW||_F, rel_change =
    norm_diff / norm_base (inf if base is 0 and the edit is not), rank_base / rank_edit (factor ranks), nrank_base /
    nrank_edit (numerical ranks), changed (norm_diff > CHANGE_RTOL * the largest singular value of dW or dW').
    totals: the same norms over all modules (root of summed squares), rel_change, energy_ratio = sum ||dW'||^2 /
    sum ||dW||^2, n_modules, n_changed, rank sums and maxima, params_edit = sum of r'(in + out)."""
    E, Bs = pairs(_as_factors(edit)), pairs(_as_factors(base))
    if set(E) != set(Bs):
        raise ValueError(f"edit and base have different modules: {sorted(set(E) ^ set(Bs))[:3]}")
    mods = {}
    tot = dict.fromkeys(("base2", "edit2", "diff2"), 0.0)
    for key in E:
        (A2, B2), (A, B) = E[key], Bs[key]
        s_b, s_e = singular_values(A, B), singular_values(A2, B2)
        s_d = singular_values(*difference((A2, B2), (A, B)))
        nb, ne, nd = (float(np.sqrt(np.sum(s**2))) for s in (s_b, s_e, s_d))
        ref = max(s_b.max(initial=0.0), s_e.max(initial=0.0))
        mods[key] = {
            "norm_base": nb,
            "norm_edit": ne,
            "norm_diff": nd,
            "rel_change": nd / nb if nb > 0 else (0.0 if nd == 0 else math.inf),
            "rank_base": int(A.shape[0]),
            "rank_edit": int(A2.shape[0]),
            "nrank_base": numerical_rank(s_b),
            "nrank_edit": numerical_rank(s_e),
            "changed": bool(nd > CHANGE_RTOL * ref),
        }
        tot["base2"], tot["edit2"], tot["diff2"] = tot["base2"] + nb**2, tot["edit2"] + ne**2, tot["diff2"] + nd**2
    nb, ne, nd = (math.sqrt(tot[k]) for k in ("base2", "edit2", "diff2"))
    totals = {
        "n_modules": len(mods),
        "n_changed": sum(m["changed"] for m in mods.values()),
        "norm_base": nb,
        "norm_edit": ne,
        "norm_diff": nd,
        "rel_change": nd / nb if nb > 0 else (0.0 if nd == 0 else math.inf),
        "energy_ratio": ne**2 / nb**2 if nb > 0 else math.inf,
        "rank_edit_max": max((m["rank_edit"] for m in mods.values()), default=0),
        "nrank_edit_sum": sum(m["nrank_edit"] for m in mods.values()),
        "nrank_base_sum": sum(m["nrank_base"] for m in mods.values()),
        "params_edit": int(sum(E[k][0].shape[0] * (E[k][0].shape[1] + E[k][1].shape[0]) for k in E)),
    }
    return {"modules": mods, "totals": totals}


def format_footprint(fp: Mapping[str, Any], top: int = 12) -> str:
    """Short text table: totals, then the top modules by rel_change."""
    t = fp["totals"]
    lines = [
        f"modules {t['n_modules']}, changed {t['n_changed']}; ||dW'-dW||/||dW|| = {t['rel_change']:.4g}, "
        f"||dW'||^2/||dW||^2 = {t['energy_ratio']:.4g}; numerical rank sum {t['nrank_edit_sum']} "
        f"(base {t['nrank_base_sum']}), max factor rank {t['rank_edit_max']}",
        f"{'module':<60} {'rel_change':>10} {'|dW|':>10} {'|dW_edit|':>10} {'rank':>9}",
    ]
    order = sorted(fp["modules"].items(), key=lambda kv: -kv[1]["rel_change"])
    for key, m in order[:top]:
        short = key.replace("model.paligemma_with_expert.gemma_expert.model.", "expert.")
        lines.append(f"{short:<60} {m['rel_change']:>10.4g} {m['norm_base']:>10.4g} {m['norm_edit']:>10.4g} "
                     f"{m['nrank_base']:>4}->{m['nrank_edit']:<4}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m wsp_cl.lora", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("info", help="modules, ranks, scales and norms of an adapter dir")
    q.add_argument("adapter", type=Path)
    q = sub.add_parser("footprint", help="footprint of an edit relative to a base adapter")
    q.add_argument("edit", type=Path)
    q.add_argument("--base", type=Path, required=True)
    q.add_argument("--top", type=int, default=12)
    args = p.parse_args(argv)
    if args.cmd == "info":
        config, factors = load_adapter(args.adapter)
        scales = sorted({f[2] for f in factors.values()})
        t = footprint(factors, factors)["totals"]
        print(f"{args.adapter}: {len(factors)} modules, r {config['r']}, lora_alpha {config['lora_alpha']}, "
              f"scales {scales}, sum ||dW||_F^2 = {t['norm_base'] ** 2:.6g}, numerical rank sum "
              f"{t['nrank_base_sum']}, sha256 {factors.source['sha256']}")
        if (args.adapter / EDIT_META).exists():
            meta = read_edit_meta(args.adapter)
            print(f"edit: operator {meta['operator']}, base {meta['base_adapter']}, rank {meta['rank']}")
    else:
        print(format_footprint(footprint(args.edit, args.base), top=args.top))


if __name__ == "__main__":
    main()
