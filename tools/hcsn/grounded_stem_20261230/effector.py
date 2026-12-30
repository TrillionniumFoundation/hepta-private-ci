"""Read-only accessibility cues for the grounded stem's MiniWoB++ action trace.

No device access. Each emitted object is a standalone text/PNG/WAV/GIF payload.
The decoders receive only the corresponding payload and a fixed public format.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from io import BytesIO
import json
from pathlib import Path
import re
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageSequence

ROLES = ("point", "traverse", "mark", "write", "focus", "vision")
WORDS = ("点选", "浏览", "选项", "输入", "聚焦", "辨色")
SIZE = (248, 448)
RATE, N = 16000, 2560
# Input is six role spikes followed by x, y, and a constant.
# First 6 logits select a word. Next 5 columns encode tally, pitch bin, RGB.
# Last 4 are display center and the two remaining frequency bins.
W = np.zeros((9, 15), dtype=np.int32)
W[:6, :6] = np.eye(6, dtype=np.int32)
W[:6, 6:11] = [
    [1, 52,  38, 218, 186],
    [2, 66, 254, 184,  69],
    [3, 78, 247, 119, 130],
    [4, 99,  78, 189, 255],
    [5,118, 172, 136, 255],
    [6,140, 242, 143,  65],
]
W[6:, 11:] = [[1, 0, 1, 0], [0, 1, 0, 1], [41, 32, 40, -10]]
W.setflags(write=False)
RADII = (20, 14, 8)


@dataclass(frozen=True)
class Event:
    role: str
    x: int
    y: int

    def __post_init__(self):
        if (self.role not in ROLES or type(self.x) is not int or type(self.y) is not int
                or not (0 <= self.x < 165 and 50 <= self.y < 360)):
            raise ValueError("invalid action")


@dataclass(frozen=True)
class Cue:
    text: str
    png: bytes
    wav: bytes
    gif: bytes


def events(record):
    """No use of task name, labels, terminal outcome, URL, or user content."""
    steps = record.get("steps") if isinstance(record, dict) else None
    if not isinstance(steps, list) or len(steps) > 16:
        raise ValueError("expected a list of up to 16 decisions")
    result = []
    for step in steps:
        if not isinstance(step, (tuple, list)) or len(step) != 5:
            raise ValueError("invalid step")
        role, x, y, score, count = step
        if type(score) is not int or type(count) is not int or not 1 <= count <= 64:
            raise ValueError("invalid score or candidate count")
        result.append(Event(role, x, y))
    return result


def _frame(index, tally, color, u, v, radius):
    im = Image.new("RGB", SIZE, (14, 23, 39))
    draw = ImageDraw.Draw(im)
    title = ImageFont.load_default(size=19)
    label = ImageFont.load_default(size=14)
    draw.text((19, 16), ROLES[index].upper(), color, font=title)
    for i in range(6):
        left = 151 + 13*i
        draw.rounded_rectangle((left, 21, left+8, 33), 2,
                               fill=(239, 245, 255) if i < tally else (53, 70, 95))
    draw.line((18, 53, 230, 53), fill=(53, 70, 95))
    draw.rounded_rectangle((34, 75, 212, 398), 6, fill=(24, 39, 60))
    for xx in range(41, 206, 20):
        draw.line((xx, 82, xx, 391), fill=(36, 55, 76))
    for yy in range(82, 392, 20):
        draw.line((41, yy, 205, yy), fill=(36, 55, 76))
    draw.line((41, v, 205, v), fill=(73, 99, 123))
    draw.line((u, 82, u, 391), fill=(73, 99, 123))
    draw.ellipse((u-radius, v-radius, u+radius, v+radius), outline=color, width=3)
    draw.rectangle((u-3, v-3, u+3, v+3), fill=(255, 255, 255))
    draw.text((42, 414), f"X   {u-41:03d}", (203, 220, 237), font=label)
    draw.text((145, 414), f"Y   {v-32:03d}", (203, 220, 237), font=label)
    return im


def _tones(bins):
    # Three audible notes, with 10 ms ramps to suppress clicks.
    ramp = np.minimum(np.arange(N), np.arange(N)[::-1])
    envelope = np.minimum(1., ramp / 160)
    phase = (2*np.pi/N) * np.outer(bins, np.arange(N))
    pcm = np.rint(9000 * envelope * np.sin(phase)).astype("<i2")
    buf = BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframes(pcm.tobytes())
    return buf.getvalue()


def render(event: Event, weights=W) -> Cue:
    signal = np.zeros(9, dtype=np.int32)
    signal[ROLES.index(event.role)] = 1
    signal[6:] = event.x, event.y, 1
    output = signal @ weights
    logits = output[:6]
    if np.count_nonzero(logits == logits.max()) != 1:
        raise ValueError("ambiguous word")
    index = int(logits.argmax())
    tally, pitch, r, g, b, u, v, bx, by = output[6:].tolist()
    text = f"{WORDS[index]}流程，在横坐标 {u-41}、纵坐标 {v-32} 处操作。"
    frames = [_frame(index, tally, (r,g,b), u, v, radius) for radius in RADII]
    still, motion = BytesIO(), BytesIO()
    frames[1].save(still, "PNG")
    # No loop flag. A single 480 ms contraction is synchronized to the three notes.
    frames[0].save(motion, "GIF", save_all=True, append_images=frames[1:],
                   duration=160, optimize=False, disposal=2)
    return Cue(text, still.getvalue(), _tones((pitch, bx, by)), motion.getvalue())


def emit(record):
    return [render(event) for event in events(record)]


# Inverse readers deliberately do not call render(), use W, or consume a trace.
def decode_text(text):
    m = re.fullmatch(r"(点选|浏览|选项|输入|聚焦|辨色)流程，在横坐标([0-9]{1,3})、纵坐标([0-9]{1,3})处操作。",
                     "".join(text.split()))
    if not m:
        raise ValueError("invalid wording")
    return Event(ROLES[WORDS.index(m[1])], int(m[2]), int(m[3]))


def decode_audio(payload):
    with wave.open(BytesIO(payload), "rb") as src:
        if (src.getnchannels(), src.getsampwidth(), src.getframerate(), src.getnframes()) != (1, 2, RATE, 3*N):
            raise ValueError("invalid audio shape")
        pcm = np.frombuffer(src.readframes(3*N), dtype="<i2").reshape(3, N)
    spectrum = np.abs(np.fft.rfft(pcm, axis=1))
    highest = np.sort(spectrum, axis=1)[:, -2:]
    if np.any(highest[:, 1] < N*200) or np.any(highest[:, 1] < 3*highest[:, 0]):
        raise ValueError("missing or ambiguous tone")
    first, second, third = spectrum.argmax(axis=1).tolist()
    return Event(ROLES[(52, 66, 78, 99, 118, 140).index(first)], second-40, third+10)


def _read_frame(frame):
    if frame.size != SIZE:
        raise ValueError("unexpected raster extent")
    rgb = np.asarray(frame.convert("RGB"))
    bright = rgb.min(axis=2) > 175
    tally = [bright[23:32, 153+i*13:158+i*13].mean() > .75 for i in range(6)]
    count = sum(tally)
    if not count or tally != sorted(tally, reverse=True):
        raise ValueError("incomplete role indicator")
    # Match the 7x7 contact as a whole. JPEG can create a handful of isolated
    # white pixels in the surrounding ring. A scattered cluster cannot win.
    summed = np.pad(bright[58:409], ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    mass = summed[7:,7:] - summed[:-7,7:] - summed[7:,:-7] + summed[:-7,:-7]
    yy, xx = np.nonzero(mass == mass.max())
    if len(xx) != 1 or mass.max() < 38 or bright[58:409].sum() > 66:
        raise ValueError("ambiguous contact")
    x, y = int(xx[0])+3, int(yy[0])+61
    event = Event(ROLES[count-1], x-41, y-32)
    # Radius is inferred from the visible outer annulus, ignoring the white center.
    patch = rgb[y-22:y+23, x-22:x+23].astype(np.int16)
    py, px = np.nonzero((np.ptp(patch, axis=2) > 62) & (patch.max(axis=2) > 150))
    if px.size < 70:
        raise ValueError("missing halo")
    radius = np.hypot(px-22, py-22)
    if np.mean(np.abs(radius - np.median(radius)) <= 2.75) < .9:
        raise ValueError("incoherent halo")
    return event, float(np.median(radius))


def decode_image(payload):
    with Image.open(BytesIO(payload)) as frame:
        event, radius = _read_frame(frame)
        if not 11.5 <= radius <= 14.5:
            raise ValueError("invalid static cue")
        return event


def decode_motion(payload):
    with Image.open(BytesIO(payload)) as movie:
        if movie.format != "GIF" or movie.n_frames != 3:
            raise ValueError("expected a 3-frame GIF")
        result = []
        for frame, expected in zip(ImageSequence.Iterator(movie), (19, 13, 7)):
            event, radius = _read_frame(frame)
            if abs(radius - expected) > 1.5 or frame.info.get("duration") != 160:
                raise ValueError("invalid contraction or timing")
            result.append(event)
        if len(set(result)) != 1:
            raise ValueError("moving contact")
        return result[0]


def verify(cue):
    values = (decode_text(cue.text), decode_image(cue.png),
              decode_audio(cue.wav), decode_motion(cue.gif))
    if len(set(values)) != 1:
        raise ValueError("modalities disagree")
    return values[0]


def export(record, directory):
    """Write one complete trace to a new directory, in step order."""
    cues = emit(record)
    if [verify(c) for c in cues] != events(record):
        raise ValueError("source mismatch")
    directory.mkdir(parents=True, exist_ok=False)
    for i, cue in enumerate(cues, 1):
        (directory / f"{i:02}.txt").write_text(cue.text, encoding="utf-8")
        for fmt in ("png", "wav", "gif"):
            (directory / f"{i:02}.{fmt}").write_bytes(getattr(cue, fmt))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl", type=Path)
    parser.add_argument("line", type=int, help="one-based record number")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    with args.jsonl.open(encoding="utf-8") as source:
        record = next((json.loads(s) for i, s in enumerate(source, 1) if i == args.line), None)
    if record is None:
        parser.error("record not found")
    export(record, args.directory)
