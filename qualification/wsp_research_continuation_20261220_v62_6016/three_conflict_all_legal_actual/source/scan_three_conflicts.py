"""One bounded all-legal fallback at the three original saved conflicts."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import types

KEY = "wsp601614-three-conflict-all-legal-envelope-20261220-v1"
MIB = 1048576
LIMITS = {"saved_fraction_parses": 4352, "full_gamma_rows": 36,
          "selected_edge_items": 1152, "fraction_arithmetic": 20000,
          "frozen_conflict_states": 3, "saved_parent_gamma_checks": 12,
          "normalized_fraction_bits": 32768, "whole_saved_rows": 1088}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def module(name, raw, origin):
    need(name not in sys.modules, "fresh pinned source module")
    value = types.ModuleType(name)
    value.__file__, value.__package__ = origin, ""
    sys.modules[name] = value
    exec(compile(raw, origin, "exec", dont_inherit=True), value.__dict__)
    return value

def failure(exc, stage):
    frames, tb = [], exc.__traceback__
    while tb is not None and len(frames) < 24:
        frames.append({"file": tb.tb_frame.f_code.co_filename, "line": tb.tb_lineno,
                       "function": tb.tb_frame.f_code.co_name})
        tb = tb.tb_next
    return {"stage": stage, "type": type(exc).__name__,
            "message": str(exc)[:2000], "frames": frames}

def interrupted(signum, frame):
    raise TimeoutError("fixed worker resource signal " + str(signum))

def main():
    need(len(sys.argv) == 4, "protocol path/SHA and scientific output")
    start_cpu, start_wall = time.process_time_ns(), time.monotonic_ns()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    resource.setrlimit(resource.RLIMIT_AS, (512 * MIB, 512 * MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MIB, MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    signal.signal(signal.SIGALRM, interrupted)
    signal.signal(signal.SIGXCPU, interrupted)
    signal.alarm(10)
    protocol_path = Path(sys.argv[1])
    protocol_raw = protocol_path.read_bytes()
    need(len(protocol_raw) <= MIB and pin(protocol_raw)["sha256"] == sys.argv[2],
         "whole frozen protocol")
    p = json.loads(protocol_raw)
    need(p["schema"] == "three-conflict-all-legal-protocol-v1" and p["key"] == KEY
         and p["limits"] == LIMITS, "fixed new question and literal operation caps")
    out = Path(sys.argv[3])
    need(str(out) == p["scientific_output"] and out.is_absolute() and out.resolve() == out
         and out.is_dir() and not list(out.iterdir()), "exact new empty scientific directory")
    need(os.sched_getaffinity(0) == {0} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
         "one-core low-priority process")
    def budget():
        need(time.process_time_ns() - start_cpu <= 5000000000
             and time.monotonic_ns() - start_wall <= 10000000000,
             "cooperative five-CPU/ten-wall budget")
    need(set(p["sources"]) == {"runtime", "binder", "pages", "core", "prior_binder"},
         "five fixed source helper roles")
    ri = p["sources"]["runtime"]
    rb = Path(ri["path"]).read_bytes()
    need(pin(rb) == {k: ri[k] for k in ("bytes", "sha256")}, "bootstrap runtime source pin")
    runtime = module("threeconflict_runtime", rb, ri["path"])
    observe, fenv_counts = runtime.environment(p["runtime"])
    before_fenv = observe()
    modules = {}
    for name in ("binder", "pages", "core", "prior_binder"):
        item = p["sources"][name]
        modules[name] = module("threeconflict_" + name, runtime.read_bound(item), item["path"])
    binder, pages_module, core, prior_binder = (
        modules[k] for k in ("binder", "pages", "core", "prior_binder"))
    all_items = [p["worker"], *p["sources"].values(), *p["provenance"].values(),
                 *p["data_files"], *prior_binder.descriptors(p)]
    allowed = {x["path"] for x in all_items + p["runtime"]["images"]}
    allowed.add(str(protocol_path))
    denials = runtime.install_audit(allowed, out, {x["path"] for x in p["sources"].values()})

    class SmallStore(pages_module.Store):
        """Narrow only the original byte-retention helper's permitted envelopes."""
        def open_file(self, name, terminal=False):
            need(len(self.records) < 64, "at most 64 scientific files")
            return super().open_file(name, terminal)
        def write_piece(self, item, raw):
            need(self.total + len(raw) <= (6 if item["terminal"] else 5) * MIB,
                 "five-MiB ordinary / six-MiB including terminal physical bytes")
            return super().write_piece(item, raw)
        def event(self, value):
            need(self.event_count < 128, "at most 128 durable phase events")
            return super().event(value)

    store = SmallStore(out)
    account = core.Accounting(budget)
    errors, completed_worlds, gamma_files = [], [], []
    current = {"stage": "source_and_producer_binding"}
    body_finished, ending_pins, after_fenv = False, False, None
    def read_task(item):
        raw = runtime.read_bound(item)
        account.hit("task_whole_file_read_calls")
        account.hit("task_whole_file_read_bytes", len(raw))
        return raw
    original_gamma = core.full_gamma
    def retained_gamma(raw, law, state, action, envelope, acc):
        ordinal = account.counts.get("full_gamma_call_intents", 0)
        need(ordinal < 36 and acc is account, "one forwarded call per admitted Gamma intent")
        account.hit("full_gamma_call_intents")
        store.event({"kind": "BEFORE_GAMMA", "ordinal": ordinal, "case": current["case_id"],
                     "state": state, "law": law, "action": action})
        value = original_gamma(raw, law, state, action, envelope, acc)
        account.hit("full_gamma_call_returns")
        data = pages_module.encoded({"ordinal": ordinal, "case_id": current["case_id"],
                                     "gamma": value})
        need(len(data) <= 65536, "bounded complete Gamma result")
        saved = store.raw("GAMMA_%03d.json" % ordinal, data)
        gamma_files.append(saved)
        store.event({"kind": "AFTER_GAMMA", "ordinal": ordinal, "bytes": saved["bytes"],
                     "sha256": saved["sha256"]})
        return value
    core.full_gamma = retained_gamma
    try:
        read_task(p["worker"])
        for item in p["sources"].values():
            read_task(item)
        store.json("STARTED.json", {"key": KEY, "protocol_sha256": sys.argv[2],
            "stage": "before world/value JSON, Fraction parses, or new Gamma",
            "runtime_image_reads": len(p["runtime"]["images"]), "source_helper_loads": 5,
            "new_Actor_calls": 0, "new_DP_passes": 0, "new_Gamma_rows": 0})
        store.json("RUNTIME_BEFORE.json", {"python_version": list(sys.version_info[:3]),
            "python_executable": sys.executable, "fenv": before_fenv,
            "CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "AS": list(resource.getrlimit(resource.RLIMIT_AS)),
            "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0)})
        body, cached, original_binding = binder.bind(p, read_task)
        store.json("INPUT_BINDING.json", original_binding)
        bound, prior_receipt = prior_binder.bind(p, read_task, body, cached)
        store.json("PRIOR_LAZY_BINDING.json", prior_receipt)
        account.hit("whole_saved_rows_schema_and_plan_bound", 1088)
        budget()
        for ordinal, case_id, n, fixed_states in prior_binder.FIXED:
            item = bound[ordinal]
            case, selected = item["case"], item["selected"]
            current = {"ordinal": ordinal, "case_id": case_id, "stage": "original_JSON_decode"}
            store.event({"kind": "WORLD_BEGIN", "ordinal": ordinal, "case_id": case_id})
            world, decoded_bytes = binder.compressed_json(
                cached[selected["world"]["recovered_path"]], 16 * MIB)
            account.hit("world_JSON_decodes")
            account.hit("world_JSON_uncompressed_bytes", decoded_bytes)
            need(len(world["states"]) == len(world["masks"]) == n,
                 "full original state/mask axes")
            need(set(world["raw_laws"]) == set(core.LAWS), "same two original common laws")
            for law in core.LAWS:
                graph = world["raw_laws"][law]
                need(len(graph["edges"]) == len(graph["terminal_rewards"]) == n,
                     "complete raw law axes")
            a0 = cached[selected["r3/ACTIONS.u8"]["recovered_path"]]
            a1 = cached[selected["e6/ACTIONS.u8"]["recovered_path"]]
            for i, mask in enumerate(world["masks"]):
                need(type(mask) is list and len(mask) == 6 and all(type(v) is bool for v in mask)
                     and mask[a0[i]] and mask[a1[i]], "all original action/mask bindings")
                need(type(world["states"][i]["tick"]) is int
                     and 0 <= world["states"][i]["tick"] <= 6, "complete original clock axis")
                account.hit("state_mask_and_action_bindings")
            value_objects = {"r3": {}, "e6": {}}
            for role in ("r3", "e6"):
                for law in core.LAWS:
                    desc = selected[role + "/" + law + "_VALUES.json.gz"]
                    obj, decoded_bytes = binder.compressed_json(cached[desc["recovered_path"]], 16 * MIB)
                    value_objects[role][law] = obj
                    account.hit("saved_value_JSON_decodes")
                    account.hit("saved_value_JSON_uncompressed_bytes", decoded_bytes)
            current["stage"] = "all_legal_exact_Gamma"
            gamma_start = len(gamma_files)
            local = core.evaluate_world(world, case, a0, a1, value_objects, item["rows"], account)
            account.hit("world_evaluations_returned")
            need(tuple(x["state"] for x in local["conflicts"]) == fixed_states,
                 "exact frozen conflict evaluation axis")
            plan = bytearray(item["plan"])
            for row in local["conflicts"]:
                i, chosen = row["state"], row["selected_action_or_255"]
                need(plan[i] == 255 and (chosen == 255 or world["masks"][i][chosen]),
                     "replace only original unresolved bytes with legal action or same sentinel")
                plan[i] = chosen
                account.hit("conflict_plan_slots_considered")
            fixed_set = set(fixed_states)
            need(len(plan) == n and all(plan[i] == item["plan"][i] for i in range(n)
                                      if i not in fixed_set), "all non-conflict plan bytes preserved")
            plan_pin = store.raw("WORLD_%03d_ABSTRACT_PLAN.u8" % ordinal, bytes(plan))
            payload = {"ordinal": ordinal, "case": case, "full_all_legal_result": local,
                       "abstract_plan": plan_pin, "previous_plan": pin(item["plan"]),
                       "changed_byte_positions": [i for i in fixed_states if plan[i] != item["plan"][i]],
                       "permitted_positions": list(fixed_states),
                       "gamma_files": gamma_files[gamma_start:],
                       "all_other_plan_bytes_identical": True}
            summary_pin = store.json("WORLD_%03d_SUMMARY.json" % ordinal, payload)
            completed_worlds.append({"ordinal": ordinal, "case_id": case_id, "states": n,
                "conflict_states": list(fixed_states),
                "choices": [{"state": x["state"], "admitted_actions": x["admitted_actions"],
                             "selected_action_or_255": x["selected_action_or_255"]}
                            for x in local["conflicts"]],
                "all_local_conflicts_resolved": local["all_local_conflicts_resolved"],
                "summary_file": summary_pin, "abstract_plan": plan_pin,
                "new_full_Gamma_rows": len(gamma_files) - gamma_start})
            account.hit("worlds_completed")
            store.event({"kind": "WORLD_COMPLETE", "ordinal": ordinal,
                         "resolved": local["all_local_conflicts_resolved"],
                         "Gamma_rows": len(gamma_files) - gamma_start})
            budget()
        for name, count in (("worlds_completed", 2), ("world_evaluations_returned", 2),
                ("world_JSON_decodes", 2), ("saved_value_JSON_decodes", 8),
                ("saved_fraction_parses", 4352), ("envelope_max_comparisons", 2176),
                ("state_mask_and_action_bindings", 1088),
                ("whole_saved_rows_schema_and_plan_bound", 1088),
                ("frozen_conflict_states", 3), ("conflict_plan_slots_considered", 3),
                ("saved_delta_sign_checks", 6), ("saved_parent_gamma_checks", 12)):
            need(account.counts.get(name) == count, "complete fixed count: " + name)
        need(account.counts.get("full_gamma_call_intents", 0)
             == account.counts.get("full_gamma_rows", 0)
             == account.counts.get("full_gamma_call_returns", 0) == len(gamma_files) <= 36,
             "every actual full Gamma returns and has a whole durable record")
        need(account.counts.get("selected_edge_items", 0) <= 1152
             and account.counts.get("fraction_arithmetic", 0) <= 20000,
             "unaltered full-row arithmetic caps")
        body_finished = True
    except BaseException as exc:
        errors.append(failure(exc, current.copy()))
    try:
        for item in all_items:
            read_task(item)
        need(protocol_path.read_bytes() == protocol_raw, "unchanged complete protocol")
        for item in p["runtime"]["images"]:
            runtime.read_bound(item, image=True)
        ending_pins = True
        after_fenv = observe()
        need(after_fenv["control_bits"] == before_fenv["control_bits"],
             "unchanged F64 interpretation controls")
        store.json("RUNTIME_AFTER.json", {"fenv": after_fenv, "metadata_calls": fenv_counts,
                                        "all_original_inputs_and_sources_unchanged": True})
    except BaseException as exc:
        errors.append(failure(exc, "ending_source_and_profile"))
    try:
        store.event({"kind": "TERMINAL", "body_finished": body_finished,
                     "worlds_completed": len(completed_worlds), "errors": len(errors),
                     "Gamma_returns": account.counts.get("full_gamma_call_returns", 0)})
    except BaseException as exc:
        errors.append(failure(exc, "terminal_event"))
    errors.extend(store.close_all())
    complete = (body_finished and ending_pins and after_fenv is not None and not errors
                and not denials and not store.poisoned
                and all(x["complete"] for x in store.records.values()))
    index_pin = None
    try:
        index_pin = store.json("OUTPUT_INDEX.json", {"files": list(store.records.values()),
            "self_and_RESULT_and_ENTRY_excluded": True,
            "physical_prefix_bytes": store.total, "poisoned": store.poisoned}, terminal=True)
    except BaseException as exc:
        complete = False
        errors.append(failure(exc, "output_index"))
    result = {"schema": "three-conflict-all-legal-result-v1", "key": KEY,
        "scientific_completed": complete,
        "status": "COMPLETE_ALL_LEGAL_FALLBACK" if complete else "FAILED_WITH_PREFIX",
        "errors": errors, "denied_events": denials, "current": current,
        "cases": completed_worlds, "counts": account.counts,
        "normalized_fraction_max_bits": account.maxbits,
        "normalized_bits_do_not_bound_unreduced_internal_integers": True,
        "floating_environment_metadata_calls": fenv_counts,
        "all_three_local_conflicts_resolved": complete and
            all(x["all_local_conflicts_resolved"] for x in completed_worlds),
        "an_empty_admitted_action_set_is_a_completed_negative_result": True,
        "new_Actor_calls": 0, "new_parent_or_selected_policy_DP_passes": 0,
        "new_HIA_calls": 0, "new_solver_training_or_parameter_candidates": 0,
        "new_full_all177_Bellman_scan": False, "Fresh6_read": False,
        "shared_weight_realization": False, "deployment_eligible": False,
        "new_selected_policy_values_or_root_gains_reported": False,
        "probability_semantics": "original JSON F64 masses and fees; exact Fraction normalization",
        "only_original_three_unresolved_plan_slots_may_change": True,
        "common_laws_remain_original_per_source_group": True,
        "full_legal_local_conflict_is_not_a_global_value_impossibility_proof": True,
        "output_index": index_pin, "output_poisoned": store.poisoned,
        "worker_cpu_ns_before_final_JSON": time.process_time_ns() - start_cpu,
        "worker_wall_ns_before_final_JSON": time.monotonic_ns() - start_wall,
        "worker_process_cpu_total_ns_before_final_JSON": time.process_time_ns(),
        "cost_scope": "parent wait4 includes source binding, decode, arithmetic and all worker I/O"}
    result_pin = store.json("RESULT.json", result, terminal=True)
    store.json("ENTRY_RESULT.json", {"schema": "three-conflict-worker-entry-result-v1", "key": KEY,
        "scientific_completed": complete, "entry_exit_code": 0 if complete else 2,
        "result": result_pin, "errors": errors, "runtime_denials": denials,
        "is_independent_watchdog": False,
        "final_success_requires_parent_wait4_full_output_and_archive_checks": True}, terminal=True)
    signal.alarm(0)
    print(json.dumps({"key": KEY, "scientific_completed": complete, "RESULT": result_pin,
                      "full_Gamma_returns": account.counts.get("full_gamma_call_returns", 0)}))
    return 0 if complete else 2

if __name__ == "__main__":
    raise SystemExit(main())
