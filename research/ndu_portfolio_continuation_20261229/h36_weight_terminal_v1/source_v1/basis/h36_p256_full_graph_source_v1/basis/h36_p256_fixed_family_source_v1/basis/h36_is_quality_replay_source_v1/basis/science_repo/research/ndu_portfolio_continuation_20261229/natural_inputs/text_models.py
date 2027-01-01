"""Real trainable text models; the frozen HCSN scientific source is untouched."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import types

import torch
from torch import nn

UPSTREAM_SHA256 = {
    "config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    "model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
}


def hcsn_types(repo):
    path = Path(repo) / "tools/hcsn/direct_stem_20261227/upstream"
    package_name = "natural_text_frozen_hcsn"
    if package_name in sys.modules:
        raise RuntimeError("load the pinned HCSN package once per process")
    package = types.ModuleType(package_name)
    package.__path__ = [str(path)]
    sys.modules[package_name] = package
    for filename, expected in UPSTREAM_SHA256.items():
        source = path / filename
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError("frozen HCSN source identity mismatch: " + filename)
        name = package_name + "." + source.stem
        spec = importlib.util.spec_from_file_location(name, source)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return (sys.modules[package_name + ".config"].HCSNConfig,
            sys.modules[package_name + ".model"].HCSNLanguageModel)


class GRULanguageModel(nn.Module):
    def __init__(self, width, layers):
        super().__init__()
        self.embedding = nn.Embedding(256, width)
        self.recurrent = nn.GRU(width, width, layers, batch_first=True)
        self.lm_head = nn.Linear(width, 256)

    def forward(self, tokens, state=None):
        hidden, state = self.recurrent(self.embedding(tokens), state)
        return dict(logits=self.lm_head(hidden), state=state)


def group(name):
    return "input_embedding" if name.startswith("embedding.") else (
        "output_decoder" if name.startswith("lm_head.") else "recurrent_body")


def gradient_receipt(model):
    squared, missing = {}, []
    for name, parameter in model.named_parameters():
        if parameter.grad is None or not torch.isfinite(parameter.grad).all():
            missing.append(name)
        else:
            key = group(name)
            squared[key] = squared.get(key, 0.) + float(parameter.grad.square().sum())
    return dict(squared_l2_by_group=squared, missing_or_nonfinite=missing,
                all_three_groups_receive_gradient=len(squared) == 3 and
                all(value > 0 for value in squared.values()) and not missing)


def parameter_change(model, initial):
    result = {}
    for name, parameter in model.named_parameters():
        key = group(name)
        difference = parameter.detach().cpu() - initial[name]
        result[key] = result.get(key, 0.) + float(difference.square().sum())
    return dict(squared_l2_by_group=result,
                all_three_groups_changed=len(result) == 3 and all(v > 0 for v in result.values()))
