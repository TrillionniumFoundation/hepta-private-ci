"""Pinned Pythia-160M inference for an offline parity test and the T4 transfer task."""

import hashlib
import json
import math
from pathlib import Path
import torch
from torch.nn import functional as F

RELEASE = "50f5173d932e8e61f858120bcb800b97af589f46"
WEIGHTS = "29d2e457a664e41c12c735f20a36dc0956a665f614a54ce5db21a32e75965270"
TOKENIZER = "c24618a1b3e6a38167beff1c72cffd126c3a66254347304b50547d12c5f25624"
WIDTH = 768
EPS = 1.0e-5


def read_weights(path, device):
    with Path(path).open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != WEIGHTS:
            raise ValueError("weights")
        f.seek(0)
        n = int.from_bytes(f.read(8), "little")
        header = json.loads(f.read(n))
        tensors = {}
        for key, s in header.items():
            if key == "__metadata__" or key.endswith(
                ("attention.bias", "attention.masked_bias", "inv_freq")
            ):
                continue
            assert s["dtype"] == "F16"
            a, b = s["data_offsets"]
            f.seek(8 + n + a)
            v = torch.frombuffer(bytearray(f.read(b - a)), dtype=torch.float16).view(
                s["shape"]
            )
            tensors[key] = v.to(device=device, dtype=torch.float32)
    return tensors


def output(W, x):
    k = "gpt_neox.final_layer_norm."
    z = F.layer_norm(x, (WIDTH,), W[k + "weight"], W[k + "bias"], EPS)
    return F.linear(z, W["embed_out.weight"])


def run_layers(W, inputs):
    dev = W["embed_out.weight"].device
    length = max(map(len, inputs))
    ids = torch.tensor([x + [0] * (length - len(x)) for x in inputs], device=dev)
    last = torch.tensor([len(x) - 1 for x in inputs], device=dev)
    select = torch.arange(len(inputs), device=dev), last
    hidden = F.embedding(ids, W["gpt_neox.embed_in.weight"])
    theta = 1 / (
        10000.0 ** (torch.arange(0, 16, 2, dtype=torch.float32, device=dev) / 16.0)
    )
    t = torch.arange(length, device=dev)[:, None] * theta[None]
    f = torch.cat([t, t], -1)[None, None]
    co, si = f.cos(), f.sin()
    mask = torch.triu(torch.ones(length, length, dtype=torch.bool, device=dev), 1)

    def rotate(z):
        a, b = z[..., :8], z[..., 8:16]
        return torch.cat(
            [z[..., :16] * co + torch.cat([-b, a], -1) * si, z[..., 16:]], -1
        )

    for layer in range(12):
        prefix = f"gpt_neox.layers.{layer}."

        def affine(key, arg, norm=False):
            w = W[prefix + key + ".weight"]
            b = W[prefix + key + ".bias"]
            if norm:
                return F.layer_norm(arg, (WIDTH,), w, b, EPS)
            return F.linear(arg, w, b)

        a = affine("input_layernorm", hidden, True)
        qkv = (
            affine("attention.query_key_value", a)
            .view(len(inputs), length, 12, 192)
            .transpose(1, 2)
        )
        q, k, v = qkv.chunk(3, -1)
        att = (rotate(q) @ rotate(k).transpose(-1, -2)) / math.sqrt(64)
        context = att.masked_fill(mask, -torch.inf).softmax(-1) @ v
        attention = affine(
            "attention.dense", context.transpose(1, 2).reshape_as(hidden)
        )
        x = affine("post_attention_layernorm", hidden, True)
        a = affine("mlp.dense_h_to_4h", x)
        branch = affine("mlp.dense_4h_to_h", F.gelu(a))
        hidden = branch + attention + hidden
    return x[select], hidden[select]
