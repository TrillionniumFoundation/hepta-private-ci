"""Predeclared time profiles and configuration-bound checkpoint loading."""
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path

import torch

from text_models import UPSTREAM_SHA256

PROFILES = ("default", "range_only", "duration_spectrum")


def identity_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def create_profile(classes, profile, seed, width, layers):
    if profile not in PROFILES:
        raise ValueError("profile must match the predeclared three-arm comparison")
    config_type, model_type = classes
    config = config_type(width=width, layers=layers, vocab_size=256, scan_mode="parallel",
                         dt_min=.05 if profile == "default" else .0001, dt_max=1.)
    torch.manual_seed(seed)
    model = model_type(config)
    intended = None
    if profile == "duration_spectrum":
        horizons = torch.logspace(math.log10(4.), math.log10(256.), width, dtype=torch.float64)
        intended = 1 / (.75 * horizons)
        with torch.no_grad():
            for index, block in enumerate(model.blocks):
                duration = torch.roll(intended, 17 * index)
                fraction = (duration - config.dt_min) / (config.dt_max - config.dt_min)
                if not ((fraction > 0).all() and (fraction < 1).all()):
                    raise AssertionError("predeclared duration is outside allowed range")
                block.time.weight.zero_()
                block.time.bias.copy_(torch.logit(fraction).to(block.time.bias.dtype))
    identity = dict(schema="hepta.natural-text-time-profile.v1", profile=profile, seed=seed,
        hcsn_config=asdict(config), upstream_sha256=UPSTREAM_SHA256,
        spectrum_boundary_horizons=[4, 256] if intended is not None else None,
        spectrum_layer_circular_shift=17 if intended is not None else None,
        body_kernel_modified=False, every_parameter_trainable=all(p.requires_grad for p in model.parameters()))
    record = dict(identity=identity, configuration_sha256=identity_sha(identity))
    record["initial_zero_input_duration_ranges"] = []
    for index, block in enumerate(model.blocks):
        duration = config.dt_min + (config.dt_max-config.dt_min) * block.time.bias.detach().double().sigmoid()
        row = dict(layer=index, minimum=float(duration.min()), maximum=float(duration.max()),
                   time_weight_squared_l2=float(block.time.weight.detach().double().square().sum()))
        if intended is not None:
            row["spectrum_duration_max_abs_error"] = float((duration-torch.roll(intended, 17*index)).abs().max())
            if row["spectrum_duration_max_abs_error"] > 1e-7 or row["time_weight_squared_l2"] != 0:
                raise AssertionError("duration-spectrum initialization mismatch")
        record["initial_zero_input_duration_ranges"].append(row)
    return model, record


def load_profile_checkpoint(classes, record, checkpoint, expected_sha256):
    identity = record["identity"]
    if identity_sha(identity) != record["configuration_sha256"]:
        raise ValueError("configuration identity mismatch")
    if identity["schema"] != "hepta.natural-text-time-profile.v1" or identity["upstream_sha256"] != UPSTREAM_SHA256:
        raise ValueError("wrong profile schema or upstream source")
    actual = hashlib.sha256(Path(checkpoint).read_bytes()).hexdigest()
    if actual != expected_sha256 or actual != record["checkpoint_sha256"]:
        raise ValueError("configuration and checkpoint must bind the same selected weights")
    config_type, model_type = classes
    model = model_type(config_type(**identity["hcsn_config"]))
    model.load_state_dict(torch.load(checkpoint, weights_only=True, map_location="cpu"), strict=True)
    return model
