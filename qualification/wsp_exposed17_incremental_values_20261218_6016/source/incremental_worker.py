"""One exact affected-ancestor replay; no model or complete value recurrence."""
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import types

ROOT = Path(__file__).resolve().parent.parent
INPUT_SHA = "6b0f598ecd898b286580659e77ec6aef2e811e1d724ad60ad3fe5e837dc78522"
CORE_SHA = "b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"
LAWS = ("independent", "learned")
EXPECTED_SOURCES = {
    "source/incremental_worker.py", "source/incremental_io.py",
    "source/fixed_value_core.py", "source/limit_bootstrap.py", "launch_once.py"
}
COUNTS = {name: 0 for name in (
    "initial_input_hash_checks", "final_input_hash_checks",
    "source_hash_checks", "final_source_hash_checks",
    "archive_member_hash_checks", "worlds_decoded", "baseline_exact_values_decoded",
    "baseline_root_identity_comparisons", "policy_vectors_consumed",
    "old_policy_legal_action_checks", "new_policy_legal_action_checks",
    "policy_action_difference_checks", "changed_action_rows",
    "old_root_support_edge_visits", "new_policy_support_edge_visits",
    "new_policy_positive_support_edges", "ancestor_predecessor_visits",
    "incremental_law_cases", "incremental_state_backups", "terminal_backups",
    "continuation_backups", "outside_A_values_reused", "whole_reference_comparisons",
    "outside_A_reference_comparisons", "root_reference_comparisons",
    "old_root_disjoint_D_cases", "old_root_disjoint_D_value_checks",
    "reference_mismatches", "outside_A_reference_mismatches",
    "forbidden_full_DP_call_attempts", "forbidden_baseline_residual_call_attempts",
    "new_full_DP_calls", "old_baseline_residual_backups",
    "new_Actor", "new_model_forward", "new_head", "new_native",
    "new_backward", "new_optimizer", "new_policy_construction",
    "new_weight_edit", "new_worlds", "new_entropy"
)}


def checked_module(name, raw, path):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def root_closure(core, law, actions, root):
    seen, pending = {root}, [root]
    while pending:
        i = pending.pop()
        action = actions[i]
        if action in core.TERMINAL:
            continue
        for probability, child, _fee in law["edges"][i][action]:
            COUNTS["old_root_support_edge_visits"] += 1
            if probability > 0 and child not in seen:
                seen.add(child)
                pending.append(child)
    return frozenset(seen)


def affected_ancestors(core, law, actions, changed):
    predecessors = [[] for _ in actions]
    for i, action in enumerate(actions):
        if action in core.TERMINAL:
            continue
        for probability, child, _fee in law["edges"][i][action]:
            COUNTS["new_policy_support_edge_visits"] += 1
            if probability > 0:
                COUNTS["new_policy_positive_support_edges"] += 1
                predecessors[child].append(i)
    affected, pending = set(changed), list(changed)
    while pending:
        i = pending.pop()
        for parent in predecessors[i]:
            COUNTS["ancestor_predecessor_visits"] += 1
            if parent not in affected:
                affected.add(parent)
                pending.append(parent)
    return frozenset(affected)


def forbid_full_dp(*args, **kwargs):
    COUNTS["forbidden_full_DP_call_attempts"] += 1
    raise RuntimeError("complete evaluator is forbidden in this replay")


def forbid_baseline_residual(*args, **kwargs):
    COUNTS["forbidden_baseline_residual_call_attempts"] += 1
    raise RuntimeError("all-state baseline backup is forbidden in this replay")


def audit(protocol, u, source_bytes):
    need = u.need
    manifest_raw = u.read_fixed(ROOT / "INPUTS_FROZEN.json", 128 * 1024)
    need(u.sha(manifest_raw) == INPUT_SHA == protocol["input_manifest_sha256"],
         "frozen input manifest")
    manifest = u.load_json(manifest_raw)
    need(manifest["schema"] == "hepta.incremental17.inputs.v1" and
         manifest["all_inputs_previously_exposed"] is True, "exposed inputs only")
    files = manifest["files"]
    need(len(files) == 86 and sum(p["bytes"] for p in files) == 2500518 and
         len({p["path"] for p in files}) == 86, "complete fixed 86-file inventory")
    payloads, pins = {}, {}
    for pin in files:
        name = pin["path"]
        payloads[name] = u.read_fixed(u.relative(ROOT, name), 16 * 1024**2, pin)
        pins[name] = pin
        COUNTS["initial_input_hash_checks"] += 1
    need(u.sha(payloads["source/fixed_value_core.py"]) == CORE_SHA and
         payloads["source/fixed_value_core.py"] ==
         source_bytes["source/fixed_value_core.py"], "original core identity")
    core = checked_module("frozen_incremental_core",
                          source_bytes["source/fixed_value_core.py"],
                          ROOT / "source/fixed_value_core.py")
    core.evaluate = forbid_full_dp
    core.verify_baseline = forbid_baseline_residual
    groups = u.load_json(payloads["inputs/ALL_POLICIES_FROZEN.json"])
    need(groups["selection_after_values_forbidden"] is True and
         groups["new_value_DP_before_freeze"] == 0 and
         len(groups["evaluation_groups"]) == 22, "original policy freeze contract")
    frozen_groups = {g["evaluation_id"]: g for g in groups["evaluation_groups"]}
    need(len(frozen_groups) == 22, "unique original evaluation groups")
    worlds, cases = manifest["worlds"], manifest["cases"]
    need(len(worlds) == 17 and len(cases) == 22 and
         len({w["world"] for w in worlds}) == 17 and
         len({c["evaluation_id"] for c in cases}) == 22 and
         {c["evaluation_id"] for c in cases} == set(frozen_groups),
         "complete world/case domain")
    by_world = defaultdict(list)
    for case in cases:
        group = frozen_groups[case["evaluation_id"]]
        need(case["world"] == group["world"] and case["modes"] == group["modes"]
             and case["policy"]["sha256"] == group["policy_sha256"] ==
             group["policy_file"]["sha256"] and
             case["policy"]["bytes"] == group["policy_file"]["bytes"] and
             set(case["laws"]) == set(LAWS), "frozen case provenance")
        need(case["policy"] == pins[case["policy"]["path"]] and
             all(case["laws"][name] == pins[case["laws"][name]["path"]]
                 for name in LAWS), "case pins are original manifest entries")
        by_world[case["world"]].append(case)
    need(set(by_world) == {w["world"] for w in worlds}, "cases cover the 17 worlds")
    bit_cap = protocol["rational_bit_cap"]
    need(bit_cap == 32768, "fixed rational bit cap")
    computed, summaries = {}, []
    maximum_value_bits = 0
    for world in worlds:
        label, n, root = world["world"], world["states"], world["root"]
        need(type(n) is int and 0 < n <= 25000 and
             type(root) is int and 0 <= root < n, "world extent and root")
        need(world["archive"] == pins[world["archive"]["path"]], "original world pin")
        members = u.world_members(payloads[world["archive"]["path"]], COUNTS)
        data = u.load_json(u.gunzip(members["INPUTS.private.json.gz"]))
        observed = u.load_json(members["WORLD_RESULT.private.json"])
        need(len(data["states"]) == len(data["masks"]) == n and
             data["root"] == observed["root"] == root and observed["states"] == n
             and observed["signature_sha256"] == world["signature_sha256"],
             "original world identities")
        masks = data["masks"]
        saved_masks = u.npy_uint(members["FULL_FORWARD.private.npz"],
                                "legal_masks.npy", "|b1", (n, 6))
        need(saved_masks == tuple(int(x) for row in masks for x in row),
             "original saved masks equal graph masks")
        old_actions = u.npy_uint(members["FULL_FORWARD.private.npz"],
                                 "matched_bp4_f32__actions.npy", "|u1", (n,))
        for i, action in enumerate(old_actions):
            need(0 <= action < 6 and masks[i][action] is True, "legal original BP4")
            COUNTS["old_policy_legal_action_checks"] += 1
        table = u.load_json(u.gunzip(members["EXACT_VALUE_TABLE.private.json.gz"]))
        need(table["schema"] == "interned-exact-fraction-values-v1" and
             table["encoding"] == "[hex signed numerator, hex positive denominator]"
             and 0 < len(table["table"]) <= 10 * n, "original exact-value table")
        laws, baseline_values, old_closures = {}, {}, {}
        for name in LAWS:
            laws[name] = core.prepare_law(data["raw_laws"][name],
                                         data["states"], masks, COUNTS)
            ids = u.npy_uint(members["EXACT_VALUE_INDICES.private.npz"],
                             "matched_bp4_f32__" + name + ".npy", "<u4", (n,))
            need(all(index < len(table["table"]) for index in ids), "intern indices")
            cache = {}
            for index in set(ids):
                pair = table["table"][index]
                need(type(pair) is list and len(pair) == 2, "original hex pair")
                cache[index] = u.exact_pair(pair[0], pair[1], 16, bit_cap)
            old_values = tuple(cache[index] for index in ids)
            COUNTS["baseline_exact_values_decoded"] += n
            saved_root = observed["arms"]["matched_bp4_f32"]["laws"][name]["root_value_exact"]
            need(len(saved_root) == 2 and old_values[root] ==
                 u.exact_pair(saved_root[0], saved_root[1], 16, bit_cap),
                 "original BP4 root identity")
            COUNTS["baseline_root_identity_comparisons"] += 1
            baseline_values[name] = old_values
            old_closures[name] = root_closure(core, laws[name], old_actions, root)
        for case in by_world[label]:
            raw_actions = payloads[case["policy"]["path"]]
            need(len(raw_actions) == n and u.sha(raw_actions) == case["policy"]["sha256"],
                 "complete frozen new policy")
            new_actions = tuple(raw_actions)
            for i, action in enumerate(new_actions):
                need(0 <= action < 6 and masks[i][action] is True, "legal frozen policy")
                COUNTS["new_policy_legal_action_checks"] += 1
            changed = frozenset(i for i, (a, b) in
                                enumerate(zip(old_actions, new_actions)) if a != b)
            COUNTS["policy_vectors_consumed"] += 1
            COUNTS["policy_action_difference_checks"] += n
            COUNTS["changed_action_rows"] += len(changed)
            for name in LAWS:
                law, old_values = laws[name], baseline_values[name]
                affected = affected_ancestors(core, law, new_actions, changed)
                old_root_unchanged = not bool(changed & old_closures[name])
                if old_root_unchanged:
                    need(root not in affected, "structural old-root closure theorem")
                    COUNTS["old_root_disjoint_D_cases"] += 1
                values = list(old_values)
                for i in sorted(affected, reverse=True):
                    value = core._row(law, new_actions, i, values)
                    need(type(value) is Fraction and
                         max(value.numerator.bit_length(),
                             value.denominator.bit_length()) <= bit_cap,
                         "bounded exact incremental value")
                    maximum_value_bits = max(maximum_value_bits,
                                             value.numerator.bit_length(),
                                             value.denominator.bit_length())
                    values[i] = value
                    COUNTS["incremental_state_backups"] += 1
                    COUNTS["terminal_backups" if new_actions[i] in core.TERMINAL
                           else "continuation_backups"] += 1
                    need(COUNTS["incremental_state_backups"] <= 19160,
                         "fixed maximal affected-state update budget")
                COUNTS["incremental_law_cases"] += 1
                COUNTS["outside_A_values_reused"] += n - len(affected)
                if old_root_unchanged:
                    need(values[root] == old_values[root], "exact unchanged root")
                    COUNTS["old_root_disjoint_D_value_checks"] += 1
                key = (case["evaluation_id"], name)
                summary = {
                    "evaluation_id": case["evaluation_id"], "world": label,
                    "law": name, "states": n, "root": root, "modes": case["modes"],
                    "old_policy_sha256": u.sha(bytes(old_actions)),
                    "new_policy_sha256": case["policy"]["sha256"],
                    "D": sorted(changed), "A": sorted(affected),
                    "D_intersect_old_root_closure": sorted(changed & old_closures[name]),
                    "old_root_closure_size": len(old_closures[name]),
                    "old_root_closure_sha256": u.sha(u.canonical(sorted(old_closures[name]))),
                    "old_root_unchanged_by_closure": old_root_unchanged,
                    "old_value_digest": u.value_vector_digest(old_values),
                    "reconstructed_value_digest": u.value_vector_digest(values),
                    "old_root_value": u.fraction_object(old_values[root]),
                    "incremental_root_value": u.fraction_object(values[root]),
                    "affected_values": [
                        {"state": i, **u.fraction_object(values[i])} for i in sorted(affected)
                    ],
                }
                need(key not in computed, "unique incremental law case")
                computed[key] = (tuple(values), old_values, affected, root)
                summaries.append(summary)
        COUNTS["worlds_decoded"] += 1
    need(COUNTS["worlds_decoded"] == 17 and COUNTS["policy_vectors_consumed"] == 22
         and len(computed) == COUNTS["incremental_law_cases"] == 44
         and sum(len(x[0]) for x in computed.values()) == 19160,
         "complete predeclared incremental extent")
    freeze = u.write_once(ROOT / "output/COMPUTED_BEFORE_REFERENCE.json", {
        "schema": "hepta.incremental17.computed-before-reference.v1",
        "input_manifest_sha256": INPUT_SHA,
        "new_reference_values_decoded_before_freeze": 0,
        "maximum_incremental_value_integer_bits": maximum_value_bits,
        "counts_at_freeze": dict(COUNTS), "cases": summaries,
    })
    first_mismatches = []
    for case in cases:
        for name in LAWS:
            reference = u.load_json(u.gunzip(payloads[case["laws"][name]["path"]]))
            values, old_values, affected, root = computed[(case["evaluation_id"], name)]
            need(reference["world"] == case["world"] and reference["law"] == name and
                 reference["policy_sha256"] == case["policy"]["sha256"] and
                 reference["encoding"] == "full ordered exact decimal rational pairs"
                 and len(reference["values"]) == len(values), "saved reference identity")
            for i, pair in enumerate(reference["values"]):
                need(type(pair) is dict and set(pair) == {"numerator", "denominator"},
                     "original reference exact-pair schema")
                target = u.exact_pair(pair["numerator"], pair["denominator"], 10, bit_cap)
                COUNTS["whole_reference_comparisons"] += 1
                if values[i] != target:
                    COUNTS["reference_mismatches"] += 1
                    if len(first_mismatches) < 64:
                        first_mismatches.append({
                            "evaluation_id": case["evaluation_id"], "law": name,
                            "state": i, "incremental": u.fraction_object(values[i]),
                            "saved": pair, "inside_A": i in affected,
                        })
                if i not in affected:
                    COUNTS["outside_A_reference_comparisons"] += 1
                    if target != old_values[i]:
                        COUNTS["outside_A_reference_mismatches"] += 1
                if i == root:
                    COUNTS["root_reference_comparisons"] += 1
    need(COUNTS["whole_reference_comparisons"] == 19160 and
         COUNTS["root_reference_comparisons"] == 44, "complete reference comparison")
    for pin in files:
        u.read_fixed(u.relative(ROOT, pin["path"]), 16 * 1024**2, pin)
        COUNTS["final_input_hash_checks"] += 1
    need(u.sha(u.read_fixed(ROOT / "INPUTS_FROZEN.json", 128 * 1024)) == INPUT_SHA,
         "unchanged input manifest")
    for pin in protocol["sources"]:
        u.read_fixed(u.relative(ROOT, pin["path"]), 64 * 1024, pin)
        COUNTS["final_source_hash_checks"] += 1
    return {
        "passed": COUNTS["reference_mismatches"] == 0 and
                  COUNTS["outside_A_reference_mismatches"] == 0,
        "computed_before_reference": freeze,
        "all_inputs_previously_exposed": True,
        "quality_or_promotion_claim": False,
        "native_value_execution_claim": False,
        "full_baseline_DP_repeated": False,
        "full_candidate_DP_repeated": False,
        "maximum_incremental_value_integer_bits": maximum_value_bits,
        "first_mismatches": first_mismatches,
        "logical_full_update_count_for_comparison_only": 19160,
        "avoided_value_backups": 19160 - COUNTS["incremental_state_backups"],
        "speedup_measured_against_timed_full_DP": False,
        "cases": [{k: v for k, v in row.items() if k != "affected_values"}
                  for row in summaries],
    }


def main():
    began, cpu = time.monotonic(), time.process_time()
    result, utility = None, None
    try:
        if len(sys.argv) != 3:
            raise ValueError("exact protocol path and SHA arguments required")
        protocol_path = Path(sys.argv[1]).resolve()
        if protocol_path != ROOT / "PROTOCOL_FROZEN.json":
            raise ValueError("fixed final protocol path")
        raw = protocol_path.read_bytes()
        if len(raw) > 64 * 1024 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
            raise ValueError("frozen protocol SHA")
        protocol = json.loads(raw)
        pins = {p["path"]: p for p in protocol["sources"]}
        if set(pins) != EXPECTED_SOURCES or len(protocol["sources"]) != len(pins):
            raise ValueError("exact five-source inventory")
        first = pins["source/incremental_io.py"]
        raw_io = (ROOT / first["path"]).read_bytes()
        if len(raw_io) != first["bytes"] or hashlib.sha256(raw_io).hexdigest() != first["sha256"]:
            raise ValueError("byte-pinned decoder")
        utility = checked_module("frozen_incremental_io", raw_io, ROOT / first["path"])
        source_bytes = {}
        for pin in protocol["sources"]:
            source_bytes[pin["path"]] = utility.read_fixed(
                utility.relative(ROOT, pin["path"]), 64 * 1024, pin)
            COUNTS["source_hash_checks"] += 1
        utility.need(protocol["schema"] == "hepta.incremental17.protocol.v1" and
                     protocol["expected_reference_values"] == 19160,
                     "fixed protocol schema/count")
        utility.write_once(ROOT / "output/WORKER_INTENT.json", {
            "schema": "hepta.incremental17.worker-intent.v1",
            "protocol_sha256": sys.argv[2], "pid": os.getpid(),
            "new_science_before_this_intent": 0,
        })
        result = audit(protocol, utility, source_bytes)
        result["status"] = "PASSED_EXACT_INCREMENTAL_EQUIVALENCE" if result["passed"] \
            else "FAILED_EXACT_REFERENCE_COMPARISON"
    except BaseException as error:
        result = {"passed": False, "status": "FAILED",
                  "error_type": type(error).__name__, "error": str(error),
                  "traceback": traceback.format_exc()}
    result.update({
        "schema": "hepta.incremental17.result.v1",
        "counts": dict(COUNTS), "CPU_seconds": time.process_time() - cpu,
        "wall_seconds": time.monotonic() - began,
        "maxrss_bytes_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "affinity": sorted(os.sched_getaffinity(0)),
        "resource_limits": {
            "CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "AS": list(resource.getrlimit(resource.RLIMIT_AS)),
            "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        },
        "python": {"executable": sys.executable, "version": sys.version},
    })
    if utility is None:
        raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        with (ROOT / "output/RESULT.json").open("xb") as stream:
            stream.write(raw)
    else:
        utility.write_once(ROOT / "output/RESULT.json", result)
    print(json.dumps({"status": result["status"], "passed": result["passed"],
                      "counts": COUNTS, "CPU_seconds": result["CPU_seconds"],
                      "wall_seconds": result["wall_seconds"]}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
