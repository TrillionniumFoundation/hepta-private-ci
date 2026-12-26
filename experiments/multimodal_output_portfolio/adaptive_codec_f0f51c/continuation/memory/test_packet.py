"""Data-free checks of wire lengths, bit layout and deterministic reconstruction."""

import struct

import numpy as np
from boundary import LOW, SPAN

import packet as p


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("invalid packet accepted")


def run():
    r = np.random.default_rng(38129)
    b = LOW + r.random((101, 8)) * SPAN
    b[0] = LOW
    b[1] = LOW + SPAN
    frame = r.integers(0, 256, size=(len(b), 32, 32, 3), dtype="u1")
    frame[0] = 0
    frame[1] = 255
    frame[2] = [36, 129, 201]
    for k, n in p.LENGTH.items():
        im = None if k in ("double", "short") else frame
        wire = p.pack(b, im, k)
        assert wire == p.pack(b.copy(), None if im is None else frame.copy(), k)
        assert all(type(row) is bytes and len(row) == n for row in wire)
        for bad in ((), (wire[0][:-1],), (wire[0] + b"0",), (bytearray(wire[0]),)):
            reject(p.unpack, bad, k)
        v, pic = p.unpack(wire, k)
        if k in ("double", "original"):
            assert wire[2][:64] == struct.pack("<8d", *b[2])
            assert np.array_equal(v, b)
        else:
            assert wire[0][:16] == bytes(16) and wire[1][:16] == b"\xff" * 16
            assert np.max(np.abs(v - b)) < SPAN / 131070 + 1e-15
        if im is None:
            assert pic is None
        elif k in ("fine", "original"):
            assert np.array_equal(frame, pic)
        elif k == "rgb":
            assert wire[2][16:] == bytes([36, 129, 201]) * 16
            assert np.array_equal(frame[:3], pic[:3])
        else:
            for i, row in enumerate(wire):
                coded = int.from_bytes(row[16:56], "little")
                true = frame[i].reshape(8, 4, 8, 4, 3).mean((1, 3)).reshape(-1, 3)
                assert all(
                    ((coded >> (5 * j)) & 31) == round(np.dot(z, p.YUV[0]) * (31 / 255))
                    for j, z in enumerate(true)
                )
            assert np.max(np.abs(pic[:3].astype(float) - frame[:3])) <= 5
        print(k, n, float(np.max(np.abs(b - v))))
    reject(p.pack, b, frame, "double")
    reject(p.pack, b * 0, None, "short")
    reject(p.unpack, (struct.pack("<8d", *([float("nan")] * 8)),), "double")
    for sz in (2, 4, 8):
        import torch

        x = r.normal(size=(11, sz, sz, 3))
        y = torch.nn.functional.interpolate(
            torch.from_numpy(x).permute(0, 3, 1, 2),
            size=32,
            mode="bilinear",
            align_corners=False,
        ).permute(0, 2, 3, 1)
        np.testing.assert_allclose(p.zoom(x), y.numpy(), atol=2e-15, rtol=1e-15)


if __name__ == "__main__":
    run()
