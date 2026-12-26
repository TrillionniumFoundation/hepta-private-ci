"""No actor panels required. Verify the public counts, value comparisons and hashes."""

import hashlib
import json
import math
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check():
    path = HERE / "policies_v1.json"
    policy = json.loads(path.read_text())
    source = json.loads((HERE / "ieo_v1.json").read_text())
    grid = {
        f"{s}{rep}{kind}{arm}"
        for s in (17, 71, 131)
        for rep in "AB"
        for kind in "HRF"
        for arm in "SE"
    }
    rules = policy["rules"]
    assert (
        policy["train"] == source["train"]
        and policy["steps"] == 2880
        and set(rules) == grid
    )
    assert len({r["model"] for r in rules.values()}) == 36
    n = policy["train"]["screen"]["included"] * 2
    contracts = 0
    for name, r in rules.items():
        assert r["parent"] == rules[name[:-1] + "E"]["parent"] and r["replay"] <= 1e-12
        assert r["active"] == [16 * n] + [0 if name.endswith("E") else 16 * n] * 4
        buying = r["plans"]["flex"]["nodes"] != r["plans"]["now"]["nodes"]
        if buying:
            assert name.endswith("S")
            contracts += 1
    assert contracts == 4
    result = {}
    for stage in ("train", "validation", "final"):
        d = json.loads((HERE / f"eval_{stage}_v1.json").read_text())
        assert (
            d["stage"] == stage
            and d["lock"] == sha(path)
            and source[stage] == d["meta"]
        )
        assert math.isclose(sum(d["label_distribution"]), 1.0, abs_tol=1e-12)
        assert set(d["observed"]) == grid
        size = 2 * source[stage]["screen"]["included"]
        totals = [0] * 3
        for name, v in d["observed"].items():
            for mode in ("now", "one", "commit", "flex"):
                m = v[mode]
                assert sum(m["counts"]) == sum(m["first"]) == sum(m["messages"]) == size
                assert 0 <= m["mean_bits"] <= m["mean_purchases"] <= 2
                assert 0 <= m["weakest"] <= min(m["quality"]) + 1e-12 <= 1 + 1e-12
                assert m["quality"][0] <= min(m["attributes"]) + 1e-12
                assert 0 <= m["mean_credits"] <= 8
                if mode == "flex":
                    assert (
                        sum(m["early"]["counts"])
                        == sum(m["recent"]["counts"])
                        == size // 2
                    )
                    for i, a in enumerate(m["counts"]):
                        totals[i] += a
            if name.endswith("E"):
                assert v["flex"]["J"] == v["now"]["J"]

        def J(seed, stem, obs=d["observed"]):
            return obs[str(seed) + stem]["flex"]["J"]

        for stem, v in d["average"].items():
            assert (
                abs(
                    statistics.fmean(J(i, stem) for i in (17, 71, 131)) - v["flex"]["J"]
                )
                < 1e-14
            )
        if stage == "final":
            assert d["bootstrap"] == {"n": 32768, "actors": 28, "seed": 913527}
            assert set(d["comparison"]) == {
                "training",
                "evolution",
                "strict",
                "reference",
            }
            for r in d["comparison"].values():
                a, b = r["difference"]
                point = [J(i, a) - J(i, b) for i in (17, 71, 131)]
                assert (
                    max(abs(x - y) for x, y in zip(point, r["seeds"], strict=True))
                    < 1e-13
                )
                assert abs(statistics.fmean(point) - r["gain"]) < 1e-13
                assert r["support"] == (r["adjusted_lower"] > 0)
                assert r["adjusted_lower"] <= r["interval"][0] <= r["interval"][1]
            assert [k for k, r in d["comparison"].items() if r["support"]] == [
                "reference"
            ]
        result[stage] = {
            "requests": size,
            "gated_histories": size * 36 * 5,
            "purchases_by_count": totals,
        }
    return {
        "stages": result,
        "parents": 18,
        "E_active_root": sum(
            r["active"][0] for k, r in rules.items() if k.endswith("E")
        ),
        "E_active_after_purchase": sum(
            sum(r["active"][1:]) for k, r in rules.items() if k.endswith("E")
        ),
        "fit_seconds": sum(r["pair_seconds"] for r in rules.values()) / 2,
    }


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, allow_nan=False))
