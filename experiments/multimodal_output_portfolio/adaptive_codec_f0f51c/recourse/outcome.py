"""Render from the actually purchased history. The scorer alone can access the target."""

import io
import wave
from fractions import Fraction

import av
import numpy as np
import torch
from media import BANDS, Outputs, bands, scores
from PIL import Image

import nine_data as nd
from generator import MASK
from losses import allowed_logits
from policy_tree import FEE, FROM, MENU, PATHS

SENTENCES = tuple(word.encode("utf-8") for word in nd.WORDS)


def render(obs, allowed, pred):
    logit, spec, offset = pred
    n = len(obs.audio)
    if (
        logit.shape != (n, 9)
        or spec.shape != (n, 4, 16)
        or offset.shape != (n, 5, 8, 8)
    ):
        raise ValueError("head shape")
    if not all(torch.isfinite(t).all() for t in pred):
        raise ValueError("nonfinite output")
    text = allowed_logits(logit, allowed).argmax(1).cpu().numpy().astype("u1")
    phase, level = bands(obs.audio[:, -4:])
    old = np.expm1(level) / 20
    unit = phase / np.maximum(old[:, :, BANDS], 1e-14)
    unit = np.where(old[:, :, BANDS] > 1e-14, unit, 1 - 2 * (np.arange(401) % 2))
    new = np.expm1(np.clip(spec.detach().cpu().numpy(), 0, 10)) / 20
    signal = np.fft.irfft(unit * new[:, :, BANDS], n=800, axis=2)
    wave16 = np.rint(signal * 32768).clip(-32768, 32767).astype("<i2")
    expanded = offset.detach().cpu().numpy().repeat(4, 2).repeat(4, 3)
    images = (
        np.rint(obs.visual[:, -1, None].astype(float) + 255 * expanded[..., None])
        .clip(0, 255)
        .astype("u1")
    )
    return Outputs(text, wave16, images[:, 1:], images[:, 0], np.empty(0), np.empty(0))


def combine(routes, j):
    if type(j) is not int or not 0 <= j < len(MENU):
        raise ValueError("bad selection")
    item = MENU[j]
    expected = {PATHS.index(item.path[:k]) for k in range(len(item.path) + 1)}
    if set(routes) != expected:
        raise ValueError("unexpected history")
    text, image, sound, video = item.source
    return Outputs(
        routes[text].script,
        routes[sound].audio,
        routes[video].video,
        routes[image].image,
        np.empty(0),
        np.empty(0),
    )


def encode(out):
    if (
        out.script.shape != (1,)
        or out.script.dtype != np.uint8
        or not 0 <= int(out.script[0]) < len(SENTENCES)
    ):
        raise ValueError("invalid sentence")
    for a, dims, dtype in (
        (out.audio, (1, 4, 800), np.int16),
        (out.video, (1, 4, 32, 32, 3), np.uint8),
        (out.image, (1, 32, 32, 3), np.uint8),
    ):
        if a.shape != dims or a.dtype != dtype:
            raise ValueError("invalid delivery")
    picture = io.BytesIO()
    Image.fromarray(out.image[0]).save(picture, format="PNG")
    audio = io.BytesIO()
    with wave.open(audio, "wb") as f:
        f.setparams((1, 2, 8000, 3200, "NONE", "not compressed"))
        f.writeframes(out.audio[0].astype("<i2").tobytes())
    video = io.BytesIO()
    with av.open(video, mode="w", format="avi") as dst:
        stream = dst.add_stream("rawvideo", rate=10)
        stream.width = stream.height = 32
        stream.pix_fmt = "bgr24"
        stream.thread_count = 1
        for k, a in enumerate(out.video[0]):
            f = av.VideoFrame.from_ndarray(a, format="rgb24")
            f.pts = k
            f.time_base = Fraction(1, 10)
            for packet in stream.encode(f):
                dst.mux(packet)
        for packet in stream.encode():
            dst.mux(packet)
    return (
        SENTENCES[int(out.script[0])],
        picture.getvalue(),
        audio.getvalue(),
        video.getvalue(),
    )


def decode(payload):
    sentence, png, wav, avi = payload
    label = np.array([SENTENCES.index(sentence)], dtype="u1")
    with Image.open(io.BytesIO(png)) as f:
        if (f.format, f.mode, f.size) != ("PNG", "RGB", (32, 32)):
            raise ValueError("wrong still encoding")
        image = np.asarray(f)[None].copy()
    with wave.open(io.BytesIO(wav), "rb") as f:
        if f.getparams()[:5] != (1, 2, 8000, 3200, "NONE"):
            raise ValueError("wrong audio format")
        pcm = np.frombuffer(f.readframes(3200), dtype="<i2").reshape(1, 4, 800)
    with av.open(io.BytesIO(avi), mode="r") as f:
        stream = f.streams.video[0]
        stream.thread_count = 1
        if stream.average_rate != 10 or stream.frames != 4:
            raise ValueError("wrong clock")
        images = []
        for i, frame in enumerate(f.decode(video=0)):
            if frame.pts * frame.time_base != Fraction(i, 10):
                raise ValueError("wrong video time")
            images.append(frame.to_ndarray(format="rgb24"))
        movie = np.stack(images)[None]
        if movie.shape != (1, 4, 32, 32, 3):
            raise ValueError("wrong video length")
    return Outputs(label, pcm, movie, image, np.empty(0), np.empty(0))


@torch.no_grad()
def evaluate(raw, model, stats, chunk=96):
    n = len(raw["script"])
    result = np.full((2 * n, len(PATHS), 4), np.nan)
    x, allow = nd.paired(raw, stats)
    for i in range(0, 2 * n, chunk):
        row = np.arange(i, min(2 * n, i + chunk))
        outputs = model(torch.as_tensor(x[row], dtype=nd.T))
        for rows, nodes, *block in outputs:
            for node in np.unique(nodes):
                selected = nodes == node
                positions = row[rows[selected]]
                data = {k: raw[k][positions % n] for k in ("wav", "frames", "script")}
                obs = nd.observe(data, MASK[node])
                candidate = render(
                    obs, torch.as_tensor(allow[positions]), [t[selected] for t in block]
                )
                result[positions, node] = scores(candidate, data)
    if not np.isfinite(result).all() or result.min() < 0 or result.max() > 1:
        raise ValueError("incomplete score panel")
    return result


def utility(grades):
    if (
        grades.shape != (len(grades), 5, 4)
        or not np.isfinite(grades).all()
        or grades.min() < 0
        or grades.max() > 1
    ):
        raise ValueError("bad scores")
    selected = grades[:, FROM, np.arange(4)]
    reward = selected.sum(2) / 8 + selected.min(2) / 2 - FEE
    return -np.expm1(-4 * reward) / 4


def actual(grades, indices):
    if (
        indices.shape != (len(grades),)
        or indices.dtype.kind not in "iu"
        or indices.min() < 0
        or indices.max() >= len(MENU)
    ):
        raise ValueError("wrong actions")
    return grades[np.arange(len(grades))[:, None], FROM[indices], np.arange(4)]
