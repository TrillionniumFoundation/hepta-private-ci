"""Exact checkpoint loading and a separately initialized optional HCSN branch."""
import hashlib
import json
import math
from pathlib import Path
import sys

import torch

from .controller import InstrumentedFast


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tensor_digest(values):
    result = hashlib.sha256()
    items = sorted(values.items()) if isinstance(values,dict) else [(str(i),t) for i,t in enumerate(values)]
    for name,tensor in items:
        value = tensor.detach().cpu().contiguous()
        result.update(name.encode()); result.update(str(tuple(value.shape)).encode())
        result.update(str(value.dtype).encode()); result.update(value.numpy().tobytes())
    return result.hexdigest()


def cache_tensors(state):
    return [value for pair in state for value in pair]


def cache_difference(left, right):
    a,b = cache_tensors(left),cache_tensors(right)
    if len(a) != len(b) or any(x.shape != y.shape for x,y in zip(a,b)):
        raise ValueError("recurrent cache structure changed")
    return max(float((x-y).abs().max()) for x,y in zip(a,b))


def load_types(repo):
    path = Path(repo)/"research/ndu_portfolio_continuation_20261229/natural_inputs"
    sys.path.insert(0,str(path))
    from text_models import hcsn_types
    return hcsn_types(repo)


def load_baseline(classes, folder, seed, spec):
    stem = f"fast_baseline_{seed}"
    record = json.loads((folder/(stem+"_training.json")).read_text())
    identity = record["metadata"]["identity"]
    if (identity["arm"] != "fast_baseline" or identity["seed"] != seed
            or identity["upstream_sha256"] != spec["upstream_sha256"]
            or record["checkpoint_sha256"] != spec["private_inputs"][stem+".pt"]["sha256"]
            or record["selected_step"] != 100):
        raise ValueError("wrong frozen baseline identity")
    model = classes[1](classes[0](**identity["config"]))
    model.load_state_dict(torch.load(folder/(stem+".pt"),weights_only=True,map_location="cpu"),strict=True)
    model.eval().requires_grad_(False)
    if sum(p.numel() for p in model.parameters()) != 25088 or model.config.scan_mode != "parallel":
        raise ValueError("baseline parameter count or original scan profile changed")
    return model,identity


def memory_factory(classes, baseline_config, seed):
    def construct():
        # Fork preserves the caller RNG; generation uses a separate Generator too.
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(seed+1000000)
            config = dict(baseline_config,width=16)
            model = classes[1](classes[0](**config))
            durations = 1/(.75*torch.logspace(math.log10(16.),math.log10(256.),16,dtype=torch.float64))
            with torch.no_grad():
                for layer,block in enumerate(model.blocks):
                    channels = (torch.arange(16)+layer) % 16
                    fraction = (durations-config["dt_min"])/(config["dt_max"]-config["dt_min"])
                    if not bool(((fraction>0)&(fraction<1)).all()):
                        raise ValueError("memory horizon outside the original time range")
                    block.time.weight.zero_()
                    block.time.bias[channels] = torch.logit(fraction).to(block.time.bias.dtype)
            model.eval().requires_grad_(False)
            if sum(p.numel() for p in model.parameters()) != 10624:
                raise ValueError("optional branch parameter count changed")
        return InstrumentedFast(model)
    return construct

