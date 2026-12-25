"""Use the HIA object to form the actual first-bias edits, one 70-term product at a time."""

from pathlib import Path
from hashlib import sha256
import ctypes as ct
import argparse
import json
import subprocess
import tempfile
from time import process_time as cpu
import numpy as np
import torch
import nominal_pilot as p

HERE = Path(__file__).resolve().parent
OBJECT = "1b28336dc4bb7ab60d3688e7c4af65ef3ec59a86975799a322771b04bcf52b96"
R = 1 << 26
B = 1 << 60
MASK = 2 * R - 1
CAP = (1 << 54) - 1
BITS = (8, 14, 22)


def link(obj):
    if sha256(obj.read_bytes()).hexdigest() != OBJECT:
        raise ValueError("object differs")
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "apply.so"
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-O3",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-shared",
                "-fPIC",
                str(obj),
                str(HERE / "pilot_dot.c"),
                "-o",
                str(dest),
            ],
            check=True,
        )
        lib = ct.CDLL(str(dest))
    for name, typ in (("cases5", np.uint64), ("eval70", np.int64)):
        method = getattr(lib, name)
        method.argtypes = [
            np.ctypeslib.ndpointer(dtype=np.uint64, ndim=2, flags="C_CONTIGUOUS,ALIGNED"),
            np.ctypeslib.ndpointer(dtype=typ, ndim=1, flags="C_CONTIGUOUS,ALIGNED,WRITEABLE"),
            ct.c_size_t,
            ct.c_int,
        ]
        method.restype = ct.c_int
    return lib


def execute(lib, packed, hia=True, cases=False):
    if packed.ndim != 2 or packed.shape[1] != (6 if cases else 70):
        raise ValueError("wrong dimensions")
    output = np.empty(len(packed), dtype=np.uint64 if cases else np.int64)
    fn = lib.cases5 if cases else lib.eval70
    if fn(packed, output, len(packed), int(hia)) != 0:
        raise ValueError("illegal dot product")
    return output


def integer(v, bits):
    t = np.rint(v * (1 << bits))
    if not np.all((t >= -R) & (t < R)):
        raise ValueError("outside fixed-point range")
    return t.astype(np.int64)


def pack(w, x):
    return (w + R).astype(np.uint64) | ((x + R).astype(np.uint64) << 27)


def oracle(row):
    *pairs, a = map(int, row)
    if any(v > CAP or v < 0 for v in pairs) or not B // 2 <= a <= 3 * B // 2:
        return 0
    return a + sum(((v & MASK) - R) * ((v >> 27) - R) for v in pairs)


def stress(lib):
    rng = np.random.default_rng(350922)
    r = rng.integers(0, CAP + 1, size=(16384, 6), dtype=np.uint64)
    r[:, 5] = rng.integers(B // 2, 3 * B // 2 + 1, size=len(r), dtype=np.uint64)
    extra = []
    for a in [0, B // 2 - 1, B // 2, B, 3 * B // 2, 3 * B // 2 + 1, 2**64 - 1]:
        for v in [0, MASK, MASK << 27, CAP]:
            extra.append([v] * 5 + [a])
    for j in range(5):
        for v in [CAP + 1, 2**64 - 1]:
            row = [CAP] * 5 + [B]
            row[j] = v
            extra.append(row)
    t = np.r_[r, np.array(extra, dtype=np.uint64)]
    ans = np.array([oracle(v) for v in t], dtype=np.uint64)
    for h in (False, True):
        assert np.array_equal(execute(lib, t, h, True), ans)
        assert np.array_equal(execute(lib, t[::-1].copy(), h, True), ans[::-1])
        for j in range(70):
            a = np.zeros((1, 70), dtype=np.uint64)
            a[0, j] = CAP + 1
            try:
                execute(lib, a, h)
            except ValueError:
                continue
            raise AssertionError("bad entry accepted")
    w = rng.integers(-R, R, size=(16384, 70))
    x = rng.integers(-R, R, size=(16384, 70))
    for i, (a, b) in enumerate([(-R, -R), (-R, R - 1), (R - 1, -R), (R - 1, R - 1), (0, 0)]):
        w[i] = a
        x[i] = b
    packed = pack(w, x)
    exact = (w * x).sum(1)
    for h in [False, True]:
        assert np.array_equal(exact, execute(lib, packed, h))
    time = [[], []]
    for j in range(15):
        for k in (j % 2, 1 - j % 2):
            start = cpu()
            v = execute(lib, packed, k)
            time[k].append(cpu() - start)
            assert np.array_equal(v, exact)
    return dict(
        object=OBJECT,
        raw=len(t),
        rejects=int((ans == 0).sum()),
        dots=len(exact),
        bad_positions=70,
        time=time,
        maximum=int(abs(exact).max()),
    )


def calculated(lib, w, x, bits):
    start = cpu()
    a = integer(w, bits)
    b = integer(x, bits)
    packet = pack(a, b)
    raw = execute(lib, packet)
    val = np.ldexp(raw.astype(np.float64), -2 * bits)
    elapsed = cpu() - start
    assert np.array_equal(raw, execute(lib, packet, False))
    assert np.array_equal(raw, a @ b)
    eps = 2.0 ** (-bits - 1)
    bound = eps * (abs(w).sum(1) + abs(x).sum()) + 70 * eps * eps
    delta = abs(w @ x - val)
    assert np.all(delta <= bound + 1e-12)
    return torch.from_numpy(val), dict(
        product=float(delta.max()),
        bound=float(bound.max()),
        edit=elapsed,
        raw=int(np.abs(raw).max()),
    )


def query(net, patch, x):
    with p.patch(net, patch):
        z = torch.cat([net(u) for u in x.split(256)])
    assert torch.isfinite(z).all()
    return z.argmax(-1)


@torch.no_grad()
def run(lib, root, out, split, i):
    _, _, _, e, z, h = p.ne.pack(root, split, i)
    old = json.loads((out / f"nominal_pilot_{split}_{i}.json").read_text())
    doc = dict(object=OBJECT, split=split, index=i, models={})
    for k in p.ARMS:
        net, _ = p.ne.load(out, split, i, k)
        layer = p.front(net)
        w = layer.weight.double().numpy()
        base = layer.bias.double()
        snapshot = [t.clone() for t in net.parameters()]
        rows = []
        for seed in p.SEEDS:
            for pool, ids in p.partitions(h, old["people"], seed):
                r = old["models"][k]["panels"][len(rows)]
                assert sha256(ids.astype("<i8").tobytes()).hexdigest() == r["digest"]
                patch, x, _ = p.transform(layer, e[pool[:32]], "location")
                query_x, query_y = e[ids], z[ids]
                ref = query(net, patch, query_x)
                correct = ref == query_y
                assert int(correct.sum()) == r["results"]["32"]["location"]["right"]
                levels = {}
                for bits in BITS:
                    value, info = calculated(lib, w, x.numpy(), bits)
                    bias = (base - value).float()
                    test = query(net, (None, bias, None), query_x)
                    ok = test == query_y
                    levels[bits] = dict(
                        **info,
                        right=int(ok.sum()),
                        changes=int((test != ref).sum()),
                        fixed=int((~correct & ok).sum()),
                        broken=int((correct & ~ok).sum()),
                        bias=float(abs(patch[1] - bias).max()),
                        changed=int((bias != patch[1]).sum()),
                    )
                    assert all(torch.equal(t, u) for t, u in zip(snapshot, net.parameters()))
                rows.append(
                    dict(
                        seed=seed,
                        person=r["person"],
                        count=len(ids),
                        right=int(correct.sum()),
                        max_input=float(x.abs().max()),
                        levels=levels,
                    )
                )
        doc["models"][k] = dict(max_weight=float(abs(w).max()), rows=rows)
        print(split, i, k, [sum(r["levels"][b]["changes"] for r in rows) for b in BITS], flush=True)
    (out / f"pilot_dot_{split}_{i}.json").write_text(
        json.dumps(doc, allow_nan=False, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    a = argparse.ArgumentParser()
    a.add_argument("object", type=Path)
    a.add_argument("root", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("split", choices=("stress", "official", "fold"))
    a.add_argument("index", type=int, nargs="?", choices=range(5))
    params = a.parse_args()
    lib = link(params.object)
    if params.split == "stress":
        info = stress(lib)
        print(info)
        (params.out / "pilot_dot_stress.json").write_text(
            json.dumps(info, allow_nan=False, indent=2) + "\n"
        )
    else:
        if params.index is None:
            a.error("missing index")
        run(lib, params.root, params.out, params.split, params.index)
