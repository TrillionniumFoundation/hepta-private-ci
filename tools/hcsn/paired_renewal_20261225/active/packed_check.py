"""Check the packed direct HIA model on every held-out position from both representations."""

import hashlib, sys, json, tempfile, math
from pathlib import Path
import numpy as np
import torch
from native_check import digest, build
from packed_src import render, OUT, SIZE, QB, B, COUNT, ITEMS
from native_src import Q
from sparse_write import Table, BYTE_CAP, COEFF_BYTES, lookup
from sparse_panel import build as get_panels, stamp
from sparse_boundary import signed
from paired import propagate
from quotes import boundary, Q0, DQ


def packet(x):
    v = 0.5 + 0.4 * signed(x)
    y = propagate(v)[0]
    return (QB * boundary(Q0 + DQ * y)).round().long().numpy().copy(order="C")


def model_blob(net):
    blob = bytearray(net.pack())
    if len(blob) != SIZE or len(net.codes) != COUNT or len(net.labels) != ITEMS:
        raise ValueError("layout")
    fingerprint = digest(blob)
    if (
        fingerprint
        != "3654e79bc056f07970f936ce13e239ec0b257f5bd874d8a8c169f1939a17891d"
    ):
        raise ValueError("pin")
    blob[:8] = b"HCSN-Q22"
    blob[256 : 256 + 4 * 128] = np.rint(-net.bias * Q).astype("<u4").tobytes()
    blob[20:52] = hashlib.sha256(blob[256:]).digest()
    return np.frombuffer(blob, dtype=np.uint8)


def invoke(f, x, m, y, short=(0, 0, 0)):
    args = []
    for a, d in zip([x, m, y], short, strict=True):
        if not a.flags.c_contiguous or a.nbytes > 1 << 20 or not 0 <= d < a.nbytes:
            raise ValueError("array")
        args.extend((a.ctypes.data, a.nbytes - d))
    return f(*args)


def batch(f, x, m):
    y = np.empty((len(x), 64, 128), dtype="<i8")
    inc = x.strides[0]
    dst = y.strides[0]
    xp = x.ctypes.data
    mp = m.ctypes.data
    yp = y.ctypes.data
    assert x.flags.c_contiguous and y.flags.c_contiguous and dst == 8 * OUT
    n = m.nbytes
    t = stamp()
    for k in range(len(x)):
        rc = f(xp + k * inc, inc, mp, n, yp + k * dst, dst)
        if rc:
            raise ArithmeticError(("call", k, rc))
    return y, stamp() - t


def controls(programs, m, x, quotes):
    ref = np.zeros((64, 128), dtype="<i8")

    def check(f, x, y):
        assert invoke(f, x, m, y) == 0

    g, f = programs
    check(f, x, ref)
    work = np.zeros_like(ref)
    check(g, quotes, work)
    assert np.array_equal(ref, work)
    swapped = np.ascontiguousarray(np.roll(quotes, 7, axis=-1))
    check(g, swapped, work)
    assert np.array_equal(ref, work)
    n = 0
    for prog, sample in [(g, quotes), (f, x)]:
        for shorten in [(1, 0, 0), (0, 1, 0), (0, 0, 1)]:
            assert invoke(prog, sample, m, work, shorten) == 255
            n += 1
        bad = sample.copy()
        bad.flat[0] = 0 if prog is g else 255
        assert invoke(prog, bad, m, work) == 255
        n += 1
    for pos in [0, 63]:
        edited = x.copy()
        edited[pos] = ord("e") if x[pos] != ord("e") else ord("x")
        incoming = packet(torch.tensor(edited[None], dtype=torch.long))[0]
        check(f, edited, work)
        other = np.empty_like(work)
        check(g, incoming, other)
        if (
            not np.array_equal(other, work)
            or not np.array_equal(ref[:pos], work[:pos])
            or np.array_equal(work[pos], ref[pos])
        ):
            raise ArithmeticError("causality")
    return n


def reference(net, x):
    # Alternate integer oracle using a full dense row table.
    W = np.zeros((len(net.codes), 128), dtype=np.int32)
    W[
        np.repeat(np.arange(len(net.codes)), np.diff(net.ptr).astype(int)), net.labels
    ] = np.rint(net.values * Q)
    x = x.ravel()
    a = np.broadcast_to(np.rint(Q * net.bias).astype(np.int32), (len(x), 128)).copy()
    for hits, ids in lookup(net, x):
        a[hits] += W[ids]
    return a.reshape(-1, 64, 128)


def score(net, programs, m, panel):
    x, target = panel
    y = target.numpy()
    digest_stream = hashlib.sha256()
    err = loss = 0.0
    t = np.zeros((3, 2))
    changed = correct = 0
    margin = 1.0
    for j, x0 in enumerate(x.split(64)):
        u = x0.numpy().astype("u1")
        start = stamp()
        q = packet(x0)
        t[0] += stamp() - start
        if j % 2 == 0:
            a, tech = batch(programs[0], q, m)
            b, plain = batch(programs[1], u, m)
        else:
            b, plain = batch(programs[1], u, m)
            a, tech = batch(programs[0], q, m)
        t[1] += tech
        t[2] += plain
        delta = q[:, :, :7] + q[:, :, 7:] - 2 * B
        gap = 2 * delta - np.pad(delta[:, :-1], ((0, 0), (1, 0), (0, 0)))
        margin = min(margin, float(abs(gap).min() / (4 * QB)))
        expected = reference(net, u)
        if not np.array_equal(a, b) or not np.array_equal(a, expected):
            raise ArithmeticError((j, np.sum(a != b), np.sum(a != expected)))
        digest_stream.update(a.tobytes())
        z = a.astype(float) / Q
        exact = z + net.bias - np.rint(Q * net.bias) / Q
        err = max(err, float(np.max(abs(z - exact))))
        pred = z.argmax(2)
        changed += int((pred != exact.argmax(2)).sum())
        y0 = y[j * 64 : j * 64 + len(u)]
        correct += int((pred == y0).sum())
        loss += float(
            np.sum(
                np.log(np.exp(z).sum(2))
                - np.take_along_axis(z, y0[:, :, None], axis=2)[:, :, 0]
            )
        )
    return dict(
        n=y.size,
        scores=y.size * 128,
        quotes=y.size * 14,
        correct=correct,
        bpb=loss / (math.log(2) * y.size),
        max_error=err,
        changes=changed,
        margin=margin,
        times=t.tolist(),
        score_digest=digest_stream.hexdigest(),
    )


def run(path, src):
    _, table, panels, _ = get_panels(path)
    net = Table.unpack(table.under(BYTE_CAP - COEFF_BYTES, "yield").pack())
    m = model_blob(net)
    data = dict(
        layout=digest(m.tobytes()),
        bytes=m.nbytes,
        sources=[],
        timing=["encode", "boundary", "ascii"],
        clocks=["wall", "process"],
        reports={},
    )
    ref = json.loads(Path("sparse_panel.json").read_text())["models"]["yield100352"]
    with tempfile.TemporaryDirectory() as d:
        codes = []
        for kind in ["priced", "discrete"]:
            folder = Path(d) / kind
            folder.mkdir()
            f, details = build(
                src, folder, kind + ".hepta", lambda: render(kind == "priced"), kind
            )
            codes.append(f)
            data["sources"].append(details)
        x = panels["validation"][0][:1]
        data["negative_checks"] = controls(
            codes, m, x[0].numpy().astype("u1"), packet(x)[0]
        )
        for name, panel in panels.items():
            r = score(net, codes, m, panel)
            if abs(r["bpb"] - ref[name]["bpb"]) > 1.0e-6:
                raise ArithmeticError("bpb")
            print(name, r, flush=True)
            data["reports"][name] = r
    return data


if __name__ == "__main__":
    data = run(*sys.argv[1:])
    Path("packed_check.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    )
