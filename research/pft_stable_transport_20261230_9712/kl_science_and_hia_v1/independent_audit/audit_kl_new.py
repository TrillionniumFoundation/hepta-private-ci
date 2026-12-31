"""Independent stdlib audit of one new, completed KL experiment archive."""
import argparse
import json
from pathlib import Path
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
from audit_common import identity, new_trace, parse, read_spec, require, same, write_json
from audit_contract import FILES, request_contract, fixed_metadata, receipt_contract
from audit_wire import read_new_archive
from audit_evidence import evidence_contract
from audit_arrays import audit_numeric
from audit_runtime import (read_small, source_freeze, source_inventory, observed_limits,
                           install_readonly_guard, safe_clock, self_cost)


def public_record(result):
    numeric = result.get("numeric",{})
    return {"schema":"pft.kl-independent-array-audit-public.v1","run_id":result.get("run_id"),
            "completed":result["completed"],"status":result["status"],"errors":result["errors"],
            "input_identities":result.get("input_identities",{}),
            "audit_source_freeze":result.get("audit_source_freeze"),
            "producer_execution_source":result.get("producer_execution_source"),
            "counts":result["counts"],"limits":result.get("limits"),"cost":result.get("cost"),
            "producer_cost_records":result.get("producer_cost_records"),
            "scientific_gates":numeric.get("scientific_gates"),
            "candidate_scientific_gates_passed":numeric.get("candidate_scientific_gates_passed"),
            "new32_comparison":numeric.get("new32_comparison"),
            "new_stored_patch_norm":numeric.get("new_stored_patch_norm"),
            "scope":result["scope"],"source_unchanged":result.get("source_unchanged",False),
            "inputs_unchanged":result.get("inputs_unchanged",False),
            "approximate_KL_independently_recomputed":False,
            "new_model_forwards":0,"new_candidates":0,"new_optimizer_calls":0,"old_npz_decodes":0}


def perform(args,result):
    trace = result["counts"]
    freeze_raw,freeze = source_freeze(BASE,args.freeze,args.freeze_sha256,trace)
    result["audit_source_freeze"] = identity(freeze_raw)
    request_raw = read_small(args.request,65536,trace)
    require(identity(request_raw)["sha256"] == args.request_sha256,"audit_request_pin")
    result["request_identity"] = identity(request_raw)
    request = parse(request_raw)
    request_contract(request)
    require(request["audit_source_freeze_sha256"] == args.freeze_sha256,"request_source_binding")
    result["run_id"] = request["run_id"]
    result["source_before"],errors = source_inventory(BASE,freeze,trace)
    require(not errors,"audit_source_before_errors:"+json.dumps(errors))
    result["limits"] = observed_limits()
    reads = [Path(BASE)/name for name in freeze["files"]]+[Path(args.freeze),Path(args.request)]
    reads += [Path(s["path"]) for s in request["files"].values()]
    install_readonly_guard(reads,args.out)
    result["guard_installed_before_scientific_inputs"] = True
    before,raws = {},{}
    result["input_identities"] = before
    try:
        result["phase"] = "read_fixed_inputs"
        for name,cap in FILES.items():
            raws[name] = read_spec(request["files"][name],trace,cap)
            before[name] = identity(raws[name])
        freeze_s,protocol,capsule,texts = fixed_metadata(raws,request)
        receipt = parse(raws["producer_receipt"])
        receipt_contract(receipt,request,freeze_s,raws["science_freeze"])
        result["producer_execution_source"] = {"actual_source":receipt["actual_source_before"],
                                                "source_archive":receipt["source_archive"],
                                                "science_freeze":receipt["source_freeze"]}
        result["producer_cost_records"] = {"phases":receipt["phases"],
            "scope":"source-bound producer observations, not a newly measured provider lifetime; separate from this audit"}
        result["producer_cost_records"]["parent_and_historical_scope"] = {k:receipt[k] for k in (
            "operator_wall_seconds_before_receipt","operator_self_cpu_seconds_before_receipt",
            "operator_self_peak_rss_kib_before_receipt","normal_provider_or_monetary_cost","physical_network_bytes",
            "old_fetch_status","possible_duplicate_old_acquisition_cost","cost_scope")}
        result["phase"] = "archive_and_record_admission"
        blobs = read_new_archive(raws["new_archive"],receipt,trace)
        scientific,inputs,grouped,counts,expected = evidence_contract(
            blobs,receipt,freeze_s,raws["science_freeze"],protocol,capsule,texts,trace)
        result["producer_forward_counts_verified"] = counts
        result["numeric"] = {}
        result["phase"] = "unique_new_array_audit"
        audit_numeric(blobs,expected,grouped,scientific,receipt,inputs,capsule,raws["capsule_data"],trace,result["numeric"])
        result["independent_checks_completed_before_posthash"] = True
    finally:
        result["phase_at_posthash"] = result["phase"]
        after,posterrors = {},[]
        for name,cap in FILES.items():
            try:
                after[name] = identity(read_spec(request["files"][name],trace,cap))
            except BaseException as error:
                posterrors.append({"input":name,"type":type(error).__name__,"message":str(error)[:512]})
        result["input_after"] = after
        result["inputs_unchanged"] = not posterrors and len(before) == len(FILES) and same(before,after)
        result["source_after"],source_errors = source_inventory(BASE,freeze,trace)
        result["source_unchanged"] = not source_errors and same(result["source_before"],result["source_after"])
        try:
            require(identity(read_small(args.freeze,65536,trace)) == identity(freeze_raw),"audit_freeze_changed")
            require(identity(read_small(args.request,65536,trace)) == identity(request_raw),"audit_request_changed")
        except BaseException as error:
            source_errors.append({"metadata":"freeze_or_request","type":type(error).__name__,"message":str(error)[:512]})
            result["source_unchanged"] = False
        result["posthash_errors"] = posterrors+source_errors
    require(result["source_unchanged"] and result["inputs_unchanged"] and not result["posthash_errors"],
            "audit_posthash_integrity")


def main():
    p = argparse.ArgumentParser()
    for name in ("freeze","freeze-sha256","request","request-sha256","out"):
        p.add_argument("--"+name,required=True)
    args = p.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=False,exist_ok=False)
    result = {"schema":"pft.kl-independent-array-audit-private.v1","completed":False,"status":"entered",
              "phase":"entry","counts":new_trace(),"errors":[],"timing_errors":[],
              "scope":["only seven new NPZ and 21 NPY; fixed eight-segment capsule, never old V3 NPZ",
                       "stored finite F32 evidence, not a new model run or reconstruction",
                       "old44 cached provenance, new32 direct byte comparison; no iid/general-knowledge inference",
                       "producer approximate KL remains unverified approximation; exact pointwise bounds separate",
                       "recorded full-model identities are compared, not independently rehashed model tensors",
                       "trusted serial local Python; audit hooks are not a hostile-code sandbox"]}
    wall = safe_clock(time.monotonic,result,"entry_wall")
    cpu = safe_clock(time.process_time,result,"entry_cpu")
    try:
        perform(args,result)
        result.update(completed=True,status="passed",phase="complete")
    except BaseException as error:
        result["errors"].append({"phase":result["phase"],"type":type(error).__name__,"message":str(error)[:2048]})
        result.update(completed=False,status="failed")
    result["cost"] = self_cost(wall,cpu,result)
    try:
        private = write_json(out/"AUDIT_PRIVATE.json",result)
        public = write_json(out/"AUDIT_PUBLIC.json",public_record(result),262144)
        print(json.dumps({"status":result["status"],"completed":result["completed"],"private":private,"public":public},sort_keys=True))
    except BaseException as error:
        print(json.dumps({"status":"audit_record_write_failed","error_type":type(error).__name__,
              "record":result},sort_keys=True,ensure_ascii=False,allow_nan=False))
        return 1
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
