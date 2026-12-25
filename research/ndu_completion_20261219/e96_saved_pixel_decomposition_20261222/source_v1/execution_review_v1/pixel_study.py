"""Read-only joins and the three predeclared selected saved pixel decompositions."""
import hashlib
import json
import struct
from e96_qual_owner_io import strict
from pixel_exact import need, record
from pixel_row import decompose, integers
from pixel_fold import Fold
from pixel_npz import data, row, INVENTORY, LAYOUTS, REFERENCE_INVENTORY, REFERENCE_LAYOUTS

SELECTIONS = ((7103, 2), (8207, 3), (9301, 2))
H = dict(job_id="1a2aa6f7b4c-d253-2154c",
    request_digest="d5cf86d33ed6ebd058cdf4d0da01006ac7daece261d513e2098adb0e54eca0ea",
    exit_code=0, complete=True, durable=True, terminal_confirmed=True, stdout_eof=True, stderr_eof=True)
CHECKS = {"mean_quality_nondecrease", "mean_pixel_error_nonincrease", "mean_path_MAC_nonincrease",
          "root_net_CE_strict_increase", "actual_reference_Armijo_quarter"}
ORDER = ["theta.image_refiner__2__bias[64]", "theta.image_refiner__0__bias[32]"]


def pin(value):
    return {k: value[k] for k in ("bytes", "sha256")}


def identical(a, b):
    return json.dumps(a, sort_keys=True, separators=(",", ":"), allow_nan=False) == \
           json.dumps(b, sort_keys=True, separators=(",", ":"), allow_nan=False)


class Inputs:
    def __init__(self, plan, reads, checkpoint):
        need(plan["selections"] == [dict(seed=s, k=k) for s, k in SELECTIONS]
             and plan["coordinate_order"] == ORDER and plan["rows_per_seed"] == 512
             and plan["eta"] == 5 and plan["epsilon"] == [1, 512] and plan["radius"] == [1, 16],
             "fixed_pixel_input_domain_and_parameter_order")
        self.pins, self.reads, self.checkpoint = plan["inputs"], reads, checkpoint
        need(len(self.pins) == 73 and sum(v["bytes"] for v in self.pins.values()) == 117746304,
             "seventy_three_explicit_input_pins_including_inner_result")
        self.before, self.after = {}, {}

    def get(self, name, document=False):
        self.checkpoint()
        need(name in self.pins and name not in self.before, "each_first_input_read_once")
        wanted = self.pins[name]
        raw, observed = self.reads.read(wanted["path"], pin(wanted), 8 << 20)
        self.before[name] = observed
        return strict(raw) if document else raw

    def finish(self, complete):
        for name in sorted(self.before):
            self.checkpoint()
            unused, observed = self.reads.read(self.pins[name]["path"], pin(self.pins[name]), 8 << 20)
            self.after[name] = observed
        need(self.before == self.after, "all_consumed_originals_byte_equal_after")
        if complete:
            need(set(self.before) == set(self.pins), "every_declared_input_consumed")
        self.reads.require_closed()

    def report(self):
        return dict(before=self.before, after=self.after,
                    not_read=sorted(set(self.pins)-set(self.before)), reader=self.reads.report())


def admit(inputs, public, proof_sources):
    need(type(public) is dict and set(public) == set(H)
         and type(public["exit_code"]) is int and public == H,
         "same_closed_original_H_actual_zero_not_a_new_authorization")
    manifest, freeze = inputs.get("endpoint_manifest", True), inputs.get("endpoint_freeze", True)
    parent, driver = inputs.get("parent", True), inputs.get("driver", True)
    inner, search = inputs.get("inner", True), inputs.get("search", True)
    order = inputs.get("input_order", True)
    em, er = inputs.get("E96_manifest", True), inputs.get("E96_result", True)
    need(type(manifest) is dict and len(manifest) == 483, "complete_original_parent_inventory")
    for name, wanted in inputs.pins.items():
        if "endpoint_member" in wanted:
            need(manifest[wanted["endpoint_member"]] == pin(wanted), "parent_member_pin:" + name)
        if "E96_member" in wanted:
            need(em["files"][wanted["E96_member"]] == pin(wanted), "E96_member_pin:" + name)
    need(em["schema"] == "hepta.e96.science-output-manifest.v1"
         and em["files"]["science/RESULT.json"] == pin(inputs.pins["E96_result"]),
         "complete_E96_output_provenance")
    frozen_root = inputs.pins["endpoint_freeze"]["path"].rsplit("/", 1)[0]
    need(freeze["schema"] == "hepta.root-law-bias.freeze.v1"
         and freeze["locations"]["frozen_root"] == frozen_root, "same_physical_source_freeze")
    for source in proof_sources:
        if source["path"].startswith(frozen_root + "/"):
            name = source["path"][len(frozen_root)+1:]
            need(pin(freeze["files"][name]) == pin(source), "original_proof_source_in_freeze:" + name)
    expected_source = dict(freeze["files"])
    expected_source["SOURCE_FREEZE.json"] = pin(inputs.pins["endpoint_freeze"])
    need(len(expected_source) == 110 and identical(parent["identity_before"]["source"]["files"], expected_source)
         and identical(parent["identity_before"], driver["identity_before"])
         and driver["publication"] == parent["identity_before"]["source"]["publication"]
         == "757659c1f3e59f327817f573dc57ba526b54180d"
         and parent["science"]["acceptance"] == {str(s): True for s, k in SELECTIONS},
         "same_published_110_sources_and_parent_child_identity")
    cleanup = parent.get("descendant_cleanup", {})
    need(parent["passed"] is True and parent["phase"] == "science"
         and type(parent["actual_child_exit"]) is int and parent["actual_child_exit"] == 0
         and parent["output_complete"] is True and parent["timed_out"] is False
         and parent["first_error"] is None and parent["errors"] == parent["io_errors"] == []
         and cleanup.get("complete") is True and cleanup.get("final_waitid") == "ECHILD"
         and cleanup.get("observed") == []
         and parent["identity_before"] is not None
         and identical(parent["identity_before"], parent["identity_after"]), "closed_physical_parent")
    need(driver["passed"] is True and driver["science_called"] is True and driver["phase"] == "science"
         and driver["first_error"] is None and driver["errors"] == []
         and driver["worker_failure"] is None
         and identical(driver["identity_before"], driver["identity_after"]), "closed_original_driver")
    need(inner["schema"] == "hepta.e96.robust-vertex-backtrack-result.v1"
         and inner["passed"] is True and inner["failure"] is None
         and identical(inner["search"], search) and identical(inner["endpoint_summaries"], search["seeds"])
         and identical(inner["input_before"], inner["input_after"])
         and identical(inner["array_before"], inner["array_after"]), "closed_inner_trial_and_input_chain")
    need(er["schema"] == "hepta.e96.reference-projection-experiment.v1" and er["passed"] is True
         and er["failure"] is er["finalization_failure"] is None
         and identical(er["inputs"]["before"], er["inputs"]["after"])
         and identical(er["arrays_before"], er["arrays_after"]), "closed_original_E96_reference")
    ids = order["ids"]
    need(order["indices"] == list(range(512)) and len(ids) == len(set(ids)) == 512
         and all(type(v) is int for v in ids)
         and pin(order["training_data"]) == pin(inputs.pins["training_data"])
         and order["training_data"]["path"] == inputs.pins["training_data"]["path"]
         and identical(inner["input_before"]["data"], order["training_data"])
         and pin(er["inputs"]["before"]["data"]) == pin(inputs.pins["training_data"]), "same_training_512_contexts")
    need(search["complete"] is True and search["failed"] is search["active"] is None
         and search["cursor"] == 24 and search["completed_trials"] == search["physical_attempts"] == 10
         and search["started_seeds"] == [7103, 8207, 9301] and len(inner["trials"]) == 10,
         "closed_original_ten_trials_not_twenty_four_physical_runs")
    found = []
    for k in range(8):
        for seed, accepted_k in SELECTIONS:
            slot = search["seeds"][str(seed)]["slots"][k]
            need((slot["seed"], slot["k"]) == (seed, k) and slot["qualified"] is True,
                 "fixed_original_k_major_slots")
            if k > accepted_k:
                need(slot["state"] == "not_run_after_first_accept" and slot["physical_attempted"] is False
                     and slot["decision"] is None, "fourteen_unrun_slots_remain_unknown")
                continue
            trial = inner["trials"][len(found)]
            need(slot["physical_attempted"] is True and (trial["seed"], trial["k"]) == (seed, k)
                 and trial["complete"] is trial["restored"] is trial["observer_restored"] is True
                 and trial["gradients_clean"] is trial["evidence_closed"] is True
                 and trial["failure"] is trial["partial_preservation"] is None
                 and trial["cleanup_errors"] == [] and trial["witnesses_compared"] == 10
                 and identical(trial["decision"], slot["decision"]), "original_closed_trial_in_order")
            decision = trial["decision"]
            need(set(decision["checks"]) == CHECKS and type(decision["accepted"]) is bool,
                 "original_five_gate_schema")
            if k == accepted_k:
                need(slot["state"] == "accepted" and decision["accepted"] is True
                     and all(v is True for v in decision["checks"].values())
                     and trial["summary"]["CE_evaluation_status"] == "evaluated", "same_selected_five_gate_endpoint")
            else:
                need(slot["state"] == "cheap_rejected" and decision["accepted"] is False
                     and trial["summary"]["CE_evaluation_status"] == "not_evaluated"
                     and decision["checks"]["root_net_CE_strict_increase"] is None
                     and decision["checks"]["actual_reference_Armijo_quarter"] is None,
                     "seven_cheap_rejections_do_not_acquire_CE")
            found.append((seed, k))
    for seed, k in SELECTIONS:
        sr = search["seeds"][str(seed)]
        need(sr["selected_k"] == k and sr["selection_provisional"] is False
             and sr["accepted_for_retained_training_domain"] is True, "unchanged_original_selection")
        binding, reference = inner["model_bindings"][str(seed)], er["reference_summaries"][str(seed)]
        need(reference["complete"] is reference["model_restoration"] is reference["flag_restoration"] is True
             and reference["observer_restored"] is reference["computations_complete"] is True
             and reference["cleanup_failures"] == []
             and reference["completed_rows"] == reference["returned_rows"] == reference["old_64_replayed_rows"] == 512
             and len(binding["identity"]) == 21
             and identical(binding["identity"], reference["final_model_identity"])
             and identical(binding["identity"], reference["fixed_weight_binding"]["full_model_identity"])
             and binding["checkpoint_pin"] == reference["fixed_weight_binding"]["STEP600"],
             "same_STEP600_all_21_roles_and_full_96_reference")
    return inner, er, ids, dict(original_H=public, selections=[dict(seed=s, k=k) for s, k in SELECTIONS],
        physical_trials=10, cheap_rejected_with_CE_unknown=7, later_unrun_unknown=14,
        new_model_calls=0, new_AD_calls=0, new_LP_calls=0, new_exp_log_calls=0)

def actual_steps(slot, binding, seed, k, work):
    need(slot["seed"] == seed and slot["k"] == k and slot["qualified"] is True
         and slot["status"] == "word_reference_qualified" and slot["coordinate_order"] == ORDER
         and slot["epsilon"] == [1, 512] and slot["eta"] == 5
         and slot["box_norm"] == "infinity" and slot["reference_rows_checked"] == 2048
         and slot["all_original_rows_rechecked_on_actual_stored_step"] is True,
         "original_qualified_full96_word_slot")
    old, new = slot["old_original_bias_hex"], slot["new_original_bias_hex"]
    final = slot["old_proposed_bias_hex"] + slot["new_proposed_bias_hex"]
    need(len(old) == 64 and len(new) == 32 and len(final) == 96
         and old == binding["old_bias_hex"] and new == binding["new_bias_hex"]
         and len(slot["actual_steps"]) == 96 and len(slot["hard_bounds"]) == 1536,
         "final_inward_adjusted_words_and_complete_pixel_bounds")
    steps = []
    for original, proposed, saved in zip(old+new, final, slot["actual_steps"]):
        a, b = work.from_dyadic(work.literal(original)), work.from_dyadic(work.literal(proposed))
        delta = work.fop("sub", b, a)
        need(delta == work.parse(saved), "actual_word_displacement_recomputed_from_final_words")
        steps.append(delta)
    radius = work.frac(1, 16 << k)
    need(work.parse(slot["radius"]) == radius and work.parse(slot["scale"]) == work.frac(1, 1 << k)
         and max(abs(v) for v in steps) == work.parse(slot["actual_step_norm_inf"])
         and all(abs(v) <= radius for v in steps), "original_actual_step_box")
    for prefix, values, width, role in (
        ("old", old, 64, "parameter::theta.image_refiner__2__bias"),
        ("new", new, 32, "parameter::theta.image_refiner__0__bias")):
        raw = b"".join(struct.pack("<d", float.fromhex(v)) for v in values)
        need(binding["identity"][role] == dict(dtype="torch.float64", shape=[width],
             sha256=hashlib.sha256(raw).hexdigest()), "original_checkpoint_bias_bytes")
        raw = b"".join(struct.pack("<d", float.fromhex(v)) for v in slot[prefix+"_proposed_bias_hex"])
        need(hashlib.sha256(raw).hexdigest() == slot[prefix+"_candidate_bias_sha256"],
             "actual_candidate_bias_bytes")
    return steps


def execute(inputs, work, output, checkpoint, public, proof_sources, state):
    inner, reference, ids, lineage = admit(inputs, public, proof_sources)
    state["lineage"] = lineage
    original, target_evidence = data(inputs.get("training_data"), inputs.reads, checkpoint)
    need(integers(original["id.npy"]) == ids, "target_payload_same_original_ids")
    state["target_members"] = target_evidence
    state["seeds"] = {str(s): dict(k=k, complete=False, rows=0, started=False) for s, k in SELECTIONS}
    completed = []
    for seed, k in SELECTIONS:
        item = state["seeds"][str(seed)]
        item["started"] = True
        prefix = str(seed)+"/"
        slot, summary = inputs.get(prefix+"slot", True), inputs.get(prefix+"summary", True)
        trial, decision = inputs.get(prefix+"trial", True), inputs.get(prefix+"decision", True)
        saved = next(t for t in inner["trials"] if (t["seed"], t["k"]) == (seed, k))
        need(identical(trial, saved) and identical(summary, trial["summary"])
             and identical(decision, trial["decision"]), "three_complete_selected_original_documents")
        need(slot["input_ids"] == ids, "same_slot_reference_identifiers")
        steps = actual_steps(slot, inner["model_bindings"][str(seed)], seed, k, work)
        raw = inputs.get(prefix+"reference")
        values, evidence = inputs.reads.selected(raw, REFERENCE_INVENTORY, REFERENCE_LAYOUTS, checkpoint)
        del raw
        need(integers(values["ids.npy"]) == ids, "E96_gradient_same_fixed_ID_order")
        item["reference_members"], item["actual_steps"] = evidence, [record(v) for v in steps]
        fold, name = Fold(work), "S"+str(seed)+"_k"+str(k)+"_ROWS.jsonl.gz"
        for start in range(0, 512, 32):
            checkpoint()
            raw = inputs.get(prefix+"arrays/"+str(start))
            arrays, evidence = inputs.reads.selected(raw, INVENTORY, LAYOUTS, checkpoint)
            del raw
            need(integers(arrays["input_index.npy"]) == list(range(start, start+32))
                 and integers(arrays["ids.npy"]) == ids[start:start+32], "full_volume_index_and_id_order")
            item.setdefault("volumes", []).append(dict(start=start, members=evidence))
            for offset in range(32):
                checkpoint()
                index = start+offset
                state["active"] = dict(seed=seed, k=k, input_index=index)
                exact, evidence = decompose(row(arrays, "baseline", offset), row(arrays, "candidate", offset),
                    original["target.npy"][index*256:(index+1)*256],
                    values["gradients.npy"][(index*3+2)*96*8:(index*3+3)*96*8], steps, work)
                line = fold.add(index, ids[index], exact, evidence)
                need(len((json.dumps(line, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode())
                     <= 65536, "predeclared_row_serialization_64KiB")
                output.append(name, line)
                item["rows"] += 1
            del arrays
        diagnostic = fold.finish(summary, slot)
        output.close_stream(name)
        need(not output.errors, "row_stream_closed_before_diagnostic")
        diagnostic.update(seed=seed, k=k, original_summary_pin=inputs.before[prefix+"summary"],
            original_slot_pin=inputs.before[prefix+"slot"], reference_pin=inputs.before[prefix+"reference"])
        target = "S"+str(seed)+"_k"+str(k)+"_DIAGNOSTIC.json"
        output.json(target, diagnostic)
        item.update(complete=True, diagnostic=target, row_stream=name,
            actual_pixel_support=diagnostic["actual_pixel_support"])
        completed.append(dict(seed=seed, k=k, diagnostic=target, row_stream=name))
        state["active"] = None
        del values, fold, diagnostic
    return dict(passed=True, complete=True, selected_endpoints=completed, rows=1536,
        pixel_support_pass_is_not_assumed=True, parameter_curvature=None, AD_error=None,
        new_model_calls=0, new_AD_calls=0, new_LP_calls=0, new_exp_log_calls=0)
