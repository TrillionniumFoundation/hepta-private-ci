"""Select a separate, validation-tested edit. The live module remains untouched."""

from copy import deepcopy
from dataclasses import dataclass
import torch

from hepta_flow import HeptaContinuousSpiking
from program_flow import propose, _labels

OPTIONS = (
    ("readout", dict(readout_only=True)),
    ("first", dict(layers=(0,))),
    ("all", {}),
    ("weighted", dict(importance=0.8)),
    ("diagonal", dict(importance=0.8, whitening=0.0)),
    ("spread", dict(importance=0.8, whitening=0.0, gain=0.65)),
)


@dataclass(frozen=True)
class Decision:
    selected: str
    correct: dict[str, int]
    validation_size: int


@torch.no_grad()
def predict(model, x, chunk=256):
    pieces = []
    for b in x.split(chunk):
        output = model(b)
        if not output.isfinite().all():
            raise ArithmeticError("nonfinite candidate scores")
        pieces.append(output.argmax(1))
    return torch.cat(pieces)


@torch.no_grad()
def candidates(model, x, y, v, vy, *, seed=11, chunk=256):
    """Score candidates using fit and validation data only. Ties prefer the incumbent."""
    _labels(model, v, vy)
    models = {"keep": deepcopy(model).eval()}
    correct = {}
    for label, config in OPTIONS:
        models[label], _ = propose(model, x, y, seed=seed, chunk=chunk, **config)
    for label, m in models.items():
        correct[label] = int((predict(m, v, chunk) == vy).sum())
    return models, Decision(max(correct, key=correct.get), correct, len(vy))


def choose(
    model: HeptaContinuousSpiking, x, y, v, vy, *, seed=11, chunk=256
) -> tuple[HeptaContinuousSpiking, Decision]:
    """Return a trainable copy. Caller supplies disjoint validation examples and decides deployment."""
    bank, report = candidates(model, x, y, v, vy, seed=seed, chunk=chunk)
    return bank[report.selected], report
