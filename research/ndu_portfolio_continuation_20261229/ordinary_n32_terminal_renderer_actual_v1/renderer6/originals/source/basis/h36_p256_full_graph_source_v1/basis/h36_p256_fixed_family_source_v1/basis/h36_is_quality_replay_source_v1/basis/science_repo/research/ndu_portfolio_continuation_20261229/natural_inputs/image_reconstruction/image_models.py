"""Real image encoders and learned decoders; HCSN readout consumes final states only."""
from dataclasses import asdict
from pathlib import Path
import sys

import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from text_models import UPSTREAM_SHA256, hcsn_types

ARCHITECTURE = dict(hcsn_width=32, hcsn_layers=2, decoder_width=64, mlp_width=41,
                    input_shape=[28, 28], dt_min=0.05, dt_max=1.0, dtype="float32")


def pinned_types(repo):
    config_type, language_type = hcsn_types(repo)
    return config_type, sys.modules[language_type.__module__].HCSNStem


class HCSNImage(nn.Module):
    def __init__(self, types):
        super().__init__()
        Config, Stem = types
        config = Config(width=32, layers=2, input_dim=28, vocab_size=256, heads={}, dt_min=.05, dt_max=1.)
        self.stem = Stem(config)
        # A final-state-only readout has no consumer for the final block's output.
        # Keep the upstream forward unchanged; exclude its unused gate/out from optimization.
        for site in (self.stem.blocks[-1].gate, self.stem.blocks[-1].out):
            site.requires_grad_(False)
        self.decoder = nn.Sequential(nn.Linear(128, 64), nn.Tanh(), nn.Linear(64, 784), nn.Sigmoid())
        self.configuration = dict(kind="hcsn_state", architecture=ARCHITECTURE, hcsn_config=asdict(config),
                                  upstream_sha256=UPSTREAM_SHA256,
                                  decoder_input="concatenated final boundary and ready states of both layers only")

    def decode(self, latent):
        if latent.ndim != 2 or latent.shape[-1] != 128:
            raise ValueError("HCSN state bottleneck shape")
        return self.decoder(2*latent - 1).reshape(-1, 28, 28)

    def forward(self, images, trace=False):
        if images.ndim != 3 or list(images.shape[1:]) != [28, 28]:
            raise ValueError("expected real [B,28,28] pixels")
        output = self.stem(images, return_edit_cache=trace)
        states = [tensor for pair in output["state"] for tensor in pair]
        latent = torch.cat(states, dim=-1)
        return dict(reconstruction=self.decode(latent), latent=latent, states=states,
                    encoded=output["cache"]["embedding"] if trace else None)


class MLPImage(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Linear(784, 41)
        self.body = nn.Linear(41, 41)
        self.decoder = nn.Linear(41, 784)
        self.configuration = dict(kind="mlp", architecture=ARCHITECTURE,
                                  decoder_input="41-dimensional nonlinear MLP latent only")

    def decode(self, latent):
        return torch.sigmoid(self.decoder(latent)).reshape(-1, 28, 28)

    def forward(self, images, trace=False):
        encoded = torch.tanh(self.encoder(images.reshape(-1, 784)))
        latent = torch.tanh(self.body(encoded))
        return dict(reconstruction=self.decode(latent), latent=latent, states=[latent],
                    encoded=encoded if trace else None)


def make_model(kind, types):
    if kind == "hcsn_state":
        return HCSNImage(types)
    if kind == "mlp":
        return MLPImage()
    raise ValueError("unknown image model")


def group(name):
    if name.startswith(("stem.input_projection.", "encoder.")):
        return "input_encoder"
    return "output_decoder" if name.startswith("decoder.") else "recurrent_or_mlp_body"


def parameter_manifest(model):
    items = [dict(name=name, parameters=value.numel(), trainable=value.requires_grad) for name, value in model.named_parameters()]
    hcsn = isinstance(model, HCSNImage)
    allocated = sum(x["parameters"] for x in items)
    active = sum(x["parameters"] for x in items if x["trainable"])
    if (allocated, active) != ((68592, 66480) if hcsn else (66835, 66835)):
        raise ValueError("actual parameter count does not match frozen architecture")
    return dict(allocated_parameters=allocated, active_parameters=active, tensors=items,
                dense_forward_macs_per_image=312832 if hcsn else 65969,
                inactive_terminal_gate_out_forward_macs_per_image=57344 if hcsn else 0,
                cost_scope="Executed dense forward matrix products only; excludes nonlinearities, scan, backward, evaluation and runtime overhead")


def gradients(model):
    squared, missing = {}, []
    inactive_with_gradient = []
    for name, parameter in model.named_parameters():
        if not parameter.requires_grad:
            if parameter.grad is not None:
                inactive_with_gradient.append(name)
        elif parameter.grad is None or not torch.isfinite(parameter.grad).all():
            missing.append(name)
        else:
            key = group(name)
            squared[key] = squared.get(key, 0.) + float(parameter.grad.detach().double().square().sum())
    return dict(squared_l2_by_group=squared, missing_or_nonfinite_active=missing,
                inactive_with_gradient=inactive_with_gradient,
                passed=len(squared) == 3 and all(v > 0 for v in squared.values()) and not missing and not inactive_with_gradient)


def changes(model, initial):
    active, inactive = {}, {}
    for name, value in model.named_parameters():
        delta = float((value.detach().cpu().double() - initial[name].double()).square().sum())
        if value.requires_grad:
            key = group(name)
            active[key] = active.get(key, 0.) + delta
        else:
            inactive[name] = delta
    return dict(active_squared_l2_by_group=active, inactive_squared_l2_by_tensor=inactive,
                all_active_groups_updated=len(active) == 3 and all(v > 0 for v in active.values()),
                inactive_unchanged=all(v == 0 for v in inactive.values()))
