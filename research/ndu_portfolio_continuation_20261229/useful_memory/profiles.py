"""Fixed fast/slow HCSN initialization and a nearby parameter-count GRU."""
import math

import torch

from memory_profiles import create_profile, identity_sha
from text_models import GRULanguageModel, UPSTREAM_SHA256

ARMS = ("fast_baseline", "duration_spectrum", "hybrid_fast_slow", "gru29")
SEEDS = (2963, 2965, 2967)


def create(classes, arm, seed):
    if arm not in ARMS or seed not in SEEDS:
        raise ValueError("fixed arm and seed required")
    torch.manual_seed(seed)
    if arm == "gru29":
        model = GRULanguageModel(29, 2)
        config = dict(width=29, layers=2)
        initialization = "PyTorch GRU defaults"
    else:
        base = "duration_spectrum" if arm == "duration_spectrum" else "range_only"
        model, record = create_profile(classes, base, seed, 32, 2)
        config = record["identity"]["hcsn_config"]
        initialization = dict(base_profile=base, slow_channels_per_layer=0)
        if arm == "hybrid_fast_slow":
            durations = 1 / (.75 * torch.logspace(math.log10(16.), math.log10(256.), 16,
                                                 dtype=torch.float64))
            with torch.no_grad():
                for index, block in enumerate(model.blocks):
                    channels = (torch.arange(16) + 16 + 17 * index) % 32
                    fraction = (durations - config["dt_min"]) / (config["dt_max"] - config["dt_min"])
                    if not bool(((fraction > 0) & (fraction < 1)).all()):
                        raise AssertionError("slow duration outside frozen HCSN range")
                    block.time.weight.index_fill_(0, channels, 0.)
                    block.time.bias[channels] = torch.logit(fraction).to(block.time.bias.dtype)
            initialization.update(slow_channels_per_layer=16, slow_horizons=[16, 256],
                                  channel_offset=16, layer_shift=17, slow_time_weights_initially_zero=True)
    identity = dict(schema="hepta.useful-memory-model.v1", arm=arm, seed=seed, config=config,
                    upstream_sha256=UPSTREAM_SHA256, initialization=initialization,
                    all_parameters_trainable=all(p.requires_grad for p in model.parameters()),
                    kernel_modified=False)
    count = sum(p.numel() for p in model.parameters())
    expected = 25544 if arm == "gru29" else 25088
    if count != expected or not identity["all_parameters_trainable"]:
        raise AssertionError("predeclared parameter count or trainability changed")
    return model, dict(identity=identity, identity_sha256=identity_sha(identity), parameters=count)


def restore(classes, metadata, state):
    identity = metadata["identity"]
    if metadata["identity_sha256"] != identity_sha(identity) or identity["upstream_sha256"] != UPSTREAM_SHA256:
        raise ValueError("model metadata identity mismatch")
    if identity["arm"] == "gru29":
        model = GRULanguageModel(**identity["config"])
    else:
        model = classes[1](classes[0](**identity["config"]))
    model.load_state_dict(state, strict=True)
    return model
