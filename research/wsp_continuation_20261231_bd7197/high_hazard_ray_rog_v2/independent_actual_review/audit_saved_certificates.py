"""Independent saved-parameter certificate audit; no analysis/helper/model imports."""
import time,resource,signal
ENTRY=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(5,5))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(10)
import io,json,hashlib,os,struct,zipfile,sys
from pathlib import Path,PurePosixPath
from fractions import Fraction as Q
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-interval-bd719729-20261231-r1")
ZIP=ROOT/"RAY_INTERVAL_V2_COMPLETE_EVIDENCE.zip"
OUT=ROOT/"independent_saved_certificate_review_v1"
ZIP_SHA="94c77c1ede56e8dec2c26fda46cf38982141d586ea3d3b5119c5ba1b398bdda6"
MANIFEST_SHA="828456428ff53e1b53cd82f876a24e67f67efcc30aeedd68731b980f35f1590e"
GAMMA=Q(99,2**53-99)
TINY=Q(196,2**1074)
audit_counts={"archive_members_read":0,"saved_parameter_rows_checked":0,
              "saved_parameter_json_decodes":0,"scalar_F32_word_decodes":0,
              "saved_slope_and_slack_equations":0,"endpoint_inequality_checks":0}
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def coeff(word):
    need(0<=word<=0x7f7fffff,"Finite positive-order F32 word")
    audit_counts["scalar_F32_word_decodes"]+=1
    return 2*Q.from_float(struct.unpack("<f",struct.pack("<I",word))[0])
def main():
    OUT.mkdir(mode=0o700,exist_ok=False)
    raw=ZIP.read_bytes()
    need(len(raw)==614602 and sha(raw)==ZIP_SHA,"Original complete archive")
    data={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        need(len(infos)==61 and len({i.filename for i in infos})==61,"Exact unique members")
        need(sum(i.file_size for i in infos)==1893022,"Bounded exact uncompressed bytes")
        for info in infos:
            path=PurePosixPath(info.filename)
            need(not path.is_absolute() and ".." not in path.parts and "\\" not in info.filename
                 and not info.is_dir() and not info.flag_bits&1,"Safe regular member name")
            b=z.read(info)  # zipfile verifies the saved CRC while decoding archive storage.
            data[info.filename]=b
            audit_counts["archive_members_read"]+=1
    need(sha(data["COMPLETE_MANIFEST.json"])==MANIFEST_SHA,"Original manifest")
    manifest=json.loads(data["COMPLETE_MANIFEST.json"])
    need(manifest["file_count_excluding_manifest"]==60,"Manifest count")
    need({x["path"] for x in manifest["files"]}==set(data)-{"COMPLETE_MANIFEST.json"},"Exact manifest namespace")
    for d in manifest["files"]:
        b=data[d["path"]]
        need(len(b)==d["bytes"] and sha(b)==d["sha256"],"Manifest member "+d["path"])
    def obj(rel):return json.loads(data["analysis_source_v2/"+rel])
    result=obj("actual_once/RESULT.json")
    terminal=obj("external_once/EXTERNAL_TERMINAL.json")
    intent=obj("external_once/DISPATCH_INTENT.json")
    worker_intent=obj("actual_once/INTENT.json")
    started=obj("external_once/PROCESS_STARTED.json")
    admission=obj("ROOT_ADMISSION.v2.json")
    review=obj("INDEPENDENT_SOURCE_REVIEW.v2.json")
    freeze=obj("SOURCE_FREEZE.json")
    materialization=obj("MATERIALIZATION_RECEIPT.json")
    need(result["status"]=="completed_parameter_analysis" and result["source_and_input_identity_pass"]
         and result["original_exact_numeric_conditions_all_pass"],"Original result status")
    need(terminal["status"]=="completed" and terminal["analysis_accepted"]
         and terminal["returncode"]==0 and terminal["child_reaped"] and terminal["cleanup_confirmed"]
         and terminal["process_launch_attempts"]==1 and terminal["process_return_observations"]==1
         and not terminal["timeout"] and not terminal["host_emergency_cleanup_required"],"Saved physical terminal")
    need(result["counts"]==terminal["worker_counts"],"Count equality")
    need(sha(data["analysis_source_v2/actual_once/RESULT.json"])==terminal["worker_result_sha256"],"Terminal result binding")
    for rel,prefix,excluded in (("actual_once/ARTIFACT_MANIFEST.json","analysis_source_v2/actual_once/","ARTIFACT_MANIFEST.json"),
                                ("external_once/WORKER_ARTIFACT_MANIFEST.json","analysis_source_v2/actual_once/",None)):
        mm=obj(rel);names={x["path"] for x in mm["files"]}
        expected={n[len(prefix):] for n in data if n.startswith(prefix)}
        if excluded:expected.remove(excluded)
        need(names==expected,"Complete saved worker inventory")
        for d in mm["files"]:
            b=data[prefix+d["path"]]
            need(len(b)==d["bytes"] and sha(b)==d["sha256"],"Worker manifest identity")
    need(intent["execution_id"]==result["execution_id"]==terminal["execution_id"]==worker_intent["execution_id"],"Execution identity")
    need(intent["owner_pid"]==worker_intent["ppid"]==result["measured_environment"]["parent_pid"],"Owner PID chain")
    need(worker_intent["pid"]==terminal["pid"]==terminal["pgid"]==started["pid"],"Child PID chain")
    need(intent["admission_sha256"]==worker_intent["admission_sha256"]==sha(data["analysis_source_v2/ROOT_ADMISSION.v2.json"]),"Admission binding")
    need(review["review_pass"] and review["scientific_execution_admitted"]
         and review["freeze_sha256"]==intent["freeze_sha256"]==sha(data["analysis_source_v2/SOURCE_FREEZE.json"]),"Review/freeze binding")
    need(review["materialization_receipt_sha256"]==sha(data["analysis_source_v2/MATERIALIZATION_RECEIPT.json"]),"Metadata binding")
    need(materialization["files"]==[{"descriptor":x["descriptor"],"readback_exact":True} for x in freeze["files"]],"42 exact original bindings")
    probes={}
    for rep in ("hcsn","ewma"):
        p=result["probes"][rep]
        rowkey="analysis_source_v2/actual_once/"+rep.upper()+"_PARAMETER_ROWS.json"
        rb=data[rowkey];rd=json.loads(rb)
        audit_counts["saved_parameter_json_decodes"]+=1
        need(len(rb)==p["parameter_rows_artifact"]["bytes"] and sha(rb)==p["parameter_rows_artifact"]["sha256"],"Rows result binding")
        need(rd["schema"]=="hepta.posterior-ray-protected-row-parameters.v1"
             and rd["representation"]==rep and rd["count"]==len(rd["rows"])==354,"Saved rows namespace")
        need(rd["input_candidate_sha256"]==p["original_candidate_sha256"]
             and rd["input_parent_sha256"]==p["original_parent_sha256"],"Candidate/parent row binding")
        word0=int(p["original_half_word"],16)
        lastword=int(p["last"]["half_word"],16)
        a0=coeff(word0);alast=coeff(lastword);anext=coeff(lastword+1)
        upper=Q(p["interval_upper_exact"])
        fixed=Q(p["fixed_other46_L1_exact"]);rms=Q(p["pair_rms_sum_exact"])
        original_cost=Q(p["original_weighted_L1_exact"])
        need(a0==Q(p["original_a_exact"])==Q(p["interval_lower_exact"])
             ==Q(p["first"]["effective_a_exact"]) and p["first"]["half_word"]==p["original_half_word"],"Origin word")
        need(alast==Q(p["last"]["effective_a_exact"]) and a0<alast<=upper<anext,"Maximal inward F32 endpoint")
        need(rms>0 and fixed>=0 and fixed+rms*a0==original_cost<=4,"Original budget decomposition")
        need(Q(p["original_old24_L1_exact"])+Q(p["original_q24_L1_exact"])==original_cost,"Original split cost")
        need(fixed+rms*upper<=4 and fixed+rms*alast<=4,"Certified endpoint budgets")
        need(p["original_a_pass"] is True and p["interval_status"]=="NONEMPTY_F32_RAY"
             and p["has_strictly_larger_F32_half"] is True
             and p["candidate_materialized"] is False and p["actual_consumer_evaluated"] is False,"Saved scope")
        need(p["lower_active_reasons"]==["NONDECREASING_ORIGINAL_COEFFICIENT"]
             and p["constant_conflicts"]==[],"Lower/constant reasons")
        independent=p["independent_slack_interval_check"]
        need(independent["applicable"] and Q(independent["delta_max_exact"])==upper-a0
             and Q(independent["lower_exact"])==a0 and Q(independent["upper_exact"])==upper,"Saved delta identity")
        identities=set();indices=set();active=[];next_violations=[];origin_min=None;last_min=None
        for row in rd["rows"]:
            ident=row["identity"];i=row["original_index"];rid=row["original_row_id"]
            need(ident==f"{rep}:{i}:{rid}" and ident not in identities and i not in indices and 0<=i<384,"Unique saved row")
            identities.add(ident);indices.add(i)
            sign=row["sign"];c=Q(row["c_exact"]);A=Q(row["A_exact"])
            qp=Q(row["q_plus_exact"]);qm=Q(row["q_minus_exact"]);mu=Q(row["margin_exact"])
            need(sign in (-1,1) and A>=abs(c) and min(qp,qm)>=0 and qp+qm>0 and mu>=0,"Mathematical domain")
            need(mu==Q.from_float(float(row["original_margin_json_value"])),"Saved binary64 margin")
            slope=sign*(qp-qm)-GAMMA*(qp+qm)
            origin=sign*c-GAMMA*A-TINY-mu+slope*a0
            need(slope==Q(row["slope_exact"]) and origin==Q(row["original_slack_exact"]) and origin>=0,"Slope/slack equation")
            at_upper=origin+slope*(upper-a0)
            at_last=origin+slope*(alast-a0)
            at_next=origin+slope*(anext-a0)
            need(at_upper>=0 and at_last>=0,"Saved real/F32 endpoint inequalities")
            if slope<0 and at_upper==0:active.append("PROTECTED_ROW:"+ident)
            if at_next<0:next_violations.append(ident)
            origin_min=origin if origin_min is None else min(origin_min,origin)
            last_min=at_last if last_min is None else min(last_min,at_last)
            audit_counts["saved_parameter_rows_checked"]+=1
            audit_counts["saved_slope_and_slack_equations"]+=2
            audit_counts["endpoint_inequality_checks"]+=3
        if fixed+rms*upper==4:active.append("WEIGHTED_L1_BUDGET")
        need(set(active)==set(p["upper_active_reasons"]) and active,"Complete upper witness")
        need(next_violations or fixed+rms*anext>4,"Next F32 word infeasible")
        probes[rep]={"saved_rows":354,"original_a0_pass":True,
            "real_upper_all_rows_and_budget_pass":True,"maximal_inward_F32_word_pass":True,
            "original_half_word":p["original_half_word"],"last_half_word":p["last"]["half_word"],
            "original_a_exact":str(a0),"last_a_exact":str(alast),
            "strictly_larger_F32_word_exists":True,"number_of_feasible_half_words":lastword-word0+1,
            "last_word_weighted_L1_exact":str(fixed+rms*alast),
            "original_min_protected_slack_exact":str(origin_min),"last_min_protected_slack_exact":str(last_min),
            "upper_active_reasons":active,"next_word_violating_saved_rows":next_violations,
            "rows_sha256":sha(rb),"new_candidate_materialization":False,"original_guard_or_score_reexecution":False}
    need(audit_counts["saved_parameter_rows_checked"]==708,"All saved rows checked")
    for key in ("original_guard_calls","score_calls","head_calls","model_calls","fit_calls",
                "optimizer_calls","candidate_materializations","exposed_1536_rows_decoded",
                "target_ELF_loads","target_native_calls","production_adoptions"):
        need(result["counts"][key]==0,"Original forbidden count")
    need("numpy" not in sys.modules and "torch" not in sys.modules and "scipy" not in sys.modules,"No numerical library import")
    report={"schema":"hepta.posterior-ray.saved-certificate-independent-audit.v1",
        "review_pass":True,"archive":{"path":str(ZIP),"bytes":len(raw),"sha256":ZIP_SHA,
            "manifest_sha256":MANIFEST_SHA,"members":61,"all_members_crc_and_sha256_pass":True},
        "saved_physical_and_source_identity_chain_pass":True,
        "external_actual_tool_status_reviewed_separately":True,
        "original_execution_id":result["execution_id"],
        "original_counts":result["counts"],"audit_counts":audit_counts,"probes":probes,
        "original_features_q_or_training_arrays_decoded":0,"original_training_json_rows_decoded":0,
        "analysis_source_import_or_execution":0,"original_helper_import_or_execution":0,
        "original_guard_calls":0,"score_head_model_native_calls":0,
        "meaning":"Certifies saved exact parameter equations and inward F32 interval endpoints only; no fresh quality, consumer or payoff claim.",
        "elapsed_before_receipt_seconds":time.monotonic()-ENTRY}
    payload=(json.dumps(report,indent=2)+"\n").encode()
    with (OUT/"SAVED_CERTIFICATE_AUDIT.json").open("xb") as f:
        f.write(payload);f.flush();os.fsync(f.fileno())
    fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    need(time.monotonic()-ENTRY<10,"Absolute saved-audit deadline")
    print(json.dumps({"review_pass":True,"report_path":str(OUT/"SAVED_CERTIFICATE_AUDIT.json"),
        "bytes":len(payload),"sha256":sha(payload),"elapsed_including_fsync_seconds":time.monotonic()-ENTRY,
        "audit_counts":audit_counts}),flush=True)
if __name__=="__main__":
    main()
