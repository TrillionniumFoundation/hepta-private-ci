"""Validate cross-file dependencies and per-case amplitude results using stdlib."""

from pathlib import Path
import hashlib
import json
import statistics as st


def summarize():
    p = json.loads(Path("amplitude.json").read_text())
    assert all(
        hashlib.sha256(Path(k).read_bytes()).hexdigest() == v
        for k, v in p["source"].items()
    )
    r = p["rows"]
    ids = json.loads(Path("robust_ids.json").read_text())["items"]
    assert len(r) == 96 and [v["id"] for v in r] == [d["id"] for d in ids]
    for row in r:
        assert row["proof"]["min"] >= -1e-9
        assert (
            row["arms"]["first"]["fraction"]
            <= row["arms"]["safe"]["fraction"] + 1e-9
            <= 1.000001
        )
    out = {}
    for k in ["full", "safe", "first", "override"]:
        values = [s["arms"][k] for s in r]
        assert all(
            q["margin_min"] >= 0.25
            and q["on"] == 15
            and q["near_changes"] == 0
            and q["same_changes"] == 12
            for q in values
        )
        out[k] = dict(
            average={
                j: st.mean(q[j] for q in values)
                for j in (
                    ["main", "para", "same"] + ([] if k == "override" else ["fraction"])
                )
            },
            margin=[
                min(q["margin_min"] for q in values),
                max(q["margin_max"] for q in values),
            ],
            max_error=max(q["error"] for q in values),
        )
    return dict(
        arms=out,
        cpu={k: st.median(row["clock"][k]["cpu"] for row in r) for k in r[0]["clock"]},
        jumps=sum(q["proof"]["jumps"] for q in r),
        rounds=max(q["proof"]["rounds"] for q in r),
        kl_vs_safe={
            k: sum(abs(q["arms"]["first"][k] - q["arms"]["safe"][k]) > 1e-5 for q in r)
            for k in ["main", "para", "same"]
        },
    )


if __name__ == "__main__":
    print(json.dumps(summarize(), indent=1, allow_nan=False))
