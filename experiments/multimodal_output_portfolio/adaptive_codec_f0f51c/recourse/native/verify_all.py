"""Cross-check HIA runs, cryptographic identities of the ordered payload digests and MAC counters."""

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EMIT = 64 * 393
REFINE = 265 * 96 + 96 * 64 + 64 * 5 + 72 * 64 + EMIT
BEGIN = REFINE + 8 * 5


def load(name):
    return json.loads((HERE / name).read_bytes())


def digest(name):
    return hashlib.sha256((HERE / name).read_bytes()).hexdigest()


def link(pairs, record):
    if any(digest(path) != record[key] for key, path in pairs.items()):
        raise ValueError("source mismatch")


def verify():
    main = load("live_v1.json")
    groups = load("grouped_live_v1.json")
    post = load("../revision/live_revision_v1.json")
    link(
        {
            "runner": "run_delivery.py",
            "build": "build_v1.json",
            "statistic": "../final_v1.json",
            "lock": "../lock_v1.json",
        },
        main,
    )
    link(
        {
            "score": "../cohort/final_public_v1.json",
            "cohort": "../cohort/lock_public_v1.json",
        },
        groups,
    )
    link({k: k for k in groups["code"]}, groups["code"])
    link(
        {
            "build": "build_v1.json",
            "primary": "../lock_v1.json",
            "training": "../revision/train_revision_v1.json",
            "scores": "../revision/final_revision_v1.json",
        },
        post,
    )
    link({k: "../revision/" + k for k in post["files"]}, post["files"])
    for mode, c in post["programs"].items():
        if c["source"] != digest("../revision/" + mode + ".hia") or any(
            v["tested"] != 65536 for v in c["coverage"].values()
        ):
            raise ValueError("incomplete HIA")
    for seed in (17, 71, 131):
        name = "hepta-" + str(seed) + "-E-"
        nominal = main["runs"][name + "flex"]["digest"]
        if (
            nominal != main["runs"][name + "commit"]["digest"]
            or nominal != post["runs"][name + "public-reuse"]["digest"]
        ):
            raise ValueError("seal mismatch")
    totals = {}
    for name, item, num in (
        ("main", main, 9),
        ("groups", groups, 6),
        ("revisions", post, 6),
    ):
        if len(item["runs"]) != num:
            raise ValueError("number of trials")
        block = {k: 0 for k in ("requests", "files", "macs", "bits", "purchases")}
        for row in item["runs"].values():
            if row.get("max_error", row.get("max_quality_error")) != 0:
                raise ValueError("nonzero quality discrepancy")
            a = row.get("actions", row.get("calls"))
            buys = row["purchases"] if a is None else a["advance"]
            if (
                row["requests"] != 2714
                or row["files"] != 10856
                or row["macs"] != (BEGIN + EMIT) * 2714 + REFINE * buys
            ):
                raise ValueError("invalid counts")
            if a is not None and (
                a["order"] != 2714 + buys
                or any(
                    t["tested"] != 65536 for t in row["program"]["coverage"].values()
                )
            ):
                raise ValueError("wrong calls")
            for k in block:
                block[k] += buys if k == "purchases" else row[k]
        totals[name] = block
    totals["total"] = {
        k: sum(row[k] for row in totals.values()) for k in totals["main"]
    }
    return totals


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, indent=2))
