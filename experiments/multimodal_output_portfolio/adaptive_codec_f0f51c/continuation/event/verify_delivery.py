"""Check published routing, formal HIA receipts, endpoint hashes and paired statistics."""

import hashlib
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(name):
    return json.loads((HERE / name).read_bytes())


def check():
    policies = load("../policies_v1.json")
    choices = load("choices_v1.json")
    log = load("stream_v1.json")
    batch = load("final_transfer_v1.json")
    truth = load("../eval_final_v1.json")["observed"]
    receipts = load("owned_v1.json")
    for k, path in (
        ("lock", "../policies_v1.json"),
        ("selection", "choices_v1.json"),
        ("owned", "owned_v1.json"),
    ):
        assert log[k] == sha((HERE / path).read_bytes())
        assert batch["choices" if k == "selection" else k] == log[k]
    assert log["meta"] == batch["meta"]
    for name, code in choices["code"].items():
        assert sha((HERE / name).read_bytes()) == code
    for rec in receipts:
        assert rec["records"] == receipts[0]["records"] and rec["complete"] == 24
        assert (
            choices["manifest"] == rec["manifest"]
            and rec["closed"]
            and not rec["pending"]
        )
    assert [r["mode"] for r in receipts] == ["invoke", "replay"]
    expected = {(k, "parent") for k in truth} | {
        (k, a) for k in choices["selection"] for a in ("candidate", "restored")
    }
    runs = {(r["name"], r["kind"]): r for r in log["streams"]}
    assert set(runs) == expected and len(runs) == len(log["streams"]) == 48
    same = 0
    for (k, label), item in runs.items():
        assert (
            item["bits"]
            <= item["purchases"]
            <= item["calls"]["order"]
            == item["requests"] + item["purchases"]
        )
        assert (
            item["calls"]["advance"] == item["purchases"]
            and item["program"] in log["artifacts"]
        )
        assert (
            item["max_error"] == 0
            and item["requests"] == 584
            and len(item["bytes"]) == 4
            and min(item["bytes"]) > 0
        )
        if label == "candidate":
            doc = batch["trajectories"][k]
            assert (
                item["J"] == doc["new"]["J"]
                and item["model"] == doc["states"]["candidate"]["state"]
            )
            assert item["model"] != runs[k, "parent"]["model"]
            assert doc["states"]["parent"] == doc["states"]["restored"]
            assert abs(doc["total"] - doc["content"] - doc["retargeting"]) < 1e-15
            same += int(item["delivery"] == runs[k, "parent"]["delivery"])
            plan = choices["selection"][k]["plans"]
        else:
            assert (
                item["J"] == truth[k]["flex"]["J"]
                and item["model"] == policies["rules"][k]["model"]
            )
            plan = policies["rules"][k]["plans"]
            if label == "restored":
                assert all(
                    item[f] == runs[k, "parent"][f]
                    for f in (
                        "delivery",
                        "program",
                        "tree",
                        "bytes",
                        "calls",
                        "credits",
                    )
                )
        assert item["tree"] == sha(
            (
                json.dumps(plan["flex"], sort_keys=True, separators=(",", ":")) + "\n"
            ).encode()
        )
    for a in ("S", "E"):
        differences = [
            batch["trajectories"][str(i) + "AH" + a]["total"] for i in (17, 71, 131)
        ]
        assert (
            abs(statistics.fmean(differences) - batch["comparison"][a]["gain"]) < 1e-13
        )
    counts = {
        k: sum(r[k] for r in runs.values())
        for k in ("requests", "purchases", "bits", "credits", "seconds")
    }
    counts["files"] = 4 * counts["requests"]
    counts["bytes"] = sum(sum(r["bytes"]) for r in runs.values())
    counts["entries_tested"] = sum(
        v["tested"] for a in log["artifacts"].values() for v in a["coverage"].values()
    )
    counts["candidate_unchanged_delivery"] = same
    assert counts["requests"] + counts["purchases"] == log["calls"]["credits"]
    return counts


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, allow_nan=False))
