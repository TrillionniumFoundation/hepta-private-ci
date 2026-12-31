"""Pixel-only event extractor. One input is exactly 160 x 160 x 3 bytes of RGB."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

SIDE = 160
N = SIDE*SIDE*3
HERE = Path(__file__).resolve().parent


def need(ok, code):
    if not ok:
        raise ValueError(code)


def tiles(mask):
    # A corner starts a local filled patch. Each occupied column/row slot casts
    # one independent vote. No text, component count or total reaches the worker.
    up = np.zeros_like(mask)
    left = np.zeros_like(mask)
    up[1:] = mask[:-1]
    left[:, 1:] = mask[:, :-1]
    ys, xs = np.nonzero(mask & ~up & ~left)
    bank = np.zeros((8, 4), dtype=np.uint8)
    col = -1
    anchor = -10
    for x, y in sorted(zip(xs.tolist(), ys.tolist())):
        if mask[y:y+8, x:x+8].sum() < 56:
            continue
        if x > anchor+2:
            anchor, col, slot = x, col+1, 0
        if col >= 8 or slot >= 4:
            return None
        bank[col, slot] = 1
        slot += 1
    return bank.ravel().tolist() if bank.any() else None


def contour(rgb):
    # The lower strip may contain controls. Estimate the centroid from darkness.
    # Each radial sector votes once on a low-to-high crossing of the mean radius.
    ink = (255.0-rgb[:105].mean(axis=2)) / 255.0
    y, x = np.nonzero(ink > 0)
    w = ink[y, x]
    if not 300 < w.sum() < 1100:
        return None
    dx = x - np.average(x, weights=w)
    dy = y - np.average(y, weights=w)
    rho = np.hypot(dx, dy)
    index = np.floor(np.arctan2(dy, dx)*(16/np.pi)+16).astype(np.int64) % 32
    area = np.bincount(index, weights=w, minlength=32)
    if area.min() < 4:
        return None
    radius = np.bincount(index, weights=w*rho, minlength=32) / area
    if radius.max()-radius.min() < 1.5:
        return None
    high = radius > (radius.max()+radius.min())/2
    return (high & ~np.roll(high, 1)).astype(np.uint8).tolist()


def read(rgb):
    """Return 32 binary events or None. This function has no browser or controller inputs."""
    need(type(rgb) is np.ndarray and rgb.dtype == np.uint8 and rgb.shape == (SIDE, SIDE, 3), "frame")
    r, g, b = np.moveaxis(rgb.astype(np.int16), -1, 0)
    blue = (b-r > 55) & (g-r > 20) & (b-g > 25) & (r > 55) & (r < 190)
    # The two paths inspect the same strip. Do not select the tile path
    # for fewer pixels than a single admissible 8x8 support can contain.
    blue[105:] = False
    if int(blue.sum()) >= 56:
        return tiles(blue)
    return contour(rgb)


def emit(msg):
    sys.stdout.buffer.write(json.dumps(msg, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()+b"\n")
    sys.stdout.buffer.flush()


def serve():
    # No selector, seed, task name, screen geometry metadata, timing or reward
    # is accepted on the inference interface. Do not give the model any labels.
    sys.path.insert(0, str(HERE))
    import vision_physical
    predict, log = vision_physical.build()
    emit(dict(ready=True))
    frames = 0
    while True:
        raw = sys.stdin.buffer.read(N)
        if not raw:
            break
        need(len(raw) == N, "partial input")
        rgb = np.frombuffer(raw, dtype=np.uint8).reshape(SIDE, SIDE, 3)
        bits = read(rgb)
        valid = bits is not None
        bits = bits if valid else [0]*32
        need(len(bits) == 32 and all(type(x) is int and x in (0, 1) for x in bits), "events")
        reply = predict(bits.copy())
        need(reply is None or type(reply) is int, "model result")
        mask = sum(x << j for j, x in enumerate(bits))
        emit(dict(frame=sha256(raw).hexdigest(), mask=mask, evidence=valid, proposal=reply))
        frames += 1
    emit(dict(frames=frames, model=log))


def synthetic():
    # Analytic controls only. No browser, target labels or model calls.
    checks = {"tiles": 0, "contour": 0, "white": 0}
    rgb = np.full((SIDE, SIDE, 3), 255, dtype=np.uint8)
    need(read(rgb) is None, "white")
    checks["white"] = 1
    for a in range(1, 11):
        for b in range(1, 11):
            rgb.fill(255)
            for x0, n in ((18, a), (92, b)):
                for k in range(n):
                    x = x0+14*(k % 3)
                    y = 72-14*(k // 3)
                    rgb[y-1:y+11, x-1:x+11] = 0
                    rgb[y:y+10, x:x+10] = [127, 176, 255]
            bits = read(rgb)
            need(bits is not None and sum(bits) == a+b, "tiles")
            checks["tiles"] += 1
    y, x = np.mgrid[:170, :170]/2+0.25
    x, y = x-42, y-42
    for n in range(3, 8):
        for degrees in range(181):
            a = np.arange(n)*(2*np.pi/n)+np.pi/n+degrees*np.pi/180
            edges = np.maximum.reduce([x*np.cos(v)+y*np.sin(v) for v in a])
            inside = np.abs(edges-35*np.cos(np.pi/n)) <= 1.5
            image = 255*(1-inside.reshape(85, 2, 85, 2).mean(axis=(1, 3)))
            rgb.fill(255)
            rgb[10:95, 35:120] = image[:, :, None].astype(np.uint8)
            bits = read(rgb)
            need(bits is not None and sum(bits) == n, "contour")
            checks["contour"] += 1
    rgb[120:135,40:42] = [127, 176, 255]
    need(read(rgb) == bits, "lower strip")
    checks["lower_strip"] = 1
    emit(checks)


if __name__ == "__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode, "use -IB")
    need(sys.argv[1:] in (["--serve"], ["--selftest"]), "mode")
    if sys.argv[1:] == ["--serve"]:
        serve()
    else:
        synthetic()
