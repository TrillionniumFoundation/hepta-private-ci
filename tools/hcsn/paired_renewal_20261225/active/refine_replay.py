"""Recover all stage decisions and measured costs from the SHD refinement runs."""

import json
from relation_results import read, check
from soft_record import decode
import numpy as np


def main():
    q = read("count_refine_check.json")
    check(q["source"])
    batch = read("count_native_check.json")
    check(batch["source"])
    out = {}
    for arm in ["nearest", "rest"]:
        rounds = np.zeros((4, 4), dtype=np.int64)
        timing = np.zeros((3, 2))
        num = control = fallback = 0
        for r, old in zip(q["records"], batch["rows"], strict=True):
            assert r["seed"] == old["seed"]
            v = r["arms"][arm]
            z = decode(v["steps"])
            y = decode(v["answer"])
            expected = decode(
                read(f"crossing_{r['seed']}_cold.json")["row"]["test"]["prediction"]
            )
            assert (
                np.array_equal(y, expected)
                and y.shape == z.shape == (2264,)
                and z.max() <= 4
            )
            assert (z == 4).sum() == v["fallback"]
            if arm == "nearest":
                assert v["rounds"][0]["wire"] == old["native"]["wire"]
            size = feedback = 0
            for i, t in enumerate(v["rounds"]):
                assert (
                    i == t["round"]
                    and t["sent"] == (z >= i).sum()
                    and t["accepted"] == (z == i).sum()
                )
                assert (
                    t["accepted_mismatch"] == 0
                    and 0 <= t["mismatch"] <= t["sent"] - t["accepted"]
                )
                assert (
                    t["bytes"] == 384 * t["sent"]
                    and t["feedback"] == (t["sent"] + 7) // 8
                )
                size += t["bytes"]
                feedback += t["feedback"]
                rounds[i] += [
                    t[k] for k in ["sent", "accepted", "mismatch", "accepted_mismatch"]
                ]
                timing += [
                    [t["timing"][k][x] for x in ["cpu", "wall"]]
                    for k in ["sender", "hia", "receiver"]
                ]
            assert (
                size + feedback + v["fallback"] * 1536 == v["total"]
                and feedback == v["feedback"]
            )
            num += v["total"]
            control += feedback
            fallback += v["fallback"]
        out[arm] = dict(
            bytes=num,
            ratio=num / (6792 * 384),
            control=control,
            rounds=rounds.tolist(),
            fallback=fallback,
            costs=timing.tolist(),
        )
    return out


if __name__ == "__main__":
    print(json.dumps(main(), separators=(",", ":"), allow_nan=False))
