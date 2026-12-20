"""Independent stored-record arithmetic audit; no model, worker or codec execution."""

from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import struct
import time
import traceback


ROOT = Path(__file__).resolve().parent
RUN = ROOT / "originals/run_01"
ASSETS = Path("/workspace/scratch/3179aefbacba/recovered_evidence/actor_budget_boundary_v1_assets")
MODES = ("text", "image", "audio", "video")
MARGIN = F(1, 1 << 32)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def fraction(value):
    if isinstance(value, dict):
        return F(int(value["numerator"]), int(value["denominator"]))
    return F(*map(int, value))


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def read(path):
    return json.loads(path.read_bytes())


def bounds(interval):
    return tuple(fraction(interval["ce_interval"][key]) for key in ("lower", "upper"))


def counts_from_words(phex):
    values = struct.unpack("<5f", bytes.fromhex(phex))
    need(all(math.isfinite(v) and v > 0 for v in values), "positive finite recorded F32 probabilities")
    weights = list(map(F.from_float, values))
    quotas = [11 * p / sum(weights) for p in weights]
    floors = [q.numerator // q.denominator for q in quotas]
    remaining = 11 - sum(floors)
    order = sorted(range(5), key=lambda i: (-(quotas[i] - floors[i]), i))
    counts = [1 + floors[i] + int(i in order[:remaining]) for i in range(5)]
    need(sum(counts) == 16 and min(counts) >= 1, "complete Hamilton count law")
    return counts


def path_mass(tree, nodes):
    result = []
    for leaf in tree["leaves"]:
        path = leaf["path"]
        if path == ["STOP"]:
            value = 64 * nodes[0][4]
        else:
            action, sign = path[:2]
            need(action in range(4) and sign in (-1, 1), "recorded first branch")
            child = nodes[1 + 2 * action + int(sign == 1)]
            if len(path) == 3:
                need(path[2] == "STOP", "canonical depth-one stop")
                value = 2 * nodes[0][action] * child[4]
            else:
                need(len(path) == 4 and path[2] in range(4) and path[3] in (-1, 1), "depth-two branch")
                value = nodes[0][action] * child[path[2]]
        result.append(value)
    need(len(result) == 73 and sum(result) == 1024, "complete canonical probability mass")
    return result


def floor_differences(trees, masses, floor):
    result = []
    for context, tree in enumerate(trees):
        threshold = floor["rows"][context]
        need(threshold["video_id"] == tree["video_id"], "floor context identity")
        qualities = [fraction(p["quality"]) for p in tree["payloads"]]
        for mode in range(4):
            quality = sum(count * qualities[leaf["payload_ids"][mode]] for count, leaf in
                          zip(masses[73 * context:73 * (context + 1)], tree["leaves"], strict=True)) / 1024
            result.append(quality - fraction(threshold["policy_law_quality_floor"][mode]))
    return result


def load_and_bind(report):
    collection = read(ROOT / "COLLECTION.json")
    for name, pin in collection["files"].items():
        raw = (ROOT / "originals" / name).read_bytes()
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "all recovered original identities")
    plan = read(ROOT.parent / "DESKTOP_PLAN.json")
    contract = read(ROOT / "originals/science/INPUT_CONTRACT.json")
    for name, pin in contract["assets"].items():
        raw = (ASSETS / name).read_bytes()
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "original pinned input bytes")
    for name, pin in plan["source_files"].items():
        raw = (ROOT / "originals/science" / name).read_bytes()
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "nine original science sources")
    need((ROOT / "originals/operation.original.py").read_bytes() == (ROOT.parent / "desktop_ops.py").read_bytes()
         and (ROOT / "originals/deployment_plan.original.json").read_bytes()
         == (ROOT.parent / "DESKTOP_PLAN.json").read_bytes(), "actual operator and plan bytes")
    execution = read(ROOT / "originals/EXECUTION_RESULT.json")
    need(execution["complete"] is True and execution["child_exit_code"] == 0
         and execution["source_and_input_postcheck_passed"] is True
         and execution["scientific_manifest_verified"] is True
         and execution["child_inherits_supervised_process_group"] is True
         and execution["new_cgroup_pids_after_child"] == [], "normal complete operational admission")
    result, selection = read(RUN / "RESULT.json"), read(RUN / "selection.json")
    need(result == execution["child_result"] == read(ROOT / "DIRECT_RESULT.json"), "same reported result")
    need(result["complete"] is True and result["decision"] == "HOLD" and result["exit_code"] == 0
         and result["nominal_slots_completed"] == 1920 and not result["accepted_new_checkpoint"], "actual HOLD")
    need(selection["selected"] == selection["baseline"] and selection["changed_coordinates"] == []
         and not selection["evaluation_used"] and not selection["selected_but_not_yet_admitted"], "no selected edit")
    raw = (ASSETS / "checkpoint/current.f32le").read_bytes()
    for name in ("selected_unaccepted.f32le", "retained_checkpoint.f32le"):
        need((RUN / name).read_bytes() == raw, "HOLD preserves every original checkpoint word")
    need(result["retained_functional_model"]["identity_sha256"] == contract["current_functional"]
         and result["fresh_work"] == {"actual_tree_count": 0, "canonical_tree_payloads_saved": 0}
         and not result["fresh_full_model_admission_passed"], "truthful no-new-model result")
    manifest = read(RUN / "ARTIFACT_MANIFEST.json")
    actual = {str(p.relative_to(RUN)): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
              for p in RUN.rglob("*") if p.is_file() and p.name != "ARTIFACT_MANIFEST.json"}
    need(manifest["complete"] is True and actual == {name: {key: pin[key] for key in ("bytes", "sha256")}
                                                   for name, pin in manifest["files"].items()}, "complete science manifest")
    report.update(archive_members_reverified=82, input_assets_reverified=212, science_sources_reverified=9,
                  retained_checkpoint_sha256=sha(raw), retained_functional_identity=contract["current_functional"],
                  producer_runtime=result["runtime"], producer_wall_seconds=result["wall_seconds"],
                  producer_cpu_seconds=result["cpu_seconds"], producer_peak_rss_bytes=result["peak_rss_bytes"])
    return contract, result, selection


def audit(report):
    contract, result, selection = load_and_bind(report)
    trees = [read(ASSETS / f"train/current/tree_{i:02d}.json") for i in range(8)]
    floors = read(ASSETS / "train/floors.json")
    baseline = selection["baseline"]
    need([t["video_id"] for t in trees] == contract["train_ids"], "fixed training context order")
    need(baseline["counts"] == [leaf["count"] for tree in trees for leaf in tree["leaves"]]
         and baseline["node_policy_f32le_hex"]
         == "".join(node["policy_f32_hex"] for tree in trees for node in tree["policy_nodes"]),
         "baseline is the original pinned law and all 72 F32 policies")
    initial = bytes.fromhex(baseline["policy_f32le_hex"])
    need(len(initial) == 460, "actual 115-word actor")
    base_hash = sha(canonical(baseline["counts"]))
    base_lower, base_upper = bounds(baseline["interval"])
    base_diff = floor_differences(trees, baseline["counts"], floors)
    need(all(v >= 0 for v in base_diff), "incumbent satisfies original floors")
    rows = [json.loads(line) for path in sorted(RUN.glob("candidates_*.jsonl"))
            for line in path.read_text().splitlines()]
    need([r["index"] for r in rows] == list(range(1920)), "all ordered nominal slots exactly once")
    laws, seen, cases = {}, {initial: None}, []
    statuses, categories = Counter(), Counter()
    matrix = Counter()
    conflicts = defaultdict(list)
    coordinate_totals = defaultdict(Counter)
    expected_nodes = 0
    for row in rows:
        i = row["index"]
        need((row["context"], row["node"], row["action"], row["side"], row["neighbor"])
             == (i // 240, (i % 240) // 30 + 1, (i % 30) // 6,
                 ("left", "right")[(i % 6) // 3], ("nearest", "lower", "upper")[i % 3]), "frozen slot ordering")
        coordinate = row["coordinate"]
        need(coordinate == (17, 39, 61, 83, 105)[row["action"]]
             and row["old_f32le_hex"] == initial[4 * coordinate:4 * coordinate + 4].hex(), "fixed one-word family")
        statuses[row["status"]] += 1
        word = bytes.fromhex(row["new_f32le_hex"]) if "new_f32le_hex" in row else None
        if word is not None:
            value = struct.unpack("<f", word)[0]
            proposed = initial[:4 * coordinate] + word + initial[4 * coordinate + 4:]
        if row["status"] == "duplicate_policy":
            need(word is not None and proposed in seen and seen[proposed] == row["first_slot"], "dedup provenance")
            continue
        if row["status"] != "evaluated":
            continue
        need(word is not None and math.isfinite(value) and abs(value) <= 4 and proposed not in seen,
             "unique finite admitted parameter proposal")
        seen[proposed] = i
        phex, nodes = row["node_policy_f32le_hex"], row["node_counts"]
        need(len(phex) == 2880 and len(nodes) == 72, "complete saved 72-node actor forward")
        masses = []
        for context, tree in enumerate(trees):
            for j in range(9):
                index = 9 * context + j
                need(counts_from_words(phex[40 * index:40 * (index + 1)]) == nodes[index], "independent Hamilton replay")
                expected_nodes += 1
            need(nodes[9 * context] == baseline["node_counts"][9 * context]
                 and phex[360 * context:360 * context + 40]
                 == baseline["node_policy_f32le_hex"][360 * context:360 * context + 40], "root words and counts unchanged")
            masses.extend(path_mass(tree, nodes[9 * context:9 * (context + 1)]))
        key = sha(canonical(masses))
        need(key == row["all_584_leaf_counts_sha256"], "independent all-leaf law identity")
        lower, upper = bounds(row["interval"])
        gap = lower - base_upper
        strict = gap > MARGIN
        need(fraction(row["versus_incumbent"]["new_minus_old_quantized_ce_lower"]) == gap
             and fraction(row["versus_incumbent"]["unquantized_ce_gain_lower"]) == gap - MARGIN
             and row["versus_incumbent"]["strictly_accepted"] == strict, "exact CE gate arithmetic")
        if key not in laws:
            differences = floor_differences(trees, masses, floors)
            laws[key] = {"law_sha256": key, "leaf_counts": masses, "floor_differences": list(map(pair, differences)),
                         "interval": row["interval"], "slot_indices": [], "coordinates": [],
                         "strict_ce_gate": strict, "floor_gate": all(v >= 0 for v in differences),
                         "same_as_baseline_law": key == base_hash,
                         "ce_delta_interval": {"lower": pair(gap), "upper": pair(upper - base_lower)}}
        law = laws[key]
        need(law["interval"] == row["interval"] and law["floor_differences"] == row["floor_differences"]
             and law["floor_gate"] == row["floor_passed"], "independent original 32-floor arithmetic")
        floor_pass, same = law["floor_gate"], law["same_as_baseline_law"]
        need(not row["selected_at_this_slot"] and not (strict and floor_pass), "correct HOLD selection")
        law["slot_indices"].append(i)
        law["coordinates"].append(coordinate)
        label = "both" if strict and floor_pass else "ce_only" if strict else (
            "same_law" if same else "floor_only_different_law" if floor_pass else "neither")
        categories[label] += 1
        matrix[f"ce_{int(strict)}_floor_{int(floor_pass)}"] += 1
        coordinate_totals[str(coordinate)][label] += 1
        failures = []
        for j, delta in enumerate(map(fraction, row["floor_differences"])):
            if delta < 0:
                label = f"{contract['train_ids'][j // 4]}:{MODES[j % 4]}"
                conflicts[label].append((i, key, delta, strict))
                failures.append({"video_id": contract["train_ids"][j // 4], "modality": MODES[j % 4],
                                 "difference": pair(delta)})
        cases.append({"slot": i, "coordinate": coordinate, "new_f32le_hex": row["new_f32le_hex"],
                      "new_parameter": value, "law_sha256": key, "strict_ce_gate": strict,
                      "floor_gate": floor_pass, "same_law": same,
                      "ce_delta_lower": pair(gap), "ce_delta_lower_display": float(gap), "failed_floors": failures})
    need(len(cases) == result["unique_candidates_evaluated"] == 170 and len(laws) == 16,
         "complete unique candidates and laws")
    need(result["helper_work"]["actor_node_calls"] == 72 * (len(cases) + 4) == 12528
         and result["proposal_activation_probes"] == 64, "actual recorded forward accounting")
    rewards = [leaf["reward_q32_raw"] for tree in trees for leaf in tree["leaves"]]
    with localcontext() as ctx:
        ctx.prec = 110
        atom = {q: (-Decimal(q) / Decimal(1 << 32)).exp() for q in set(rewards)}
        for law in laws.values():
            need(sum(law["leaf_counts"]) == 8192, "pooled candidate mass")
            value = -(sum(Decimal(k) * atom[q] for k, q in zip(law["leaf_counts"], rewards, strict=True)) / 8192).ln()
            lower, upper = bounds(law["interval"])
            need(Decimal(lower.numerator) / lower.denominator <= value <= Decimal(upper.numerator) / upper.denominator,
                 "independent 110-digit direct CE numerical cross-check")
            law["ce_decimal_numerical_crosscheck"] = str(value)
            law["coordinates"] = sorted(set(law["coordinates"]))
    floor_summary = [{"context_modality": name, "candidate_failures": len(items),
                      "distinct_failed_laws": len({r[1] for r in items}),
                      "ce_improving_candidate_failures": sum(r[3] for r in items),
                      "minimum_difference": pair(min(r[2] for r in items)),
                      "minimum_difference_display": float(min(r[2] for r in items))}
                     for name, items in sorted(conflicts.items())]
    report.update(complete=True, decision="HOLD", source_identities_verified=True,
                  nominal_slot_status_counts=dict(statuses), unique_candidate_count=len(cases),
                  distinct_law_count=len(laws), disjoint_candidate_categories=dict(categories),
                  ce_floor_matrix=dict(matrix), by_parameter_coordinate=dict(coordinate_totals),
                  independent_allocator_nodes=expected_nodes, original_floor_failures=floor_summary,
                  numerical_ce_crosscheck={"decimal_precision": 110, "laws": len(laws),
                      "new_rigorous_interval_proof_claimed": False},
                  baseline_ce_interval=baseline["interval"]["ce_interval"], baseline_ce_display=float(base_lower),
                  best_ce_candidate=max(cases, key=lambda row: fraction(row["ce_delta_lower"])),
                  all_candidates_passed_both=0, root_policy_unchanged=True,
                  scientific_code_or_media_executed=False, new_model_forwards=0,
                  candidate_family_changed=False, thresholds_changed=False,
                  producer_actor_calls=12528, producer_additional_activation_probes=64,
                  full_generation_invocations=0, unexecuted_full_admission_not_claimed=True)
    for name, value in (("CANDIDATE_ATTRIBUTION.json", {"schema": "hepta.actor-boundary.candidate-attribution.v1", "rows": cases}),
                        ("LAW_ATTRIBUTION.json", {"schema": "hepta.actor-boundary.law-attribution.v1", "laws": list(laws.values())})):
        with (ROOT / name).open("xb") as stream:
            stream.write(canonical(value))


def main():
    start = time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    report = {"schema": "hepta.actor-budget-boundary.independent-record-audit.v1", "complete": False,
              "auditor_sha256": sha(Path(__file__).read_bytes())}
    code = 1
    try:
        audit(report)
        code = 0
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        report.update(exit_code=code, audit_wall_seconds=time.monotonic() - start,
                      audit_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        with (ROOT / "POST_AUDIT.json").open("x") as stream:
            stream.write(json.dumps(report, sort_keys=True, indent=2) + "\n")
        print(json.dumps(report, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
