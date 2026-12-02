"""Unquantized Qwen3.5 MLX adapter; original BF16 tensor bits retained.

This is an independently implemented evaluation adapter, not the author's vLLM
pipeline. Sampling semantics follow vLLM v0.33.0's documented operations; RNG and
backend kernels differ. Norm offsets remain raw and are added in FP32 at runtime.
"""
import hashlib
import importlib.metadata
import json
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import numpy as np
from mlx.utils import tree_flatten
from mlx_lm.models.qwen3_5 import Model as QwenModel, ModelArgs
from mlx_lm.utils import load_model, load_tokenizer

NORM_SUFFIXES = (
    ".input_layernorm", ".post_attention_layernorm",
    ".q_norm", ".k_norm", "model.norm",
)


class RawOffsetRMSNorm(nn.Module):
    """Transformers Qwen3_5RMSNorm equation with the original offset parameter."""
    def __init__(self, dims, eps):
        super().__init__()
        self.weight = mx.zeros((dims,), dtype=mx.bfloat16)
        self.eps = eps

    def __call__(self, x):
        z = x.astype(mx.float32)
        z = z * mx.rsqrt(mx.mean(z * z, axis=-1, keepdims=True) + self.eps)
        return (z * (1.0 + self.weight.astype(mx.float32))).astype(x.dtype)


def replace_module(root, path, module):
    bits = path.split(".")
    obj = root
    for bit in bits[:-1]:
        obj = obj[int(bit)] if isinstance(obj, list) else getattr(obj, bit)
    if isinstance(obj, list):
        obj[int(bits[-1])] = module
    else:
        setattr(obj, bits[-1], module)


class ExactQwenModel(QwenModel):
    def __init__(self, args):
        super().__init__(args)
        replaced = []
        for name, module in list(self.named_modules()):
            if any(name.endswith(s) for s in NORM_SUFFIXES):
                if not isinstance(module, nn.RMSNorm):
                    raise TypeError(f"Unexpected norm type at {name}: {type(module)}")
                replace_module(self, name, RawOffsetRMSNorm(module.weight.size, module.eps))
                replaced.append(name)
        self.raw_offset_norm_names = tuple(replaced)
        if not replaced:
            raise ValueError("No offset norms replaced")

    def sanitize(self, weights):
        result = {}
        for key, value in weights.items():
            if key.startswith(("vision_tower", "model.visual")) or "mtp." in key:
                continue
            if key.startswith("model.language_model"):
                key = key.replace("model.language_model", "language_model.model", 1)
            elif not key.startswith("language_model."):
                key = "language_model." + key
            if "conv1d.weight" in key and value.shape[-1] != 1:
                value = value.moveaxis(2, 1)
            # No BF16 folding of 1 + norm weight: that loses original precision.
            result[key] = value
        if self.language_model.args.tie_word_embeddings:
            head = result.pop("language_model.lm_head.weight", None)
            if head is not None:
                embed = result["language_model.model.embed_tokens.weight"]
                if head.shape != embed.shape or not bool(mx.array_equal(head, embed).item()):
                    raise ValueError("Tied head differs from embedding")
        return result


def load_exact(path):
    path = Path(path)
    cfg = json.loads((path / "config.json").read_text())
    for section in [cfg, cfg.get("text_config", {})]:
        if any(k in section for k in ("quantization", "quantization_config", "quantize_activations")):
            raise ValueError("Quantized or altered activation configuration forbidden")
    if cfg.get("model_type") != "qwen3_5":
        raise ValueError("Unexpected model architecture")
    model, cfg = load_model(
        path, strict=True, lazy=False,
        get_model_classes=lambda config: (ExactQwenModel, ModelArgs),
    )
    tok = load_tokenizer(path, eos_token_ids=cfg.get("eos_token_id"))
    return model, tok, cfg


def raw_mlx_bytes(value, expected_dtype):
    if expected_dtype == "BF16":
        if value.dtype != mx.bfloat16:
            raise ValueError(f"BF16 dtype changed to {value.dtype}")
        # Every BF16 is exactly representable in FP32; recover its uint16 bits.
        a = np.asarray(value.astype(mx.float32))
        return (a.view(np.uint32) >> 16).astype("<u2").tobytes()
    dtypes = {"F32": (mx.float32, "<f4"), "F16": (mx.float16, "<f2"),
              "I64": (mx.int64, "<i8"), "I32": (mx.int32, "<i4")}
    dt, npdt = dtypes[expected_dtype]
    if value.dtype != dt:
        raise ValueError(f"{expected_dtype} dtype changed to {value.dtype}")
    return np.asarray(value).astype(npdt, copy=False).tobytes()


def audit_loaded(model, model_path, st):
    """Compare every loaded language tensor to raw checkpoint bytes."""
    flat = dict(tree_flatten(model.parameters()))
    checked, excluded, seen = [], [], set()
    for shard in sorted(Path(model_path).glob("model*.safetensors")):
        head, offset = st.read_header(shard)
        with shard.open("rb") as f:
            for source, entry in head.items():
                if source == "__metadata__":
                    continue
                if source.startswith(("model.visual", "vision_tower")) or "mtp." in source:
                    excluded.append(source)
                    continue
                key = source.replace("model.language_model", "language_model.model", 1)
                if not key.startswith("language_model."):
                    key = "language_model." + key
                if key not in flat:
                    if key == "language_model.lm_head.weight" and model.language_model.args.tie_word_embeddings:
                        key = "language_model.model.embed_tokens.weight"
                    else:
                        raise ValueError("Raw tensor missing from loaded model: " + key)
                value = flat[key]
                if "conv1d.weight" in key and tuple(entry["shape"]) != tuple(value.shape):
                    value = value.moveaxis(1, 2)
                if tuple(value.shape) != tuple(entry["shape"]):
                    raise ValueError("Shape differs: " + key)
                a, b = entry["data_offsets"]
                f.seek(offset + a)
                original = f.read(b - a)
                original_sha = hashlib.sha256(original).hexdigest()
                loaded_sha = hashlib.sha256(raw_mlx_bytes(value, entry["dtype"])).hexdigest()
                if loaded_sha != original_sha:
                    raise ValueError("Loaded tensor bits differ: " + key)
                checked.append({"source": source, "loaded": key, "dtype": entry["dtype"],
                                "shape": entry["shape"], "bytes": b - a, "sha256": original_sha})
                seen.add(key)
    extra = set(flat) - seen
    if extra:
        raise ValueError("Unaudited loaded parameters: " + repr(sorted(extra)))
    return {"checked_tensors": checked, "excluded_nonlanguage_tensors": excluded,
            "raw_offset_norms": list(model.raw_offset_norm_names),
            "quantized": False, "parameter_bytes": sum(x["bytes"] for x in checked)}


class GeneratedPresence:
    """Only generated output tokens count, once each; complete generated history."""
    def __init__(self, penalty=1.5):
        self.penalty = penalty
        self.seen = None
        self.previous_length = None

    def __call__(self, tokens, logits):
        z = logits.astype(mx.float32)
        if self.seen is None:
            self.seen = mx.zeros((logits.shape[-1],), dtype=mx.float32)
            self.previous_length = len(tokens)  # final prefill fragment is prompt
        elif len(tokens) > self.previous_length:
            fresh = tokens[self.previous_length:]
            self.seen = mx.put_along_axis(self.seen, fresh, mx.ones(fresh.shape, dtype=mx.float32), axis=0)
            self.previous_length = len(tokens)
        return z - self.penalty * self.seen[None, :]


def filtered_logits(logprobs, temperature=0.6, top_k=20, top_p=0.95):
    """vLLM torch reference: temperature, ascending sort, top-k, then top-p."""
    z = logprobs.astype(mx.float32) / temperature
    indices = mx.argsort(z, axis=-1)
    ordered = mx.take_along_axis(z, indices, axis=-1)
    threshold = ordered[:, -top_k:-top_k+1] if top_k > 1 else ordered[:, -1:]
    ordered = mx.where(ordered < threshold, -float("inf"), ordered)
    probs = mx.softmax(ordered, axis=-1)
    cumulative = mx.cumsum(probs, axis=-1)
    retain = cumulative > (1.0 - top_p)
    retain = mx.concatenate([retain[:, :-1], mx.ones((retain.shape[0], 1), dtype=mx.bool_)], axis=-1)
    ordered = mx.where(retain, ordered, -float("inf"))
    restored = mx.put_along_axis(mx.full(z.shape, -float("inf"), dtype=z.dtype), indices, ordered, axis=-1)
    return restored


def sampler(logprobs):
    return mx.random.categorical(filtered_logits(logprobs))


def sample_seed(item_id, replicate, master=0):
    raw = f"hepta-wsp-e649:{master}:{item_id}:{replicate}".encode()
    return int.from_bytes(hashlib.sha256(raw).digest()[:4], "little")


def versions():
    result = {}
    for k in ("mlx", "mlx-lm", "transformers", "numpy", "safetensors", "math-verify"):
        try: result[k] = importlib.metadata.version(k)
        except importlib.metadata.PackageNotFoundError: result[k] = None
    return result

