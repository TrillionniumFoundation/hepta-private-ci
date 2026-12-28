"""Recheck the selected arithmetic and source bindings, offline, with no external packages."""
import ast
import hashlib
import itertools
import json
import re
from fractions import Fraction
from pathlib import Path

DIR = Path(__file__).resolve().parent


def require(ok, name):
    if not ok:
        raise ValueError(name)


def sources(data):
    previous = data["confirmation"]["sources"]["consumer_source_label_by_dep_info"]
    for tip, parent, tree, rows in data["public"]:
        require(parent == previous, "public ancestry")
        for oid in [tip, tree, *(h for _, h in rows)]:
            require(re.fullmatch("[a-f0-9]{40}", oid), "object syntax")
        previous = tip
    locks = data["locks"]
    require(locks["chain"] == data["public"][0][0], "consumer revision")
    require(len(locks["git_blobs"]) == 3, "pin and lock files")
    for path, _, new, size, occurrences in locks["git_blobs"]:
        line = next(r for r in locks["fixed"] if r.startswith("row " + path + " "))
        require(line.split()[3:5] == [new, str(size)], "generated blob")
        require(occurrences in (2, 6), "pin counts")
    meta = [row.split() for row in locks["metadata"] if row.startswith("return ")]
    require(len(meta) == 2 and all(x[2] == "0" for x in meta)
            and meta[0][-2:] == meta[1][-2:], "metadata locked replay")
    for stage in ("bazel1", "bazel2"):
        group = locks[stage]
        cases = [int(x) for x in re.findall(r"(\d+) passed;", "\n".join(group))]
        require(len(cases) == 9 and sum(cases) == 376, "Linux Bazel counts")
        require([r.split()[2] for r in group if r.startswith("result ")] == ["1", "0"],
                "keep joint failure distinct")
    require(len([r for r in locks["lib"] if r.startswith("artifact lib")]) == 4,
            "native libraries")


def consensus(data):
    c = data["confirmation"]
    require(c["submissions"] + c["queries"] == c["native_processes_excluding_pilot"] == 226,
            "native process count")
    for key, rec in c["runs"].items():
        mixed = data["mixtures"][key]
        p = rec["cases"]["prefix"]
        require(p["distinct_tip_transaction_pairs"] == mixed["confirmed"] + mixed["deferred"] == 1320,
                "observed pairs")
        require(len(set(map(tuple, p["projected_pairs_now_returned"]))) * 4
                == mixed["held_by_depth"] == p["depth_gate_only_rows"] == 48, "deferred by depth")
        require(p["confirmed_pairs"] == mixed["confirmed"] == 840, "confirmed")
        require(rec["independent_submit_matching_states"] == 26, "submit control")
        require(rec["differing_terminal_file_offsets_zero_based"] == [27, 95], "database bytes")
    require(not c["production_activation"] and c["unknown_parameters_unchanged"] == 18
            and c["open_obligations_unchanged"] == 13, "no qualification")


def models(data):
    h = data["selection"]["history190"]
    rows = h["composed_vs_base_files"]["by_cluster"]
    require(len(rows) == 26 and [sum(c) for c in zip(*rows)] == [190, 83, 36, 17, 54], "paired rows")
    require(all(sum(r[1:]) == r[0] for r in rows), "file counts")
    m = h["composed_vs_best_observed_single"]
    require((m["composed_correct"], m["single_correct"], m["gap"]) == (119, 125, -6),
            "best reference")
    require(not m["best_file_outcomes_observed"], "unobserved pairing")
    # Condition on the four documented common misses from the original hard router.
    feasible = [(wins, wins + 6, 65 - wins) for wins in range(66) if 65 - wins >= 4]
    require(len(feasible) == 62 and max(125 + w for w, _, _ in feasible) == 186, "oracle bound")
    cost = m["cost"]
    ratio = Fraction(m["composed_correct"] * cost["single_expert_macs"],
                     m["single_correct"] * cost["composed_macs"])
    require(ratio == Fraction(cost["composed_to_single_correct_per_mac"]) == Fraction(119, 375),
            "MAC-normalized ratio")
    require(all(Fraction(125 + k, 190 + 2*k) < Fraction(125, 190)
                for k in range(1, 191)), "positive substitutions")
    require(data["selection"]["decision"] == data["cost"]["decision"] == "NO_UPDATE", "hold")


def retention(data):
    saved = data["retention"]
    records = [{} for _ in range(3)]
    for row in saved["attempts"]:
        if not row.startswith("part "):
            continue
        _, i, role, exit_code, digest, events = row.split(" ", 5)
        require(re.fullmatch("[a-f0-9]{64}", digest), "log digest")
        require(role not in records[int(i)], "distinct phase")
        records[int(i)][role] = (int(exit_code), ast.literal_eval(events))
    for group, phases in zip([126, 127, 117], records):
        require([phases[x][0] for x in ("cold", "resume", "readback")] == [101, 0, 0], "phase exits")
        cold = phases["cold"][1]["COLD"]
        require(cold["elapsed_ns"] >= 10**10 and cold["expired"] and not cold["output"]
                and not cold["ok"], "preserve expired cold attempt")
        follow = phases["resume"][1]
        require(follow["PREFIX"]["groups"] == follow["DONE"]["reused"] == group, "durable progress")
        require(follow["DONE"]["changes"] == (128 - group) * 24, "suffix accounting")
        require(follow["RESUME"]["ok"] and not follow["RESUME"]["expired"], "new request")
        back = phases["readback"][1]["READBACK"]
        require(back["funding"] == 128 * 6 and back["bytes"] == 1440802, "closed plan")
    require(len(saved["wire"]) == 3 and len({x.split()[-1] for x in saved["wire"]}) == 1,
            "identical plan files")
    rows = [r.split() for r in saved["diagnostic"] if r.startswith("test ")]
    for name, passes in (("archive", 8), ("discovery", 7)):
        sub = [r for r in rows if r[1].startswith(name)]
        require(len(sub) == 8 and sum(r[2] == "0" for r in sub) == passes, name)


def distribution(data):
    plans = {"A": [5, 5, 18, 40], "B": [5, 6, 24, 40], "C": [21, 21, 42, 42]}
    masks = [sum(g) for n in range(4) for g in itertools.combinations([3, 12, 48], n)]
    for name, item in data["domains"].items():
        require(item["attempted"] == 192 and item["successful"] + item["unavailable"] == 192,
                "all choices")
        require(item["successful"] * 4 == item["frames"], "four frames")
        require(item["independent_domains"] == 0 and not item["production"], "local fixture")
        hits = item["full_domain_mask_version_hits"]
        require(sum(sum(hits[str(i)]) for i in masks) == item["domain_successes"], "domain count")
        if name in plans:
            layout = plans[name]
            works = [all(m & x for x in layout) for m in range(64)]
            require(3 * sum(works) == item["successful"], "host counts")
            require(all(hits[str(m)] == [works[m]] * 3 for m in masks), "domain coverage")
    c, old = (data["domains"][x] for x in ("C", "legacy"))
    require(c["total_payload_stored_all_versions"] == old["total_payload_stored_all_versions"],
            "storage equality")
    require([old["full_domains_by_live_count"][1], c["full_domains_by_live_count"][1]] == [3, 9],
            "single surviving domain")
    cases = data["rs46"]
    require(cases["first"][0].startswith("case disk 101 "), "first timeout")
    matches = [line.split(" ", 2)[-1] for line in cases["repeat"] if line.startswith("summary ")]
    require(len(matches) == 4 and matches[:2] == matches[2:], "score transport")


def settlements(data):
    payment = data["payments"]
    require(len(payment["per_path"]) == 7, "path count")
    for item in payment["per_path"]:
        require(sum(item["net"]) + item["total_fee"] == 0, "dispositions")
        require(item["total_fee"] + 1000 * item["height"] == item["pending"], "pre-maturity supply")
    for o in payment["run_profiles"].values():
        require((o["rows"], o["tests"], o["transitions"]) == (152, 6, 124), "raw denominator")


def main():
    raw = (DIR / "observations.json").read_bytes()
    data = json.loads(raw)
    require(data["schema"] == 2, "schema")
    for reader in (sources, consensus, models, retention, distribution, settlements):
        reader(data)
    blocks = data["gates"]["blockers"]
    require(len(blocks) == 12 and sum(b["priority"] == 0 for b in blocks) == 8
            and not any(b["closed"] for b in blocks), "production status")
    print("PASS", hashlib.sha256(raw).hexdigest(), "HOLD_NO_GO", "NO_UPDATE")


if __name__ == "__main__":
    main()
