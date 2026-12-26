"""The source encodes one new grant. The receiver only sees the channel and its packet."""

import numpy as np
import packet
import state_mux as mux
import torch
from boundary import LOW, SPAN
from build_inputs import prefix, supplied
from quantize_ieo import render
from torch.nn import functional as F

MODES = ("E", "L", "Z", "B")


def still(mode, g):
    if mode not in MODES or g not in (0, 1, 2):
        raise ValueError("grammar")
    return (mode == "E" and g == 0) or (mode == "L" and g == 2)


def prepare(plans, pictures):
    candidates, _, which = mux.encode_images(plans, pictures)
    return which, candidates[np.arange(len(which)), which]


def observed(const, wav, frames, prompts):
    if len(wav) != len(frames) or prompts.shape != (len(wav),):
        raise ValueError("source")
    return const.transform(0, prefix(wav, frames), prompts)


def new_input(const, g, block):
    return const.transform(g, supplied(g, block))


@torch.inference_mode()
def boundary(model, x, g):
    if g not in (0, 1, 2) or not np.isfinite(x).all() or x.ndim != 2:
        raise ValueError("channel")
    cue = x[:, -2:]
    if not np.isin(cue, [0, 1]).all() or not np.all(cue.sum(1) == int(g == 0)):
        raise ValueError("unavailable cue")
    z = torch.as_tensor(x, dtype=torch.float64)
    marker = F.one_hot(torch.full((len(z),), g, dtype=torch.long), 3).to(z)
    return (LOW + SPAN * model.encode(torch.cat((z, marker), 1)).sigmoid()).numpy()


def send(b, mode, g, visual=None):
    if still(mode, g) != (visual is not None):
        raise ValueError("illegal visual grant")
    if visual is None:
        return packet.pack(b, None, "short")
    return mux.write(b, *visual)


@torch.inference_mode()
def receive(plans, model, template, mode, g, payload, previous=None):
    if (previous is None) != (g == 0):
        raise ValueError("missing prefix")
    if still(mode, g):
        b, frame, _ = mux.read(plans, payload)
    else:
        b, _ = packet.unpack(payload, "short")
        frame = previous[1] if previous is not None else None
    if previous is not None:
        old = previous[0]
        if old.shape != b.shape or old.dtype != torch.float64:
            raise ValueError("state shape")
        initial = (old + torch.from_numpy(b)) * 0.5
    else:
        initial = torch.from_numpy(b)
    latest = model.core.advance(initial, 1)[0]
    return (latest, frame), render(model.emit(latest), template, frame)
