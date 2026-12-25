"""Admit the three root-law candidates before this fixed external-distribution retest."""
import hashlib
from pathlib import Path
import numpy as np
import torch
from bias_edit import BiasEdit, KEY
from forward_ledger import need
from pinned_inputs import arrays, identity_file, load_model, model_identity, read_json, raw

SEEDS = (7103, 8207, 9301)
RAW_SHA = "a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e"


def pins(bindings):
    need(bindings["schema"] == "hepta.usps.root-law-retest-inputs.v1"
         and bindings["seeds"] == list(SEEDS)
         and set(bindings["models"]) == set(bindings["candidates"]) == {str(s) for s in SEEDS},
         "fixed_complete_input_roles")
    scope = bindings["scope"]
    need(scope["evaluation_role"] == "fixed_external_distribution_retest"
         and scope["official_test_domain_previously_exposed"] is True
         and scope["real_holdout_qualified"] is False
         and scope["candidate_fit_or_selection_on_this_data"] is False
         and scope["planned_only"] is False, "explicit_exposed_domain_scope")
    need(bindings["raw"]["bytes"] == 1831726 and bindings["raw"]["sha256"] == RAW_SHA,
         "same_original_usps_archive")
    result = {"raw": bindings["raw"], "producer_source_freeze": bindings["producer_source_freeze"]}
    need(set(bindings["producer_run"]) == {"start", "terminal", "outer_result", "driver_result", "result", "manifest"},
         "complete_original_producer_receipts")
    result.update({"producer/" + k: v for k, v in bindings["producer_run"].items()})
    for seed in SEEDS:
        tag = str(seed)
        need(set(bindings["models"][tag]) == {"actor", "generator", "checkpoint"}
             and set(bindings["candidates"][tag]) == {"bias", "proposal", "roles"}, "all_three_weight_roles")
        result.update({tag + "/model/" + k: v for k, v in bindings["models"][tag].items()})
        result.update({tag + "/candidate/" + k: v for k, v in bindings["candidates"][tag].items()})
    return result


def snapshot(bindings):
    observed = {}
    for role, pin in pins(bindings).items():
        need(isinstance(pin, dict) and set(pin) == {"path", "bytes", "sha256"}
             and isinstance(pin["path"], str) and type(pin["bytes"]) is int and pin["bytes"] > 0
             and isinstance(pin["sha256"], str) and len(pin["sha256"]) == 64, "actual_pin_required:" + role)
        path = Path(pin["path"])
        actual = identity_file(path)
        need(path.stat().st_nlink == 1 and actual == {k: pin[k] for k in ("bytes", "sha256")},
             "unchanged_single_link_input:" + role)
        observed[role] = dict(path=pin["path"], **actual)
    need(len(observed) == 26, "twenty_six_input_roles")
    return observed


def parent_reports(bindings):
    source = read_json(bindings["producer_source_freeze"], 1048576)
    plan = source["plan"]["science"]
    need(source["schema"] == "hepta.root-law-bias.freeze.v1"
         and plan["seeds"] == list(SEEDS) and plan["inputs_per_seed"] == 512
         and plan["bias_coordinates"] == 64 and plan["bias_Linf_radius"] == "1/16"
         and plan["proposals_per_seed"] == 1 and plan["preference"]["eta"] == 5,
         "frozen_parent_experiment")
    run = {k: read_json(v, 1 << 24) for k, v in bindings["producer_run"].items()}
    terminal, outer, driver, result = (run[k] for k in ("terminal", "outer_result", "driver_result", "result"))
    job = run["start"]["job"]
    need(job["id"] == terminal["job_id"] == bindings["producer_job_id"]
         and job["request_digest"] == bindings["producer_request_digest"] and job["host"] == "rog",
         "same_actual_parent_job")
    argv = job["args"]
    for flag, expected in (("--root", source["locations"]["frozen_root"]),
                           ("--output", source["locations"]["science"]["outer_output"]),
                           ("--freeze-sha256", bindings["producer_source_freeze"]["sha256"]),
                           ("--publication", bindings["producer_source_publication"]), ("--phase", "science")):
        need(argv.count(flag) == 1 and argv[argv.index(flag) + 1] == expected, "parent_actual_argv:" + flag)
    base = Path(source["locations"]["science"]["outer_output"])
    for name, suffix in (("outer_result", "RESULT.json"), ("driver_result", "science/DRIVER_RESULT.json"),
                         ("result", "science/RESULT.json"), ("manifest", "science/MANIFEST.json")):
        need(bindings["producer_run"][name]["path"] == str(base / suffix), "original_parent_output_path")
    need(terminal["state"] == "succeeded" and type(terminal["exit_code"]) is int and terminal["exit_code"] == 0
         and terminal["timed_out"] is False and terminal["output_complete"] is True
         and terminal["output_durable"] is True and terminal["terminal_publication_confirmed"] is True,
         "actual_original_producer_terminal")
    need(outer["passed"] is True and type(outer["actual_child_exit"]) is int and outer["actual_child_exit"] == 0
         and outer["timed_out"] is False and outer["output_complete"] is True
         and outer["descendant_cleanup"]["complete"] is True
         and outer["descendant_cleanup"]["final_waitid"] == "ECHILD"
         and outer["descendant_cleanup"]["observed"] == [], "actual_original_owner_closed")
    need(outer["identity_before"] == outer["identity_after"]
         and outer["identity_before"]["source"]["publication"] == bindings["producer_source_publication"],
         "same_parent_source_publication")
    need(driver["passed"] is True and driver["science_called"] is True and driver["first_error"] is None
         and driver["errors"] == [] and driver["identity_before"] == driver["identity_after"], "original_driver_identity")
    tags = {str(s) for s in SEEDS}
    need(result["schema"] == "hepta.root-law-bias.experiment.v1" and driver["phase"] == "science"
         and result["passed"] is True and result["failure"] is None and result["work_plan_validated"] is True
         and result["plan"] == plan and result["input_before"] == result["input_after"]
         and result["array_before"] == result["array_after"]
         and set(result["proposals"]) == set(result["reference_summaries"]) == set(result["endpoint_summaries"]) == tags
         and result["all_witnesses_compared"] == 30
         and result["optimizer_steps"] == result["explicit_sampler_draws"] == 0,
         "three_actual_retained_candidates")
    need(run["manifest"]["RESULT.json"] == {k: bindings["producer_run"]["result"][k] for k in ("bytes", "sha256")},
         "original_science_result_manifest")
    for seed in SEEDS:
        tag = str(seed)
        for role, filename in (("bias", "CANDIDATE_BIAS.npz"), ("proposal", "PROPOSAL.json"), ("roles", "MODEL_ROLES.json")):
            need(bindings["candidates"][tag][role]["path"] == str(base / "science" / tag / filename),
                 "candidate_original_path")
            need(run["manifest"][tag + "/" + filename] ==
                 {k: bindings["candidates"][tag][role][k] for k in ("bytes", "sha256")}, "candidate_in_original_manifest")
        for role, pin in bindings["models"][tag].items():
            need(result["input_before"][tag + "/" + role] == pin, "same_original_model_inputs")
        reference = result["reference_summaries"][tag]
        need(reference["complete"] is True and reference["completed_rows"] == 512
             and reference["flag_restoration"] is True and reference["model_restoration"] is True
             and reference["evidence_written"] is True, "original_reference_completed_and_restored")
        need(result["model_cleanup"][tag]["restored"] is True
             and result["model_cleanup"][tag]["observer_restored"] is True
             and result["model_cleanup"][tag]["gradients_clean"] is True, "original_model_restored")
    return dict(job_id=terminal["job_id"],
                original_acceptance={s: result["endpoint_summaries"][s]["accepted_for_retained_training_domain"]
                                     for s in result["endpoint_summaries"]},
                all_three_kept_regardless_of_training_acceptance=True,
                evaluation_role="fixed_external_distribution_retest", real_holdout_qualified=False)


class PinnedRoles:
    def __init__(self, model, original, values, saved_roles, proposal):
        candidate = saved_roles["candidate_identity"]
        need(saved_roles["original_identity"] == saved_roles["current_identity"] == original
             and set(candidate) == set(original) and saved_roles["optimizer_steps"] == 0
             and saved_roles["analytic_proposals"] == 1
             and {k: v for k, v in candidate.items() if k != KEY} == {k: v for k, v in original.items() if k != KEY},
             "complete_parent_model_roles")
        need(values.shape == (64,) and values.dtype == np.float64 and np.isfinite(values).all()
             and [float(v).hex() for v in values] == proposal["proposed_bias_hex"], "actual_saved_bias")
        identity = dict(shape=[64], dtype="torch.float64", sha256=hashlib.sha256(raw(values)).hexdigest())
        old_bias = dict(model.named_parameters())["theta.image_refiner__2__bias"].detach()
        need(proposal["schema"] == "hepta.root-law-bias.proposal.v1" and proposal["rows"] == 512
             and proposal["risk_parameter"] == 5
             and proposal["radius"] == {"numerator_hex": "0x1", "denominator_hex": "0x10"}
             and proposal["nominal_step_scale"] == "1" and proposal["reference_passes"] == 1
             and proposal["candidate_count"] == 1 and proposal["line_searches"] == proposal["optimizer_steps"] == 0,
             "one_fixed_root_law_proposal")
        need(identity == candidate[KEY] and [float(v).hex() for v in old_bias] == proposal["original_bias_hex"],
             "candidate_byte_identity_before_usps_decode")
        self.impl = BiasEdit(model, original, tuple(float(v) for v in values))
        self.expected = {"baseline": original, "candidate": candidate}

    def __call__(self, role):
        result = self.impl(role)
        need(result == self.expected[role], "exact_frozen_parent_role")
        return result

    def report(self):
        result = self.impl.report()
        result.update(analytic_proposals=0, source_proposals=1, fit_calls=0,
                      expected_parent_roles=self.expected, candidate_from_frozen_parent=True)
        return result


def admit(bindings, records, checkpoint, state):
    parent = parent_reports(bindings)
    admitted = {}
    for seed in SEEDS:
        checkpoint()
        tag = str(seed)
        model, original, metadata = load_model(bindings["models"][tag], seed, records)
        state["models"][seed], state["originals"][seed] = model, original
        state["linear_bindings"][seed] = ("linear" in vars(model), vars(model).get("linear"))
        candidate = bindings["candidates"][tag]
        proposal, roles = read_json(candidate["proposal"], 1 << 24), read_json(candidate["roles"], 1 << 24)
        need(proposal["seed"] == seed, "actual_candidate_seed")
        values = arrays(candidate["bias"], records, tag + ":fixed_candidate_bias",
                        ("image_refiner_2_bias",), ("image_refiner_2_bias",))["image_refiner_2_bias"]
        edit = PinnedRoles(model, original, values, roles, proposal)
        state["edits"][seed] = edit
        need(model_identity(model) == original, "admission_made_no_parameter_edit")
        admitted[tag] = dict(original=original, candidate=edit.expected["candidate"],
                             STEP600_schema=metadata["schema"], bias=bindings["candidates"][tag]["bias"])
    need(len(admitted) == 3 and len(records) == 12 and all(r["opened"] and r["returned"] for r in records)
         and len({r["path"] for r in records}) == 12, "all_candidates_before_first_example")
    return dict(parent=parent, admitted=admitted, first_example_decode_not_started=True)
