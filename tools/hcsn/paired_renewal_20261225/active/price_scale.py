"""Development comparison of the same exact teacher under two new physical encodings."""

import sys
from pathlib import Path
import json
from time import perf_counter as now
import torch

from abandonment import transmit
from amount_pair import encode_amount
from conditional_prices import Cold, QL, QH, XL, XH
from price_targets import prepare, digest, BITS, ROOT2
from price_write import run


def to_message(x, q):
    return transmit(encode_amount(x, q, 8)[:, None])[0][:, 0]


def bounds(u, v, l, r):
    low = torch.cat([(0.18 - v) / 0.14, (l - 0.09) / 0.007], -1)
    high = torch.cat([(0.18 - u) / 0.14, (r - 0.09) / 0.007], -1)
    base = low.new_tensor([0.0] * 10 + [-1.0] * 10)
    return torch.maximum(low, base) / ROOT2, high.clamp_max(1) / ROOT2


def check(codec, slow):
    x, q = torch.meshgrid(
        torch.linspace(XL, XH, 73, dtype=torch.float64),
        torch.linspace(QL, QH, 67, dtype=torch.float64),
        indexing="ij",
    )
    msg = to_message(x, q)
    report = {}
    for bits in BITS:
        for cond in (False, True):
            w = codec.encode(msg, bits, cond)
            t0 = now()
            a, b, c, d = codec.decode(w, bits, cond)
            tm = now() - t0
            t0 = now()
            w0 = slow.encode(msg, bits, cond)
            aa, bb, cc, dd = slow.decode(w0, bits, cond)
            elapsed = now() - t0
            cover = lambda a, b, c, d: (a <= x) & (x <= b) & (c <= q) & (q <= d)
            m = cover(a, b, c, d)
            assert m.all() and cover(aa, bb, cc, dd).all()
            # Two different implementations may have different quantizer boundaries.
            delta = max(
                float((z - v).abs().max())
                for z, v in zip((a, b, c, d), (aa, bb, cc, dd), strict=True)
            )
            report[("conditional" if cond else "independent") + str(bits)] = dict(
                n=m.numel(),
                covered=int(m.sum()),
                xmax=float((b - a).max()),
                qmax=float((d - c).max()),
                word_mismatch=int((w != w0).sum()),
                delta=delta,
                check_encode_and_decode=elapsed,
                table_decode=tm,
            )
            print(
                "grid",
                bits,
                cond,
                report[("conditional" if cond else "independent") + str(bits)],
                flush=True,
            )
    # Exact price edges and their neighboring representable floats.
    edges = {}
    for bits in BITS:
        n = 1 << bits
        ids = torch.arange(1, n, max(1, n // 512))
        z = codec.p1[0] + (codec.p1[1] - codec.p1[0]) * ids / n
        a = torch.cat([z, torch.nextafter(z, z - 1), torch.nextafter(z, z + 1)])
        i = codec.code(a, codec.p1, n)
        first = codec.cell("up", i, codec.p1, n)
        u, v = codec.secondary(first, True)
        yy = u + (v - u) * 0.5
        y = torch.stack([torch.nextafter(yy, u), yy, torch.nextafter(yy, v)], 1)
        first_axis = a[:, None].expand_as(y)
        msg = torch.stack((first_axis, y), -1)
        w = codec.encode(msg, bits, True)
        ii, jj = w.unbind(-1)
        assert (ii == i[:, None]).all()

        def range_check(axis, l, h, word):
            start = l + (h - l) * word / n
            end = l + (h - l) * (word + 1) / n
            return bool(((axis >= start - 1e-13) & (axis <= end + 1e-13)).all())

        assert range_check(first_axis, *codec.p1, ii) and range_check(
            y, u[:, None], v[:, None], jj
        )
        edges[bits] = w.numel() // 2
        print("edge", bits, edges[bits], flush=True)
    refused = 0
    for w, bit in [
        (torch.tensor([-1, 0]), 12),
        (torch.tensor([4096, 3]), 12),
        (torch.tensor([0, 4095]), 2),
        (torch.tensor([0, 4095]), 12),
        (torch.tensor([1.0, 3.0]), 16),
    ]:
        try:
            codec.decode(w, bit, False)
        except ValueError:
            refused += 1
    assert refused == 5
    return dict(grid=report, edges=edges, rejected=refused)


@torch.no_grad()
def test(cache):
    torch.set_num_threads(1)
    old = json.loads(Path("price_write.json").read_text())["setup"]
    assert cache["setup"]["sha"] == old["sha"]
    t = now()
    net = Cold()
    build = now() - t
    ref = check(net, Cold(False))
    t = now()
    a, d = (cache["target"] * ROOT2).chunk(2, -1)
    x, q = 0.18 - 0.14 * a, 0.09 + 0.007 * d
    msg = to_message(x, q)
    price = now() - t
    hist = {}
    ranges = {}
    for bits in BITS:
        for cond in (False, True):
            name = ("conditional" if cond else "independent") + str(bits)
            t = now()
            w = net.encode(msg, bits, cond)
            encode = now() - t
            t = now()
            lo, hi = bounds(*net.decode(w, bits, cond))
            decode = now() - t
            n = cache["target"].numel()
            assert bool(((lo <= cache["target"]) & (cache["target"] <= hi)).all())
            ranges[name] = lo, hi
            width = hi - lo
            hist[name] = dict(
                total=n,
                digest=digest(w),
                encode=encode,
                decode=decode,
                width=float(width.mean()),
                mean_a=float(width[:, :10].mean()),
                mean_d=float(width[:, 10:].mean()),
                maximum=float(width.max()),
                max_error=float(((lo + hi) * 0.5 - cache["target"]).abs().max()),
            )
            print(name, hist[name], flush=True)
    args = dict(
        validation=ref,
        build=build,
        price=price,
        bytes=net.size,
        counts=net.count,
        first=[float(v) for v in net.p1],
        second=[float(v) for v in net.p2],
        transmission=hist,
        sha=old["sha"],
        old=old["old"],
    )
    return run({**cache, "setup": args, "coded": ranges})


if __name__ == "__main__":
    path = Path(sys.argv[1])
    data = (
        prepare(path)
        if path.suffix == ".npz"
        else torch.load(path, map_location="cpu", weights_only=True)
    )
    Path("price_scale.json").write_text(
        json.dumps(test(data), separators=(",", ":"), allow_nan=False) + "\n"
    )
