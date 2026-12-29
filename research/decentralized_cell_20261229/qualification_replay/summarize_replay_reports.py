#!/usr/bin/env python3
"""Summarize frozen replay reports; does not generate worlds or rerun qualification."""
from __future__ import annotations
import argparse
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--collected", type=Path, default=Path(__file__).resolve().parent / "collected")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "REPLAY_REPORT_SUMMARY.json")
    args = parser.parse_args()
    review = args.collected / "review"
    read = lambda name: json.loads((review / name).read_bytes())
    cloud = read("CLOUD_REPLAY_REVIEW.json")
    index = read("observations/WITNESS_INDEX.json")
    summary = read("intervals/INTERVAL_SUMMARY.json")
    comparison = read("observations/REFERENCE_COMPARISON.json")
    manifest = read("MANIFEST.json")
    release = read("RELEASE_CONFIRMATION.json")
    archive = read("ARCHIVE_MEMBERS.json")
    failures: list[str] = []
    def require(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)
    grid = {(s, c) for s in range(29122026, 29122050) for c in ("factor_cues", "opaque_pair_cues")}
    actual = {(r["seed"], r["context"]) for r in index["candidates"]}
    require(actual == grid and len(index["candidates"]) == 48, "candidate grid")
    require(comparison["exact"] and not comparison["mismatches"], "reference comparison")
    require(comparison["rows"] == 576 and comparison["candidates"] == 48, "reference counts")
    require(summary["precision"] == 80 and summary["threshold"] == "960", "numeric contract")
    require(summary["all_checks_certified"] and not summary["failures"], "interval summary")
    require(release["state"] == "COLLECTED" and release["phase"] == "released"
            and release["effect_status"] == "confirmed", "release record")
    require(archive["member_count"] == 160 and len(archive["members"]) == 160, "archive members")
    require(len(manifest["retained_files"]) == 159, "manifest files")
    require(set(manifest["retained_files"]) | {"MANIFEST.json"} ==
            {a["path"] for a in archive["members"]}, "archive member set")
    verified_local_reports = []
    for name, expected in manifest["retained_files"].items():
        p = review / name
        if p.is_file():
            b = p.read_bytes()
            require(len(b) == expected["bytes"] and digest(b) == expected["sha256"],
                    "archived report bytes: " + name)
            verified_local_reports.append(name)
    decisions = []
    variants: dict[str, dict] = {name: {"prior_margins": [], "crossing_excesses": [],
        "certifies_original": 0, "certifies_replay": 0, "ambiguous_prefixes": 0,
        "resolved_float_differences": 0} for name in summary["variants"]}
    for row in index["candidates"]:
        c = read(f"intervals/{row['context']}-{row['seed']}.json")
        require(c["all_checks_certified"], f"candidate {row['context']} {row['seed']}")
        require(c["gain_reconstructed_bit_exact"] and c["float_evidence_digest_matches"]
                and not c["float_mask_different_prefixes"]
                and not c["observed_gain_mean_differences"], "reconstruction " + row["file"])
        accepted = row["decision"]["accepted"]
        first = row["decision"]["first_all_crossing"]
        decisions.append({"seed": row["seed"], "context": row["context"], "accepted": accepted,
                          "first_all_crossing": first, "samples": row["samples"],
                          "qualification_seen_count": row["qualification_seen_count"]})
        for name, v in c["variants"].items():
            a = variants[name]
            a["certifies_original"] += int(v["certifies_original"])
            a["certifies_replay"] += int(v["certifies_replay"])
            a["ambiguous_prefixes"] += len(v["ambiguous_prefixes"])
            a["resolved_float_differences"] += len(v["resolved_float_differences"])
            require(v["original_first"] == first and v["replay_first"] == first
                    and v["first_certified_joint_crossing"] == first
                    and v["first_possible_joint_crossing"] == first,
                    "first crossing " + row["file"] + " " + name)
            require(v["required_non_crossing_prefixes"] ==
                    v["certified_required_non_crossing_prefixes"], "prior prefixes " + row["file"])
            require(accepted == (first is not None), "acceptance/crossing consistency")
            a["prior_margins"].append(Decimal(v["minimum_certified_blocking_margin"]))
            if first is not None:
                crossing = [x for x in v["critical_or_ambiguous_or_different_prefixes"]
                            if x["prefix"] == first]
                require(len(crossing) == 1, "crossing witness")
                with localcontext() as ctx:
                    ctx.prec = 110
                    a["crossing_excesses"].append(min(
                        Decimal(b[0]) - Decimal(960) for b in crossing[0]["bounds"].values()))
    for name, a in variants.items():
        a["minimum_prior_non_crossing_margin"] = str(min(a.pop("prior_margins")))
        a["minimum_original_crossing_lower_excess"] = str(min(a.pop("crossing_excesses")))
        expected = cloud["variant_aggregate"][name]
        for key in ("minimum_prior_non_crossing_margin", "minimum_original_crossing_lower_excess"):
            require(Decimal(a[key]) == Decimal(expected[key]), "aggregate margin " + name + " " + key)
        for key in ("certifies_original", "certifies_replay", "ambiguous_prefixes", "resolved_float_differences"):
            require(a[key] == expected[key], "aggregate count " + name + " " + key)
    counts = {}
    for context in ("factor_cues", "opaque_pair_cues"):
        chosen = [d for d in decisions if d["context"] == context]
        counts[context] = {"candidates": len(chosen), "accepted": sum(d["accepted"] for d in chosen),
                           "rejected": sum(not d["accepted"] for d in chosen)}
    result = {
        "schema": "hepta.replay-report-summary.v1",
        "request_id": cloud["request_id"],
        "scope": "Post-run report cross-check only; no rerun, new world, new alpha or adoption",
        "all_report_checks_passed": not failures,
        "failures": failures,
        "archive": cloud["artifact"],
        "archive_member_count": archive["member_count"],
        "archived_files": len(manifest["retained_files"]),
        "exact_archived_reports_verified_locally": verified_local_reports,
        "full_archive_verification_source": "CLOUD_REPLAY_REVIEW.json remote archive audit",
        "candidate_counts": counts,
        "observed_gain_entries": 48 * 8192 * 4,
        "reference_comparison": comparison,
        "variants": variants,
        "binary64_stake_minus_rational": summary["stake_binary64_minus_rational"],
        "decisions": decisions,
        "release_confirmation": release,
        "new_worlds": 0, "new_alpha": 0, "adoption_changed": False,
        "original_history_recovered": False,
        "physical_loss_certified": False,
        "reported_cloud_charge": cloud["reported_cloud_charge"],
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"output": str(args.output), "sha256": digest(args.output.read_bytes()),
                      "all_report_checks_passed": not failures, "failures": failures,
                      "candidate_counts": counts}, ensure_ascii=False))
    return 0 if not failures else 1

if __name__ == "__main__":
    raise SystemExit(main())

