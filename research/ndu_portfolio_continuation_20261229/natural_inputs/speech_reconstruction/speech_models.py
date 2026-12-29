"""Natural PCM encoders and state-only waveform decoders with no source-sample skip."""
from dataclasses import asdict
from pathlib import Path
import sys

import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "image_reconstruction"))
from image_models import changes, gradients, pinned_types
from text_models import UPSTREAM_SHA256

ARCHITECTURE = dict(samples=4096, frame_samples=64, max_frames=64, hcsn_width=32, hcsn_layers=2,
                    decoder_width=64, mlp_width=34, dt_min=.05, dt_max=1., dtype="float32",
                    last_valid_frame_state_only=True, decoder_receives_lengths=False)


def valid_mask(waveforms, lengths):
    if waveforms.ndim != 2 or waveforms.shape[1] != 4096 or lengths.shape != (waveforms.shape[0],):
        raise ValueError("expected [B,4096] real PCM and [B] valid lengths")
    if not bool(((lengths > 0) & (lengths <= 4096)).all()):
        raise ValueError("invalid real PCM prefix length")
    return torch.arange(4096, device=waveforms.device)[None, :] < lengths[:, None]


class HCSNSpeech(nn.Module):
    def __init__(self, types):
        super().__init__()
        Config, Stem = types
        config = Config(width=32, layers=2, input_dim=64, vocab_size=256, heads={}, dt_min=.05, dt_max=1.)
        self.stem = Stem(config)
        for site in (self.stem.blocks[-1].gate, self.stem.blocks[-1].out):
            site.requires_grad_(False)
        self.decoder = nn.Sequential(nn.Linear(128, 64), nn.Tanh(), nn.Linear(64, 4096), nn.Tanh())
        self.configuration = dict(kind="hcsn_state", architecture=ARCHITECTURE, hcsn_config=asdict(config),
            upstream_sha256=UPSTREAM_SHA256,
            decoder_input="actual boundary and ready states of both layers at the last valid PCM frame only")

    def decode(self, latent):
        if latent.ndim != 2 or latent.shape[-1] != 128:
            raise ValueError("HCSN speech state bottleneck shape")
        return self.decoder(2*latent - 1)

    def forward(self, waveforms, lengths, trace=False):
        masked = waveforms * valid_mask(waveforms, lengths)
        output = self.stem(masked.reshape(-1, 64, 64), return_edit_cache=True)
        last = torch.div(lengths-1, 64, rounding_mode="floor")
        batch = torch.arange(waveforms.shape[0], device=waveforms.device)
        # Gather actual causal prefix states; padded future frames never enter this readout.
        blocks = output["cache"]["blocks"]
        if not isinstance(blocks, dict) or set(blocks) != set(range(len(self.stem.blocks))):
            raise ValueError("pinned HCSN cache must map every canonical layer index to its flow")
        states = [blocks[layer][key][batch, last] for layer in range(len(self.stem.blocks)) for key in ("b", "ready")]
        latent = torch.cat(states, dim=-1)
        return dict(reconstruction=self.decode(latent), latent=latent, states=states,
                    encoded=output["cache"]["embedding"] if trace else None)


class MLPSpeech(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder, self.body, self.decoder = nn.Linear(4096, 34), nn.Linear(34, 34), nn.Linear(34, 4096)
        self.configuration = dict(kind="mlp", architecture=ARCHITECTURE,
                                  decoder_input="34-dimensional nonlinear MLP latent only")

    def decode(self, latent):
        return torch.tanh(self.decoder(latent))

    def forward(self, waveforms, lengths, trace=False):
        encoded = torch.tanh(self.encoder(waveforms * valid_mask(waveforms, lengths)))
        latent = torch.tanh(self.body(encoded))
        return dict(reconstruction=self.decode(latent), latent=latent, states=[latent], encoded=encoded if trace else None)


def make_model(kind, types):
    if kind == "hcsn_state":
        return HCSNSpeech(types)
    if kind == "mlp":
        return MLPSpeech()
    raise ValueError("unknown speech reconstruction model")


def parameter_manifest(model):
    items = [dict(name=name, parameters=value.numel(), trainable=value.requires_grad) for name, value in model.named_parameters()]
    allocated = sum(x["parameters"] for x in items)
    active = sum(x["parameters"] for x in items if x["trainable"])
    hcsn = isinstance(model, HCSNSpeech)
    if (allocated, active) != ((285024, 282912) if hcsn else (283848, 283848)):
        raise ValueError("actual speech parameter counts differ from frozen architecture")
    return dict(allocated_parameters=allocated, active_parameters=active, tensors=items,
        dense_forward_macs_per_example=925696 if hcsn else 279684,
        inactive_terminal_gate_out_forward_macs_per_example=131072 if hcsn else 0,
        cost_scope="Executed dense forward products for all 64 frames, including padded suffix; excludes scan, nonlinearities, backward and overhead")


def masked_mse(reconstruction, target, lengths):
    mask = valid_mask(target, lengths)
    return ((reconstruction-target).square()*mask).sum() / mask.sum()
