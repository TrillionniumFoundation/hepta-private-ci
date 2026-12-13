"""Prefix-only adapter to the native CREMA stem. The event recurrence stays in NumPy."""

from hashlib import sha256
import subprocess

import numpy as np

Q = 1 << 24
BYTE = Q // 256
NAMES = ("text", "audio", "image", "video")
DIMS = (4, 160, 100, 100)
VOCAB = ("DFA", "TIE", "IOM")
RESPONSE = 1 + 96 + 248 * 4


def as_u8(values):
    a = np.rint(values * 255)
    if not np.array_equal(values, a/255) or a.min() < 0 or a.max() > 255:
        raise ValueError("expected a grid of normalized u8 values")
    return a.astype("u1")


def packet(word, audio, image, frame):
    token = VOCAB.index(word) if word in VOCAB else 3
    text = bytes(int(i == token) for i in range(4))
    return (text, audio.tobytes(), image.tobytes(), frame.tobytes())


class Stem:
    """One persistent native process. Each response precedes the next tick."""

    def __init__(self, binary):
        self.binary = binary
        self.calls = 0
        self.stream = sha256()
        self.manifest = None
        self.drive = np.random.default_rng(17519).standard_normal((144, 48)) / 12

    def __enter__(self):
        self.proc = subprocess.Popen([self.binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        return self

    def __exit__(self, exc_type, exc, tb):
        self.proc.stdin.close()
        code = self.proc.wait(timeout=30)
        self.proc.stdout.close()
        if code and exc_type is None:
            raise RuntimeError(f"stem exited with {code}")

    def project(self, parts, mask=0):
        if not 0 <= mask < 15 or tuple(map(len, parts)) != DIMS:
            raise ValueError("invalid widths or mask")
        request = bytes([mask]) + b"".join(bytes(len(p)) if mask & (1 << i) else p
                                           for i, p in enumerate(parts))
        self.proc.stdin.write(request)
        self.proc.stdin.flush()
        reply = self.proc.stdout.read(RESPONSE)
        if len(reply) != RESPONSE or reply[0] != mask:
            raise ValueError("invalid stem response")
        if self.manifest is None:
            self.manifest = reply[33:65].hex()
        if self.manifest != reply[33:65].hex():
            raise ValueError("manifest changed")
        self.calls += 1
        self.stream.update(reply[65:97])
        return np.frombuffer(reply, "<i4", offset=97), reply[1:97]

    def states(self, words, audio, video, event):
        n, ticks = video.shape[:2]
        if n < 1 or len(words) != n or ticks not in (1, 3, 5) or (
                audio.shape != (n, 4*ticks, 40) or video.shape != (n, ticks, 10, 10)):
            raise ValueError("only admitted CREMA prefixes of length 1, 3 or 5")
        a, v = as_u8(audio), as_u8(video)
        h = np.zeros((n, 48))
        adapt = h.copy()
        trace = h.copy()
        states, visible = [], []
        for k in range(ticks):
            rows = []
            for i, word in enumerate(words):
                parts = packet(word, a[i, 4*k:4*k+4], v[i, 0], v[i, k])
                rows.append(self.project(parts)[0])
            q = np.stack(rows)
            if q[:, 244:].any() or (k == 0 and not np.array_equal(q[:, 44:144], q[:, 144:244])):
                raise ValueError("unexpected missing inputs or inconsistent first frame")
            text = q[:, :4] / Q
            u = q[:, 4:44] / (BYTE * 255)
            im = (q[:, 44:144] if k == 0 else q[:, 144:244]) / (BYTE * 255)
            signal = np.c_[text, u, im]
            if event:
                h = .74*h + (signal-.4) @ self.drive
                spike = (np.abs(h) > .38 + adapt) * np.sign(h)
                h -= spike * (.38 + adapt)
                adapt = .8*adapt + .12*np.abs(spike)
                trace = .65*trace + spike
            visible.append(signal[:, 4:])
            if k in (0, 2, 4):
                base = np.c_[text, im, u]
                if k:
                    base = np.c_[base, np.mean(visible, axis=0), visible[-1]-visible[0]]
                states.append(np.c_[base, h, trace, adapt] if event else base)
        return states

    def visible(self, words, a, v, event, stage):
        if stage not in (0, 1, 2) or v.shape[1] != 2*stage + 1:
            raise ValueError("stage and prefix disagree")
        return self.states(words, a, v, event)[-1]
