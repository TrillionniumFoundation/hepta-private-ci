"""Only anonymous raw signals and the fixed 60 calibration recordings enter this process."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
PINS = {
    "human_digit.py": "55f431caab7d0fb0a0602609fa184d813d933097214558381b9e0f0bc5ebbd93",
    "optical_bank.py": "8ea2485eaac1a2d4722719c75710482da3ed95c405cf085a7ca6f92488541755",
    "optical_weights.json": "0b38e6930310e902b641290511e8ce9d0480ae3de506701665911a9b3d86e14b",
    "pen_motion_weights.json": "bb70387395103d19f8d4b6e5597da843cb6245af6ccfd1100d3a34b35e01fa5c",
    "pen_motion_v2_weights.json": "ed78b868d0817cb1594491294009cdad436579f53e44ce5f225c6243b59bb5ca"
}


def need(ok, name):
    if not ok:
        raise ValueError(name)


def frozen():
    for name, value in PINS.items():
        need(sha256((HERE/name).read_bytes()).hexdigest() == value, name)
    sys.path.insert(0, str(HERE))
    import optical_bank as pen
    import human_digit as ear
    for module in (pen, ear):
        need(Path(module.__file__).resolve().parent == HERE, "import")
    return pen, ear


def sound_reader(ear, calibration):
    # The original Reader constructs external TTS negatives. Use only its acoustic math.
    bank = tuple(ear._features(pcm, (1.0,))[0] for pcm in calibration)
    def predict(pcm):
        if pcm is None:
            return None
        x = ear._features(pcm, ear.WARP)
        if x is None:
            return None
        d, _ = ear._distances(x, bank)
        return int(ear._pool(d).argmin())
    return predict


def features(raw):
    x = raw.astype(float)/16
    grid = np.arange(8, dtype=float)
    weight = np.maximum(.01, x.sum((1,2)))
    def shifted(ink, dim, gain):
        center = ink.sum(3-dim) @ grid/weight
        delta = np.clip((3.5-center)*gain, -.60, .60)
        z = np.zeros_like(ink)
        if dim == 1:
            z[:, 1:, :] = ink[:, :-1, :]
            opposite = np.zeros_like(ink)
            opposite[:, :-1, :] = ink[:, 1:, :]
        else:
            z[:, :, 1:] = ink[:, :, :-1]
            opposite = np.zeros_like(ink)
            opposite[:, :, :-1] = ink[:, :, 1:]
        return ink + np.maximum(delta, 0)[:, None, None]*(z-ink) + np.maximum(-delta, 0)[:, None, None]*(opposite-ink)
    middle = shifted(x, 1, .30)
    weight = np.maximum(.01, middle.sum((1,2)))
    x = shifted(middle, 2, .65)
    def norm(a):
        y = a.reshape((len(x), -1))
        return y/np.maximum(np.linalg.norm(y, axis=1, keepdims=True), 1.e-12)
    dy, dx = np.gradient(np.pad(x, ((0,0), (1,1), (1,1))), axis=(1,2))
    directed = np.maximum(0, np.stack([dy, -dy, dx, -dx], axis=1))
    z = directed*4
    for ax in (2, 3):
        z += np.roll(directed, 1, axis=ax)+np.roll(directed, -1, axis=ax)
    runs = []
    for v in (x, x.swapaxes(1, 2)):
        a = v[:, None] > np.array([.23, .43, .67])[None, :, None, None]
        starts = a & ~np.pad(a[:, :, :, :-1], ((0,0),(0,0),(0,0),(1,0)))
        runs.append(starts.sum(axis=3).mean(axis=1))
    profile = np.concatenate([*runs, x.sum(1)*.45, x.sum(2)*.45], axis=1)
    return norm(x), norm(z), norm(profile)


def image_reader(pen):
    raw, start = pen.bank()
    references = features(raw)
    def predict(payload):
        if payload is None:
            return None
        image = np.frombuffer(payload, dtype="u1").reshape(1,8,8)
        need(image.max() <= 16, "intensity")
        if not image.any():
            return None
        scores = features(image)
        # All three comparisons select a single shared, manually drawn template.
        cost = sum(w*np.rint(4096*np.clip(1-a @ b.T, 0, 2)).astype("i8")
                   for w, a, b in zip((6, 4, 3), scores, references, strict=True))
        distances = np.minimum.reduceat(cost, start, axis=1)
        return int(distances[0].argmin())
    return predict


def run(raw):
    cal, trials = json.loads(raw.decode("ascii"))
    need(len(cal) == 60 and len(trials) == 40, "signal counts")
    def b64(value):
        return base64.b64decode(value, validate=True)
    pen, ear = frozen()
    listen = sound_reader(ear, [b64(z) for z in cal])
    look = image_reader(pen)
    signals = [(b64(u), b64(v)) for u, v in trials]
    # The two readers run independently. Repeated observations reuse the exact same proposal.
    digits = [listen(s) for s, _ in signals]
    quantities = [look(im) for _, im in signals]
    def pack(left, right):
        return [[d, None if x is None else x+1] for d, x in zip(left, right, strict=True)]
    arms = dict(
        main=pack(digits, quantities),
        no_audio=pack([listen(None)]*40, quantities),
        no_image=pack(digits, [look(None)]*40),
        silence=pack([listen(bytes(len(s))) for s, _ in signals], quantities),
        empty=pack(digits, [look(bytes(64))]*40),
        swap_audio=pack(digits[1:]+digits[:1], quantities),
        swap_image=pack(digits, quantities[1:]+quantities[:1]))
    return dict(blind=sha256(raw).hexdigest(), arms=arms, pins=PINS)


if __name__ == "__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 1, "use -IB")
    raw = sys.stdin.buffer.read(1300001)
    need(len(raw) <= 1300000, "input")
    sys.stdout.buffer.write(json.dumps(run(raw), sort_keys=True, separators=(",", ":")).encode()+b"\n")
