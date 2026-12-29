"""Fixed-path HCSN state to the existing four NeuralMedia heads.

Requires caller-pinned original model implementations. This is a new FP64
state / FP32 head profile; it does not inherit MP1 or native Q24 qualification.
The constructor takes ownership of both supplied model instances.
"""
import torch
from torch import nn

CANONICAL_ORDER = ("text", "image", "audio", "video")
STATE_ORDER = ("text", "audio", "image", "video")
HEAD_DIMENSIONS = (16448, 3072, 16000, 12288)
PROJECTION_SEED = 3419


class MediaBridge(nn.Module):
    def __init__(self, portfolio, media):
        super().__init__()
        if portfolio.width != 12 or not 1 <= portfolio.dimension <= 4096:
            raise ValueError("declared width12 initial-state model required")
        if any(p.dtype != torch.float64 or p.device.type != "cpu" for p in portfolio.parameters()):
            raise ValueError("portfolio must use CPU FP64")
        if any(p.dtype != torch.float32 or p.device.type != "cpu" for p in media.parameters()):
            raise ValueError("original media parameters must use CPU FP32")
        for mode, dimension in enumerate(HEAD_DIMENSIONS):
            if tuple(media.weights[f"head{mode}_w"].shape) != (dimension, 16):
                raise ValueError("head weight shape")
            if tuple(media.weights[f"head{mode}_b"].shape) != (dimension,):
                raise ValueError("head bias shape")
        self.portfolio, self.media = portfolio, media
        # These modules are not used by this fixed-path media objective.
        for p in self.portfolio.readouts.parameters():
            p.requires_grad_(False)
        for p in self.portfolio.actor.parameters():
            p.requires_grad_(False)
        for name, p in self.media.weights.items():
            p.requires_grad_(name.startswith("head"))
        # Isolate this explicitly new projection's initialization from the
        # caller's RNG stream. Its actual state pins belong in the run record.
        with torch.random.fork_rng(devices=[], enabled=True):
            torch.manual_seed(PROJECTION_SEED)
            self.projection = nn.Linear(96, 16, dtype=torch.float64, device="cpu")
        self.calls = {name: 0 for name in ("encode_attempt", "encode_complete",
                                         "refine_attempt", "refine_complete",
                                         "projection_attempt", "projection_complete",
                                         "head_attempt", "head_complete")}

    def fixed_path(self, features, observed, path):
        if type(path) is not tuple or len(path) > 2 or any(type(a) is not int or a not in range(4)
                                                        for a in path):
            raise ValueError("one original admissible path of depth at most two")
        if features.dtype != torch.float64 or features.device.type != "cpu":
            raise ValueError("CPU FP64 feature ABI")
        if tuple(features.shape) != (1, 4, self.portfolio.dimension):
            raise ValueError("one request with four named-order feature slots")
        if observed.dtype != torch.int64 or observed.device.type != "cpu" or tuple(observed.shape) != (1,):
            raise ValueError("one CPU integer observed modality")
        mode = int(observed[0])
        if mode not in range(4) or not bool(torch.isfinite(features[0, mode]).all()):
            raise ValueError("observed input must be valid and finite")
        self.calls["encode_attempt"] += 1
        context, state = self.portfolio.encode(features, observed)
        self.calls["encode_complete"] += 1
        for step, action in enumerate(path):
            self.calls["refine_attempt"] += 1
            state = self.portfolio.refine(context, state, action, step)
            self.calls["refine_complete"] += 1
        self.calls["projection_attempt"] += 1
        latent64 = torch.tanh(self.projection(state.flatten(1)))[0]
        latent32 = latent64.to(torch.float32)
        self.calls["projection_complete"] += 1
        if not bool(torch.isfinite(latent32).all()) or bool((latent32.abs() > 1).any()):
            raise ValueError("bounded latent projection")
        outputs = {}
        for index, name in enumerate(CANONICAL_ORDER):
            self.calls["head_attempt"] += 1
            value = self.media.head(latent32, index, innovation=0)
            self.calls["head_complete"] += 1
            outputs[name] = value
        return {"context": context, "state": state, "latent64": latent64,
                "latent32": latent32, "heads": outputs, "path": path}

    def parameter_inventory(self):
        return [{"name": name, "shape": list(p.shape), "words": p.numel(),
                 "dtype": str(p.dtype), "trainable": p.requires_grad}
                for name, p in self.named_parameters()]


def represented_wires(forward, codec, retained_wires):
    """Append each original wire to caller-owned storage before proceeding.

    The continuous graph stays in forward. Argmax, casting and codec
    quantization define actual bytes. A smooth head gradient is proposal-only.
    An exception preserves all preceding emitted wires in retained_wires.
    """
    if type(retained_wires) is not dict or retained_wires:
        raise ValueError("fresh caller-owned wire dictionary required")
    if set(forward["heads"]) != set(CANONICAL_ORDER):
        raise ValueError("all four original head outputs required")
    for mode, name in enumerate(CANONICAL_ORDER):
        value = forward["heads"][name]
        if value.dtype != torch.float32 or value.device.type != "cpu" or not bool(torch.isfinite(value).all()):
            raise ValueError("finite CPU FP32 original head result")
        expected = (64, 257) if mode == 0 else (HEAD_DIMENSIONS[mode],)
        if tuple(value.shape) != expected:
            raise ValueError("declared original head output shape")
        values = value.detach().argmax(-1).tolist() if mode == 0 else value.detach().tolist()
        retained_wires[name] = codec.emit(mode, values)
    return retained_wires
