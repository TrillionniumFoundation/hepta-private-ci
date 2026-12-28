"""Offline arithmetic replay of selected measurements. No deployment or network."""
from hashlib import sha256
from itertools import combinations
from math import ceil
from pathlib import Path
from statistics import median
import json
import re

HERE = Path(__file__).resolve().parent


def need(condition, label):
    if not condition:
        raise ValueError(label)


def read(name):
    return json.loads((HERE / name).read_bytes())


def check_disks(d):
    stats = []
    for host in d["pairs"]:
        need(len(host) == 24 and len(set(tuple(r[:3]) for r in host)) == 24, "pair coverage")
        for j, case, pos, rev, elapsed, pressure, out, rc, passed, size, digest in host:
            need(j in (0, 1) and case in range(3) and pos in range(4), "coordinates")
            need(rev == ((0, 1, 1, 0)[pos] ^ ((j + case) % 2)), "order")
            need(passed is (rc == 0) and elapsed > 0 and pressure >= 0 and out >= 0, "pair status")
            need(size > 0 and re.fullmatch("[0-9a-f]{64}", digest), "raw log pin")
        stats.append([[sum(row[8] for row in host if row[1] == i and row[3] == j)
                       for j in range(2)] for i in range(3)])
    need(stats == [[[2, 3], [3, 2], [0, 1]], [[4, 4], [4, 4], [4, 4]]], "paired disk")
    earlier = []
    for rows in [d["original_61"], *d["dedicated_62"]]:
        need(len(rows) == 12 and len({(r[1], r[2]) for r in rows}) == 12, "single run")
        earlier.append([sum(r[9] for r in rows if (r[3] == "tmpfs") == t) for t in [True, False]])
    need(earlier == [[3, 0], [3, 9], [3, 9]], "storage controls")
    return stats


def check_cohorts(pins):
    totals = []
    for sample, placement in zip(pins, [(9, 18, 36, 9), (7, 56, 7, 56)]):
        histogram = [0] * 7
        for mask in range(64):
            if all(mask & group for group in placement):
                histogram[mask.bit_count()] += 1
        need(sample["online_histograms"] == [histogram] * 3, "version permutations")
        need(sample["frames"] == 12 * sum(histogram), "observed chunk count")
        need(sample["attempts"] == 192, "availability denominator")
        totals.append(3 * sum(histogram))
    need(totals == [81, 147], "available combinations")
    return totals


def overlaps(windows):
    count = sum(max(a, c) < min(b, d) for (a, b), (c, d) in combinations(windows, 2))
    end = -1
    disjoint = 0
    for a, b in sorted(windows, key=lambda t: t[1]):
        if a >= end:
            end = b
            disjoint += 1
    return [len(windows), count, disjoint]



def check_clock(metadata):
    rows = read("clock-analysis.json")
    need(sha256((HERE / "clock-analysis.json").read_bytes()).hexdigest() == metadata["analysis_sha256"],
         "timing capture")
    results = {}
    for scenario in ("growth", "hot"):
        sample = rows[scenario]
        points = sample.pop("rows")
        need(sample == metadata["summaries"][scenario], "timing summary")
        need(len(points) == 20 and sample["confirmed"] == 80, "transactions")
        for h, row in enumerate(points, 1):
            need(row["h"] == h, "height")
            need(row["ack"] - row["start"] == row["intake_to_ack"], "ack")
            need(row["confirmed"] - row["start"] == row["intake_to_confirmation"], "confirmation")
            need(row["confirmed"] - row["ack"] == row["ack_to_confirmation"], "confirmation tail")
            low = row["verify"] + row["activate"] + row["transport_and_service"]
            high = row["intake_to_ack"] - row["sign"] - row["work"]
            need(low <= row["ready_to_ack"] <= high, "block ready to ack")
        for key, expected in sample["metrics_ns"].items():
            values = sorted(row[key] for row in points)
            need([values[0], median(values), values[ceil(len(values) * .95) - 1], values[-1]]
                 == expected, "quantile " + key)
        for key in ("ack", "confirmed"):
            windows = [(row["start"], row[key]) for row in points]
            need(overlaps(windows) == sample["overlap"][key], "temporal dependence")
        results[scenario] = sample["overlap"]["confirmed"]
    return results


def main():
    r = read("measurements.json")
    need(r["schema"] == 1 and r["production_activation"] is False, "scope")
    for name, expected in [("public_chain", 14), ("private_chain", 10)]:
        chain = r[name]
        need(len(chain) == expected, name)
        need(all(re.fullmatch("[0-9a-f]{40}", v) for row in chain for v in row[:3]), "Git IDs")
        need(all(a[0] == b[1] for a, b in zip(chain, chain[1:])), "parent chain")
    need(r["disk"]["pair_commits"] == [c[0] for c in r["public_chain"][6:8]], "builds")
    need(r["pacing"]["commit"] == r["public_chain"][-3][0], "pacing ref")
    need(r["route"]["commit"] == r["public_chain"][-1][0], "scoring ref")
    scope = r["gates"]
    need(not scope["closed_groups"] and not scope["independent_72h"], "gates")
    need([x["priority"] for x in scope["blockers"]] == [0]*8 + [1]*3 + [2], "priorities")
    need(all(not x["closed"] for x in scope["blockers"]), "production")
    records = r["records"]
    need({k for k, v in records.items() if v["exit"] != 0} ==
         {"s35joint", "s36sub", "s36aws"}, "retain non-successes")
    for n in ("s32pos", "s32posmem"):
        counts = [int(item.split()[0]) for item in
                  [row.split("ok. ")[1] for row in records[n]["lines"] if row.startswith("counts ")]]
        need(len(counts) == 19 and sum(counts) == 46, "interoperability")
    need("result refusal PASS HOLD_NO_GO 23 18 13" in records["s35bound"]["lines"], "qualification")
    log = r["bazel"]
    need(log["commit"] == r["private_chain"][-1][0] and log["schema"] == 28, "build identity")
    need(len(log["test_logs"]) == 9 and sum(t[2] for t in log["test_logs"]) == 376, "Bazel results")
    need(len(log["skipped"]) == 5 and all(t.endswith("-windows-cross") for t in log["skipped"]), "skips")
    route = r["route"]["receipt"]
    need(route["distinct_predictions"] * 3 == route["distinct_scores"] == 1626, "shape")
    need(route["score_sha256"][1] == route["score_sha256"][2] != route["score_sha256"][0],
         "retained scoring")
    need(len(r["route"]["disk_sha256"]) == 3 and len(set(r["route"]["disk_sha256"])) == 1, "replay")
    need(route["production_activation"] is False and route["correct_by_role"] ==
         [[100, 48], [132, 38]], "preserve regression")
    print(json.dumps(dict(
        paired_disk_passes=check_disks(r["disk"]),
        complete_masks_of_192=check_cohorts(r["schedule_pins"]),
        confirmation_overlap=check_clock(r["pacing"]),
        production=scope["production"], upgrade=scope["upgrade"]
    ), sort_keys=True))


if __name__ == "__main__":
    main()
