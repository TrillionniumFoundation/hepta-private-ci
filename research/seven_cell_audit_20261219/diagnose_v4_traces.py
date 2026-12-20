"""Describe every saved v4 gate decision without training or rescoring a model.

Usage: python diagnose_v4_traces.py --archive original.tar.xz --output result.json
The archive and both original file manifests are verified before analysis.
Gate arrays are recorded scalar NLL scores, not independently recomputed labels.
Each arm/round has its own source and candidate pair; comparisons across arm
trajectories are descriptive and do not identify causes of held-out differences.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import tarfile


ARCHIVE_SHA = "c1a43c76665c1046b6e10d3639e18ad60916347e553b4dc9c581cd19fa9fe30b"
PREFIX = "evidence/joint_continual/"
PROTOCOL = "source/research/seven_cell_audit_20261219/joint_continual_protocol.json"
POLICY = "source/scripts/hepta_cells/joint_continual_study.py"
SEEDS = list(range(2026121921, 2026121929))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_archive(path):
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == ARCHIVE_SHA,
                "archive SHA differs from the fixed original")
    hashes, saved, names = {}, {}, set()
    keep = {"source/SOURCE_MANIFEST.json", "evidence/MANIFEST.json", PROTOCOL,
            PREFIX + "PROTOCOL.json", PREFIX + "RESULT.json"}
    with tarfile.open(path, "r|xz") as archive:
        for member in archive:
            name = str(PurePosixPath(member.name))
            require(not PurePosixPath(name).is_absolute()
                    and ".." not in PurePosixPath(name).parts and name not in names,
                    "unsafe or duplicate archive path")
            names.add(name)
            if member.isdir():
                continue
            require(member.isfile(), "unexpected nonregular archive member")
            retain = name in keep or name.endswith("/TRAINING_TRACE.json")
            digest, size, content = hashlib.sha256(), 0, bytearray()
            with archive.extractfile(member) as stream:
                while block := stream.read(1048576):
                    size += len(block)
                    digest.update(block)
                    if retain:
                        content.extend(block)
            require(size == member.size, "short archive member")
            hashes[name] = digest.hexdigest()
            if retain:
                saved[name] = json.loads(content)
    source = saved["source/SOURCE_MANIFEST.json"]
    evidence = saved["evidence/MANIFEST.json"]
    require(len(source["files"]) == 75 and len(evidence) == 2797,
            "original manifest coverage differs")
    for name, digest in source["files"].items():
        require(hashes.get("source/" + name) == digest, "source SHA differs: " + name)
    for name, digest in evidence.items():
        require(hashes.get(name) == digest, "evidence SHA differs: " + name)
    require({n for n in hashes if n.startswith("source/")}
            == {"source/" + n for n in source["files"]}
            | {"source/SOURCE_MANIFEST.json"}, "unlisted source file")
    require({n for n in hashes if n.startswith("evidence/")}
            == set(evidence) | {"evidence/MANIFEST.json"}, "unlisted evidence file")
    return saved, hashes, source


def replay(gate, old, anchor, arm, order, protocol):
    def accepts(source, target):
        return (gate[target] <= gate[source] - protocol["minimum_gate_improvement"]
                and old[target] <= anchor + protocol["old_task_tolerance_nll"])

    if arm == "joint":
        return ([0, 1] if accepts(0, 3) else []), []
    selected, state, attempts = [], 0, []
    for component in order:
        target = state | (1 << component)
        accepted = accepts(state, target)
        attempts.append(accepted)
        if accepted:
            selected.append(component)
            state = target
    return selected, attempts


def describe_round(event, arm, seed, rho, batch, anchor, protocol):
    value = event["evaluation"]
    gate, old = value["gate"], value["old"]["nll"]
    current = value["current_task"]["nll"]
    require(len(gate) == len(old) == len(current) == 4
            and all(math.isfinite(x) for x in gate + old + current + [anchor]),
            "four finite recorded combinations required")
    order = [0, 1] if (seed + rho + batch) % 2 == 0 else [1, 0]
    require(value["arm"] == arm and value["anchor"] == anchor
            and value["released_batch"] == batch
            and value["tick"] == batch + protocol["feedback_delay_batches"]
            and value["order"] == order, "round identity/order differs")
    require(all(math.isclose(gate[i], (old[i] + current[i]) / 2,
                             rel_tol=0, abs_tol=1e-14) for i in range(4)),
            "recorded gate does not equal its recorded two-panel mean")
    selected, attempts = replay(gate, old, anchor, arm, order, protocol)
    require(selected == value["selected"], "recorded policy decision differs")
    chosen = sum(1 << i for i in selected)
    epsilon = protocol["minimum_gate_improvement"]
    limit = anchor + protocol["old_task_tolerance_nll"]
    feasible = [0] + [i for i in (1, 2, 3)
                      if gate[i] <= gate[0] - epsilon and old[i] <= limit]
    require(chosen in feasible, "selected mask outside finite hold/update set")
    best = min(feasible, key=lambda i: (gate[i], i))
    regret = gate[chosen] - gate[best]
    require(regret >= 0, "negative finite-set gate regret")
    singles = [i for i in (1, 2) if i in feasible]
    missed_single = (arm == "joint" and any(
        gate[i] <= gate[chosen] - epsilon for i in singles))
    missed_both = (arm == "sequential" and not attempts[0] and chosen != 3
                   and 3 in feasible and gate[3] <= gate[chosen] - epsilon)
    pure_synergy = (missed_both and 1 not in feasible and 2 not in feasible)
    return dict(seed=seed, correlation_index=rho, arm=arm, round=batch,
                chosen=chosen, best=best, feasible=feasible, regret=regret,
                positive_regret=regret > 0, actionable_regret=regret >= epsilon,
                source_guard_violation=old[0] > limit,
                joint_missed_better_single=missed_single,
                joint_hold_with_feasible_single=arm == "joint" and chosen == 0
                and bool(singles),
                joint_both_with_better_single=missed_single and chosen == 3,
                sequential_missed_better_both=missed_both,
                sequential_pure_synergy=bool(pure_synergy))


FLAGS = ["positive_regret", "actionable_regret", "source_guard_violation",
         "joint_missed_better_single", "joint_hold_with_feasible_single",
         "joint_both_with_better_single", "sequential_missed_better_both",
         "sequential_pure_synergy"]


def summarize(rows):
    require(bool(rows), "empty diagnostic group")
    values = [row["regret"] for row in rows]
    return dict(rounds=len(rows), gate_regret_sum_nll=math.fsum(values),
                gate_regret_mean_nll=math.fsum(values) / len(rows),
                gate_regret_max_nll=max(values),
                chosen_mask_counts={str(i): sum(r["chosen"] == i for r in rows)
                                    for i in range(4)},
                minimum_mask_counts={str(i): sum(r["best"] == i for r in rows)
                                     for i in range(4)},
                **{key: sum(bool(row[key]) for row in rows) for key in FLAGS})


def diagnose(saved, hashes, source):
    metadata = saved[PREFIX + "PROTOCOL.json"]
    protocol = saved[PROTOCOL]
    require(metadata["protocol"] == protocol
            and metadata["protocol_sha256"] == hashes[PROTOCOL]
            and metadata["partition"] == "confirmation" and metadata["smoke"] is False
            and metadata["seeds"] == protocol["confirmation_seeds"] == SEEDS
            and metadata["correlation_indices"] == [0, 1, 2],
            "fixed full confirmation partition differs")
    expected = {(seed, rho): PREFIX + f"{seed}-{rho}/TRAINING_TRACE.json"
                for seed in SEEDS for rho in range(3)}
    require({name for name in saved if name.endswith("/TRAINING_TRACE.json")}
            == set(expected.values()), "complete 24-case trace set required")
    count = (len(protocol["phases"]) * protocol["batches_per_phase"]
             - protocol["feedback_delay_batches"])
    rows = []
    for (seed, rho), name in expected.items():
        trace = saved[name]
        require(trace["seed"] == seed
                and trace["correlation"] == protocol["correlations"][rho]
                and set(trace["arms"]) == {"frozen", "joint", "sequential"},
                "trace case identity differs")
        require(not trace["arms"]["frozen"]["events"], "frozen arm unexpectedly adapts")
        for arm in ("joint", "sequential"):
            events = trace["arms"][arm]["events"]
            require(len(events) == count, "released-round count differs")
            rows.extend(describe_round(event, arm, seed, rho, batch,
                                       trace["old_anchor"], protocol)
                        for batch, event in enumerate(events))
    overall = {arm: summarize([r for r in rows if r["arm"] == arm])
               for arm in ("joint", "sequential")}
    summaries = []
    columns = ["seed", "correlation_index", "joint_mean_regret_nll",
               "joint_missed_better_single", "joint_hold_with_feasible_single",
               "sequential_mean_regret_nll", "sequential_missed_better_both",
               "sequential_pure_synergy"]
    for seed, rho in expected:
        a = {arm: summarize([r for r in rows if r["seed"] == seed
                             and r["correlation_index"] == rho and r["arm"] == arm])
             for arm in overall}
        summaries.append([seed, rho, a["joint"]["gate_regret_mean_nll"],
                          a["joint"]["joint_missed_better_single"],
                          a["joint"]["joint_hold_with_feasible_single"],
                          a["sequential"]["gate_regret_mean_nll"],
                          a["sequential"]["sequential_missed_better_both"],
                          a["sequential"]["sequential_pure_synergy"]])
    seed_rows = []
    for seed in SEEDS:
        a = {arm: summarize([r for r in rows if r["seed"] == seed and r["arm"] == arm])
             for arm in overall}
        seed_rows.append([seed, a["joint"]["gate_regret_mean_nll"],
                          a["joint"]["joint_missed_better_single"],
                          a["joint"]["joint_hold_with_feasible_single"],
                          a["sequential"]["gate_regret_mean_nll"],
                          a["sequential"]["sequential_missed_better_both"],
                          a["sequential"]["sequential_pure_synergy"]])
    return dict(
        schema="hepta.joint-continual-v1-gate-diagnostic.v1",
        status="DESCRIPTIVE_SAVED_TRACE_ONLY", archive_sha256=ARCHIVE_SHA,
        source_base_commit_label=source["base_commit"],
        source_manifest_sha256=hashes["source/SOURCE_MANIFEST.json"],
        policy_source_sha256=hashes[POLICY], protocol_sha256=hashes[PROTOCOL],
        verified_source_files=75, verified_evidence_files=2797,
        coverage=dict(cases=24, seeds=SEEDS, correlation_indices=[0, 1, 2],
                      adapting_arms=["joint", "sequential"],
                      rounds_per_case_arm=count, total_rounds=len(rows)),
        frozen_thresholds=dict(minimum_gate_improvement=protocol["minimum_gate_improvement"],
                               old_task_tolerance_nll=protocol["old_task_tolerance_nll"]),
        mask_order={"0": "source MEM + source PRED (00)",
                    "1": "candidate MEM + source PRED (10)",
                    "2": "source MEM + candidate PRED (01)",
                    "3": "candidate MEM + candidate PRED (11)"},
        definitions=dict(
            feasible="00 hold plus nonzero masks with G(mask)<=G(00)-epsilon and old(mask)<=anchor+tolerance; source-guard violations are counted separately",
            minimum="minimum recorded G over that finite set; exact ties choose the lower integer mask",
            regret="recorded G(actual selected mask) minus that finite-set minimum, raw NLL",
            joint_missed_better_single="a feasible 10 or 01 beats the actual 00/11 selection by at least frozen epsilon",
            sequential_missed_better_both="first attempted singleton was rejected, 11 is feasible, and 11 beats the actual selected mask by at least frozen epsilon",
            sequential_pure_synergy="subset of missed 11 rounds where neither singleton is feasible from 00",
            aggregation="all rounds retained; seed rows average all three correlations, each with the same ten released rounds"),
        policy_replay_mismatches=0, overall=overall,
        seed_columns=[column for column in columns if column != "correlation_index"],
        seed_rows=seed_rows,
        case_columns=columns, case_rows=summaries,
        trace_sha256={f"{seed}-{rho}": hashes[name]
                      for (seed, rho), name in expected.items()},
        limits=[
            "Training/gate inputs and labels were not retained; recorded scalar gate scores are not independently rescored here.",
            "No fitting, model inference, new labels, threshold change, seed selection, or new confirmation evaluation is performed.",
            "Each finite comparison uses one arm/round's existing source and candidates; different arms generally have different trajectories.",
            "These counts cannot causally explain the held-out arm difference or predict an enumeration arm's full trajectory.",
            "Frozen has no candidate-round gate table and is not assigned a fabricated gate regret.",
            "NLL is raw and unbounded; this is descriptive, with no confidence bound, significance, population-risk, RSI, or total-physical-cost claim.",
        ], inferential_claims=False, training_performed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = diagnose(*load_archive(args.archive))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        stream.write("{\n")
        for index, (key, value) in enumerate(result.items()):
            if index:
                stream.write(",\n")
            stream.write("  " + json.dumps(key) + ": ")
            if key in ("case_rows", "seed_rows"):
                stream.write("[\n    " + ",\n    ".join(
                    json.dumps(row, allow_nan=False) for row in value) + "\n  ]")
            else:
                stream.write(json.dumps(value, indent=2, allow_nan=False)
                             .replace("\n", "\n  "))
        stream.write("\n}\n")
    print(json.dumps({"status": result["status"], "coverage": result["coverage"],
                      "overall": result["overall"]}, allow_nan=False))


if __name__ == "__main__":
    main()
