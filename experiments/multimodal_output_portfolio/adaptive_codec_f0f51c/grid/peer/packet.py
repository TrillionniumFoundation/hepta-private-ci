"""Lossless file round trips at the committed GRID clocks."""

import io
import wave
from dataclasses import dataclass
from fractions import Fraction

import av
import numpy as np
from PIL import Image

EDGES = np.array(
    [0, 5, 10, 16, 24, 34, 47, 62, 80, 104, 132, 163, 198, 238, 285, 339, 401]
)
INDEX = np.repeat(np.arange(16), np.diff(EDGES))
PHRASES = (
    tuple(b"The command is " + w + b".\n" for w in (b"bin", b"lay", b"place", b"set")),
    tuple(b"The color is " + w + b".\n" for w in (b"blue", b"green", b"red", b"white")),
)
NAMES = ("answer.txt", "still.png", "voice.wav", "motion.avi")


def transform(pcm):
    z = np.fft.rfft(pcm / 32768.0)
    rms = np.sqrt(np.add.reduceat(np.abs(z) ** 2, EDGES[:-1], axis=-1) / np.diff(EDGES))
    return z, rms


def synthesize(pcm, log):
    z, rms = transform(pcm)
    level = rms[..., INDEX]
    unit = np.divide(z, level, where=level > 0, out=np.ones_like(z))
    ratio = np.expm1(np.clip(log, 0.0, 10.0)) / 20
    result = np.fft.irfft(unit * ratio[..., INDEX], n=800)
    return np.clip(np.rint(32768 * result), -32768, 32767).astype("<i2")


@dataclass(frozen=True)
class Media:
    word: np.ndarray
    audio: np.ndarray
    frames: np.ndarray

    def __post_init__(self):
        n = len(self.word)
        for a, dt, shape in (
            (self.word, np.int64, (n,)),
            (self.audio, np.int16, (n, 6, 800)),
            (self.frames, np.uint8, (n, 16, 32, 32, 3)),
        ):
            if a.dtype != dt or a.shape != shape:
                raise ValueError("media")
        if not np.isin(self.word, range(4)).all():
            raise ValueError("word")

    def files(self, i, cue):
        if cue not in (0, 1) or not 0 <= i < len(self.word):
            raise ValueError("question")
        txt = PHRASES[cue][self.word[i]]
        still = io.BytesIO()
        Image.fromarray(self.frames[i, -1]).save(still, format="PNG", compress_level=1)
        audio = io.BytesIO()
        with wave.open(audio, "wb") as f:
            f.setparams((1, 2, 8000, 4800, "NONE", "not compressed"))
            f.writeframes(self.audio[i].astype("<i2").tobytes())
        film = io.BytesIO()
        with av.open(film, "w", format="avi") as f:
            stream = f.add_stream("rawvideo", rate=25)
            stream.width = stream.height = 32
            stream.thread_count = 1
            stream.pix_fmt = "bgr24"
            for j, pic in enumerate(self.frames[i, :15]):
                frame = av.VideoFrame.from_ndarray(pic, format="rgb24")
                frame.pts = j
                frame.time_base = Fraction(1, 25)
                f.mux(stream.encode(frame))
            f.mux(stream.encode())
        return txt, still.getvalue(), audio.getvalue(), film.getvalue()


def render(view, pred):
    a, v = view.history
    if not all(np.isfinite(t).all() for t in (pred.logits, pred.sound, pred.residual)):
        raise ArithmeticError("invalid head")
    pcm = synthesize(a, pred.sound)
    ref = v[:, None].astype(float)
    delta = np.repeat(np.repeat(pred.residual, 4, 2), 4, 3)[..., None]
    pic = np.rint(ref + 255 * delta).clip(0, 255).astype(np.uint8)
    return Media(pred.logits.argmax(1), pcm, pic)


def decode(cue, files):
    txt, png, wav, avi = files
    if cue not in (0, 1) or any(type(f) is not bytes for f in files):
        raise ValueError("packet")
    word = PHRASES[cue].index(txt)
    with Image.open(io.BytesIO(png)) as image:
        if (image.format, image.mode, image.size, image.n_frames) != (
            "PNG",
            "RGB",
            (32, 32),
            1,
        ):
            raise ValueError("image")
        still = np.asarray(image).copy()
    with wave.open(io.BytesIO(wav), "rb") as f:
        if f.getparams()[:5] != (1, 2, 8000, 4800, "NONE"):
            raise ValueError("audio")
        pcm = np.frombuffer(f.readframes(4800), dtype="<i2").reshape(6, 800)
    movie = np.empty((16, 32, 32, 3), dtype=np.uint8)
    movie[-1] = still
    with av.open(io.BytesIO(avi), "r") as f:
        if f.format.name != "avi" or len(f.streams) != 1:
            raise ValueError("movie")
        stream = f.streams.video[0]
        stream.thread_count = 1
        if (stream.codec_context.name, stream.average_rate, stream.frames) != (
            "rawvideo",
            25,
            15,
        ):
            raise ValueError("video format")
        count = 0
        for img in f.decode(video=0):
            if count >= 15 or (img.width, img.height, img.pts * img.time_base) != (
                32,
                32,
                Fraction(count, 25),
            ):
                raise ValueError("clock")
            movie[count] = img.to_ndarray(format="rgb24")
            count += 1
        if count != 15:
            raise ValueError("incomplete")
    return word, pcm, movie


def reference(view, word):
    a, v = view.history
    return Media(word, a, np.repeat(v[:, None], 16, axis=1))


def recover(cue, media):
    words = np.empty_like(media.word)
    a = np.empty_like(media.audio)
    v = np.empty_like(media.frames)
    sizes = np.empty((len(cue), 4), dtype=np.int64)
    for i, q in enumerate(cue):
        data = media.files(i, q)
        sizes[i] = [len(f) for f in data]
        words[i], a[i], v[i] = decode(q, data)
    if not all(
        np.array_equal(src, rec)
        for src, rec in ((media.word, words), (media.audio, a), (media.frames, v))
    ):
        raise ArithmeticError("delivery mismatch")
    return Media(words, a, v), sizes
