"""Fixed strict candidates and retained-H provenance; stdlib only, no scientific imports."""
import hashlib
import json
import math
from pathlib import Path
import struct
from bootstrap import identity, inventory, need

SEEDS = (7103, 8207, 9301)
SELECTED = {"7103": 4, "8207": 5, "9301": 4}
PARENT = "8b38f606ac57d838c4e7658a47cf0aa11fe87aab"
STRICT = "45194c4f7a1bbd1c0cecd34248171d1e1da75936"
RETAINED = "4a9bfeae5712d1fd00ea92bd4fed7f5a16a77b56"
RAW_SHA = "a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e"
ORIGINAL_JOB, RETAINED_JOB = "1a2a69c1e46-d253-18aff", "1a2a6c99788-d253-190fa"
STRICT_ROOT = Path("/home/qian-qi/.cache/ndu-hard-mac-strict-endpoint-runtime-282018167c22-v2")
GATES = {"root_net_CE_strict_increase", "mean_quality_nondecrease",
         "mean_pixel_error_nonincrease", "actual_reference_Armijo_quarter", "mean_path_MAC_nonincrease"}
EVIDENCE = {"RESULT.json", "H_PUBLIC.json", "ORIGINAL_H_PUBLIC.json", "MANIFEST.json",
            "TRIALS_RETAINED.json", "SOURCE_INPUT_RUNTIME_BEFORE.json",
            "SOURCE_INPUT_RUNTIME_AFTER.json", "ORIGINAL_CHECKS.json", "OWNER_EVIDENCE.json"}


def same(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def small_pin(row):
    need(type(row) is dict and set(row) == {"path", "bytes", "sha256"}
         and type(row["path"]) is str and type(row["bytes"]) is int and row["bytes"] > 0
         and type(row["sha256"]) is str and len(row["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in row["sha256"]), "actual_input_pin_required")
    return {k: row[k] for k in ("bytes", "sha256")}


def contract_pins(bindings):
    need(bindings["schema"] == "hepta.usps.strict-retained-retest-inputs.v1"
         and same(bindings["seeds"], list(SEEDS)) and same(bindings["selected_k"], SELECTED)
         and bindings["mechanical_source_publication"] == PARENT
         and bindings["strict_source_publication"] == STRICT
         and bindings["retained_publication"] == RETAINED, "fixed_strict_source_contract")
    scope = bindings["scope"]
    need(scope["evaluation_role"] == "fixed_external_distribution_retest"
         and scope["official_test_domain_previously_exposed"] is True
         and scope["real_holdout_qualified"] is False
         and scope["candidate_fit_or_selection_on_this_data"] is False
         and scope["training_selection_frozen"] is True and scope["external_candidate_reselection"] is False
         and scope["planned_only"] is False, "explicit_exposed_domain_scope")
    need(small_pin(bindings["raw"]) == {"bytes": 1831726, "sha256": RAW_SHA}, "same_original_usps_archive")
    need(set(bindings["retained"]) == EVIDENCE and
         set(bindings["models"]) == set(bindings["candidates"]) == set(SELECTED), "all_fixed_input_roles")
    result = {k: bindings[k] for k in ("raw", "mechanical_source_freeze", "strict_source_freeze",
                                      "strict_source_inputs", "original_manifest", "search")}
    result.update({"retained/" + k: v for k, v in bindings["retained"].items()})
    for tag in SELECTED:
        need(set(bindings["models"][tag]) == {"actor", "generator", "checkpoint"}
             and set(bindings["candidates"][tag]) == {"bias", "proposal", "roles"}, "all_three_weight_roles")
        result.update({tag + "/model/" + k: v for k, v in bindings["models"][tag].items()})
        result.update({tag + "/candidate/" + k: v for k, v in bindings["candidates"][tag].items()})
    need(len(result) == 33 and len({v["path"] for v in result.values()}) == 33,
         "thirty_three_distinct_fixed_input_roles")
    for row in result.values():
        small_pin(row)
    return result


def read_pin(pin, limit=1048576):
    expected = small_pin(pin)
    need(pin["bytes"] <= limit, "bounded_provenance_json")
    path = Path(pin["path"])
    need(identity(path) == expected, "provenance_identity_before")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    need(len(raw) == expected["bytes"] and hashlib.sha256(raw).hexdigest() == expected["sha256"]
         and identity(path) == expected, "complete_unchanged_provenance_bytes")
    return json.loads(raw)


def load_reports(bindings):
    return dict(source=read_pin(bindings["strict_source_freeze"]),
                inputs=read_pin(bindings["strict_source_inputs"]),
                manifest=read_pin(bindings["original_manifest"]), search=read_pin(bindings["search"]),
                evidence={k: read_pin(v) for k, v in bindings["retained"].items()},
                proposals={s: read_pin(c["proposal"]) for s, c in bindings["candidates"].items()})


def validate_reports(bindings, reports):
    contract_pins(bindings)
    source, mf, search, e = (reports[k] for k in ("source", "manifest", "search", "evidence"))
    need(set(e) == EVIDENCE, "complete_retained_evidence")
    plan = source["plan"]["science"]
    need(source["schema"] == "hepta.root-law-bias.freeze.v1" and len(source["files"]) == 117
         and source["locations"]["frozen_root"] == str(STRICT_ROOT / "frozen_v1")
         and source["locations"]["science"]["outer_output"] == str(STRICT_ROOT / "science_run_v1")
         and same(plan["seeds"], list(SEEDS)) and plan["inputs_per_seed"] == 512
         and same(plan["steps_k"], list(range(8))) and plan["maximum_complete_trials"] == 24
         and plan["maximum_trials_per_seed"] == 8, "original_strict_experiment")
    need(source["files"]["INPUT_BINDINGS.json"] == small_pin(bindings["strict_source_inputs"])
         and bindings["strict_source_inputs"]["path"] == str(STRICT_ROOT / "frozen_v1/INPUT_BINDINGS.json")
         and reports["inputs"]["new_scientific_executions"] == 0
         and same(reports["inputs"]["old_inputs_unchanged"]["models"], bindings["models"]),
         "strict_original_source_inputs")
    for key, relative in (("strict_source_freeze", "frozen_v1/SOURCE_FREEZE.json"),
                          ("original_manifest", "science_run_v1/MANIFEST.json"),
                          ("search", "science_run_v1/science/SEARCH_RESULT.json")):
        need(bindings[key]["path"] == str(STRICT_ROOT / relative), "original_artifact_location:" + key)
    original, actual = e["ORIGINAL_H_PUBLIC.json"], e["H_PUBLIC.json"]
    need(original["job_id"] == ORIGINAL_JOB and original["state"] == "failed"
         and type(original["exit_code"]) is int and original["exit_code"] == 1
         and original["host"] == "rog" and original["timed_out"] is False
         and original["output_complete"] is True and original["output_durable"] is True
         and original["terminal_publication_confirmed"] is True
         and original["stdout"]["eof"] is True and original["stderr"]["eof"] is True,
         "original_failed_H_preserved")
    request = original["request"]
    argv = request["args"]
    for flag, expected in (("--root", str(STRICT_ROOT / "frozen_v1")),
                           ("--output", str(STRICT_ROOT / "science_run_v1")),
                           ("--freeze-sha256", bindings["strict_source_freeze"]["sha256"]),
                           ("--publication", STRICT), ("--phase", "science")):
        need(argv.count(flag) == 1 and argv[argv.index(flag) + 1] == expected, "original_actual_argv:" + flag)
    need(request["cwd"] == "/home/qian-qi/.cache" and request["timeout_seconds"] == 3000
         and request["cpu_quota_percent"] == 200 and request["memory_max_bytes"] == 2147483648,
         "original_H_budget_not_rewritten")
    need(actual["job_id"] == RETAINED_JOB and actual["state"] == "succeeded"
         and type(actual["exit_code"]) is int and actual["exit_code"] == 0 and actual["host"] == "rog"
         and actual["output_complete"] is True and actual["output_durable"] is True
         and actual["terminal_publication_confirmed"] is True
         and actual["stdout_eof"] is True and actual["stderr_eof"] is True
         and actual["timed_out"] is False and actual["cancelled"] is False, "retained_actual_H_zero_complete")
    retained = e["RESULT.json"]
    need(retained["schema"] == "hepta.strict-endpoint.retained-result.v1"
         and retained["retained_checks_complete"] is True and retained["original_H_job_id"] == ORIGINAL_JOB
         and type(retained["original_H_exit_code"]) is int and retained["original_H_exit_code"] == 1
         and type(retained["original_child_exit_code"]) is int and retained["original_child_exit_code"] == 0
         and retained["original_outer_snapshot_passed"] is True
         and retained["original_failed_H_and_all_original_files_unchanged"] is True
         and retained["complete_explicit_output_set"] == 678 and len(mf) == 677
         and retained["original_manifest"] == small_pin(bindings["original_manifest"])
         and retained["complete_original_bytes"] == sum(x["bytes"] for x in mf.values())
             + bindings["original_manifest"]["bytes"], "original_complete_retained_output")
    need(retained["original_numeric_expected_count"] == 676
         and retained["original_final_count_gate_passed"] is False
         and retained["original_final_return_time_proved"] is False
         and retained["original_final_size_and_deadline_gate_executed"] is False,
         "unexecuted_original_final_gates_not_fabricated")
    need(all(type(retained[k]) is int and retained[k] == 0 for k in
             ("NPZ_decodes", "new_LP_solves", "new_exp_log_calls", "new_gradient_calls",
              "new_model_calls", "new_probability_laws", "new_reverse_calls"))
         and retained["upstream_reverse_API_calls"] == 4608, "retained_byte_check_scope")
    retained_manifest = e["MANIFEST.json"]
    need(retained_manifest["excludes_itself"] is True, "retained_manifest_scope")
    for name in EVIDENCE - {"MANIFEST.json", "H_PUBLIC.json"}:
        need(retained_manifest["files"][name] == small_pin(bindings["retained"][name]),
             "retained_manifest_member:" + name)
    owner = e["OWNER_EVIDENCE.json"]
    need(type(owner["child_exit_code"]) is int and owner["child_exit_code"] == 0
         and owner["original_H_exit_code"] == 1 and owner["live_process_observation_attempted"] is False
         and owner["original_owner_cleanup"]["complete"] is True
         and owner["original_owner_cleanup"]["final_waitid"] == "ECHILD"
         and owner["original_owner_cleanup"]["observed"] == [], "original_owner_closed")
    before, after = (e["SOURCE_INPUT_RUNTIME_" + p + ".json"] for p in ("BEFORE", "AFTER"))
    need(before["phase"] == "before" and after["phase"] == "after"
         and same({k: v for k, v in before.items() if k != "phase"},
                  {k: v for k, v in after.items() if k != "phase"})
         and before["source_files"] == 118 and before["model_input_files"] == 10
         and before["model_files_decoded"] is False and before["original_imports_reexecuted"] is False,
         "original_source_runtime_inputs_verified_unchanged")
    checks, trials = e["ORIGINAL_CHECKS.json"], e["TRIALS_RETAINED.json"]
    need(checks["array_pair_rows"] == 8192 and checks["array_volumes"] == 256
         and checks["original_saved_work_comparisons"] == 92 and checks["total_reward_keys"] == 229376
         and checks["upstream_reverse_API_calls"] == 4608
         and checks["independent_original_array_or_proof_check_reexecuted"] is False, "saved_checks_scope")
    need(same(trials["all_slots"], search) and same(trials["first_accepted_k"], SELECTED)
         and trials["all_original_negative_rows_retained"] is True
         and trials["production_adopted"] is False and trials["real_holdout_qualified"] is False
         and len(trials["trials"]) == 16, "all_original_trials_retained")
    need(search["complete"] is True and search["active"] is None and search["failed"] is None
         and search["cursor"] == 24 and search["completed_trials"] == search["physical_attempts"] == 16
         and same(search["order"], [dict(k=k, seed=s) for k in range(8) for s in SEEDS])
         and set(search["seeds"]) == set(SELECTED) and same(retained["original_selected_k"], SELECTED)
         and retained["original_all_24_slots_preserved"] is True
         and retained["original_completed_trials"] == 16 and retained["original_not_run_after_first_accept"] == 8,
         "frozen_first_feasible_selection")
    need(mf["science/SEARCH_RESULT.json"] == small_pin(bindings["search"]), "original_search_manifest")
    accepted = {}
    for tag, selected in SELECTED.items():
        state = search["seeds"][tag]
        need(type(state["selected_k"]) is int and state["selected_k"] == selected
             and state["accepted_for_retained_training_domain"] is True and state["status"] == "accepted"
             and state["selection_provisional"] is False and len(state["slots"]) == 8
             and state["production_adopted"] is False and state["real_holdout_qualified"] is False,
             "selected_training_candidate:" + tag)
        for k, row in enumerate(state["slots"]):
            need(type(row["k"]) is int and row["k"] == k and type(row["seed"]) is int
                 and row["seed"] == int(tag) and row["qualified"] is True, "complete_ordered_slots")
            if k > selected:
                need(row["state"] == "not_run_after_first_accept" and row["physical_attempted"] is False
                     and row["decision"] is None, "unrun_later_slots_preserved")
                continue
            decision = row["decision"]
            need(row["physical_attempted"] is True and set(decision["checks"]) == GATES
                 and all(type(x) is bool for x in decision["checks"].values())
                 and decision["accepted"] is (k == selected)
                 and decision["accepted"] is all(decision["checks"].values())
                 and row["state"] == ("accepted" if k == selected else "evaluated_rejected"),
                 "all_original_five_gates")
        for role, name in (("bias", "CANDIDATE_BIAS.npz"), ("proposal", "PROPOSAL.json"), ("roles", "MODEL_ROLES.json")):
            pin = bindings["candidates"][tag][role]
            rel = "science/" + tag + "/k" + str(selected) + "/" + name
            need(pin["path"] == str(STRICT_ROOT / "science_run_v1" / rel)
                 and mf[rel] == small_pin(pin), "original_selected_member:" + tag + "/" + role)
        need(source["files"]["fixed_directions/CANDIDATE_" + tag + "_" + str(selected) + ".json"]
             == small_pin(bindings["candidates"][tag]["proposal"]), "same_frozen_S2_wrapper")
        need(reports["proposals"][tag]["seed"] == int(tag), "proposal_seed_before_models")
        strict_slot(reports["proposals"][tag])
        accepted[tag] = True
    return dict(job_id=ORIGINAL_JOB, original_H_exit_code=1, retained_H_job_id=RETAINED_JOB,
                retained_H_exit_code=0, selected_k=dict(SELECTED), original_acceptance=accepted,
                all_three_kept_regardless_of_training_acceptance=True, upstream_reverse_API_calls=4608,
                original_final_size_and_deadline_gate_executed=False,
                evaluation_role="fixed_external_distribution_retest", real_holdout_qualified=False)


def strict_slot(proposal):
    seed = proposal["seed"]
    need(type(seed) is int and str(seed) in SELECTED and type(proposal["k"]) is int
         and proposal["k"] == SELECTED[str(seed)] and proposal["schema"] == "hepta.strict-margin.stored-slot.v1"
         and proposal["status"] == "formed" and proposal["qualified"] is True
         and proposal["endpoint_evaluated"] is False and proposal["new_gradient_calls"] == 0,
         "frozen_strict_wrapper_history")
    slot = proposal["slot"]
    need(slot["schema"] == "hepta.strict-reference-margin.slot.v1" and type(slot["k"]) is int
         and slot["k"] == proposal["k"] and slot["qualified"] is True and slot["endpoint_evaluated"] is False
         and slot["actual_qplus_gradient_claimed"] is False and slot["quantized_success_guaranteed"] is False
         and slot["unknown_remainder_bounds_filled"] is False and slot["new_gradient_calls"] == 0
         and same(slot["scale"], {"numerator_hex": "0x1", "denominator_hex": hex(1 << slot["k"])}),
         "frozen_slot_semantics")
    need(set(slot["algebraic_gates"]) == {"negative_MAC_half_margin", "negative_pixel_half_margin",
                                         "quality_half_margin", "root_half_margin"}
         and all(v is True for v in slot["algebraic_gates"].values()), "stored_four_reference_guards")
    for role in ("producer", "independent"):
        need(proposal[role]["complete"] is True and proposal[role]["qualified"] is True
             and proposal[role]["status"] == ("formed" if role == "producer" else "verified"),
             "saved_slot_formation_and_independent_check")
    words = {}
    for role in ("original_bias_hex", "proposed_bias_hex"):
        hs = slot[role]
        need(type(hs) is list and len(hs) == 64 and all(type(h) is str and len(h) <= 32 for h in hs),
             "sixty_four_f64_words")
        values = tuple(float.fromhex(h) for h in hs)
        need(all(math.isfinite(v) and v.hex() == h for v, h in zip(values, hs)), "finite_canonical_bias_words")
        words[role] = values
    need(hashlib.sha256(struct.pack("<64d", *words["proposed_bias_hex"])).hexdigest()
         == slot["candidate_bias_sha256"], "stored_candidate_word_digest")
    return slot


def upstream(root, bindings):
    pins = contract_pins(bindings)
    parent = Path(bindings["mechanical_source_freeze"]["path"]).parent
    fid = identity(parent / "SOURCE_FREEZE.json")
    need(fid == small_pin(bindings["mechanical_source_freeze"]), "mechanical_parent_freeze")
    frozen = read_pin(bindings["mechanical_source_freeze"])
    need(frozen["schema"] == "hepta.root-law-bias.freeze.v1"
         and frozen["locations"]["frozen_root"] == str(parent)
         and inventory(parent) == frozen["files"] | {"SOURCE_FREEZE.json": fid}, "mechanical_parent_closed_tree")
    mapping = json.loads((root / "MECHANICAL_REFERENCES.json").read_bytes())
    need(mapping["schema"] == "hepta.usps.mechanical-references.v1" and mapping["parent_publication"] == PARENT
         and len(mapping["files"]) == 19, "mechanical_source_contract")
    references = {}
    for name, row in mapping["files"].items():
        original, relative = Path(row["path"]), Path(name)
        need(not relative.is_absolute() and ".." not in relative.parts and original == parent / relative,
             "same_parent_member")
        expected = small_pin(row)
        need(frozen["files"][name] == expected and identity(original) == expected
             and identity(root / name) == expected, "mechanical_bytes:" + name)
        references[name] = dict(original=row, actual=expected)
    observed = {}
    for role, row in pins.items():
        actual = identity(Path(row["path"]))
        need(actual == small_pin(row), "unchanged_input:" + role)
        observed[role] = dict(path=row["path"], **actual)
    reports = load_reports(bindings)
    provenance = validate_reports(bindings, reports)
    strict_root = Path(bindings["strict_source_freeze"]["path"]).parent
    strict_fid = small_pin(bindings["strict_source_freeze"])
    need(inventory(strict_root) == reports["source"]["files"] | {"SOURCE_FREEZE.json": strict_fid},
         "original_strict_source_closed_tree")
    need(identity(parent / "SOURCE_FREEZE.json") == fid
         and identity(strict_root / "SOURCE_FREEZE.json") == strict_fid, "stable_parent_source_freezes")
    return dict(parent_source_freeze=fid, strict_source_freeze=strict_fid,
                references=references, inputs=observed, retained_candidate_provenance=provenance,
                scope="All fixed candidates and original raw archive hashed without decoding; original H1 retained.")
