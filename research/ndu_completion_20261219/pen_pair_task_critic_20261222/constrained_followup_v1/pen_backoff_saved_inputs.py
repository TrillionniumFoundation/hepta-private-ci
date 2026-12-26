"""Fixed saved PEN backoff inputs; no filesystem, model, native, fit or exp call.
Caller owns Reader/Epoch and the accepted read-only reconciliation of one failed H.
The failed scientific H and negative QUALITY are never reclassified as success.
"""
import hashlib
import json
from fractions import Fraction
from types import SimpleNamespace
import pen_pair_critic as critic
from pen_pair_data import canonical_bytes, ARCHIVE_SHA256
from pen_pair_verify import footer

ROOT = "/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1"
ROOTS = {"data": ROOT+"/data_run_v1", "science": ROOT+"/science_numpy_v1",
         "reconciliation": ROOT+"/receipt_reconciliation_v1"}
PARENT_FREEZE = dict(bytes=3375,
    sha256="b4f02b0a14b4f713d2644601a4d805cc6d400fa4c0ae086b077aa99d797c21cf")
KNOWN_ENTRY_ERROR = dict(message="actual_Owner_receipt_full_join",
    stage="Owner_output_inventory", type="ValueError")
ROW_BYTES = 16384
META_CAPS = {
    "reconciliation/RESULT.json": 1048576,
    "reconciliation/MANIFEST.json": 65536,
    "data/DATA_MANIFEST.json": 65536,
    "data/INFERENCE.json": 262144, "data/LABELS.json": 16384,
    "data/DATA_RECEIPT.json": 1048576, "data/DATA_RESULT.json": 1048576,
    "science/MANIFEST.json": 65536, "science/RESULT.json": 6*1048576,
    "science/FIT.json": 1048576, "science/QUALITY.json": 1048576,
    "science/critic.bin": 7776, "science/DATA_RECEIPT.json": 1048576,
}
CAPS = dict(META_CAPS)
CAPS.update({f"science/teacher_{i:02}.jsonl": 80*ROW_BYTES for i in range(16)})
CAPS.update({f"science/test_{i:02}.jsonl": 128*ROW_BYTES for i in range(8)})
PAYLOAD_BYTES_CAP = 52*1048576
EXP_COUNTS = dict(ratio_calls=1, exp_interval_calls=1, integer_divide_calls=49,
    interval_multiply_calls=58, interval_add_calls=49,
    exp_nonconstant_terms=48, exp_squarings=10)
need = critic.need

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def loads(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "unique_saved_JSON_keys")
            out[key] = value
        return out
    def bad(_):
        raise ValueError("finite_saved_JSON_numbers")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def exact(value):
    if type(value) is Fraction:
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    if type(value) is dict:
        return {k: exact(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [exact(v) for v in value]
    return value

class SavedInputs:
    """37 fixed logical reads, each at most once. Reader keeps actual syscall/EOF
    charges; these counters count payloads, not syscalls. Callback returns
    (whole_bytes, original observation with path/pin/nine-field metadata).
    """
    def __init__(self, pins, read_saved, checkpoint, work):
        need(type(work) is dict and not work and callable(read_saved)
             and callable(checkpoint), "fresh_saved_input_account")
        need(type(pins) is dict and set(pins) == set(CAPS), "all_37_fixed_actual_pins")
        expected = {}
        for name, cap in CAPS.items():
            p = pins[name]
            need(type(p) is dict and set(p) == {"bytes", "sha256"}
                 and type(p["bytes"]) is int and 0 < p["bytes"] <= cap
                 and type(p["sha256"]) is str and len(p["sha256"]) == 64
                 and all(c in "0123456789abcdef" for c in p["sha256"])
                 and int(p["sha256"], 16) != 0, "complete_actual_input_pin:"+name)
            expected[name] = dict(p)
        need(sum(p["bytes"] for p in expected.values()) <= PAYLOAD_BYTES_CAP,
             "all_payload_pins_fit_fixed_cap")
        self.expected, self.read_saved, self.checkpoint = expected, read_saved, checkpoint
        self.work = work
        work.update(attempts=[], returned=0, expected_bytes_reserved=0,
            returned_payload_bytes=0, teacher_rows=0, test_rows=0, JSON_documents=0)

    def read(self, name):
        need(name in CAPS and len(self.work["attempts"]) < 37
             and all(a["name"] != name for a in self.work["attempts"]),
             "fixed_nonreplayed_saved_input")
        expected = self.expected[name]
        need(self.work["expected_bytes_reserved"]+expected["bytes"] <= PAYLOAD_BYTES_CAP,
             "saved_payload_cap_before_callback")
        self.checkpoint()
        item = dict(name=name, pin=dict(expected), complete=False, observation=None)
        self.work["attempts"].append(item)
        self.work["expected_bytes_reserved"] += expected["bytes"]
        raw, observation = self.read_saved(name, dict(expected), CAPS[name])
        need(type(raw) is bytes and len(raw) == expected["bytes"]
             and pin(raw) == expected, "whole_saved_payload_pin:"+name)
        part, member = name.split("/", 1)
        need(type(observation) is dict and set(observation) == {"path", "pin", "metadata"}
             and observation["path"] == ROOTS[part]+"/"+member
             and observation["pin"] == expected
             and type(observation["metadata"]) in (tuple, list)
             and len(observation["metadata"]) == 9
             and all(type(v) is int for v in observation["metadata"]),
             "original_Reader_observation:"+name)
        item.update(complete=True, observation=observation)
        self.work["returned"] += 1
        self.work["returned_payload_bytes"] += len(raw)
        self.checkpoint()
        return raw

    def json(self, name):
        raw = self.read(name)
        self.work["JSON_documents"] += 1
        return loads(raw), raw

def metadata(reader, accepted_reconciliation):
    """Caller authenticates the exact new reconciliation H/Root acceptance and
    the original source/Epoch/interval provenance. The old H remains exit 1.
    """
    values, originals = {}, {}
    for name in META_CAPS:
        if name.endswith(".bin"):
            originals[name] = reader.read(name)
        else:
            values[name], originals[name] = reader.json(name)
    dm, sm = values["data/DATA_MANIFEST.json"], values["science/MANIFEST.json"]
    data_members = {"INFERENCE.json", "LABELS.json", "DATA_RECEIPT.json", "DATA_RESULT.json"}
    science_members = {n.split("/",1)[1] for n in CAPS if n.startswith("science/")}
    science_members.remove("MANIFEST.json")
    need(dm["schema"] == "hepta.pen-pair.data-manifest.v1"
         and set(dm["files"]) == data_members
         and dm["archive"] == dict(bytes=1668118,sha256=ARCHIVE_SHA256)
         and dm["model_sha256"] == critic.MODEL_SHA, "fixed_parent_data_manifest")
    need(sm["schema"] == "hepta.pen-pair.science-manifest.v1"
         and set(sm["files"]) == science_members and sm["completed"] is False
         and sm["quality_passed"] is False and sm["command_files"] == {},
         "exact_original_failed_science_manifest")
    for prefix, manifest in (("data",dm),("science",sm)):
        for member, p in manifest["files"].items():
            need(p == reader.expected[prefix+"/"+member], "manifest_to_actual_pin")
    result, fit, quality = (values["science/"+name] for name in
                            ("RESULT.json","FIT.json","QUALITY.json"))
    need(result["schema"] == "hepta.pen-pair.science-result.v1"
         and result["completed"] is False and result["first_error"] is None
         and result["cleanup_errors"] == [] and result["byte_cleanup"] == []
         and result["quality_passed"] is False and result["all_fixed_work_returned"] is True
         and result["entry"]["source_freeze"] == PARENT_FREEZE
         and result["entry"]["entry_error"] is None
         and result["entry"]["entry_cleanup"] == [KNOWN_ENTRY_ERROR]
         and result["numerical_epoch"]["snapshots"]["before"]["complete"] is True
         and result["numerical_epoch"]["snapshots"]["after"]["complete"] is True,
         "exact_known_failure_with_all_scientific_work_returned")
    check_reconciliation(values, reader, result, accepted_reconciliation)
    need(result["fit"] == reader.expected["science/FIT.json"]
         and result["quality"] == reader.expected["science/QUALITY.json"]
         and sm["quality_passed"] == result["quality_passed"] == quality["quality_passed"],
         "parent_reports_join_without_requiring_quality_gain")
    data, labels = values["data/INFERENCE.json"], values["data/LABELS.json"]
    receipt = values["data/DATA_RECEIPT.json"]
    data_sha = pin(originals["data/DATA_RECEIPT.json"])["sha256"]
    need(originals["science/DATA_RECEIPT.json"] == originals["data/DATA_RECEIPT.json"]
         and values["data/DATA_RESULT.json"]["passed"] is True
         and receipt["schema"] == "hepta.pen-pair.fixed-data.v1"
         and receipt["archive_sha256"] == ARCHIVE_SHA256
         and receipt["model_sha256"] == critic.MODEL_SHA
         and receipt["selection_uses_labels"] is False
         and receipt["fresh_independent_test"] is False, "original_data_identity_and_exposure")
    seen = set()
    for split,n in (("critic_fit",512),("baseline_calibration",128),("exposed_test",256)):
        x,y = data[split],labels[split]
        need(type(x) is list and type(y) is list and len(x) == len(y) == n,
             "fixed_data_pair_count")
        for pair,truth in zip(x,y):
            need(type(pair) is list and len(pair)==2 and type(truth) is list and len(truth)==2
                 and all(type(v) is int and 0<=v<=9 for v in truth), "two_true_digit_labels")
            for raw in pair:
                need(type(raw) is list and len(raw)==16 and
                     all(type(v) is int and 0<=v<=100 for v in raw), "raw16_input_range")
                b=bytes(raw)
                need(b not in seen, "original_selected_raw_input_disjointness")
                seen.add(b)
        ids = receipt["selections"][split]
        need(ids["pair_count"]==n
             and pin(canonical_bytes(x))["sha256"]==ids["input_sha256"]
             and pin(canonical_bytes(y))["sha256"]==ids["labels_sha256"],
             "exact_raw_inputs_and_ground_truth_binding")
    raw, f = originals["science/critic.bin"], fit["fit"]
    need(len(raw)==7776 and raw[:8]==critic.MAGIC and raw[8:40].hex()==critic.MODEL_SHA
         and raw[40:72].hex()==data_sha and fit["artifact"]==pin(raw)
         and f["schema"]=="hepta.pen-pair.one-ridge.v1"
         and f["artifact_sha256"]==pin(raw)["sha256"] and f["artifact_bytes"]==7776
         and f["model_sha256"]==critic.MODEL_SHA and f["data_receipt_sha256"]==data_sha
         and f["fit_pairs"]==512 and f["feature_width"]==192
         and f["actions"]==[list(x) for x in critic.MENU]
         and f["ridge_lambda"]==1 and f["intercept_penalized"] is False
         and f["critic_solves"]==1 and f["validation_used_to_fit"] is False
         and f["generator_updates"]==f["neural_backward_calls"]==0
         and fit["calibration_proposals_used_to_refit"] is False
         and fit["test_model_calls_before_freeze"]==0, "one_original_frozen_ridge_artifact")
    baseline=fit["calibration_baseline"]
    need(type(baseline) is int and baseline==2 and
         quality["schema"]=="hepta.pen-pair.saved-quality-gate.v1"
         and quality["fixed_baseline"]==baseline and quality["learned_policy"]==3
         and quality["contexts"]==256 and quality["epsilon"]==exact(Fraction(1,512)),
         "same_original_baseline_and_quality_profile")
    ew=result["exp_work"]
    need(ew["schema"]=="hepta.canonical-reward.work.v1"
         and ew["started"] is ew["completed"] is True and ew["first_error"] is None
         and ew["active"] is None and ew["reward_moment_exp_started"]==2
         and ew["reward_moment_exp_returned"]==2 and ew["attempted"]==ew["returned"]
         and ew["attempted"]["blocks"]==2
         and ew["attempted"]["integer_expression_units_reserved"]==4096
         and ew["attempted"]["reward_moment_exp_reserved"]==2
         and all(v==0 for k,v in ew["attempted"].items() if k not in
                 ("blocks","integer_expression_units_reserved","reward_moment_exp_reserved"))
         and ew["interval_observed"]=={k:2*v for k,v in EXP_COUNTS.items()}
         and ew["last_exp_delta"]==EXP_COUNTS, "actual_two_fixed_interval_call_receipts")
    atoms=quality["certified_atoms"]
    need(type(atoms) is list and len(atoms)==2, "two_parent_atoms")
    lower,upper=[Fraction(1)],[Fraction(1)]
    for saved,arg in zip(atoms,([-5,2],[-5,1])):
        v=saved["interval"]
        need(saved["argument"]==arg and set(v)=={"lo","hi","denominator_power"}
             and v["denominator_power"]==160 and
             all(type(v[k]) is str and 1<=len(v[k])<=49 and v[k].isascii()
                 and v[k].isdecimal() for k in ("lo","hi")), "bounded_original_exp160_words")
        lo,hi=int(v["lo"]),int(v["hi"])
        need(0<lo<=hi<(1<<160), "positive_exp160_bounds")
        lower.append(Fraction(lo,1<<160));upper.append(Fraction(hi,1<<160))
    need(upper[2]<lower[1] and upper[1]<1, "ordered_parent_exp_atoms")
    return dict(data=data,labels=labels,data_sha=data_sha,raw=raw,fit=fit,
                quality=quality,result=result,lower=lower,upper=upper)


def check_reconciliation(values, reader, result, accepted):
    """Read-only evidence must already be accepted by Root. This value check does
    not confer authority or replace the caller's H/Root-review authentication.
    """
    need(type(accepted) is dict and set(accepted)==
         {"publication","Root_review","H","RESULT","MANIFEST"},
         "exact_reconciliation_acceptance_fields")
    need(type(accepted["publication"]) is str and len(accepted["publication"])==40 and
         set(accepted["publication"]) <= set("0123456789abcdef") and
         type(accepted["Root_review"]) is dict and
         set(accepted["Root_review"])=={"bytes","sha256"} and
         type(accepted["Root_review"]["bytes"]) is int and accepted["Root_review"]["bytes"]>0 and
         type(accepted["Root_review"]["sha256"]) is str and
         len(accepted["Root_review"]["sha256"])==64 and
         set(accepted["Root_review"]["sha256"])<=set("0123456789abcdef") and
         accepted["RESULT"]==reader.expected["reconciliation/RESULT.json"] and
         accepted["MANIFEST"]==reader.expected["reconciliation/MANIFEST.json"],
         "Root_accepted_reconciliation_exact_pins")
    h=accepted["H"]
    need(h["job_id"]=="1a2b1d54a3a-d253-2e6c2" and
         h["request_digest"]=="d91b61c95dc282f206f3b42addebb295c84a2a88ab9156c66094375dc2f09eaa" and
         type(h["exit_code"]) is int and h["exit_code"]==0 and
         all(h[k] is True for k in ("complete","durable","terminal_confirmed",
                                    "stdout_eof","stderr_eof")) and
         h["timed_out"] is False and h["cancelled"] is False,
         "one_exact_accepted_read_only_H")
    r=values["reconciliation/RESULT.json"];m=values["reconciliation/MANIFEST.json"]
    need(r["schema"]=="hepta.pen-pair.receipt-pack-result.v1" and r["passed"] is True and
         r["first_error"] is None and r["cleanup_errors"]==r["byte_cleanup"]==[] and
         r["original_H_exit_code"]==1 and r["original_quality_passed"] is False and
         r["whole_experiment_accepted"] is False and r["automatic_replay_allowed"] is False and
         all(r[k]==0 for k in ("new_model_calls","new_Owner_calls","new_fit_calls","new_exp_calls")),
         "support_success_preserves_original_negative_science")
    need(m["schema"]=="hepta.pen-pair.receipt-pack-manifest.v1" and m["passed"] is True and
         m["original_H_exit_code"]==1 and m["original_quality_passed"] is False and
         m["files"]=={"ORIGINALS.tar.gz":r["archive"],
                     "RESULT.json":reader.expected["reconciliation/RESULT.json"]},
         "support_manifest_result_and_archive_join")
    q=r["qualification"]
    names=["empty_snapshot_survives_later_append","persisted_completed_sample_survives_final_append",
        "partial_sample_and_nested_error_are_detached","returned_snapshot_cannot_mutate_meter",
        "two_Owner_receipts_keep_their_original_prefix","all_ninety_six_sample_records_are_detached"]
    need(q["passed"] is True and q["attempted"]==q["complete"]==names and
         q["report_started"]==q["report_calls"]==8 and q["first_error"] is None,
         "six_snapshot_cases_already_completed_not_replayed")
    original={name.split("/",1)[1] for name in CAPS if name.startswith("science/")}
    original.update("commands/"+phase+"."+suffix for phase in ("teacher","test")
                    for suffix in ("argv.json","stdin.bin","stderr.bin","receipt.json"))
    need(len(original)==38 and set(r["original_before"])==set(r["original_after"])==original and
         r["original_before"]==r["original_after"] and
         len(r["source_before"])==13 and r["source_before"]==r["source_after"] and
         r["runtime_before"] is not None and r["runtime_before"]==r["runtime_after"] and
         r["original_directory_before"]==r["original_directory_after"],
         "complete_source_runtime_original_first_last")
    for name in CAPS:
        if name.startswith("science/"):
            short=name.split("/",1)[1]
            need(r["original_before"][short]["pin"]==reader.expected[name],
                 "reconciled_original_full_pin:"+short)
    archive=set(original)|{"_provenance/ORIGINAL_H_STATUS.json",
                           "_provenance/ORIGINAL_ROOT_PREFIX_SCOPE.json"}
    need(len(archive)==40 and set(r["archive_members"])==archive and
         all(r["archive_members"][n]==r["original_before"][n]["pin"] for n in original) and
         r["archive_uncompressed"]["bytes"]==19599360 and
         r["compression"]==dict(format="gzip",compresslevel=6,mtime=0,
                                compress_calls=1,decompress_calls=1),
         "raw_original_members_remain_unchanged")
    c=r["reconciliation"]
    need(c["schema"]=="hepta.pen-pair.saved-reconciliation.v1" and c["reconciled"] is True and
         c["complete_files"]==sorted(original) and c["original_H_exit_code"]==1 and
         c["original_quality_passed"] is False and c["whole_experiment_accepted"] is False and
         c["automatic_model_replay"] is False and
         all(c[k]==0 for k in ("model_calls","Owner_calls","fit_calls","exp_calls")) and
         c["original_work_summary"]==result["work_summary"],
         "accepted_original_bytes_and_work_only")
    need(len(c["complete_phases"])==len(c["receipt_differences"])==2,
         "both_original_stdout_and_receipt_pairs")
    for i,(phase,rows) in enumerate((("teacher",1280),("test",1024))):
        receipt=result[phase]["receipt"]
        observed=dict(bytes=receipt["observed_bytes"]["stdout"],
                      sha256=receipt["observed_sha256"]["stdout"])
        need(c["complete_phases"][i]==dict(phase=phase,rows=rows,reconstructed_stdout=observed),
             "reconciled_original_stream:"+phase)
        d=c["receipt_differences"][i]
        need(d==dict(phase=phase,path=".disk_measurement.samples.length",original=1,
             in_RESULT=2,appended_sample=result["disk"]["samples"][1]),
             "only_known_live_list_difference:"+phase)

def saved_rows(reader, phase, result, checker):
    """Hash raw saved shards plus original raw footer; no JSON reserialization
    substitutes for the original Owner stream identity.
    """
    need(phase in ("teacher","test"), "only_original_streams")
    count,per,total = (16,80,1280) if phase=="teacher" else (8,128,1024)
    record=result[phase];sink=record["sink"]
    need(record["completed"] is True and sink["complete"] is True
         and sink["first_error"] is None and sink["records"]==total
         and len(sink["files"])==count, "accepted_original_stream")
    digest=hashlib.sha256();size=0
    for i in range(count):
        name=f"{phase}_{i:02}.jsonl"
        need(sink["files"][i]==dict(name=name,pin=reader.expected["science/"+name]),
             "saved_shard_inventory")
        raw=reader.read("science/"+name)
        lines=raw.splitlines(keepends=True)
        need(len(lines)==per and all(0<len(s)<=ROW_BYTES and s.endswith(b"\n")
             and b"\r" not in s for s in lines), "exact_complete_native_shard_lines")
        digest.update(raw);size+=len(raw)
        for line in lines:
            reader.checkpoint()
            row=loads(line);reader.work["JSON_documents"]+=1
            need(row.get("schema")=="hepta.pen-pair.native-row.v1"
                 and row["phase"]==phase, "fixed_original_row_schema_and_phase")
            yield row
            reader.work[phase+"_rows"]+=1
    encoded=sink["footer_raw_hex"]
    need(type(encoded) is str and 0<len(encoded)<=2*ROW_BYTES and len(encoded)%2==0
         and all(c in "0123456789abcdef" for c in encoded), "original_footer_hex")
    tail=bytes.fromhex(encoded);obj=loads(tail)
    reader.work["JSON_documents"]+=1
    need(tail.endswith(b"\n") and obj==sink["footer"] and
         obj["schema"]=="hepta.pen-pair.native-complete.v1"
         and obj["records"]==total and obj["phase"]==phase and
         obj["request_sha256"]==record["request"]["sha256"], "original_complete_footer")
    digest.update(tail);size+=len(tail)
    observed=dict(bytes=size,sha256=digest.hexdigest())
    need(observed==sink["delivered_stdout_pin"] and
         observed==dict(bytes=record["receipt"]["observed_bytes"]["stdout"],
                        sha256=record["receipt"]["observed_sha256"]["stdout"]),
         "all_saved_shards_plus_original_footer_equal_Owner_stdout")
    footer(SimpleNamespace(footer=obj,finished=True),checker,reader.data_sha)
    need(checker.work==record["partial_native_work"], "full_original_saved_validation_work")
