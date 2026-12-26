"""Call only the last layers for admitted output improvements."""

import numpy as np
from scipy.special import expit

import motion
import packet
import receiver


def trunk(view, model, kind, norm):
    x, y = receiver.channels(norm, view)
    cue = view.cue
    initial = receiver.begin(x, y, cue, np.full(len(cue), view.seen), model)
    b = motion.triplet(initial, model, kind)
    if not np.array_equal(model["timing"], np.eye(3)):
        raise ValueError("clock")
    z = 2 * (b - motion.LOW) / motion.SPAN - 1
    clock = np.broadcast_to(model["timing"], (len(cue), 3, 3))
    h = np.concatenate((z, clock), 2)
    for layer in ("time.0", "time.2"):
        h = receiver.affine(h, model, layer)
        h *= expit(h)
    if not np.isfinite(h).all():
        raise ArithmeticError("shared representation")
    return h


def words(h, model, cue):
    z = receiver.affine(h[:, -1], model, "text")
    answer = z.reshape(-1, 2, 4)[np.arange(len(cue)), cue]
    if not np.isfinite(answer).all():
        raise ArithmeticError("word output")
    return answer


def root(view, gauge_model, norm):
    if view.seen:
        raise ValueError("prefix only")
    return words(trunk(view, gauge_model, "H", norm), gauge_model, view.cue)


def paint(v, layer):
    if not np.isfinite(layer).all():
        raise ArithmeticError("picture")
    r = .18 * np.tanh(layer).reshape(len(v), -1, 8, 8)
    up = np.repeat(np.repeat(r, 4, axis=2), 4, axis=3)
    pixels = v[:, None].astype(float) + 255 * up[..., None]
    return np.rint(pixels).clip(0, 255).astype(np.uint8)


def deliver(view, draft, mask, model, kind, norm):
    if (
        type(mask) is not int or mask not in range(16)
        or view.seen.bit_count() + mask.bit_count() > 2
        or draft.shape != (len(view.prompts),)
    ):
        raise ValueError("unavailable combination")
    # Affordability, including failed attempts, is checked in the dispatcher.
    if not mask:
        return packet.reference(view, draft)
    h = trunk(view, model, kind, norm)
    text = words(h, model, view.cue).argmax(1) if mask & 1 else draft
    pcm, pic = view.history
    if mask & 4:
        log = np.logaddexp(0., receiver.affine(h, model, "sound"))
        if not np.isfinite(log).all():
            raise ArithmeticError("voice")
        pcm = packet.synthesize(pcm, log.reshape(-1, 6, 16))
    frames = np.repeat(pic[:, None], 16, axis=1)
    if mask & 2:
        frames[:, -1:] = paint(pic, receiver.affine(h[:, -1], model, "still"))
    if mask & 8:
        frames[:, :15] = paint(pic, receiver.affine(h, model, "film"))
    return packet.Media(text, pcm, frames)
