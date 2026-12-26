"""Audit actual sealed Hepta outcomes; expected payoff is not nonlinear NDU."""
import argparse
import csv
from fractions import Fraction
import gzip
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from hepta_cohort_metrics import compare_paired


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def load_json(root, relative, provenance):
    raw = (root / relative).read_bytes()
    provenance[relative] = pin(raw)
    return json.loads(raw)


def signature(public):
    # Same semantic fields as the pinned original schedule_signature.
    value = {k: v for k, v in public.items() if k not in ("id", "packets", "packet_sha256")}
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode()).hexdigest()


def audit_phase(root, phase, count, excluded, provenance):
    worlds = load_json(root, phase + "/worlds.json", provenance)
    receipt = load_json(root, phase + "/sampling.json", provenance)
    tape = (root / phase / "entropy.bin").read_bytes()
    provenance[phase + "/entropy.bin"] = pin(tape)
    need(pin(tape) == receipt["entropy"], phase + ": entropy identity")
    need(len(worlds) == count, phase + ": complete world count")
    need(receipt["frozen_exclusion_within_phase"] is True, "fixed phase exclusions required")
    need(receipt["independent_128bit_seed_per_proposal"] is True, "independent proposal seeds required")
    need(receipt["history_count"] == len(excluded), phase + ": exclusion count")
    ids, keys, hashes = set(), set(), []
    for index, row in enumerate(worlds):
        need(row["world_index"] == index, phase + ": world order")
        need(row["world_id"] == row["public"]["id"], phase + ": public identity")
        need(row["world_id"] not in ids, phase + ": duplicate metadata ID")
        ids.add(row["world_id"])
        digest = signature(row["public"])
        need(digest == row["signature_sha256"] and digest not in excluded, phase + ": semantic exclusion")
        hashes.append(digest)
        keys.add((row["block"], row["split"], row["slot"], digest))
    accepted = set()
    for row in receipt["proposals"]:
        need(row["accepted"] == (row["signature_sha256"] not in excluded), phase + ": rejection rule drift")
        if row["accepted"]:
            accepted.add((row["block"], row["split"], row["slot"], row["signature_sha256"]))
    need(keys == accepted, phase + ": accepted ledger mismatch")
    need(Counter(r["split"] for r in worlds) == {"iid": count // 2, "ood": count // 2}, "balanced domains")
    need(receipt["peer_duplicates_retained"] == count - len(set(hashes)), "peer duplicate count")
    return worlds, set(hashes)


def checked_records(rows, worlds, arms):
    world_map = {row["world_id"]: row for row in worlds}
    panel, baseline = {}, {}
    for row in rows:
        key = row["law"], row["arm"], row["world_id"]
        need(key not in panel, "duplicate law/arm/world outcome")
        need(row["law"] in ("learned", "independent") and row["arm"] in arms, "undeclared law or arm")
        need(row["world_id"] in world_map, "unknown confirmation world")
        world = world_map[row["world_id"]]
        need(row["split"] == world["split"] and row["reporting_group"] == world["block"], "world metadata drift")
        need(row["block_id"] == row["world_id"], "bootstrap unit must be the independently sampled world")
        need(row["value_is_return_component_not_full_nonlinear_NDU"] is True, "payoff/NDU distinction required")
        for field in ("baseline_valid", "candidate_valid"):
            need(type(row[field]) is bool, "Boolean validity required")
        for field in ("baseline_return", "candidate_return"):
            need(type(row[field]) in (int, float) and math.isfinite(row[field]), "finite observed payoff required")
        base_key = row["law"], row["world_id"]
        base = row["baseline_valid"], row["baseline_return"]
        need(base_key not in baseline or baseline[base_key] == base, "baseline differs across candidates")
        baseline[base_key] = base
        panel[key] = row
    expected = {(law, arm, world) for law in ("learned", "independent") for arm in arms for world in world_map}
    need(set(panel) == expected, "incomplete paired confirmation panel")
    return panel


def component_report(rows, draws, seed):
    report = compare_paired(rows, bootstrap_draws=draws, seed=seed)
    report["schema"] = "hepta.wsp.fixed_base_expected_payoff.v1"
    for old, new in (("global_ndu", "global_expected_payoff"),
                     ("base_valid_ndu", "base_valid_expected_payoff"),
                     ("base_invalid_ndu", "base_invalid_expected_payoff"),
                     ("ndu_decomposition", "payoff_decomposition")):
        report[new] = report.pop(old)
    report.pop("ndu_policy")
    report["scalar"] = "per-world expected canonical terminal payoff minus complete path fees"
    report["validity_scope"] = "complete finite root-PMF evaluation; task completion probability remains a separate metric"
    report["production_NDU_claimed"] = False
    report["uncertainty_scope"] = "diagnostic world-sampling interval, fixed checkpoint and editor; unadjusted for multiple comparisons"
    return report


def analyze(root, history_path, draws=2000, seed=20261222):
    provenance = {}
    status = load_json(root, "summary.json", provenance)
    need(status["status"] == "completed", "incomplete experiments cannot produce quality conclusions")
    protocol = load_json(root, "FROZEN_PROTOCOL.json", provenance)
    quality = load_json(root, "quality_summary.json", provenance)
    candidates = load_json(root, "CANDIDATES_FROZEN_BEFORE_CONFIRMATION.json", provenance)
    sealed = load_json(root, "ALL_ACTIONS_SEALED_BEFORE_EVALUATION.json", provenance)
    need(candidates["confirmation_data_generated"] is False and sealed["law_graphs_computed"] == 0,
         "candidate and action sealing order required")
    for name, expected in candidates["bodies"].items():
        relative = "candidates/" + name + ".f64le"
        raw = (root / relative).read_bytes()
        need(pin(raw) == expected, "candidate body differs from frozen identity")
        provenance[relative] = pin(raw)
    need(quality["production_NDU_claimed"] is False and quality["automatic_promotion"] is False,
         "bounded scientific interpretation required")
    history = history_path.read_bytes()
    need(pin(history)["sha256"] == protocol["input_pins"]["history6032.sha256.bin"], "historical mirror pin")
    need(len(history) == 6032 * 32, "complete history mirror")
    history_set = {history[i:i+32].hex() for i in range(0, len(history), 32)}
    need(len(history_set) == 6032, "unique historical signatures")
    provenance["external_history_mirror"] = pin(history)
    dev, dev_hashes = audit_phase(root, "development", 64, history_set, provenance)
    worlds, confirm_hashes = audit_phase(root, "confirmation", 128, history_set | dev_hashes, provenance)
    need({r["world_id"] for r in sealed["worlds"]} == {r["world_id"] for r in worlds}, "sealed world coverage")
    raw = (root / "cohort_rows.jsonl.gz").read_bytes()
    provenance["cohort_rows.jsonl.gz"] = pin(raw)
    rows = [json.loads(line) for line in gzip.decompress(raw).decode().splitlines() if line.strip()]
    arms = sorted(set(quality["arms"]) - {"parent"})
    need(set(quality["arms"]) == set(protocol["arms"]), "frozen arm list drift")
    panel = checked_records(rows, worlds, arms)
    reports, table, crosschecks = {}, [], []
    for law in ("learned", "independent"):
        for split in ("iid", "ood"):
            selected = [r for r in worlds if r["split"] == split]
            for candidate, base in [(arm, "parent") for arm in arms] + [("lp49", "adam49")]:
                paired = []
                for world in selected:
                    row = panel[law, candidate, world["world_id"]]
                    other = row if base == "parent" else panel[law, base, world["world_id"]]
                    paired.append({"sample_id": row["world_id"], "block_id": row["block_id"],
                        "base": {"valid": other["baseline_valid" if base == "parent" else "candidate_valid"],
                                 "ndu": other["baseline_return" if base == "parent" else "candidate_return"]},
                        "candidate": {"valid": row["candidate_valid"], "ndu": row["candidate_return"]}})
                result = component_report(paired, draws, seed)
                name = f"{law}/{split}/{candidate}_vs_{base}"
                result.update(law=law, split=split, candidate=candidate, baseline=base,
                              baseline_validity_reference=base, data_role="confirmation")
                reports[name] = result
                stats = result["global_expected_payoff"]
                ci = stats["ci95"] or [None, None]
                table.append({"law": law, "split": split, "candidate": candidate, "baseline": base,
                    "worlds": result["n"], "independent_blocks": stats["n_blocks"],
                    "baseline_mean": stats["base_mean"], "candidate_mean": stats["candidate_mean"],
                    "mean_payoff_gain": stats["mean"], "ci95_low": ci[0], "ci95_high": ci[1],
                    "base_valid_worlds": result["base_valid_expected_payoff"]["n"],
                    "base_invalid_worlds": result["base_invalid_expected_payoff"]["n"]})
                expected = quality["groups"][law][split]["arms"][candidate]
                interval = expected["vs_parent" if base == "parent" else "vs_adam49"]["mean_delta_interval"]
                low, high = (float(Fraction(x)) for x in interval)
                distance = max(low - stats["mean"], stats["mean"] - high, 0.0)
                need(distance < 1e-12, "payoff mean disagrees with independent directed-mixture result")
                crosschecks.append(distance)
    report = {"schema": "hepta.wsp.actual_confirmation_payoff_review.v1", "provenance": provenance,
        "experiment_status": "completed", "actual_checkpoint_evidence": True,
        "official_paper_model_quality_reproduction": False, "production_NDU_claimed": False,
        "worlds": len(worlds), "development_worlds": len(dev), "historical_signatures": len(history_set),
        "development_confirmation_semantic_overlap": len(dev_hashes & confirm_hashes),
        "confirmation_history_overlap": len(confirm_hashes & history_set),
        "unique_confirmation_signatures": len(confirm_hashes),
        "sampling_target": "original generator conditional on exclusion of fixed historical and development signatures",
        "ood_scope": "OOD relative to original E6 training; present development data also contain this domain",
        "scalar_scope": "expected payoff component only; pooled nonlinear CVaR is evaluated separately",
        "validity_scope": "input evaluator validity, not a fabricated answer-format or task-completion label",
        "model_forwards": 0, "optimizer_steps": 0, "candidate_changes": 0,
        "max_mean_crosscheck_float_discrepancy": max(crosschecks),
        "diagnostic_intervals_only": True, "automatic_promotion": False, "panels": reports}
    return report, table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_directory", type=Path)
    parser.add_argument("--history-mirror", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    args = parser.parse_args()
    report, table = analyze(args.evidence_directory, args.history_mirror)
    args.output_directory.mkdir(parents=True, exist_ok=True)
    (args.output_directory / "actual_confirmation_cohorts.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    with (args.output_directory / "actual_confirmation_cohorts.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    print(json.dumps({"worlds": report["worlds"], "paired_comparisons": len(table),
        "semantic_overlap": report["development_confirmation_semantic_overlap"],
        "primary_lp_vs_adam": [r for r in table if r["baseline"] == "adam49"]}))


if __name__ == "__main__":
    main()
