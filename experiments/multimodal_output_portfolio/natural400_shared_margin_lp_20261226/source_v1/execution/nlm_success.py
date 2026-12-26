"""Stdlib-only terminal/readback gate; never repeat LP, exact dots or a model."""
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import zipfile
from outer_support import record,checked_manifest,stream_record
from n4_fraction import decode as exact
from nlm_counts import PHASE,roles,measured

LABELS=[97,105,105,101,116,97,110,112]

def read_json(path):
    row=record(path)
    if row["bytes"]>16<<20:raise ValueError("Bounded complete result")
    return json.loads(Path(path).read_bytes())

def raw(value):
    if type(value) is not dict or set(value)!={"bytes","hex","sha256"}:
        raise ValueError("Canonical retained bytes")
    b=bytes.fromhex(value["hex"])
    if len(b)!=value["bytes"] or sha256(b).hexdigest()!=value["sha256"]:
        raise ValueError("Byte identity")
    return b

def word(value):
    b=raw(value)
    if len(b)!=8:raise ValueError("One F64 word")
    x=struct.unpack("<d",b)[0]
    if not math.isfinite(x):raise ValueError("Finite objective word")
    return Q.from_float(x)

def archived(root,manifest,expected):
    path=root/"science.original.zip"
    if record(path)!=expected:raise ValueError("Complete child ZIP changed")
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(manifest["files"])|{"FILE_MANIFEST.json"}:
            raise ValueError("Complete archive membership")
        for name,wanted in manifest["files"].items():
            with z.open(name) as handle:got=stream_record(handle)
            if got!=wanted:raise ValueError("Archived original SHA: "+name)
        with z.open("FILE_MANIFEST.json") as handle:got=stream_record(handle)
        if got!=record(root/"science/FILE_MANIFEST.json"):raise ValueError("Archived manifest SHA")

def all_true(row):
    return type(row) is dict and bool(row) and all(v is True for v in row.values())

def actual_certificate(row,cert):
    rows=row["rows"]
    if len(rows)!=8 or row["logits_compared"]!=752:raise ValueError("Eight complete actual logit rows")
    gamma=Q(17,2**53-17);omega=Q(33,2**1075)/(1-Q(17,2**53))
    if exact(cert["gamma17"])!=gamma or exact(cert["underflow_absolute_per_logit"])!=omega:
        raise ValueError("Fixed RN and underflow bound")
    lows=[];margins=[];passing=[]
    for i,r in enumerate(rows):
        actual=tuple(Q.from_float(float.fromhex(x)) for x in r["actual94_words"])
        logits=tuple(exact(x) for x in r["exact_logits94"])
        absproducts=tuple(exact(x) for x in r["absolute_product_sums94"])
        bounds=tuple(exact(x) for x in r["declared_RN_bounds"])
        errors=tuple(abs(x-y) for x,y in zip(actual,logits))
        if (len(actual)!=94 or len(logits)!=94 or len(bounds)!=94 or len(absproducts)!=94
                or tuple(exact(x) for x in r["absolute_errors"])!=errors
                or any(x<0 for x in absproducts)
                or bounds!=tuple(gamma*x+omega for x in absproducts)):
            raise ValueError("Saved exact-logit/actual-word error envelope")
        ti=LABELS[i]-33
        margin=min(actual[ti]-x for j,x in enumerate(actual) if j!=ti)
        ok=all(a<=b for a,b in zip(errors,bounds))
        if (r["row"]!=i or exact(r["actual_minimum_margin"])!=margin
                or r["all94_within_RN_model"] is not ok or r["strict_winner"] is not (margin>0)):
            raise ValueError("Actual strict winner/error consistency")
        passing.append(ok and margin>0)
        margins.extend(logits[ti]-x for j,x in enumerate(logits) if j!=ti)
        lows.extend(logits[ti]-x-bounds[ti]-bounds[j] for j,x in enumerate(logits) if j!=ti)
    lower=min(lows);minimum=min(margins);ok=all(passing)
    if (row["passed"] is not ok or exact(cert["certified_margin_lower"])!=lower
            or exact(cert["minimum_exact_margin"])!=minimum
            or cert["all_pairs_positive"] is not (lower>0)
            or cert["exact_logits"]!=752 or cert["exact_margins"]!=744):
        raise ValueError("Certificate summary and saved full rows")
    return ok

def verify(root,plan,commit,bank_root):
    root=Path(root);science=root/"science";policy=plan["resources"]
    mf=record(science/"FILE_MANIFEST.json")
    files=checked_manifest(science,"FILE_MANIFEST.json",mf["sha256"])
    manifest=read_json(science/"FILE_MANIFEST.json")
    result=read_json(science/"RESULT.json");process=read_json(science/"PROCESS.json")
    admission=read_json(science/"ADMISSION.json");receipt=read_json(root/"science.RECEIPT.json")
    if (manifest.get("inventory_errors")!=[] or
            {str(p.relative_to(science)) for p in science.rglob("*") if p.is_file()}!=set(files)|{"FILE_MANIFEST.json"}
            or any((science/n).exists() for n in ("FAILURE.json","records/STORAGE_FAILURE.json"))):
        raise ValueError("Complete successful immutable science inventory")
    if (result.get("passed") is not True or result.get("schema")!=plan["result_schema"]
            or result.get("source_manifest")!=plan["source_manifest"] or result.get("published_commit")!=commit
            or process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
            or process.get("error","missing") is not None or process.get("finalization_errors")!=[]
            or receipt.get("passed") is not True or receipt.get("process")!=process
            or receipt.get("finalization_errors")!=[]
            or receipt["archive"].get("preservation_passed") is not True
            or receipt["archive"].get("within_fixed_cap") is not True
            or receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True):
        raise ValueError("Actual terminal/finalization/archive must succeed")
    archived(root,manifest,receipt["archive"]["archive_record"])
    if record(root/"science.original.zip")["bytes"]>policy["archive_cap"]:
        raise ValueError("Fixed child archive cap")
    if (admission.get("role")!="shared_text_real8_margin_robustness"
            or admission.get("source_manifest")!=plan["source_manifest"] or admission.get("published_commit")!=commit
            or admission.get("bank_root")!=bank_root or admission.get("bank_manifest_sha256")!=plan["bank_manifest_sha256"]
            or admission.get("C_binding")!=plan["binding_file"]
            or admission.get("C_binding_canonical_sha256")!=plan["binding_canonical_sha256"]
            or admission.get("current_binding")!=plan["selected_binding_file"]
            or admission.get("current_binding_canonical_sha256")!=plan["selected_binding_canonical_sha256"]
            or admission["limits"]["actual_limits"]!=policy["child_limits"]
            or admission["limits"]["requested_limits"]!=policy["child_limits"]
            or len(admission["limits"]["affinity_after"])!=1):
        raise ValueError("Actual source/current/C/resources binding")
    source_after=read_json(science/"SOURCE_AFTER.json")
    if source_after!={"files":admission["source_files"],"unchanged":True}:
        raise ValueError("Complete source identity after actual work")
    before=read_json(science/"ENVIRONMENT_BEFORE.json");after=read_json(science/"ENVIRONMENT_AFTER.json")
    sb=read_json(science/"SOLVER_ENVIRONMENT_BEFORE.json");sa=read_json(science/"SOLVER_ENVIRONMENT_AFTER.json")
    if (before["runtime_job_id"]!=admission["runtime_job_id"] or after["runtime_job_id"]!=before["runtime_job_id"]
            or after.get("all_before_files_unchanged") is not True
            or before["process"]["affinity"]!=after["process"]["affinity"] or len(before["process"]["affinity"])!=1
            or before["process"]["nice"]!=15 or after["process"]["nice"]!=15
            or sa.get("all_before_files_unchanged") is not True
            or sb["critical_files"]!=sa["critical_files"]
            or sb["critical_files"]!=plan["solver_critical_files"]
            or sb["version"]!=plan["scipy_version"]
            or result.get("solver_lock")!=plan["solver_lock"] or result.get("environment_lock")!=plan["environment_lock"]):
        raise ValueError("Actual unchanged NumPy and solver dependency environment")
    if result.get("setup_actual")!=plan["expected_setup"] or process.get("setup_actual")!=plan["expected_setup"]:
        raise ValueError("One original recovery, one solver import, one robustness attempt")
    if any(result.get(n)!=0 for n in plan["zero_result_fields"]):
        raise ValueError("Unexpected old/new qualification, eval or physical work")
    if (result["labels"]!=LABELS or result["original_owner_identity"]!=plan["selected_owner"]
            or result["parameter_words"]!=825327 or result["allowed_edit_words"]!=1598
            or result["quality_gain_claim"] is not False or result["optimizer_optimality_claim"] is not False
            or result["current_input_gate"]["binding_sha256"]!=plan["selected_binding_canonical_sha256"]):
        raise ValueError("Independent fixed-label robustness scope")
    order=result["target_order"]
    if (order["generated_before_new_targets"] is not True or order["target_reads"]!=0 or order["early_target_events"]!=[]
            or result["current_check"]["passed"] is not True or not all_true(result["current_check"]["checks"])):
        raise ValueError("Current complete generation before targets and original replay")
    features=result["feature_binding"];x=raw(features["feature_bytes"])
    if (len(x)!=1024 or sha256(x).hexdigest()!=plan["feature_sha256"] or features["labels"]!=LABELS
            or raw(result["fixed_historical_B_word"])!=raw(plan["historical_B_word"])):
        raise ValueError("Fixed complete feature words and independent B")
    words=[[struct.unpack_from("<d",x,8*(16*i+j))[0].hex() for j in range(16)] for i in range(8)]
    if features["feature_words"]!=words:raise ValueError("All128 exact feature words")
    prior=result["prior_exact_real_CE_gate"]
    if (prior.get("certified") is not True or any(prior.get(key) is not True for key in
            ("true_CE_at_least_fixed_word_baseline","true_CE_at_least_original_historical_real_CE",
             "true_CE_improves_by_at_least_delta"))
            or exact(prior["baseline_exact_word_value"])!=word(plan["historical_B_word"])):
        raise ValueError("Inherited real-CE proof and independent B word")
    if not actual_certificate(result["original_actual_certificate_check"],result["current_certificate"]):
        raise ValueError("Current exact/actual certificate")
    inspected=result["solver_inspection"];candidate=inspected["usable"]
    if type(candidate) is not bool or result["branch"]!=("candidate" if candidate else "solver_no_usable_word_proposal"):
        raise ValueError("Finite one-solver branch")
    dual_called=inspected["dual_suggestion_available"]
    if type(dual_called) is not bool or inspected["full_original_capture"]!=result["solver_complete_return"]["capture"]:
        raise ValueError("Actual raw solver return before the retained inspection")
    expected=roles(candidate,dual_called)
    actual=result["actual_counts"]
    wanted={PHASE+":"+n:{"requested":v,"attempted":v,"returned":v,"failed":0,"refused_before_call":0}
            for n,v in expected.items()}
    restore={"c0_adapter_construct":1,"input_owner":2,"head_owner":2,"core_owner":2}
    wanted.update({"restoration:"+n:{"requested":v,"attempted":v,"returned":v,"failed":0,"refused_before_call":0}
                   for n,v in restore.items()})
    if (actual["calls"]!=wanted or actual["logging_errors"]!=[] or actual["open_call_ids"]!=[]
            or actual!=process["actual_counts"] or result["counts"]["passed"] is not True
            or not all_true(result["counts"]["checks"]) or result["counts"]["expected_roles"]!=expected
            or result["counts"]["measured_delta"]!=measured(candidate)
            or result["counts"]["static_batches"]!=1+int(candidate)
            or result["solver_counts"]!={"linprog_attempted":1,"linprog_returned":1,"complete_result_retained":1,"automatic_retries":0}):
        raise ValueError("Actual complete call matrix, paid failures and no retries")
    d=result["decision"];accepted=False
    if candidate:
        if not d["invariants_passed"] or not all_true(d["invariants"]):
            raise ValueError("Only authorized words and original physical copy invariant")
        if (raw(d["fixed_B_word"])!=raw(plan["historical_B_word"])
                or raw(d["current_CE_word"])!=raw(result["current_ce_word"])
                or raw(d["current_NDU_word"])!=raw(result["current_ndu_word"])):
            raise ValueError("Current and candidate objective word lineage")
        rows=d["per_row"]
        if len(rows)!=8:raise ValueError("Every actual training hard return required")
        payload_ok=[];quality_ok=[];labels_ok=[]
        for i,r in enumerate(rows):
            old=tuple(raw(v) for v in r["current_payloads"]);new=tuple(raw(v) for v in r["candidate_payloads"])
            pq=(old==new and len(old)==4)
            qq=(r["current_quality"]==r["candidate_quality"] and r["current_net"]==r["candidate_net"]
                and r["current_fees"]==r["fees"] and r["current_target"]==r["candidate_target"]
                and r["current_observation"]==r["candidate_observation"])
            if (r["row"]!=i or r["bank_index"]!=i+8 or r["fixed_label"]!=LABELS[i]
                    or r["actual_label"]!=new[0][1] or r["all4_payloads_identical"] is not pq
                    or r["all_quality_fees_identical"] is not qq):
                raise ValueError("Actual full hard equality metadata")
            payload_ok.append(pq);quality_ok.append(qq);labels_ok.append(new[0][1]==LABELS[i])
        newcert=result["candidate_certificate"];oldcert=result["current_certificate"]
        point_ok=actual_certificate(d["actual_certificate_check"],newcert)
        tests={"all32_payloads_identical":all(payload_ok),
            "all8_exact_quality_fee_net_identical":all(quality_ok),"all8_same_fixed_labels":all(labels_ok),
            "actual_CE_word_identical":raw(d["candidate_CE_word"])==raw(d["current_CE_word"]),
            "actual_NDU_word_identical":raw(d["candidate_NDU_word"])==raw(d["current_NDU_word"]),
            "actual_CE_above_fixed_B":word(d["candidate_CE_word"])>=word(d["fixed_B_word"]),
            "candidate_all_exact_RN_lower_bounds_positive":newcert["all_pairs_positive"],
            "actual752_and_winners_pass":point_ok,
            "strict_certified_margin_improvement":exact(newcert["certified_margin_lower"])>exact(oldcert["certified_margin_lower"]),
            "strict_certified_closed_radius_improvement":exact(newcert["closed_half_radius"])>exact(oldcert["closed_half_radius"])}
        if d["acceptance_tests"]!=tests:raise ValueError("Independent robust/hard decision mismatch")
        accepted=all(tests.values())
        if d["accepted"] is not accepted:raise ValueError("Actual adoption Boolean")
        if result["dual_upper"]["available"]:
            gap=exact(result["dual_upper"]["upper_bound"])-exact(newcert["minimum_exact_margin"])
            if gap<0 or exact(d["exact_candidate_to_upper_gap"])!=gap:
                raise ValueError("Unconditional bound/candidate exact gap")
    elif (d["accepted"] is not False or result["candidate_owner_identity"] is not None
          or result["owner_change"] is not None or result["candidate_certificate"] is not None):
        raise ValueError("Unusable solver result must retain current owner")
    selected=result["candidate_owner_identity"] if accepted else plan["selected_owner"]
    if (result["accepted"] is not accepted or result["selected_owner_identity"]!=selected
            or result["original_owner_retained_on_nonadoption"] is not (not accepted)
            or result["outer_success_required_before_selected_owner_use"] is not True):
        raise ValueError("Final adoption requires complete outer success")
    index=science/"COMPLETE_READBACKS.json";rows=read_json(index)
    names=[r["capture"] for r in rows]
    if (record(index)!=result["complete_readbacks"] or len(names)!=result["major_readback_count"]
            or len(set(names))!=len(names) or result["selected_owner_capture"] not in names
            or result["solver_complete_return"]["capture"] not in names):
        raise ValueError("Full selected owner, solver and exact-prefix readbacks")
    return {"result":result,"process":process,"admission":admission,"receipt":receipt,
        "science_file_manifest":mf,"selected_owner_identity":selected,"accepted":accepted,
        "archive_sha_and_eof_crc_rechecked":True,"new_model_LP_or_exact_dot_calls":0}
