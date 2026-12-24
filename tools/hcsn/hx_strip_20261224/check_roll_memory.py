"""Reproduce held-out code controls and verify the stored addressed reads."""

import argparse
import json
from pathlib import Path

import numpy as np
from roll_memory import GAINS, BASE, DIGEST, DELAYS, all_words, corpus
from check_roll_phase import compare


def read(tag):
    return json.loads(Path("roll_memory_" + tag.lower() + ".json").read_text())


def verify(rows, counts, name):
    assert {int(i) for i in rows} == set(DELAYS)
    for k, g in rows.items():
        assert g.keys() == counts.keys()
        for kind, methods in g.items():
            assert set(methods) == {*GAINS, *BASE}
            for arm, v in methods.items():
                n = v["count"]
                assert n == counts[kind] and 0 <= v["robust"] <= v["bytes"] <= n
                assert 8 * v["bytes"] <= v["bits"] <= 7 * n + v["bytes"]
                assert (
                    np.isfinite(v["mean"])
                    and np.isfinite(v["signed_min"])
                    and v["signed_min"] <= v["mean"] + 1e-12
                )
                if arm in ("tanh", "gate", "strong"):
                    assert v["robust"] == n and v["signed_min"] > 0.9
                if arm == "strong":
                    assert v["signed_min"] > 0.939
            if name in ("0.0", "0.25") or int(k) == 4096:
                print(
                    name,
                    k,
                    kind,
                    n,
                    " ".join(f"{a}={v['bytes']}/{v['robust']}" for a, v in methods.items()),
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--text-data", action="store_true")
    args = p.parse_args()
    r = read("all")
    assert r["error"] < 1e-12
    compare(all_words(), r)
    for noise, rows in r["runs"].items():
        verify(rows, {"held": 248}, noise)
    for tag, sha in DIGEST.items():
        v = read(tag)
        assert v["source"] == sha and len(bytes.fromhex(v["offsets"])) == 32
        assert 0 < v["changed"] <= 256
        verify(v["runs"], dict(retained=256, updated=256, changed=v["changed"]), tag)
        if args.text_data:
            compare(corpus(tag), v)
