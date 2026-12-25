"""One bounded reduction of the six old failures. No model/AD/LP/exp/log/scoring calls."""
import json
import sys
from diagnosis_math import Arithmetic, need
from diagnosis_layouts import INVENTORY, LAYOUTS, REF_INVENTORY, REF_LAYOUTS, LEAF_MACS, integers
from diagnosis_reference import Reference
from diagnosis_rows import row, prefixes
from diagnosis_reduce import Trial
from diagnosis_io import Runtime, CAPS, LIMITS

TRIALS = ((8207, 0), (9301, 0), (8207, 3), (8207, 5), (7103, 6), (8207, 7))

ALLOCATION_PLAN = dict(version="reuse_saved_exact_values_v2_r2", constant_MAC_values=320,
    bound_kind="componentwise_conservative_upper_bound",
    reference_initialization_per_seed=202000, reference_seeds=3,
    per_trial=dict(step=800, initializer=60, finish=200), trials=6,
    per_pair=dict(row=23000, prefixes=1100, prediction=600, baseline_bridge=3900, reducer_at_most=40),
    pairs=3072, fraction_operation_cap=100000000, complete_success_upper_bound=88594760,
    scope="Unchanged Fraction reservation; conservative rounded function bounds, no zero-data allowance.")


def admission(rt, binding):
    need(binding["schema"] == "hepta.six-failure.fixed-inputs.v1"
         and binding["science_source_commit"] == "2500f4258e07c9691266730233f6e54b8bc6a6b9"
         and binding["trials"] == [list(v) for v in TRIALS]
         and len(rt.inputs) == 126, "one_fixed_complete_old_diagnosis_plan")
    manifests = {"S": rt.read("S/MANIFEST.json", True), "R": rt.read("R/MANIFEST.json", True),
                 "F": rt.read("F/SOURCE_FREEZE.json", True)["files"]}
    for name, pin in rt.inputs.items():
        owner, relative = name.split("/", 1)
        if name in ("S/MANIFEST.json", "R/MANIFEST.json", "F/SOURCE_FREEZE.json"):
            continue
        need(manifests[owner][relative] == {k: pin[k] for k in ("bytes", "sha256")},
             "selected_input_bound_to_complete_original_manifest")
    parent = rt.read("S/RESULT.json", True)
    need(parent["passed"] is True and parent["phase"] == "science"
         and type(parent["actual_child_exit"]) is int and parent["actual_child_exit"] == 0
         and parent["output_complete"] is True and parent["timed_out"] is False
         and parent["first_error"] is None and not parent["errors"] and not parent["io_errors"]
         and parent["automatic_retry"] is False
         and parent["descendant_cleanup"]["complete"] is True
         and parent["descendant_cleanup"]["final_waitid"] == "ECHILD"
         and parent["descendant_cleanup"]["observed"] == []
         and parent["identity_before"] == parent["identity_after"]
         and parent["science"]["acceptance"] == {str(s): False for s in (7103, 8207, 9301)}
         and parent["science"]["completed_trials"] == 6
         and parent["science"]["new_reverse_API_calls"] == 0
         and parent["science"]["upstream_reverse_API_calls"] == 4608,
         "original_complete_science_rejection_and_owner_closure")
    order = rt.read("S/science/INPUT_ORDER.json", True)
    source = rt.read("F/SOURCE_BINDINGS.json", True)
    ids = order["ids"]
    need(order["indices"] == list(range(512)) and len(ids) == len(set(ids)) == 512
         and all(type(v) is int for v in ids) and order["training_data"] == source["data"]
         and order["unexposed_holdout"] is False, "same_fixed_training_and_original_source_inputs")
    search = rt.read("S/science/SEARCH_RESULT.json", True)
    need(search["complete"] is True and search["failed"] is None and search["active"] is None
         and search["cursor"] == 24 and search["completed_trials"] == search["physical_attempts"] == 6,
         "closed_original_six_trial_search")
    actual = []
    decisions = {}
    for seed, k in [(s, k) for k in range(8) for s in (7103, 8207, 9301)]:
        state = search["seeds"][str(seed)]
        slot = state["slots"][k]
        need(slot["k"] == k and slot["seed"] == seed and state["status"] == "all_rejected"
             and state["accepted_for_retained_training_domain"] is False
             and state["selected_k"] is None, "original_all_rejected_slot_state")
        if slot["physical_attempted"]:
            need(slot["state"] == "evaluated_rejected" and slot["decision"]["accepted"] is False,
                 "original_evaluated_rejected_slot")
            actual.append((seed, k))
            decisions[(seed, k)] = slot["decision"]
    need(tuple(actual) == TRIALS, "exact_original_physical_trial_order")
    plan = rt.read("S/PARENT_ARRAY_PLAN.json", True)
    result = rt.read("S/PARENT_ARRAY_RESULT.json", True)
    expected = [dict(seed=s, k=k, start=i) for s, k in TRIALS for i in range(0, 512, 32)]
    need(plan["inventory"] == sorted(INVENTORY) and plan["volume_order"] == expected
         and result["complete"] is True and result["active"] is None and result["close_error"] is None
         and result["pair_rows"] == 3072 and len(result["volumes"]) == 96,
         "original_full_saved_array_closure")
    for item, expected_volume in zip(result["volumes"], expected):
        relative = str(expected_volume["seed"]) + "/k" + str(expected_volume["k"]) + \
                   "/ARRAYS_" + str(expected_volume["start"]).zfill(3) + ".npz"
        need(item["relative"] == relative and item["archive_identity"] == manifests["S"]["science/" + relative],
             "every_original_saved_array_volume_identity")
    return ids, decisions, parent


def main(binding, started, boot_cost, final_metadata):
    rt = Runtime(binding["output"], binding["inputs"], started, boot_cost)
    a = Arithmetic(rt.check, LIMITS["fraction_operations"], LIMITS["fraction_bits"])
    reports, progress, first_error = [], dict(reference_seeds=0, trials=0, volumes=0, rows=0, prefixes=0), None
    try:
        rt.save("PLAN.json", dict(schema="hepta.six-failure.diagnostic-plan.v1",
            input_bindings=binding, caps=CAPS, limits=LIMITS, allocation_plan=ALLOCATION_PLAN,
            before_array_decode=True,
            selected_array_members=sorted(LAYOUTS), all_original_array_members=sorted(INVENTORY),
            reference_members=sorted(REF_LAYOUTS), saved_trial_order=TRIALS,
            original_scientific_failures_preserved=True, new_scientific_endpoint_evaluations=0))
        ids, decisions, parent = admission(rt, binding)
        refs = {}
        for seed in (7103, 8207, 9301):
            values, _ = rt.npz("R/science/" + str(seed) + "/REFERENCE_VALUES.npz", REF_INVENTORY, REF_LAYOUTS)
            proposal = rt.read("R/science/" + str(seed) + "/PROPOSAL.json", True)
            cert = rt.read("F/fixed_directions/CERTIFICATE_" + str(seed) + ".json", True)
            refs[seed] = Reference(seed, values, proposal, cert, ids, a, rt.check)
            progress["reference_seeds"] += 1
        rt.save("REFERENCE_REDUCTION.json", [refs[s].report() for s in (7103, 8207, 9301)])
        need(a.cap == ALLOCATION_PLAN["fraction_operation_cap"]
             and ALLOCATION_PLAN["complete_success_upper_bound"] < a.cap, "unchanged_fraction_budget")
        mac_values = tuple(a.integer(v) for v in LEAF_MACS)
        baselines = {}
        for seed, k in TRIALS:
            stem = "S/science/" + str(seed) + "/k" + str(k) + "/"
            proposal = rt.read(stem + "PROPOSAL.json", True)
            summary = rt.read(stem + "SUMMARY.json", True)
            step, products = refs[seed].step(proposal, k)
            trial = Trial(seed, k, ids, summary, decisions[(seed, k)], products, step, a)
            for start in range(0, 512, 32):
                values, evidence = rt.npz(stem + "ARRAYS_" + str(start).zfill(3) + ".npz", INVENTORY, LAYOUTS)
                need(integers(values["input_index.npy"]) == list(range(start, start + 32))
                     and integers(values["ids.npy"]) == ids[start:start + 32], "all_saved_volume_IDs")
                signature = {name: ev["payload"] for name, ev in evidence.items() if name.startswith("baseline_")}
                prior = baselines.setdefault((seed, start), signature)
                need(signature == prior, "same_original_baseline_selected_words_across_k")
                for local in range(32):
                    rt.check()
                    index = start + local
                    pair, metrics = row(values, local, a, mac_values)
                    per_prefix, route = prefixes(pair, metrics, a)
                    prediction = refs[seed].prediction(index, step)
                    bridge = refs[seed].baseline_bridge(index, pair["baseline"]["scores"], pair["baseline"]["means"])
                    saved = trial.add(index, metrics, prediction, route, bridge)
                    rt.append("ROWS.jsonl.gz", dict(seed=seed, k=k, **saved))
                    for item in per_prefix:
                        rt.append("PREFIXES.jsonl.gz", dict(seed=seed, k=k, input_index=index,
                            identifier=ids[index], **item))
                        progress["prefixes"] += 1
                    progress["rows"] += 1
                progress["volumes"] += 1
                rt.checkpoint_volume()
            report = trial.finish()
            name = "TRIAL_" + str(seed) + "_" + str(k) + ".json"
            rt.save(name, report)
            reports.append(dict(seed=seed, k=k, result=name, original_accepted=False))
            progress["trials"] += 1
        need(progress == dict(reference_seeds=3, trials=6, volumes=96, rows=3072, prefixes=30720)
             and rt.work["NPZ_open_returned"] == 99 and rt.work["NPY_member_read_returned"] == 3093,
             "full_fixed_diagnostic_work_completed")
        need(a.attempts == a.returned <= ALLOCATION_PLAN["complete_success_upper_bound"]
             and a.blocked == 0, "complete_fixed_allocation_bound")
        rt.close_streams()
        rt.final_inputs()
        final_metadata()
        rt.check(sweep=True)
        rt.save("RESULT.json", dict(schema="hepta.six-failure.diagnostic-result.v1",
            complete=True, evidence_closed=True, original_acceptance={str(s): False for s in refs},
            progress=progress, trials=reports, arithmetic=a.report(), allocation_plan=ALLOCATION_PLAN,
            actual_cost=rt.report(),
            original_actual_registered_work=parent["science"]["folded_work"],
            original_upstream_reverse_API_calls=4608,
            new_model_calls=0, new_reverse_API_calls=0, new_gradient_evaluations=0,
            new_LP_solves=0, new_exp_log_calls=0, new_reward_evaluations=0,
            success_scope="Complete saved-data refold only; all six original scientific candidates stay rejected.",
            cost_scope="Snapshot before RESULT and MANIFEST writes/readback; final actual H covers all process work."))
        rt.check(sweep=True)
        rt.output_manifest()
        rt.check(sweep=True)
        print(json.dumps(dict(complete=True, progress=progress, original_accepted=False,
            actual_cost_after_all_file_io=rt.report(),
            timing_scope="Entry through this final stdout snapshot; authoritative H covers exit and final checks.")), flush=True)
        rt.check(sweep=True)
        return 0
    except BaseException as error:
        first_error = dict(type=type(error).__name__, message=str(error)[:4096])
        rt.closing = True
        cleanup = []
        try:
            rt.close_streams()
        except BaseException as close_error:
            cleanup.append(dict(type=type(close_error).__name__, message=str(close_error)[:4096]))
        try:
            name = "FINALIZATION_FAILURE.json" if "RESULT.json" in rt.names else "RESULT.json"
            rt.save(name, dict(schema="hepta.six-failure.diagnostic-result.v1",
                complete=False, unresolved_incomplete=True, original_acceptance_unchanged=True,
                first_error=first_error, cleanup_errors=cleanup, progress=progress,
                arithmetic=a.report(), allocation_plan=ALLOCATION_PLAN, actual_cost=rt.report()))
            if "MANIFEST.json" not in rt.names:
                rt.output_manifest()
        except BaseException as saved_error:
            cleanup.append(dict(type=type(saved_error).__name__, message=str(saved_error)[:4096]))
        print(json.dumps(dict(complete=False, first_error=first_error, cleanup_errors=cleanup,
            actual_cost_snapshot=rt.report())), flush=True)
        return 1
