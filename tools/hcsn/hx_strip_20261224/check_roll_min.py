"""Audit row counts, packed bytes and held-out outcomes. Re-decode saved streams."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import numpy as np

from check_roll_har import SEEDS


def check(native=False):
    from roll_min import bank, unpack, decode
    from roll_teachers import restore
    from roll_write import weights

    if native:
        from roll_native import binary

        binary()
    candidates = bank()
    parent = hashlib.sha256(candidates.numpy().tobytes()).hexdigest()
    assert parent == "c6b7ae4d787d3a8baaf183f7dc2e728385ba37799d012c8f1ddbbdea8a82f676"
    labels = json.loads(Path("roll_subjects.json").read_text())["truth"]
    all_rows = {}
    for seed in SEEDS:
        obj = json.loads(Path(f"roll_min_{seed}.json").read_text())
        target = restore(seed)
        gold = json.loads(Path(f"roll_har_{seed}.json").read_text())["arms"]["roll"]["guesses"]
        assert obj["seed"] == seed and obj["bank"] == parent
        assert len(obj["records"]) == 33
        for kind in ("ordered", "pivot", "sensitive", "direct"):
            for extra in ([0, 16] if kind == "sensitive" else [0]):
                for bit in (8, 12, 16, 20, 24, 32, 64):
                    if bit == 64 and (kind == "direct" or extra):
                        continue
                    name = f"{kind}_{extra}_{bit}"
                    row = obj["records"][name]
                    guess = row["guesses"]
                    assert len(guess) == 2947 and set(guess) <= set("012345")
                    assert row["flips"] == sum(a != b for a, b in zip(guess, gold))
                    assert row["right"] == sum(a == b for a, b in zip(guess, labels))
                    assert len(row["condition"]) == (0 if kind == "direct" else 3)
                    assert all(v >= 1 for v in row["condition"])
                    assert len(row["relative"]) == 3 and np.isfinite(row["relative"]).all()
                    assert row["encode"] > 0 and row["decode"] > 0
                    size = 8 + 12 * int(bit < 32)
                    if kind in ("pivot", "sensitive"):
                        size += 2 * (146 + 2 * extra)
                    size += sum(
                        (bit * n + 7) // 8 for n in (112, (17 + extra) * 16, (129 + extra) * 6)
                    )
                    assert size == row["size"]
                    if bit == 64:
                        assert max(row["relative"]) < 1e-9
                    if (kind == "sensitive" and not extra and bit in (16, 20, 24)) or (
                        kind == "direct" and bit == 16
                    ):
                        blob = base64.b64decode(row["data"], validate=True)
                        assert len(blob) == size and hashlib.sha256(blob).hexdigest() == row["hash"]
                        k, b, i, j, params = unpack(blob)
                        assert k == kind and b == bit and sum(v.size for v in params) == 1158
                        for malformed in [blob[:-1], blob + b"x", b"XXXX" + blob[4:]]:
                            try:
                                unpack(malformed)
                                raise AssertionError("invalid length or version")
                            except ValueError:
                                pass
                        if native or kind == "direct":
                            actual, _, _ = decode(blob, candidates)
                            for label, reported in zip(("embed", "out", "head"), row["relative"]):
                                a = weights(getattr(actual, label)).astype(float)
                                t = weights(getattr(target, label)).astype(float)
                                err = np.linalg.norm(t - a) / np.linalg.norm(t)
                                assert abs(err - reported) < (1e-10 if kind == "direct" else 1e-4)
                    all_rows.setdefault(name, []).append(row)
    print("version bytes flips max-relative-error condition median-ms-capture-encode-decode")
    for key, values in all_rows.items():
        c = np.median([k["condition"] for k in values], 0)
        cost = 1000 * np.median(
            [[v[k] for k in ("capture", "encode", "decode")] for v in values], 0
        )
        print(
            key,
            values[0]["size"],
            sum(k["flips"] for k in values),
            f"{np.max([k['relative'] for k in values]):.6g}",
            np.round(c, 2),
            np.round(cost, 3),
        )
    return all_rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--native", action="store_true")
    check(p.parse_args().native)
