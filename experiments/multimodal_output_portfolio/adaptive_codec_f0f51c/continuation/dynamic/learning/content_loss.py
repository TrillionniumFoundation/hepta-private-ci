"""Five content histories and three picture rights with a shared evolving state."""

import numpy as np
import state_mux as mux
import torch
from blend_rule import sample_weights
from build_inputs import inputs, labels
from generator import VISUAL
from media import bands
from nine_data import T, piece
from policy_tree import FROM
from torch.nn import functional as F

import allocation as a

CHUNK = 192


def blocks(plans, images, template):
    pictures = []
    for i in (11, 15):
        packets, _, tags = mux.encode_images(plans, images[:, i])
        pictures.append(mux.images(plans, tags, packets[np.arange(len(tags)), tags]))
    pictures.append(np.broadcast_to(template, pictures[0].shape))
    target = images[:, [20, 16, 17, 18, 19]].astype(float)
    mse = []
    tile = []
    for frame in pictures:
        err = (frame[:, None] - target) / 255
        mse.append((err**2).mean((2, 3, 4)))
        tile.append(err.reshape(len(images), 5, 8, 4, 8, 4, 3).mean((3, 5, 6)))
    return np.stack(mse, 1), np.stack(tile, 1)


def batch(raw, const, plans):
    n = len(raw["actor"])
    chunks = [
        blocks(plans, raw["frames"][i : i + 64], const.template)
        for i in range(0, n, 64)
    ]
    moments = [np.concatenate(arr * 2) for arr in zip(*chunks, strict=True)]
    audio = bands(raw["wav"][:, 16:20])[1]
    data = {
        "mse": moments[0],
        "tile": moments[1],
        "x": inputs(raw, const),
        "target": np.tile(audio, (2, 1, 1)),
        "label": labels(raw),
        "prob": sample_weights(np.tile(raw["actor"], 2)),
    }
    if any(len(x) != 2 * n or not np.isfinite(x).all() for x in data.values()):
        raise ValueError("invalid training view")
    return {
        k: torch.tensor(x, dtype=torch.long if k == "label" else T)
        for k, x in data.items()
    }


def forward(model, data):
    columns = []
    indices = []
    sup = []
    n = len(data["x"])
    for row, node, logits, spectrum, delta in model(data["x"]):
        ce = F.cross_entropy(logits, data["label"][row], reduction="none")
        audio = (spectrum - data["target"][row]).square().mean((1, 2))
        v = data["mse"][row] + (
            delta[:, None] * (delta[:, None] + 2 * data["tile"][row])
        ).mean((3, 4))
        if v.detach().min() < -1e-12:
            raise ValueError("negative squared error")
        sup.append(ce + 0.5 * audio + 0.5 * torch.log1p(v[:, 0] / 0.0025).mean(1))
        # Early always uses stored 11. Late uses 15 only after V. Zero retains the template.
        anchor = np.stack(
            (np.zeros_like(node), 2 - np.asarray(VISUAL)[node], np.full_like(node, 2)),
            1,
        )
        v = v[np.arange(len(row))[:, None], anchor]
        picture = 1 / (1 + v[:, :, 0] / 0.0025)
        movie = 1 / (1 + v[:, :, 1:].mean(2) / 0.0025)
        columns.append(
            torch.stack(
                (
                    torch.exp(-ce[:, None]).expand_as(movie),
                    picture,
                    (1 / (1 + audio[:, None])).expand_as(movie),
                    movie,
                ),
                2,
            )
        )
        indices.append(row * 5 + node)
    order = np.argsort(np.concatenate(indices))
    if not np.array_equal(np.concatenate(indices)[order], np.arange(n * 5)):
        raise ValueError("history coverage")
    vectors = torch.cat(columns)[order].reshape(n, 5, 3, 4)
    p, image, sound, video = (vectors[:, FROM[:, k], :, k] for k in range(4))
    gross = (image + sound + video) / 8
    right = gross + 0.125 + 0.5 * torch.minimum(image, torch.minimum(sound, video))
    m = torch.lerp(torch.exp(-4 * gross), torch.exp(-4 * right), p).transpose(1, 2)
    supervised = torch.cat(sup)[order].reshape(n, 5).mean(1)
    return m, supervised


@torch.no_grad()
def materials(model, data, chunk=CHUNK):
    n = len(data["x"])
    result = np.empty((n, *a.SHAPE))
    supervised = 0.0
    for i in range(0, n, chunk):
        part = piece(data, slice(i, i + chunk))
        m, s = forward(model, part)
        result[i : i + chunk] = m.numpy()
        supervised += float(torch.dot(s, part["prob"]))
    return result, supervised


def replay(model, data, jac, ref, supervised, chunk=CHUNK):
    n = len(data["x"])
    gap = 0.0
    for i in range(0, n, chunk):
        rows = slice(i, i + chunk)
        part = piece(data, rows)
        m, s = forward(model, part)
        gap = max(gap, float(np.max(abs(m.detach().numpy() - ref[rows]))))
        if gap > 1e-12:
            raise ArithmeticError("training replay")
        loss = (
            torch.dot(s, part["prob"])
            if supervised
            else -(m * m.new_tensor(jac[rows])).sum()
        )
        loss.backward()
    for p in model.parameters():
        if p.grad is None or not torch.isfinite(p.grad).all():
            raise ValueError("missing gradient")
    return gap
