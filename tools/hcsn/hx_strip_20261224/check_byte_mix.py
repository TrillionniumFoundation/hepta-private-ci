"""Cross-check all eight unsigned lanes, coverage, quantization and label regressions."""

import argparse
import json
from pathlib import Path
import numpy as np
from byte_mix import DEN, OBJECT, integer, oracle, BAD, stress, library, trial


def read(name):
    return json.loads(Path(name + ".json").read_text())


def bounds():
    # Six largest-remainder entries: if m are rounded up the sum of their
    # fractions is at least m*m/6. Thus twice the deficit is at most three.
    assert max(2 * m * (6 - m) / 6 for m in range(7)) == 3
    for q in DEN:
        w = np.eye(6) * 0.65 + (np.ones((6, 6)) - np.eye(6)) * 0.07
        a = integer(w, q)
        assert (a.sum(1) == q).all() and (a.diagonal() >= q * 65 // 100).all()
        if q >= 127:
            assert 7 * (1 - np.tanh(10 * (2 * (q * 65 // 100) / q - 1))) + 0.2 < 0.25
        for b in range(256):
            spread = ((b & 85) * 4398314962945 & 281479271743489) + (
                (((b >> 1) & 85) * 4398314962945 & 281479271743489) << 8
            )
            assert q * spread == oracle([(q << 8) | b] + [0] * 5)
    assert 251 * sum(2 ** (8 * k) for k in range(8)) < 2**64
    assert oracle([65536] + [0] * 5) == BAD and oracle([0] * 6) == BAD
    assert oracle([251 * 256 + 255] + [0] * 5) == int("fb" * 8, 16)
    x = np.array([[0.25, 0.25, 0.25, 0.25, 0, 0]])
    assert not np.array_equal(integer(x, 251), integer(x[:, ::-1], 251)[:, ::-1])


def inspect():
    r = read("byte_mix_stress")
    assert (
        r["object"] == OBJECT and r["cases"] == 24086 and r["reject"] == 22 and r["batch"] == 131072
    )
    assert r["outputs"] == "e273bbdce6e03ed70467d2d66cf4df870e05c85a469bb96f5ef453d529c35124"
    ms = np.array(r["seconds"]) * 1000
    assert ms.shape == (11, 2) and np.isfinite(ms).all() and (ms > 0).all()
    print("ms C/HIA", np.median(ms, axis=0))
    for tag, saved in (("tower", "roll_distant"), ("field", "roll_field_delay")):
        gold = read(saved)
        data = read("byte_mix_" + tag)
        assert set(data) == set(map(str, DEN))
        for q in DEN:
            b = data[str(q)]
            assert len(bytes.fromhex(b["codes"])) == 32
            assert min(b["errors"]) >= 0 and max(b["errors"]) <= 3 / q + 1e-11
            assert 0 <= b["permute"] <= 6 / q + 1e-11 and 0 <= b["tie"] <= 3624
            assert set(b["rows"]) == ({"0", "512", "4096"} if q == 251 else {"0", "512"})
            for delay, row in b["rows"].items():
                x = {k: np.array(t) for k, t in row.items()}
                for key, v in x.items():
                    assert v.shape == (2, 2) and v.dtype.kind == "i"
                    assert 0 <= v.min() <= v.max() <= (7248 if key == "bits" else 906)
                assert (x["hit"] == x["was"] + x["gained"] - x["lost"]).all()
                assert (x["change"] >= x["gained"] + x["lost"]).all()
                assert (x["bits"] >= 8 * x["hit"]).all() and (x["bits"] <= 7 * 906 + x["hit"]).all()
                if q >= 127:
                    assert (x["change"] + x["covered"] <= 906).all()
                for i, k in enumerate(("1", "64")):
                    for j, d in enumerate(("V_to_A", "A_to_V")):
                        r = gold[k][d]
                        assert x["covered"][i, j] == sum(r["covered"])
                        assert x["was"][i, j] == sum(
                            r["immediate" if delay == "0" else "strong_" + delay]
                        )
            print(
                tag,
                q,
                b["errors"],
                b["tie"],
                "changed, lost, gained",
                *[x[k].sum(1).tolist() for k in ("change", "lost", "gained")]
            )
        z = read("byte_guard")[tag]
        assert len(z) == 2 and z[0]["ties"] == 0 and z[1]["ties"] == data["251"]["tie"]
        assert z[0]["rows"] == z[1]["rows"]
        for item in z:
            assert set(item["rows"]) == {"0", "64", "512", "4096"}
            for a, c in zip(item["bits"], item["bytes"], strict=True):
                assert 0 <= c <= 1812 and c <= a <= 8 * c
            for delay, v in item["rows"].items():
                assert v["changed"] == 0 and len(bytes.fromhex(v["digest"])) == 32
                for i, k in enumerate(("1", "64")):
                    key = "immediate" if delay == "0" else "strong_" + delay
                    assert v["hit"][i] == sum(sum(r[key]) for r in gold[k].values())
        print("fallback", tag, z[0]["bits"], z[0]["bytes"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--object", type=Path)
    p.add_argument("--replay", action="store_true")
    args = p.parse_args()
    bounds()
    inspect()
    if args.object:
        lib = library(args.object)
        u = stress(lib)
        r = read("byte_mix_stress")
        assert all(r[k] == u[k] for k in r if k != "seconds")
        if args.replay:
            from byte_guard import check

            for name in ("tower", "field"):
                assert trial(name, lib) == read("byte_mix_" + name)
                assert check(lib, name) == read("byte_guard")[name]
    elif args.replay:
        p.error("replay needs the HIA object and media features")
