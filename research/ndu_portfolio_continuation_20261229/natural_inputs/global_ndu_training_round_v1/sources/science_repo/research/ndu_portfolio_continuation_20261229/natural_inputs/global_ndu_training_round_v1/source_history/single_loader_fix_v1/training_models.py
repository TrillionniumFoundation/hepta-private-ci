"""Original pinned predictors plus the already-qualified persistent-context episode."""
import hashlib
import json
from dataclasses import asdict
import torch
from context_stream import ContextHead, ContextStream
from model_data import construct, module_types

KINDS = ("image", "speech")
HEAD_SEEDS = {"image": 3301, "speech": 3302}
ACTIVE_COUNTS = {"original": (66480, 282912), "context": (95184, 348480)}
PER_EXAMPLE = {
    "original": {"image": (312832, 56, 6272), "speech": (925696, 128, 32768)},
    "context": {"image": (341504, 56, 6272), "speech": (991232, 128, 32768)},
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def tensor_bytes(value):
    return value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()


def tensor_identity(value):
    return dict(shape=list(value.shape), dtype=str(value.dtype), device=str(value.device),
                sha256=hashlib.sha256(tensor_bytes(value)).hexdigest())


def group(name):
    kind, raw = name.split(".", 1)
    if kind not in KINDS:
        raise ValueError("fixed modality group")
    if raw.startswith("context_head."):
        return kind + ".context_head"
    if raw.startswith("stem.input_projection."):
        return kind + ".input_encoder"
    return kind + (".output_decoder" if raw.startswith("decoder.") else ".recurrent_body")


class Predictor:
    def __init__(self, kind, architecture, model):
        if kind not in KINDS or architecture not in ACTIVE_COUNTS:
            raise ValueError("fixed predictor")
        self.kind, self.architecture, self.model = kind, architecture, model
        self.head = ContextHead(kind, HEAD_SEEDS[kind]) if architecture == "context" else None
        self.model.eval()
        if self.head is not None:
            self.head.eval()
        active = self.parameters(active_only=True)
        if sum(p.numel() for p in active.values()) != ACTIVE_COUNTS[architecture][KINDS.index(kind)]:
            raise ValueError("frozen active parameter count")
        if len(active) != (20 if architecture == "context" else 18):
            raise ValueError("frozen active tensor count")

    def parameters(self, active_only=False):
        items = [(self.kind + "." + name, p) for name, p in self.model.named_parameters()]
        if self.head is not None:
            items += [(self.kind + ".context_head." + name, p)
                      for name, p in self.head.named_parameters()]
        return {name: p for name, p in sorted(items) if not active_only or p.requires_grad}

    def buffers(self):
        items = [(self.kind + "." + name, p) for name, p in self.model.named_buffers()]
        if self.head is not None:
            items += [(self.kind + ".context_head." + name, p)
                      for name, p in self.head.named_buffers()]
        return dict(sorted(items))

    def modules(self):
        yield from self.model.modules()
        if self.head is not None:
            yield from self.head.modules()

    def forward(self, x, lengths, generation):
        if self.architecture == "original":
            output = (self.model(x, trace=True) if self.kind == "image"
                      else self.model(x, lengths, trace=True))
        else:
            stream = ContextStream(self.model, self.head, self.kind, generation)
            stream.encode_once(x, lengths)
            for _ in range(stream.steps):
                stream.advance_one()
            output = stream.decode()
        return output["reconstruction"]

    def checkpoint(self):
        return dict(model={name: p.detach().clone() for name, p in self.model.state_dict().items()},
                    head=None if self.head is None else {
                        name: p.detach().clone() for name, p in self.head.state_dict().items()})


def pair(repo, loaded, architecture):
    modules, types = module_types(repo)
    result, metadata = {}, {}
    for kind in KINDS:
        model, metadata[kind] = construct(kind, loaded, modules, types)
        result[kind] = Predictor(kind, architecture, model)
    return result, metadata


def parameters(predictors, active_only=False):
    merged = {}
    for kind in KINDS:
        merged.update(predictors[kind].parameters(active_only))
    return dict(sorted(merged.items()))


def buffers(predictors):
    merged = {}
    for kind in KINDS:
        merged.update(predictors[kind].buffers())
    return dict(sorted(merged.items()))


def value_identity(predictors):
    return {name: tensor_identity(value) for name, value in
            {**parameters(predictors), **buffers(predictors)}.items()}


def configuration(predictors):
    return {kind: dict(model=p.model.configuration, stem=asdict(p.model.stem.config),
                       architecture=p.architecture,
                       head=None if p.head is None else dict(
                           kind=p.head.kind, seed=p.head.seed, steps=p.head.steps))
            for kind, p in predictors.items()}


class Fence:
    """A trusted experiment fence, not an owner/adoption mechanism."""
    def __init__(self, predictors, data, label):
        self.predictors = predictors
        self.refs = {**parameters(predictors), **buffers(predictors)}
        self.versions = {name: (id(p), p._version, p.requires_grad, p.dtype, p.device)
                         for name, p in self.refs.items()}
        self.data = data
        self.data_versions = {name: (id(p), p._version) for name, p in data.items()}
        self.rng = torch.get_rng_state().clone()
        self.configuration = canonical(configuration(predictors))
        self.values = value_identity(predictors)
        self.inputs = {name: tensor_identity(p) for name, p in data.items()}
        self.generation = hashlib.sha256(canonical(dict(
            label=label, parameters=self.values, inputs=self.inputs,
            configuration_sha256=hashlib.sha256(self.configuration).hexdigest(),
            rng_sha256=hashlib.sha256(tensor_bytes(self.rng)).hexdigest()))).hexdigest()
        self.check()

    def check(self, content=False):
        current = {**parameters(self.predictors), **buffers(self.predictors)}
        if set(current) != set(self.refs):
            raise ValueError("parameter/buffer registry changed during one generation")
        for name, p in current.items():
            if (id(p), p._version, p.requires_grad, p.dtype, p.device) != self.versions[name]:
                raise ValueError("parameter/buffer changed during one generation: " + name)
            if p.grad is not None:
                raise ValueError("autograd.grad must not populate parameter buffers")
        if any((id(p), p._version) != self.data_versions[name] for name, p in self.data.items()):
            raise ValueError("input/mask changed during one generation")
        if not torch.equal(torch.get_rng_state(), self.rng):
            raise ValueError("global RNG changed during deterministic replay")
        if canonical(configuration(self.predictors)) != self.configuration:
            raise ValueError("configuration changed")
        if any(module.training for predictor in self.predictors.values() for module in predictor.modules()):
            raise ValueError("all predictors remain in deterministic eval mode")
        if content and (value_identity(self.predictors) != self.values or
                        {name: tensor_identity(p) for name, p in self.data.items()} != self.inputs):
            raise ValueError("parameter or input content changed")
        return True


def terminal(kind, reconstruction, target, lengths):
    if (reconstruction.device.type != "cpu" or reconstruction.dtype != torch.float64
            or reconstruction.shape != target.shape
            or not bool(torch.isfinite(reconstruction).all())):
        raise ValueError("original finite FP64 reconstruction")
    if kind == "image":
        if not bool(((reconstruction >= 0) & (reconstruction <= 1)).all()):
            raise ValueError("bounded image decoder")
        losses = (reconstruction - target).square().reshape(target.shape[0], -1).mean(1)
        y = -.25 - losses
    else:
        if not bool((reconstruction.abs() <= 1).all()):
            raise ValueError("bounded speech decoder")
        mask = torch.arange(4096)[None, :] < lengths[:, None]
        losses = ((reconstruction - target).square() * mask).sum(1) / lengths
        y = -.25 - .5 * losses
    if not bool(torch.isfinite(y).all()) or not bool(((y >= -2.25) & (y <= -.25)).all()):
        raise ValueError("fixed terminal continuation support")
    return y, losses
