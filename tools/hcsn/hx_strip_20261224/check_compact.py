"""Check archive counts and the score vectors near the 16-bit comparison boundary."""

from pathlib import Path
import json
import numpy as np
from group_hia import BLOCK
from compact_group import bad_inputs, Compact, layout, HEADER


def serializers():
    assert bad_inputs() == 14
    rng = np.random.default_rng(125)
    n = 0
    for a, b in ((1, 1), (2, 3), (24, 32), (36, 36)):
        for bits in (8, 12, 16):
            for count in (1, 42, 167, 168):
                keys = (1 << count) - 1
                v = tuple(
                    rng.integers(0, limit + 1, size=c, dtype=np.int64)
                    for c, limit in layout(a, b, bits, keys)
                )
                for x, (_, limit) in zip(v, layout(a, b, bits, keys), strict=True):
                    x[0] = limit
                    if len(x) > 1:
                        x[-1] = 0
                r = Compact(a, b, bits, bytes(32), keys, (0,) * (a + b), v)
                for t in (True, False):
                    payload = r.encode(t)
                    recovered = Compact.decode(payload)
                    assert recovered.encode(t) == payload and recovered.encode(not t) == r.encode(
                        not t
                    )
                    for x, y in zip(r.values, recovered.values, strict=True):
                        assert np.array_equal(x, y)
                    n += 1
    print(n, "integer roundtrips")


def detail(row):
    x, y = [np.array(row[k]) for k in ("reference", "approximation")]
    assert x.shape == y.shape and len(x) in (6, 3)
    i = x.argmax()
    top = x == x[i]
    assert np.array_equal(top, y == y.max())
    d = y - x
    assert np.all(d[top] == d[i])
    second = np.sort(x)[-2]
    assert x[i] - second <= 2 * np.abs(d).max()
    a = x[i] - x[~top]
    b = d[i] - d[~top]
    assert np.all(a + b > 0)
    return (int(top.sum() > 1), int(np.all(a > np.ptp(d))), int(np.all(a > abs(b))))


def verify():
    serializers()
    output = {8: [], 12: [], 16: []}
    for task in ("A", "V"):
        c = json.loads(Path(f"compact_{task}.json").read_bytes())
        p = json.loads(Path(f"planes_{task}.json").read_bytes())
        g = json.loads(Path(f"group_{task}.json").read_bytes())
        assert c["task"] == task and c["object"] == BLOCK and c["rejected"] == 14
        assert len(c["rows"]) == 16
        for row, ref, r in zip(c["rows"], p["rows"], g["rows"], strict=True):
            assert all(row[k] == ref[k] == r[k] for k in ("seed", "method"))
            a = r["width"]
            b = 32 if task == "A" else 36
            for v, t in zip(row["levels"], ref["levels"], strict=True):
                bits = v["bits"]
                assert bits == t["bits"] and len(bytes.fromhex(v["digest"])) == 32
                for count, k in ((42, "shard"), (168, "packed")):
                    shape = layout(a, b, bits, (1 << count) - 1)
                    h = HEADER.size + a + b
                    assert v[k] == h + sum((n * mx.bit_length() + 7) // 8 for n, mx in shape)
                    assert v["fixed"] == h + sum(n * (4 if bits == 8 else 8) for n, _ in shape)
                assert all(v[k] > 0 for k in ("encode", "decode", "fold", "merge"))
                for m, z, n in zip(
                    v["tests"], t["report"], (684, 684, 222, 222, 405, 405), strict=True
                ):
                    assert m["digest"] == z["digest"] and m["basic"] == z["safe"]
                    assert m["exact"] == n - z["changed"]
                    assert 0 <= m["basic"] <= m["range"] <= m["contrast"] <= m["exact"] <= n
                    if bits == 16:
                        assert len(m["cases"]) == n - m["basic"]
                        missing = (
                            np.asarray([detail(i) for i in m["cases"]], int).reshape(-1, 3).sum(0)
                        )
                        assert missing.tolist() == [
                            m["ties"],
                            m["range"] - m["basic"],
                            m["contrast"] - m["basic"],
                        ]
                    else:
                        assert not m["cases"]
                output[bits].append(v)
    for bits, rows in output.items():
        assert len(rows) == 32
        tests = [v for r in rows for v in r["tests"]]
        print(
            bits,
            "basic/range/pairwise/exact/ties",
            *[sum(v[k] for v in tests) for k in ("basic", "range", "contrast", "exact", "ties")],
            "median bytes and us",
            np.round(
                np.median(
                    [[r["fixed"], r["packed"], 1e6 * r["encode"], 1e6 * r["decode"]] for r in rows],
                    0,
                ),
                2,
            ),
        )
    print("all 23 borderline score vectors checked")


if __name__ == "__main__":
    verify()
