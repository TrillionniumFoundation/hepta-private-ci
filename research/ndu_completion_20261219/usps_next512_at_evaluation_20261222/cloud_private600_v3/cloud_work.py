"""One bounded scientific child. The existing private600 runner remains the only Owner."""
import os
from pathlib import Path
import signal
import time
from cloud_bytes import IO, SegmentedOutput, need, pin, canonical, unique, ARTIFACTS, OUTPUT_NAMESPACE
from cloud_packet import data_members, unpack_prefix, PREFIX_NAMES
from cloud_admission import (SERIES, SCIENCE_BUNDLE, owner_inputs, input_after,
                             authorization, accepted_numeric)
from cloud_epoch import load_science, sources_after, configure, snapshot, fixed_numeric_qualification

WORK_SECONDS, FINAL_SECONDS, ALARM_SECONDS = 480, 540, 550
RESULT_CAP, EPOCH_CAP, FAILURE_CAP = 2 << 20, 3 << 20, 16 << 20


def error_record(error):
    return dict(type=type(error).__name__, message=str(error)[:1200])


def allowed_outputs(stage, group):
    result = {"RUN_START.json": 16384, "EPOCH_BEFORE.json": EPOCH_CAP,
              "EPOCH_AFTER.json": EPOCH_CAP, "RESULT.json": RESULT_CAP,
              "FAILURE.json": FAILURE_CAP}
    if stage == "qualification":
        result["QUALIFICATION.json"] = 4 << 20
    elif stage == "group":
        for index in range(8*group, 8*(group+1)):
            for role, cap in (("INTENT", 16384), ("AUDIT", 8 << 20), ("SCORE", 32768), ("COMMIT", 65536)):
                result["%s_%04d.json" % (role, index)] = cap
        result["CHECKPOINT_G%02d.json" % group] = 262144
        if group == 0:
            result["FACTOR.json"] = 65536
    else:
        result["ALL512_COMPARISONS.json"] = 4 << 20
    return result


class ScoreReader:
    output_namespace = OUTPUT_NAMESPACE
    def __init__(self, records):
        self.records = records
    def __call__(self, name, expected, maximum):
        raw = self.records[name]
        need(type(raw) is bytes and 0 < len(raw) <= maximum and pin(raw) == expected,
             "authenticated_original_logical_score_bytes")
        return raw


def main(entry_path, embedded, bootstrap_start, io):
    start = bootstrap_start
    work = Path.cwd()
    need(type(io) is IO and io.deadline == start + WORK_SECONDS, "one_bootstrap_and_science_IO_ledger")
    record = dict(schema="hepta.usps-cloud.child-result.v1", series=SERIES,
        stage=None, group=None, passed=False, first_error=None, final_errors=[],
        source_before={}, source_after={}, input_before={}, input_after={},
        phase="original_owner_admission", source_freeze_sha256=None,
        original_owner=None, prefix_decode={}, restore={}, preparation=None,
        epoch_before=None, epoch_after=None, epoch_equal=False, numeric_acceptance=None,
        qualification=None, scientific=None, book=None, output_pins={}, physical_IO=None,
        automatic_retry=False, no_new_process_owner=True, original_science_sources=32,
        real_holdout_qualified=False, physical_feasibility=None,
        wall_seconds=600, work_seconds=WORK_SECONDS, final_seconds=FINAL_SECONDS,
        model_or_exp_equivalence_to_ROG_claimed=False)
    writer = owner = prepared = data = prep_work = rows = science_before = fenv = None
    scientific = book = qualification = None
    outer_root, science_root = work / "outer_sources", work / "science_sources"
    def remember(error, phase, secondary=False):
        item = dict(phase=phase, **error_record(error))
        if not secondary and record["first_error"] is None:
            record["first_error"] = item
        else:
            record["final_errors"].append(item)
    def put(name, value, cap):
        raw = canonical(value, cap)
        observed = writer(name, raw)
        record["output_pins"][name] = observed
        return observed
    def alarm(_signum, _frame):
        raise TimeoutError("bounded_private600_child_alarm")
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, start + ALARM_SECONDS - time.monotonic()))
    try:
        # Bootstrap only materialized these same embedded source bytes; every one is read again here.
        need({p.name for p in outer_root.iterdir()} == set(embedded), "exact_outer_source_inventory")
        for name, text in embedded.items():
            raw = text.encode("utf-8")
            _, record["source_before"][name] = io.read(outer_root/name, 65536, pin(raw), private=True)
        bodies, record["input_before"], owner = owner_inputs(io, work, entry_path)
        record["original_owner"] = owner
        science_bundle = unique(bodies["SCIENCE_SOURCES.json"])
        science_pins = {r["name"]: {k: r[k] for k in ("bytes", "sha256")} for r in science_bundle["files"]}
        freeze = dict(schema="hepta.usps-cloud.complete-source-freeze.v1",
            entry=owner["entry"]["pin"], outer={n: pin(t.encode("utf-8")) for n, t in embedded.items()},
            science=science_pins, science_bundle=SCIENCE_BUNDLE)
        freeze_raw = canonical(freeze, 32768)
        record["source_freeze_sha256"] = pin(freeze_raw)["sha256"]
        auth = authorization(bodies["CLOUD_AUTH.json"], bodies, owner, record["source_freeze_sha256"])
        stage, group = auth["stage"], auth["group"]
        record.update(stage=stage, group=group, authorization_pin=pin(bodies["CLOUD_AUTH.json"]),
                      stage_key=auth["stage_key"], owning_task=auth["owning_task"],
                      provider_request_id=auth["provider_request_id"],
                      expected_submit_key=auth["submit_key"], source_freeze=freeze)
        writer = SegmentedOutput(io, work, allowed_outputs(stage, group), stage=stage, group=group)
        put("RUN_START.json", dict(schema="hepta.usps-cloud.stage-intent.v1",
            series=SERIES, stage=stage, group=group, source_freeze=pin(freeze_raw),
            stage_key=auth["stage_key"], owning_task=auth["owning_task"],
            provider_request_id=auth["provider_request_id"], submit_key=auth["submit_key"],
            authorization=pin(bodies["CLOUD_AUTH.json"]), inputs={k: pin(v) for k,v in bodies.items()},
            identity={k: owner["attestation"][k] for k in
                      ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")},
            current_stage_must_not_be_replayed=True), 16384)
        record["phase"] = "original_data_source_admission"
        members, plan = data_members(bodies["DATA_INPUTS.zip"], auth["data_members"], start+WORK_SECONDS)
        rows, science_before = load_science(io, science_root, bodies["SCIENCE_SOURCES.json"], SCIENCE_BUNDLE)
        record["science_before"] = science_before
        _, _, fenv = configure()
        import usps_holdout_prepare as preparation
        import holdout_at_study as study
        from holdout_at_budget import new_book
        from holdout_at_restore import restore_complete_prefix
        prep_work = preparation.new_work()
        record["preparation"] = prep_work
        original = {role: members[role+".npz"] for role in plan["weight_inputs"]}
        prepared, data = preparation.prepare(original, plan, members["COHORT.npz"],
            unique(members["COHORT_RECEIPT.json"]), work=prep_work)
        preparation.identity_pass(prepared, data, prep_work, "before")
        record["phase"] = "actual_cloud_epoch_before"
        epoch_before = snapshot(io, work, fenv)
        record["epoch_before"] = put("EPOCH_BEFORE.json", epoch_before, EPOCH_CAP)
        if stage == "qualification":
            record["phase"] = "new_cloud_fixed_qualification"
            qualification = {}
            fixed_numeric_qualification(start+WORK_SECONDS, qualification, io, work/"byte_cases")
            record["qualification"] = put("QUALIFICATION.json", qualification, 4 << 20)
        else:
            record["numeric_acceptance"] = accepted_numeric(bodies["NUMERIC_QUALIFICATION.json"],
                auth, record["epoch_before"], pin(bodies["DATA_INPUTS.zip"]))
            record["phase"] = "authenticated_complete_prefix"
            prefix = {name: bodies[name] for name in PREFIX_NAMES if name in bodies}
            restored = unpack_prefix(prefix, auth["prefix"], group, stage == "fold",
                                     start+WORK_SECONDS, record["prefix_decode"])
            expected = prepared[2]["mean600"]
            binding = dict(source_freeze_sha256=record["source_freeze_sha256"],
                cohort_sha256=pin(members["COHORT.npz"])["sha256"],
                cohort_receipt_sha256=pin(members["COHORT_RECEIPT.json"])["sha256"],
                input_plan_sha256=pin(members["INPUT_PLAN.json"])["sha256"],
                numerical_epoch_sha256=record["epoch_before"]["sha256"],
                mean_parameters=expected["parameter_identity"], mean_buffers=expected["buffers"],
                output_namespace=OUTPUT_NAMESPACE)
            if group == 0:
                need(restored == {}, "empty_first_group_original_prefix")
                book = new_book(binding)
            else:
                commits = [restored["COMMIT_%04d.json" % i] for i in range(8*group)]
                book = restore_complete_prefix(binding, restored["FACTOR.json"], commits, work=record["restore"])
                for i, accepted in enumerate(auth["prior_groups"]):
                    need(book["commits"][8*(i+1)-1]["commit"] == accepted["commit_last"],
                         "saved_prefix_matches_every_accepted_owner_group")
            record["book"] = book
            need(book["committed"] == 8*group, "fixed_eight_context_group_boundary")
            record["phase"] = "original_scientific_" + stage
            if stage == "group":
                scientific = study.new_group_record()
                study.run_group(prepared, data, binding, book, group, writer,
                    record=scientific, deadline=start+WORK_SECONDS)
                need(scientific["complete"] is True and book["committed"] == 8*(group+1),
                     "exact_eight_new_committed_contexts")
            else:
                scientific = study.new_fold_record()
                study.fold_saved(book, binding, ScoreReader(restored), writer,
                    record=scientific, deadline=start+WORK_SECONDS)
                need(scientific["complete"] is True and book["fold_complete"] is True,
                     "original_two_all512_saved_comparisons")
            record["scientific"] = scientific
    except BaseException as error:
        remember(error, record["phase"])
    finally:
        # No additional model, law, exp, log or retry is introduced by finalization.
        io.deadline = start + FINAL_SECONDS
        if prepared is not None:
            try:
                import usps_holdout_prepare as preparation
                preparation.identity_pass(prepared, data, prep_work, "after")
            except BaseException as error:
                remember(error, "model_and_input_identity_after", True)
        if fenv is not None:
            try:
                epoch_after = snapshot(io, work, fenv)
                record["epoch_after"] = put("EPOCH_AFTER.json", epoch_after, EPOCH_CAP)
                need(record["epoch_after"] == record["epoch_before"], "complete_cloud_numeric_epoch_before_after")
                record["epoch_equal"] = True
            except BaseException as error:
                remember(error, "actual_cloud_epoch_after", True)
        if rows is not None:
            try:
                record["science_after"] = sources_after(io, science_root, rows, science_before)
            except BaseException as error:
                remember(error, "original_32_sources_after", True)
        if owner is not None:
            try:
                record["input_after"] = input_after(io, work, record["input_before"], owner)
            except BaseException as error:
                remember(error, "original_private_inputs_after", True)
        try:
            need({p.name for p in outer_root.iterdir()} == set(embedded), "exact_outer_source_inventory_after")
            for name, text in embedded.items():
                _, record["source_after"][name] = io.read(outer_root/name, 65536, pin(text.encode("utf-8")), private=True)
            need(record["source_after"] == record["source_before"], "all_outer_sources_before_after_equal")
        except BaseException as error:
            remember(error, "outer_sources_after", True)
        record["passed"] = (record["first_error"] is None and not record["final_errors"]
                            and record["epoch_equal"] and owner is not None)
        if writer is not None:
            try:
                if not record["passed"]:
                    failure = dict(schema="hepta.usps-cloud.partial-science.v1",
                        first_error=record["first_error"], final_errors=record["final_errors"],
                        scientific=scientific, book=book, qualification=qualification,
                        preparation=prep_work, prefix_decode=record["prefix_decode"], restore=record["restore"],
                        IO=dict(io.work), no_retry_permission=True)
                    put("FAILURE.json", failure, FAILURE_CAP)
                    # Large active law data are retained in FAILURE, not duplicated into RESULT.
                    if scientific is not None:
                        record["scientific"] = {k:v for k,v in scientific.items() if k != "active_context"}
                record["physical_IO"] = dict(io.work)
                record["elapsed_before_result"] = time.monotonic()-start
                put("RESULT.json", record, RESULT_CAP)
                writer.finish(record["passed"], record["first_error"] or
                              (record["final_errors"][0] if record["final_errors"] else None))
            except BaseException as error:
                remember(error, "append_only_output_finalization", True)
                record["passed"] = False
        signal.setitimer(signal.ITIMER_REAL, 0)
        # Original Owner retains this exact stream even when low-level I/O prevented a manifest.
        summary = dict(schema="hepta.usps-cloud.child-summary.v1", stage=record["stage"],
            group=record["group"], passed=record["passed"], first_error=record["first_error"],
            final_errors=record["final_errors"], physical_IO=dict(io.work),
            scientific_totals=None if book is None else
                {k:book[k] for k in ("committed", "path_calls_started", "path_calls_returned",
                                    "union_exp_started", "union_exp_returned")},
            elapsed=time.monotonic()-start, whole_original_Owner_terminal_gate_still_required=True)
        print(canonical(summary, 16384).decode("ascii"), end="", flush=True)
    return 0 if record["passed"] else 1
