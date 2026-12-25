"""Compile retained successor edits into a sparse affine head over boundary differences."""

from dataclasses import dataclass
from pathlib import Path
import argparse
import json
import struct
from time import process_time
import numpy as np
from scipy.special import softmax
import restart_decouple as data
from restart_decouple import table, m, contexts

V = 65
HEADER = struct.Struct("<4sB4Hd")
CODECS = {8: "i1", 16: "<f2", 32: "<f4", 64: "<f8"}


@dataclass
class Layer:
    key: np.ndarray
    weight: np.ndarray
    keep: np.ndarray


def index(layer, key):
    pos = np.searchsorted(layer.key, key)
    pos = np.minimum(pos, len(layer.key) - 1)
    ok = layer.key[pos] == key
    return np.where(ok, pos, -1)


def increment(scores, layer, key):
    i = index(layer, key)
    ok = i >= 0
    scores[ok] += layer.weight[i[ok]]


def compile_rows(raw):
    tables, lam = table.decode(raw)
    _, unigram, total = tables[0]
    bias = np.log((unigram[0] + 0.5) / (total[0] + 0.5 * V))
    layers = []
    err = 0.0
    for keys, c, n in tables[1:]:
        scores = np.tile(bias, (len(keys), 1))
        for h, layer in enumerate(layers, 1):
            increment(scores, layer, keys % (V**h))
        p = softmax(scores, axis=1)
        keep = c > 0
        before = (p * ~keep).sum(1)
        rem = n - c.sum(1)
        assert np.all((before > 0) | (rem == 0))
        free = lam + rem / np.where(before > 0, before, 1.0)
        weights = np.where(keep, np.log(lam + c / p) - np.log(free)[:, None], 0.0)
        q = softmax(scores + weights, axis=1)
        err = max(err, float(abs(q - table.project(p, c, n, lam)).max()))
        layers.append(Layer(keys, weights, keep))
    return (bias, layers), err


def pack(net, width):
    bias, layers = net
    dtype = CODECS[width]
    maximum = max(abs(layer.weight).max() for layer in layers)
    unit = float(maximum / (255 * 127)) if width == 8 else 0.0
    parts = [HEADER.pack(b"HXB1", width, *(len(k.key) for k in layers), unit)]
    parts.append(bias.astype("<f2" if width == 8 else dtype).tobytes())
    for h, layer in enumerate(layers, 1):
        for key, weight, keep in zip(layer.key, layer.weight, layer.keep, strict=True):
            ids = np.flatnonzero(keep)
            values = weight[ids]
            parts.append(int(key).to_bytes(h, "little") + bytes([len(ids)]))
            parts.append(ids.astype(np.uint8).tobytes())
            if width == 8:
                level = int(np.clip(np.ceil(abs(values).max() / (127 * unit)), 1, 255))
                parts.append(bytes([level]))
                values = np.rint(values / (level * unit))
                assert abs(values).max() <= 127
            parts.append(values.astype(dtype).tobytes())
    return b"".join(parts)


def unpack(raw):
    magic, width, *rest = HEADER.unpack_from(raw)
    if magic != b"HXB1" or width not in CODECS:
        raise ValueError("header")
    *sizes, unit = rest
    if any(c < 1 or c > V**h for h, c in enumerate(sizes, 1)):
        raise ValueError("layer size")
    if not (np.isfinite(unit) and (unit > 0 if width == 8 else unit == 0)):
        raise ValueError("scale")
    offset = HEADER.size

    def take(n, dtype):
        nonlocal offset
        size = np.dtype(dtype).itemsize * n
        if offset + size > len(raw):
            raise ValueError("truncated")
        out = np.frombuffer(raw, dtype, count=n, offset=offset)
        offset += size
        return out

    bias = take(V, "<f2" if width == 8 else CODECS[width]).astype(float)
    if not np.isfinite(bias).all():
        raise ValueError("invalid bias")
    layers = []
    for h, length in enumerate(sizes, 1):
        if offset + length * (h + 3) > len(raw):
            raise ValueError("invalid length")
        keys = np.empty(length, np.int64)
        weight = np.zeros((length, V))
        keep = np.zeros((length, V), bool)
        for k in range(length):
            key = int.from_bytes(take(h, "u1").tobytes(), "little")
            if key >= V ** h or (k and key <= keys[k - 1]):
                raise ValueError("address order")
            keys[k] = key
            n = int(take(1, "u1")[0])
            if not 1 <= n <= V:
                raise ValueError("width")
            ids = take(n, "u1")
            if ids[-1] >= V or (ids[1:] <= ids[:-1]).any():
                raise ValueError("symbol order")
            factor = unit * int(take(1, "u1")[0]) if width == 8 else 1.0
            values = take(n, CODECS[width]).astype(float) * factor
            if factor <= 0 or not np.isfinite(values).all():
                raise ValueError("weights")
            weight[k, ids] = values
            keep[k, ids] = True
        layers.append(Layer(keys, weight, keep))
    if offset != len(raw):
        raise ValueError("trailing bytes")
    return bias, layers


def symbolic(net, x):
    bias, layers = net
    logits = np.tile(bias, (x.size, 1))
    for layer, key in zip(layers, list(contexts(x))[1:], strict=True):
        increment(logits, layer, key.ravel())
    return softmax(logits, axis=1)


def matched(net, raw, parts):
    rows = []
    for i, z in enumerate(parts):
        x, y = m.cut(z, 256) if not i else data.split(z, 256)
        # Limit workspace by batch. All actual positions, including short prefixes, are checked.
        maxerr = maxlog = 0.0
        differing = size = 0
        distinct = set()
        for a in np.array_split(x, 1 + len(x) // 256):
            p = m.baseline(raw, a, V)
            q = symbolic(net, a)
            size += a.size
            differing += int((p.argmax(1) != q.argmax(1)).sum())
            maxerr = max(maxerr, float(abs(p - q).max()))
            maxlog = max(maxlog, float(abs(np.log(p / q)).max()))
            for h, b in enumerate(contexts(a)):
                keys = b[:, h - 1] if 0 < h < 4 else b[:, 3:] if h == 4 else np.array([], int)
                distinct.update((h, int(v)) for v in np.unique(keys))
        rows.append(
            dict(size=size, distinct=len(distinct), maximum=maxerr, log=maxlog, changes=differing)
        )
    return rows


def limits(old, new):
    b, l = old
    p, q = new
    error = [float(abs(b - p).max())]
    for a, c in zip(l, q, strict=True):
        assert np.array_equal(a.keep, c.keep) and np.array_equal(a.key, c.key)
        error.append(float(abs(a.weight - c.weight).max()))
    return error


def benchmark(net, raw, part, width, write=False):
    clock = process_time()
    image = pack(net, width)
    duration = process_time() - clock
    if write:
        Path(f"boundary{width}.hxb").write_bytes(image)
    times = []
    for _ in range(3):
        clock = process_time()
        q = unpack(image)
        times.append(process_time() - clock)
    err = limits(net, q)
    result = []
    for t in (256, 1024):
        x, y = data.split(part, t)
        start = process_time()
        b = symbolic(q, x)
        elapsed = process_time() - start
        p = m.baseline(raw, x, V)
        log = float(abs(np.log(b / p)).max())
        assert log <= 2 * sum(err) + 1.0e-10
        prior = data.evaluate(p, y)
        score = data.evaluate(b, y)
        score.pop("blocks")
        score.update(
            t=t,
            log=log,
            maximum=float(abs(b - p).max()),
            query=elapsed,
            delta=score["bits"] - prior["bits"],
            changes=int((p.argmax(1) != b.argmax(1)).sum()),
        )
        result.append(score)
    return dict(
        width=width,
        sha=m.digest(image),
        bytes=len(image),
        pack=duration,
        load=times,
        error=err,
        tests=result,
    )


def run(root, write=False):
    _, parts = m.load(root, "tiny")
    raw = (Path(root) / "edit256.hxe").read_bytes()
    assert m.digest(raw) == json.loads(Path("decouple.json").read_text())["setup"]["sha"]
    start = process_time()
    net, err = compile_rows(raw)
    clock = process_time() - start
    coverage = matched(net, raw, parts)
    print("coverage", coverage, flush=True)
    cases = []
    for width in (64, 32, 16, 8):
        row = benchmark(net, raw, parts[2], width, write)
        print(
            width,
            row["bytes"],
            [(s["t"], s["bits"], s["changes"]) for s in row["tests"]],
            flush=True,
        )
        cases.append(row)
    return dict(
        raw=m.digest(raw),
        compile=clock,
        local=err,
        coverage=coverage,
        cells=[len(k.key) for k in net[1]],
        coeff=[int(k.keep.sum()) for k in net[1]],
        cases=cases,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    a = p.parse_args()
    doc = run(a.root, True)
    Path("restart_compile.json").write_text(json.dumps(doc, allow_nan=False, indent=2) + "\n")
