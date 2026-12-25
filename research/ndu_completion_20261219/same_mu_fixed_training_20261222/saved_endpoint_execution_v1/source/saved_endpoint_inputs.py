"""Authenticate one closed same-mu run and adapt fixed saved NPY bytes; no model."""
import hashlib
import json
import struct
from baseline_io import Reads

CAPS = dict(NPZ_open_attempts=5, NPZ_open_returned=5,
    NPY_member_read_attempts=17, NPY_member_read_returned=17,
    NPY_uncompressed_bytes_read=1 << 20)
DATA = {"x.npy", "target.npy", "label.npy", "id.npy"}
ENDPOINT = {"metrics.npy", "root_moment_eta5.npy", "quality.npy", "pixel.npy",
            "macs.npy", "utility.npy", "route_mass.npy"}
ENDPOINT.add("id.npy")
BASELINE = {"id.npy", "metrics.npy", "train_ids.npy"}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def pin(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}


def prepare(raw, plan, review, checkpoint, report):
    reader = Reads(checkpoint, CAPS)
    report.update(stage="producer_admission", completed=False, first_error=None,
                  column_word_checks=0, decoded_id_words=0, member_evidence={})
    try:
        checkpoint()
        need(set(raw) == set(plan["files"]), "fixed_eight_inputs")
        need(all(pin(raw[k]) == plan["files"][k]["pin"] for k in raw),
             "whole_current_input_pins")
        h = review["H"]
        need(review["schema"] == "ndu.same-mu-fixed-fit.root-actual-review.v1"
             and h["job_id"] == plan["producer_H"]["job_id"]
             and h["request_digest"] == plan["producer_H"]["request_digest"]
             and type(h["exit_code"]) is int and h["exit_code"] == 0
             and h["state"] == "succeeded"
             and all(h[k] is True for k in ("output_complete", "output_durable",
                                            "terminal_publication_confirmed"))
             and h["timed_out"] is False and h["cancelled"] is False
             and h["logs"]["stdout_eof"] is True and h["logs"]["stderr_eof"] is True,
             "closed_original_producer_H")
        outer, fit, manifest = (json.loads(raw[k]) for k in ("outer", "fit", "manifest"))
        need(manifest == review["native_manifest"] == plan["inner_manifest"]
             and len(manifest) == 18, "complete_original_manifest")
        for key, member in (("fit","RESULT.json"), ("initial","initial_training.npz"),
                            ("final","final_training.npz"), ("baseline","context_baseline.npz")):
            need(manifest[member] == plan["files"][key]["pin"], "selected_manifest_member")
        need(outer["schema"] == "hepta.same-mu.fixed-fit-result.v1"
             and outer["passed"] is True and type(outer["exit_code"]) is int
             and outer["exit_code"] == 0 and outer["first_error"] is None
             and outer["final_errors"] == []
             and outer["attempted"] == outer["completed"] == ["same_mu_n1"]
             and outer["not_started"] == [] and set(outer["runs"]) == {"same_mu_n1"}
             and outer["runs"]["same_mu_n1"] == fit, "closed_outer_inner_join")
        need(outer["source_inputs_before_passed"] is True
             and outer["source_inputs_runtime_after_passed"] is True
             and len(outer["critical_before"]) == 14
             and outer["critical_before"] == outer["critical_after"]
             and outer["runtime_gate_IO"]["cleanup_errors"] == [],
             "producer_source_and_runtime_closed")
        old_reads = outer["source_IO"]
        need(old_reads["file_checks"] == old_reads["reads_attempted"] ==
             old_reads["reads_returned"] == len(old_reads["observations"]) == 62
             and all(r["stable"] is True and r["error"] is None
                     and r["expected"] == r["observed"] for r in old_reads["observations"]),
             "all_producer_read_receipts")
        need(outer["fixture"] == plan["prior_qualification_receipt"],
             "original_sixteen_case_receipt_unchanged")
        profile, w = outer["profile"], fit["selected_compute_work"]
        need(profile["profile"] == plan["training_profile"]
             and profile["metric_order"] == ["moment_eta5","negative_quality","pixel","mac_over_18000"]
             and fit["seed"] == 1103 and fit["arm"] == "joint"
             and fit["training_objective"] == "uniform_P1078_root_moment_eta5"
             and fit["eta"] == 5 and fit["epsilon"] == fit["dual_step"] == 1/512
             and fit["dual_cap"] == 1 and fit["dual_initial"] == "zero"
             and fit["context_seed"] == 1201103 and fit["leaf_seed"] == 1401103
             and fit["completed_updates"] == 600 and fit["external_inputs_read"] is False
             and fit["hard_gate_evaluation"] == "not_evaluated",
             "fixed_original_training_scope")
        need(outer["fit_work"]["same_mu_n1"] == w and w["numerical_completed"] is True
             and w["phase"] == "final_output" and w["first_error"] is None
             and w["cleanup_errors"] == [], "complete_original_work")
        for name in ("begin", "context_draw", "form", "backward", "optimizer", "dual", "selected"):
            need(w[name+"_attempted"] == w[name+"_returned"] == 600, "six_hundred:"+name)
        need(w["completed_steps"] == w["completed_updates"] == 600
             and w["dual_records"] == 601
             and w["observed_batches_sha256"] == w["saved_batch_prefix_sha256"] ==
                 outer["batch_sha256"] == plan["batch_sha256"]
             and outer["context_draws_precomputed"] is False,
             "completed_draw_and_dual_chain")
        full = w["full_score_calls"]
        need(len(full) == 34 and w["full_summary_contexts"] == 2156,
             "two_complete_full_score_passes")
        for i, row in enumerate(full):
            checkpoint()
            offset, count = (i % 17) * 64, min(64, 1078 - (i % 17) * 64)
            x = row["work"]
            need(row["phase"] == ("initial" if i < 17 else "final")
                 and row["offset"] == offset and row["contexts"] == count
                 and row["returned"] is True and x["completed"] is True
                 and x["first_error"] is None
                 and x["linear_attempted_mac"] == x["linear_returned_mac"] == 646432*count
                 and x["moment_exp_attempted_elements"] == x["moment_exp_returned_elements"] == 320*count
                 and all(v["returned"] is True for v in x["metric_events"]),
                 "full_score_actual_return_and_cost")
        need(w["baseline"]["before"] == w["baseline"]["after"]
             and w["baseline"]["before"]["error"] is None
             and w["baseline"]["before"]["finite_range_checked"] is True
             and w["api"]["before"] == w["api"]["after"], "baseline_and_API_stable")
        for name in ("train", "cohort"):
            wanted = plan["files"][name]
            matches = [r for r in old_reads["observations"]
                       if r["path"] == wanted["path"] and r["observed"] == wanted["pin"]]
            need(len(matches) == 2, "producer_original_data_before_after:"+name)
        report["producer"] = dict(H=plan["producer_H"], source_ref=review["source_ref"],
            dispatch_ref=review["dispatch_ref"], actual_ref=plan["actual_ref"],
            original_work=review["work"], original_hard_gate="not_evaluated",
            scope="authenticated closed producer; original model/runtime are not rerun or requalified")
        report["stage"] = "selected_NPY_reads"
        def take(key, inventory, layouts):
            values, evidence = reader.selected(raw[key], inventory, layouts, checkpoint)
            report["member_evidence"][key] = evidence
            return values
        train = take("train", DATA, {"id.npy":("<i8",(1078,))})
        cohort = take("cohort", DATA, {"id.npy":("<i8",(512,))})
        layouts = {"metrics.npy":("<f8",(1078,4)), "id.npy":("<i8",(1078,))}
        layouts.update({n+".npy":("<f8",(1078,)) for n in ("root_moment_eta5","quality","pixel","macs")})
        initial, final = (take(k, ENDPOINT, layouts) for k in ("initial","final"))
        baseline = take("baseline", BASELINE, {"id.npy":("<i8",(512,)),
            "metrics.npy":("<f8",(512,4)), "train_ids.npy":("<i8",(1078,))})
        need(initial["id.npy"] == final["id.npy"] == train["id.npy"] == baseline["train_ids.npy"]
             and cohort["id.npy"] == baseline["id.npy"], "original_train_and_C512_ID_bytes")
        ids = [x[0] for x in struct.iter_unpack("<q",cohort["id.npy"])]
        report["decoded_id_words"] = len(ids)
        need(ids == outer["constraint_ids"], "producer_C512_order")
        b = w["baseline"]["before"]
        need(pin(train["id.npy"]) == b["train_ids"]
             and pin(cohort["id.npy"]) == b["constraint_ids"]
             and pin(baseline["metrics.npy"]) == b["values"] == b["contract_copy"],
             "producer_baseline_payload_pins")
        for values in (initial, final):
            for i in range(1078):
                checkpoint()
                row, field = 32*i, 8*i
                need(values["metrics.npy"][row:row+8] ==
                     values["root_moment_eta5.npy"][field:field+8], "moment_column_word")
                need(values["metrics.npy"][row+16:row+24] ==
                     values["pixel.npy"][field:field+8], "pixel_column_word")
                q = int.from_bytes(values["quality.npy"][field:field+8], "little")
                minus_q = int.from_bytes(values["metrics.npy"][row+8:row+16], "little")
                need(minus_q == (q ^ (1 << 63)), "negative_quality_column_word")
                report["column_word_checks"] += 3
        reader.require_closed()
        need(reader.actual["NPZ_open_returned"] == 5
             and reader.actual["NPY_member_read_returned"] == 17, "complete_fixed_NPY_reads")
        payload = dict(train_ids_before=initial["id.npy"], train_ids_after=final["id.npy"],
            constraint_ids=cohort["id.npy"], baseline_ids=baseline["id.npy"],
            metrics_before=initial["metrics.npy"], metrics_after=final["metrics.npy"],
            baseline_metrics=baseline["metrics.npy"], macs_before=initial["macs.npy"],
            macs_after=final["macs.npy"])
        report.update(completed=True, stage="nine_payloads_ready",
                      payload_pins={k:pin(v) for k,v in payload.items()})
        return payload
    except BaseException as error:
        report["first_error"] = dict(type=type(error).__name__,message=str(error)[:1000])
        raise
    finally:
        report["NPZ_reads"] = reader.report()
