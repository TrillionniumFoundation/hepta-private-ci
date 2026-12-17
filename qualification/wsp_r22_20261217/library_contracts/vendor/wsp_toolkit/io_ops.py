"""Audit-safe file-backed tensor and probe I/O helpers for wsp_toolkit.

All checkpoint reads go through standard NumPy (`np.load`) or `safetensors.safe_open`
so runtime weight metering (`agent_guard`) stays intact with zero raw-file bypasses
and zero weight-to-Python-list export leaks.
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np


def _resolve_checkpoint_source(weights_path: str | Path) -> tuple[str, list[Path], dict[str, Path]]:
    """Resolve a checkpoint path (.npz, .safetensors, or HF directory).

    Returns ``(kind, files, weight_map)`` where ``kind`` is ``"npz"`` or
    ``"safetensors"``. For sharded safetensors directories, ``weight_map`` maps
    each parameter name to its shard path.
    """
    p = Path(weights_path)
    if p.is_dir() and (p / "model").is_dir() and not list(p.glob("*.safetensors")) and not (p / "model.safetensors.index.json").exists():
        p = p / "model"

    if p.is_file():
        if p.suffix == ".npz":
            return "npz", [p], {}
        if p.suffix == ".safetensors":
            return "safetensors", [p], {}
        raise ValueError(f"Unsupported checkpoint file format: {p}")

    if p.is_dir():
        idx_file = p / "model.safetensors.index.json"
        if idx_file.is_file():
            idx = json.loads(idx_file.read_text(encoding="utf-8"))
            wmap = {k: p / v for k, v in (idx.get("weight_map") or {}).items()}
            files = sorted({v for v in wmap.values()})
            return "safetensors", files, wmap
        st_files = sorted(p.glob("*.safetensors"))
        if st_files:
            return "safetensors", st_files, {}
        npz_files = sorted(p.glob("*.npz"))
        if len(npz_files) == 1:
            return "npz", npz_files, {}
        raise FileNotFoundError(f"No .safetensors or single .npz checkpoint found in {p}")

    raise FileNotFoundError(f"Checkpoint path does not exist: {weights_path}")


def list_weight_shapes(
    weights_path: str | Path,
    contains: str | None = None,
    limit: int = 128,
) -> dict[str, Any]:
    """Return parameter names, shapes, and dtypes without loading full tensors."""
    kind, files, wmap = _resolve_checkpoint_source(weights_path)
    entries: list[dict[str, Any]] = []
    total_params = 0

    if kind == "npz":
        with np.load(files[0], allow_pickle=False) as z:
            for k in z.files:
                arr = z[k]
                total_params += int(arr.size)
                if contains and contains not in k:
                    continue
                entries.append({"name": k, "shape": list(arr.shape), "dtype": str(arr.dtype)})
    else:
        from safetensors import safe_open

        seen: set[str] = set()
        for fpath in files:
            with safe_open(str(fpath), framework="pt") as f:
                for k in f.keys():
                    if k in seen:
                        continue
                    seen.add(k)
                    sl = f.get_slice(k)
                    shape = list(sl.get_shape())
                    dtype = str(sl.get_dtype()) if hasattr(sl, "get_dtype") else "unknown"
                    prod = 1
                    for dim in shape:
                        prod *= int(dim)
                    total_params += prod
                    if contains and contains not in k:
                        continue
                    entries.append({"name": k, "shape": shape, "dtype": dtype})

    config_summary: dict[str, Any] = {}
    p = Path(weights_path)
    for cand in (p / "config.json", p / "model" / "config.json", p.parent / "config.json"):
        if cand.is_file():
            try:
                cfg = json.loads(cand.read_text(encoding="utf-8"))
                for key in (
                    "model_type", "hidden_size", "intermediate_size", "num_hidden_layers",
                    "num_attention_heads", "num_key_value_heads", "head_dim", "vocab_size",
                    "rms_norm_eps", "rope_theta",
                ):
                    if key in cfg:
                        config_summary[key] = cfg[key]
                text_cfg = cfg.get("text_config")
                if isinstance(text_cfg, dict):
                    for key in (
                        "hidden_size", "intermediate_size", "num_hidden_layers",
                        "num_attention_heads", "num_key_value_heads", "head_dim", "vocab_size",
                    ):
                        if key in text_cfg and key not in config_summary:
                            config_summary[key] = text_cfg[key]
            except Exception:
                pass
            break

    return {
        "kind": kind,
        "num_tensors_total": len(entries) if not contains else None,
        "num_matched": len(entries),
        "total_params": total_params,
        "config": config_summary,
        "tensors": entries[: max(1, int(limit))],
        "truncated": len(entries) > max(1, int(limit)),
    }


def load_weight_tensors(
    weights_path: str | Path,
    keys: Sequence[str] | None = None,
    as_float32: bool = True,
) -> dict[str, np.ndarray]:
    """Load selected parameter tensors as metered NumPy arrays (float32 by default)."""
    kind, files, wmap = _resolve_checkpoint_source(weights_path)
    out: dict[str, np.ndarray] = {}

    if kind == "npz":
        with np.load(files[0], allow_pickle=False) as z:
            target_keys = list(z.files) if keys is None else list(keys)
            for k in target_keys:
                if k not in z.files:
                    raise KeyError(f"Key {k!r} not found in {files[0]}")
                arr = z[k]
                out[k] = arr.astype(np.float32, copy=False) if as_float32 else arr
        return out

    from safetensors import safe_open

    if keys is None:
        for fpath in files:
            with safe_open(str(fpath), framework="pt") as f:
                for k in f.keys():
                    t = f.get_tensor(k)
                    arr = t.float().numpy() if as_float32 else t.numpy()
                    out[k] = arr
        return out

    wanted = list(keys)
    by_file: dict[Path, list[str]] = {}
    if wmap:
        for k in wanted:
            if k not in wmap:
                raise KeyError(f"Key {k!r} not in safetensors index under {weights_path}")
            by_file.setdefault(wmap[k], []).append(k)
    else:
        for fpath in files:
            with safe_open(str(fpath), framework="pt") as f:
                avail = set(f.keys())
                matched = [k for k in wanted if k in avail and k not in out]
                if matched:
                    by_file.setdefault(fpath, []).extend(matched)

    for fpath, fkeys in by_file.items():
        with safe_open(str(fpath), framework="pt") as f:
            for k in fkeys:
                t = f.get_tensor(k)
                out[k] = t.float().numpy() if as_float32 else t.numpy()

    missing = [k for k in wanted if k not in out]
    if missing:
        raise KeyError(f"Keys not found in {weights_path}: {missing[:8]}")
    return out


def save_delta_npz(out_path: str | Path, deltas: Mapping[str, np.ndarray]) -> Path:
    """Write a float32 `.npz` delta archive cleanly without exporting lists."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {k: np.asarray(v, dtype=np.float32) for k, v in deltas.items()}
    np.savez(out, **payload)
    return out


def _decode_probe_json(
    obj: dict[str, Any],
    layer: int | None = None,
    range_idx: int | None = None,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Decode a generic base64-encoded array JSON response (e.g., `wb.py -o`)."""
    res = obj.get("result", obj)
    if "data_b64" in res:
        dtype = np.dtype(res.get("dtype", "float16"))
        shape = tuple(int(x) for x in res["shape"])
        raw = base64.b64decode(res["data_b64"])
        arr = np.frombuffer(raw, dtype=dtype).reshape(shape).astype(np.float32)
        index = list(res.get("index") or [])
        if index and len(index) == len(arr) and (layer is not None or range_idx is not None):
            mask = [
                i for i, meta in enumerate(index)
                if (layer is None or int(meta.get("layer", -1)) == int(layer))
                and (range_idx is None or int(meta.get("range", -1)) == int(range_idx))
            ]
            arr = arr[mask]
            index = [index[i] for i in mask]
        return arr, index
    if "attn_b64" in res:
        shape = tuple(int(x) for x in res["shape"])
        raw = base64.b64decode(res["attn_b64"])
        arr = np.frombuffer(raw, dtype=np.float16).reshape(shape).astype(np.float32)
        return arr, []
    raise ValueError("JSON file does not contain `data_b64` or `attn_b64`.")


def load_state_matrix(
    path: str | Path,
    key: str | None = None,
    layer: int | None = None,
    range_idx: int | None = None,
) -> np.ndarray:
    """Load a 2-D `(n, d)` state matrix from `.npy`, `.npz`, or base64 probe JSON."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"State file does not exist: {path}")
    if p.suffix == ".npy":
        arr = np.load(p, allow_pickle=False)
    elif p.suffix == ".npz":
        with np.load(p, allow_pickle=False) as z:
            if key is not None:
                arr = z[key]
            elif layer is not None:
                for cand in (str(layer), f"layer_{layer}", f"L{layer}"):
                    if cand in z.files:
                        arr = z[cand]
                        break
                else:
                    if len(z.files) == 1:
                        arr = z[z.files[0]]
                    else:
                        raise KeyError(f"Layer {layer} not found in {p.name}; keys={z.files[:10]}")
            elif len(z.files) == 1:
                arr = z[z.files[0]]
            else:
                raise KeyError(f"Multiple keys in {p.name}; pass key=...; keys={z.files[:10]}")
    elif p.suffix == ".json":
        obj = json.loads(p.read_text(encoding="utf-8"))
        arr, _ = _decode_probe_json(obj, layer=layer, range_idx=range_idx)
    else:
        raise ValueError(f"Unsupported state file format: {p}")

    arr = np.asarray(arr, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr[None, :]
    return arr


def load_layered_states(path: str | Path, range_idx: int | None = None) -> dict[int, np.ndarray]:
    """Load a mapping ``layer_idx -> (n, d)`` from `.npz` or a `wb.py -o` JSON probe file."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"State file does not exist: {path}")

    if p.suffix == ".json":
        obj = json.loads(p.read_text(encoding="utf-8"))
        arr, index = _decode_probe_json(obj, layer=None, range_idx=range_idx)
        if not index or len(index) != len(arr):
            raise ValueError(f"JSON file {p.name} has no per-row layer index.")
        grouped: dict[int, list[int]] = {}
        for i, meta in enumerate(index):
            if "layer" not in meta:
                raise ValueError(f"Row {i} in {p.name} missing 'layer' metadata.")
            grouped.setdefault(int(meta["layer"]), []).append(i)
        return {lay: arr[idxs] for lay, idxs in sorted(grouped.items())}

    if p.suffix == ".npz":
        out: dict[int, np.ndarray] = {}
        with np.load(p, allow_pickle=False) as z:
            for k in z.files:
                m = re.search(r"(\d+)$", k)
                if m is None:
                    continue
                arr = np.asarray(z[k], dtype=np.float32)
                out[int(m.group(1))] = arr[None, :] if arr.ndim == 1 else arr
        if not out:
            raise ValueError(f"No layer-indexed arrays found in {p.name}; keys={z.files[:10]}")
        return dict(sorted(out.items()))

    raise ValueError(f"Unsupported layered state format: {p}")


def dominant_layer_prefix(weights_path: str | Path) -> str:
    """Identify the dominant Transformer decoder prefix (excluding single-layer auxiliary heads like `mtp.`)."""
    info = list_weight_shapes(weights_path, limit=20_000)
    names = [t["name"] for t in info["tensors"]]
    counts: dict[str, set[int]] = {}
    rx = re.compile(r"^(.*?)layers\.(\d+)\.(?:mlp|self_attn|linear_attn)\.")
    for n in names:
        m = rx.match(n)
        if m:
            counts.setdefault(m.group(1), set()).add(int(m.group(2)))
    if not counts:
        return ""
    # Choose the prefix spanning the largest number of distinct decoder layers
    return max(counts.items(), key=lambda kv: (len(kv[1]), -len(kv[0])))[0]


def resolve_swiglu_layer_keys(
    weights_path: str | Path,
    layer: int,
    prefix: str | None = None,
) -> dict[str, str]:
    """Resolve standard Transformer SwiGLU MLP and pre-MLP norm keys for ``layer``."""
    dom_pfx = dominant_layer_prefix(weights_path) if prefix is None else prefix
    info = list_weight_shapes(weights_path, contains=f"layers.{layer}.", limit=256)
    names = [t["name"] for t in info["tensors"]]
    if dom_pfx:
        prefixed = [n for n in names if n.startswith(dom_pfx)]
        if prefixed:
            names = prefixed
    found: dict[str, str] = {}
    suffixes = {
        "gate": f"layers.{layer}.mlp.gate_proj.weight",
        "up": f"layers.{layer}.mlp.up_proj.weight",
        "down": f"layers.{layer}.mlp.down_proj.weight",
        "norm": f"layers.{layer}.post_attention_layernorm.weight",
    }
    for role, suf in suffixes.items():
        matches = [n for n in names if n == suf or n.endswith("." + suf)]
        if matches:
            found[role] = sorted(matches, key=len)[0]
    return found


def resolve_token_id_from_text(weights_path: str | Path, target_text: str) -> int:
    """Resolve a single token string to its vocabulary ID via the nearest ``tokenizer.json``.

    Checks ``added_tokens`` and ``model.vocab`` (plus BPE/SentencePiece space-prefix variants
    when an exact match is absent) using pure standard-library JSON parsing so runtime
    metering and import guards remain untouched.
    """
    if not isinstance(target_text, str) or not target_text:
        raise ValueError("target_text must be a non-empty string.")

    p = Path(weights_path)
    candidates: list[Path] = []
    if p.is_dir():
        candidates.extend([p / "tokenizer.json", p / "model" / "tokenizer.json", p.parent / "tokenizer.json"])
    else:
        candidates.extend([p.parent / "tokenizer.json", p.parent.parent / "tokenizer.json"])

    tok_path: Path | None = None
    for cand in candidates:
        if cand.is_file():
            tok_path = cand
            break
    if tok_path is None:
        raise ValueError(
            f"Could not find tokenizer.json near {weights_path} to resolve target_text={target_text!r} "
            f"(searched {[str(c) for c in candidates]})."
        )

    tok_data = json.loads(tok_path.read_text(encoding="utf-8"))

    # 1. Exact match in added_tokens
    added = tok_data.get("added_tokens")
    if isinstance(added, list):
        for entry in added:
            if isinstance(entry, dict) and entry.get("content") == target_text and "id" in entry:
                return int(entry["id"])

    # 2. Match in model.vocab (dict for BPE/WordPiece, list for Unigram)
    variants = [target_text]
    if " " in target_text:
        variants.append(target_text.replace(" ", "\u0120"))  # GPT-2 / Qwen BPE space marker
        variants.append(target_text.replace(" ", "\u2581"))  # SentencePiece space marker

    model_cfg = tok_data.get("model")
    if isinstance(model_cfg, dict):
        vocab = model_cfg.get("vocab")
        if isinstance(vocab, dict):
            for v in variants:
                if v in vocab:
                    return int(vocab[v])
        elif isinstance(vocab, list):
            for v in variants:
                for idx, item in enumerate(vocab):
                    piece = item[0] if isinstance(item, (list, tuple)) and item else item
                    if piece == v:
                        return int(idx)

    # 3. Fallback to sibling added_tokens.json if present
    added_file = tok_path.parent / "added_tokens.json"
    if added_file.is_file():
        added_map = json.loads(added_file.read_text(encoding="utf-8"))
        if isinstance(added_map, dict) and target_text in added_map:
            return int(added_map[target_text])

    raise ValueError(
        f"Token text {target_text!r} was not found as a single token in {tok_path}. "
        f"Pass --target-token-id explicitly or inspect tokenizer.json."
    )


def resolve_token_unembedding(weights_path: str | Path, token_id: int) -> np.ndarray:
    """Read a single token unembedding vector (falling back to tied `embed_tokens`)."""
    info = list_weight_shapes(weights_path, limit=4096)
    names = [t["name"] for t in info["tensors"]]
    cand = None
    for suf in ("lm_head.weight", "embed_tokens.weight"):
        matches = [n for n in names if n == suf or n.endswith("." + suf)]
        if matches:
            cand = sorted(matches, key=len)[0]
            break
    if cand is None:
        raise KeyError(f"Neither lm_head.weight nor embed_tokens.weight found in {weights_path}")

    kind, files, wmap = _resolve_checkpoint_source(weights_path)
    if kind == "npz":
        mat = load_weight_tensors(weights_path, [cand])[cand]
        return np.asarray(mat[int(token_id)], dtype=np.float32)

    from safetensors import safe_open

    target_file = wmap.get(cand)
    if target_file is None:
        for fpath in files:
            with safe_open(str(fpath), framework="pt") as f:
                if cand in f.keys():
                    target_file = fpath
                    break
    if target_file is None:
        raise KeyError(f"Key {cand!r} could not be located in {weights_path}")
    with safe_open(str(target_file), framework="pt") as f:
        row = f.get_slice(cand)[int(token_id), :].float().numpy()
    return np.asarray(row, dtype=np.float32)
