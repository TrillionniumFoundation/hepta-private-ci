"""Causal speech delivery. Only the broker can grant a second observation.

No target enters the packet encoder, the policy, or the verifier. Decode the
actual four payloads, then let a separate evaluator compute quality.
"""

import io
import time
import wave
from dataclasses import dataclass
from fractions import Fraction

import av
import numpy as np
from PIL import Image

from media import SCRIPTS, Observation


@dataclass(frozen=True)
class Request:
    audio: np.ndarray
    frames: np.ndarray
    letter: int


class Broker:
    def __init__(self, request, withheld_audio, withheld_video):
        self.request = request
        self._held = withheld_audio, withheld_video
        self.mask = 0
        self.balance = 3
        self.path = []

    def read(self, grant):
        if (
            type(grant) is not int
            or grant not in (1, 2)
            or self.mask & grant
            or grant > self.balance
        ):
            raise ValueError("illegal purchase")
        self.balance -= grant
        self.mask |= grant
        self.path.append(grant)
        return self._held[grant - 1].copy()

    def verify(self, route):
        expected = [[], [1], [2], [1, 2], [2, 1]]
        if (
            type(route) is not int
            or route not in range(5)
            or expected[route] != self.path
            or self.mask + self.balance != 3
        ):
            raise ValueError("incorrect receipt")


def initial(request):
    if (
        request.letter not in (0, ord("K"), ord("D"))
        or request.audio.shape != (12, 800)
        or request.frames.shape != (12, 32, 32, 3)
    ):
        raise ValueError("invalid root request")
    return Observation(
        request.audio[None],
        request.frames[None],
        request.frames[None, 11],
        np.array([request.letter]),
        0,
    )


def append(obs, which, block):
    if type(which) is not int or which not in (1, 2) or obs.mask & which:
        raise ValueError("duplicated grant")
    if which == 1:
        if block.shape != (4, 800) or block.dtype != np.int16:
            raise ValueError("malformed A")
        a, v = np.concatenate((obs.audio, block[None]), axis=1), obs.visual
    else:
        if block.shape != (4, 32, 32, 3) or block.dtype != np.uint8:
            raise ValueError("malformed V")
        a, v = obs.audio, np.concatenate((obs.visual, block[None]), axis=1)
    return Observation(a, v, obs.initial, obs.revealed, obs.mask | which)


def validate_scripts(scripts):
    if (
        type(scripts) is not tuple
        or len(scripts) != 2
        or any(type(t) is not bytes or not 1 <= len(t) <= 256 for t in scripts)
        or scripts[0] == scripts[1]
    ):
        raise ValueError("expected two distinct UTF-8 scripts")
    for t in scripts:
        t.decode("utf-8")


def encode(out, *, scripts=SCRIPTS):
    validate_scripts(scripts)
    if (
        out.script.shape != (1,)
        or out.audio.shape != (1, 4, 800)
        or out.image.shape != (1, 32, 32, 3)
        or out.video.shape != (1, 4, 32, 32, 3)
    ):
        raise ValueError("one complete delivery required")
    if not np.isin(out.script, [0, 1]).all():
        raise ValueError("invalid script id")
    sentence = scripts[int(out.script[0])]
    picture = io.BytesIO()
    Image.fromarray(out.image[0]).save(picture, format="PNG")
    sound = io.BytesIO()
    with wave.open(sound, "wb") as w:
        w.setparams((1, 2, 8000, 3200, "NONE", "not compressed"))
        w.writeframes(out.audio[0].astype("<i2").tobytes())
    video = io.BytesIO()
    with av.open(video, mode="w", format="avi") as dst:
        stream = dst.add_stream("rawvideo", rate=10)
        stream.width = stream.height = 32
        stream.pix_fmt = "bgr24"
        stream.thread_count = 1
        for k, pixels in enumerate(out.video[0]):
            frame = av.VideoFrame.from_ndarray(pixels, format="rgb24")
            frame.time_base = Fraction(1, 10)
            frame.pts = k
            for packet in stream.encode(frame):
                dst.mux(packet)
        for packet in stream.encode():
            dst.mux(packet)
    return sentence, picture.getvalue(), sound.getvalue(), video.getvalue()


def decode(payload, *, scripts=SCRIPTS):
    validate_scripts(scripts)
    txt, png, wav, avi = payload
    text = txt.decode("utf-8")
    script = np.array([scripts.index(text.encode("utf-8"))], dtype=np.uint8)
    with Image.open(io.BytesIO(png)) as im:
        if (im.format, im.mode, im.size) != ("PNG", "RGB", (32, 32)):
            raise ValueError("bad image format")
        still = np.array(im)[None]
    with wave.open(io.BytesIO(wav), "rb") as raw:
        if raw.getparams()[:5] != (1, 2, 8000, 3200, "NONE"):
            raise ValueError("bad PCM format")
        pcm = np.frombuffer(raw.readframes(3200), dtype="<i2").reshape(1, 4, 800)
    with av.open(io.BytesIO(avi), mode="r") as src:
        stream = src.streams.video[0]
        stream.thread_count = 1
        if stream.average_rate != 10 or stream.frames != 4:
            raise ValueError("bad video clock")
        frames = []
        for k, f in enumerate(src.decode(video=0)):
            if f.pts * f.time_base != Fraction(k, 10):
                raise ValueError("bad frame position")
            frames.append(f.to_ndarray(format="rgb24"))
        movie = np.stack(frames)[None]
    if movie.shape != (1, 4, 32, 32, 3):
        raise ValueError("bad video")
    return script, still, pcm, movie


def serve(request, read, policy, experts):
    # The policy takes only an authorized feature vector and its own carry.
    t0 = time.perf_counter()
    obs = initial(request)
    output = experts[0].predict(obs)
    first, carry = policy.begin(output.design)
    if type(first) is not int or first not in (0, 1, 2):
        raise ValueError("bad first action")
    route = first
    if first:
        obs = append(obs, first, read(first))
        output = experts[first].predict(obs)
        go = policy.resume(carry, first, output.design)
        if type(go) is not bool:
            raise ValueError("bad second action")
        if go:
            other = 3 - first
            obs = append(obs, other, read(other))
            output = experts[3].predict(obs)
            route += 2
    t1 = time.perf_counter()
    payload = encode(output)
    t2 = time.perf_counter()
    return route, payload, (t1 - t0, t2 - t1)


class Static:
    def __init__(self, route):
        if type(route) is not int or route not in range(5):
            raise ValueError("no such path")
        self.route = route

    def begin(self, x):
        return self.route - 2 if self.route > 2 else self.route, None

    def resume(self, carry, first, x):
        return self.route > 2
