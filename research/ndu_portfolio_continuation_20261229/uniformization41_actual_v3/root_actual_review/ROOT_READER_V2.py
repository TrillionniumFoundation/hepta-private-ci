"""Independent read-only review of saved uniformization V3 results.
No import or execution of candidate/reference/fixture/model/AST code.
Exact arithmetic here checks saved values and analytic error formulas only.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
from fractions import Fraction as F

if len(sys.argv)!=3: raise SystemExit("usage: reader ORIGINAL_ROOT NEW_REVIEW_OUTPUT")
ROOT=Path(sys.argv[1]).resolve(strict=True)
OUT=Path(sys.argv[2]).resolve()
if ROOT==OUT or ROOT in OUT.parents or OUT in ROOT.parents:
    raise ValueError("SEPARATE_SOURCE_AND_REVIEW_OUTPUT_REQUIRED")
CHECKS,IDENTITIES,VALUES=[],{},[]
READ_BYTES=0
POS=("P01_h_zero","P02_q_zero_d_nonzero","P03_j_zero","P04_l_zero_x_four",
     "P05_noncommuting_three","P06_full_four_j32_m31",
     "P07_legal_negative_direction","P08_rare_rate_2m63","P09_one_state_d_zero")

def check(name,ok):
    if len(CHECKS)>=10000: raise RuntimeError("CHECK_CAP")
    CHECKS.append({"name":name,"passed":ok is True})
    if ok is not True: raise AssertionError(name)

def raw(name):
    global READ_BYTES
    path=ROOT/name
    check("regular."+name,path.is_file() and not path.is_symlink())
    data=path.read_bytes()
    READ_BYTES+=len(data)
    check("read_cap."+name,len(data)<=2097152 and READ_BYTES<=16777216)
    IDENTITIES[name]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    return data

def obj(name): return json.loads(raw(name))

def pin(prefix,row):
    name=prefix+row["path"]
    if name not in IDENTITIES: raw(name)
    check("pin."+name,IDENTITIES[name]=={k:row[k] for k in ("bytes","sha256")})

def ratio(v):
    check("ratio.shape",type(v) is dict and set(v)=={"n","d"} and
          all(type(v[k]) is str and len(v[k])<=50000 for k in ("n","d")))
    n,d=int(v["n"],16),int(v["d"],16)
    check("ratio.canonical",d>0 and math.gcd(abs(n),d)==1)
    return F(n,d)

def matrix(v,n):
    check("matrix.shape",type(v) is list and len(v)==n and all(type(r) is list and len(r)==n for r in v))
    return tuple(tuple(ratio(x) for x in row) for row in v)

def input_matrix(v):
    check("input.tuple",v["type"]=="tuple" and 1<=len(v["items"])<=4 and all(r["type"]=="tuple" for r in v["items"]))
    return matrix([r["items"] for r in v["items"]],len(v["items"]))

def norm(a): return max(sum(abs(x) for x in row) for row in a)
def difference(a,b): return tuple(tuple(x-y for x,y in zip(ar,br)) for ar,br in zip(a,b))
def scale(a,z): return tuple(tuple(x*z for x in row) for row in a)
def ident(n): return tuple(tuple(F(i==j) for j in range(n)) for i in range(n))
def encoded(x): return {"n":format(x.numerator,"x"),"d":format(x.denominator,"x")}

def values(inputs):
    attempts=terms=refops=0
    kept={}
    check("fixed_positives",tuple(x["case_id"] for x in inputs["positive"])==POS)
    for case in inputs["positive"]:
        name=case["case_id"]
        q,d=input_matrix(case["generator"]),input_matrix(case["direction"])
        n=len(q)
        h,rate,step=(ratio(case[k]) for k in ("horizon","rate","feasible_step"))
        cr=obj("actual/science/candidate/"+name+".json")
        rr=obj("actual/science/reference/"+name+".json")
        cp=obj("actual/science/comparison/"+name+".json")
        check(name+".identity",cr["case_id"]==rr["case_id"]==cp["case_id"]==name and cr["outcome"]==rr["outcome"]=="RETURN")
        check(name+".input_seal",cr["input_sha256"]==IDENTITIES["actual/science/INPUT_CASES.json"]["sha256"])
        pin("actual/science/",cp["candidate"])
        pin("actual/science/",cp["reference"])
        c,r,cmp=cr["result"],rr["result"],cp["comparison"]
        p,f=matrix(c["transition"],n),matrix(c["direction"],n)
        pc,fc=matrix(r["transition_center"],n),matrix(r["direction_center"],n)
        ep,ef=ratio(r["transition_norm_tail"]),ratio(r["direction_norm_tail"])
        a,b=ratio(c["poisson_mass_lower"]),ratio(c["poisson_first_moment_lower"])
        pb,fb=ratio(c["row_total_variation_bound"]),ratio(c["direction_row_l1_bound"])
        z=h*norm(q)
        check(name+".domain",rate>0 and h>=0 and 0<step<=1 and rate*h<=4 and z<=8)
        check(name+".row_mass",all(sum(row)==0 for row in (*q,*d,*f)) and all(sum(row)==1 and all(x>=0 for x in row) for row in p))
        check(name+".generator_signs",all(q[i][j]>=0 and q[i][j]+step*d[i][j]>=0 for i in range(n) for j in range(n) if i!=j))
        check(name+".exit_rates",all(-q[i][i]<=rate and -(q[i][i]+step*d[i][i])<=rate for i in range(n)))
        check(name+".retained_mass",0<=a<=1 and 0<=b<=rate*h)
        check(name+".candidate_bound_formulas",pb==1-a and fb==norm(d)/rate*(rate*h-b))
        check(name+".reference_norms",ratio(r["q_norm"])==norm(q) and ratio(r["d_norm"])==norm(d) and ratio(r["z"])==z and r["block_degree"]==64)
        check(name+".tail_formulas",ep==z**65/math.factorial(65)/(1-z/66) and ef==h*norm(d)*z**64/math.factorial(64)/(1-z/65))
        for kind,center,tail in (("transition",pc,ep),("direction",fc,ef)):
            intervals=r[kind+"_intervals"]
            check(name+"."+kind+".interval_shape",len(intervals)==n and all(len(row)==n for row in intervals))
            for i in range(n):
                for j in range(n):
                    pair=intervals[i][j]
                    check(name+"."+kind+".interval",len(pair)==2 and ratio(pair[0])==center[i][j]-tail and ratio(pair[1])==center[i][j]+tail)
        dp,df=norm(difference(pc,p))/2,norm(difference(fc,f))
        for kind,dist,tail,bound in (("transition",dp,ep/2,pb),("direction",df,ef,fb)):
            low,high=max(F(0),dist-tail),dist+tail
            check(name+"."+kind+".exact_comparison",ratio(cmp[kind+"_center_distance"])==dist and ratio(cmp[kind+"_error_lower"])==low and ratio(cmp[kind+"_error_upper"])==high)
            check(name+"."+kind+".upper_covered",high<=bound and cmp[kind+"_upper_covered"] is True and cmp[kind+"_lower_exceeds_bound"] is False)
        check(name+".coverage_scope",cmp["status"]=="PASS" and cmp["used_intersection_as_coverage"] is False and cmp["reference_norm_tail_multiplied_by_states"] is False and cmp["additional_candidate_or_reference_calls"]==0)
        cw,rw=c["work"],r["work"]
        expected=64*(16*n**3+8*n*n)+16*n*n+6*n+148
        check(name+".candidate_work",1<=cw["attempts"]<17000 and sum(x[1] for x in cw["by_kind"])==cw["attempts"] and cw["completed_terms"]==case["poisson_cutoff"]+1 and cw["expired"] is False)
        check(name+".reference_work",rw["attempts"]==rw["completed_operations"]==case["reference_operations"]==expected and sum(x[1] for x in rw["by_kind"])==expected and rw["series_terms_completed"]==64 and rw["tail_terms_completed"]==65 and rw["expired"] is False)
        check(name+".unknowns",c["scope"]=="FINITE_AFFINE_CTMC_ONLY" and c["execution_permission"]==r["authority"]=="DENY_ALL" and c["physical_cost"] is c["calibration_coverage"] is None)
        attempts+=cw["attempts"]
        terms+=cw["completed_terms"]
        refops+=rw["attempts"]
        kept[name]=(q,d,h,p,f,pc,fc,ep,ef,c)
        VALUES.append({"case_id":name,"states":n,"transition_bound":encoded(pb),"transition_upper":encoded(dp+ep/2),"direction_bound":encoded(fb),"direction_upper":encoded(df+ef),"transition_bound_display":format(float(pb),".8g"),"direction_bound_display":format(float(fb),".8g"),"display_not_used_for_gate":True})
    for name in (POS[0],POS[1],POS[8]):
        q,d,h,p,f,pc,fc,ep,ef,c=kept[name]
        check(name+".exact_anchor",ep==ef==0 and pc==ident(len(q)) and fc==scale(d,h))
    for name in (POS[2],POS[3]):
        q,d,h,p,f,pc,fc,ep,ef,c=kept[name]
        check(name+".conservative_anchor",p==ident(len(q)) and norm(f)==0 and ratio(c["direction_row_l1_bound"])==h*norm(d) and norm(fc)>ef)
    q,d,h,p,f,pc,fc,ep,ef,c=kept[POS[4]]
    comm=tuple(tuple(sum(q[i][k]*d[k][j]-d[i][k]*q[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    check("P05.noncommuting",comm==((F(0),F(1,2),F(-1,2)),(F(0),)*3,(F(0),)*3))
    check("P06.maximum_z",kept[POS[5]][2]*norm(kept[POS[5]][0])==8)
    check("P07.negative_direction",kept[POS[6]][1]==scale(kept[POS[6]][0],F(-1,2)))
    q,d,h,p,f,pc,fc,ep,ef,c=kept[POS[7]]
    check("P08.rare_positive",q[0][1]==F(1,2**63) and p[0][1]>0 and f[0][1]>0 and pc[0][1]>ep and fc[0][1]>ef)
    return attempts,terms,refops

def review():
    paths=sorted(p for p in ROOT.rglob("*") if p.is_file())
    check("original_count",len(paths)==153)
    for path in paths: raw(path.relative_to(ROOT).as_posix())
    check("original_bytes",sum(v["bytes"] for v in IDENTITIES.values())==1666533)
    inputs=obj("actual/science/INPUT_CASES.json")
    check("inputs_before_calls",inputs["candidate_calls_before_seal"]==inputs["reference_calls_before_seal"]==0 and inputs["reference_implementation_imported"] is False)
    attempts,terms,refops=values(inputs)
    check("rejection_count",len(inputs["rejections"])==23)
    negatives=[]
    for item in inputs["rejections"]:
        name,code=item["fixture"]["case_id"],item["fixture"]["expected_code"]
        negatives.append(name)
        r=obj("actual/science/candidate/"+name+".json")
        check(name+".refusal",r["outcome"]=="RAISE" and r["code"]==r["expected_code"]==code)
        w=r["work"]
        check(name+".work",w["attempts"]==sum(x[1] for x in w["by_kind"]) and w["completed_terms"]==0 and w["expired"] is (code=="DEADLINE"))
        if code=="WORK_LIMIT": check(name+".first_excess",w["attempts"]==2 and w["operation_limit"]==1)
        if code=="DEADLINE": check(name+".preexpired",w["attempts"]==1 and w["deadline_ns"]==0)
        attempts+=w["attempts"]
    q=obj("actual/science/QUALIFICATION.json")
    check("qualification_pin",IDENTITIES["actual/science/QUALIFICATION.json"]=={"bytes":1710,"sha256":"5089eb0596da300884efa2cb3d78a850254fbaba67da3ff04083d4c976009391"})
    check("totals",(attempts,terms,refops)==(29135,153,171212)==(q["candidate_attempts"],q["candidate_positive_terms"],q["reference_operations"]))
    check("qualification_scope",q["scope"]=="FIXED_FINITE_AFFINE_CTMC_9P23R" and q["status"]=="PASS" and q["scientific_passed"] is True and q["physical_cost"] is q["natural_calibration"] is None and q["encoder_or_critic_qualified"] is False and q["full_failure_branch_coverage"] is False and q["preexpired_deadline_only"] is True)
    eraw=raw("actual/science/CALL_EVENTS.jsonl")
    events=[json.loads(line) for line in eraw.splitlines()]
    check("event_count",len(events)==82 and [e["sequence"] for e in events]==list(range(82)))
    check("event_clock",all(a["monotonic_ns"]<=b["monotonic_ns"] for a,b in zip(events,events[1:])))
    expected=[("candidate",n) for n in (*POS,*negatives)]+[("reference",n) for n in POS]
    for i,(stage,name) in enumerate(expected):
        a,b=events[2*i:2*i+2]
        check("call_pair."+stage+"."+name,a["stage"]==b["stage"]==stage and a["case_id"]==b["case_id"]==name and a["event"]=="ENTER" and b["event"]==("RAISE" if name in negatives else "RETURN"))
        pin("actual/science/",b["result"])
    cs=obj("actual/science/CANDIDATE_SEAL.json")
    check("candidate_boundary",cs["candidate_calls"]==32 and cs["reference_calls"]==0 and cs["reference_implementation_imported"] is False)
    prefix=eraw[:cs["call_event_prefix"]["bytes"]]
    check("candidate_event_pin",hashlib.sha256(prefix).hexdigest()==cs["call_event_prefix"]["sha256"] and len(prefix.splitlines())==64)
    pin("actual/science/",cs["inputs"])
    for row in cs["candidate_results"]: pin("actual/science/",row)
    boundary=obj("actual/science/REFERENCE_IMPORT_BOUNDARY.json")
    check("reference_boundary",events[63]["monotonic_ns"]<=cs["sealed_monotonic_ns"]<=boundary["readback_monotonic_ns"]<=events[64]["monotonic_ns"] and boundary["reference_calls_so_far"]==0 and boundary["reference_implementation_absent"] is True and boundary["reference_receives_candidate_values"] is False)
    rs=obj("actual/science/REFERENCE_SEAL.json")
    for key in ("reference_originals","comparisons"):
        check("nine_"+key,len(rs[key])==9)
        for row in rs[key]: pin("actual/science/",row)
    before,after=obj("actual/science/SOURCE_BEFORE.json"),obj("actual/science/SOURCE_AFTER.json")
    check("source_50_unchanged",before["files"]==after["files"] and len(before["files"])==50 and after["unchanged"] is True and before["source_freeze_sha256"]=="23e83461c2407b96d4dff2776bf039ba1a5c6b2b0fd77fcc6094ca1335277265")
    for row in before["files"]: pin("science_source/",row)
    sm=obj("actual/science/SCIENCE_MANIFEST.json")
    for row in sm["members"]: pin("actual/science/",row)
    snames={p.relative_to(ROOT/"actual/science").as_posix() for p in (ROOT/"actual/science").rglob("*") if p.is_file()}
    check("science_set",snames=={r["path"] for r in sm["members"]}|{"SCIENCE_MANIFEST.json"} and len(snames)==sm["inclusive_files"]==66)
    check("science_bytes",sum(IDENTITIES["actual/science/"+n]["bytes"] for n in snames)==sm["inclusive_bytes"]==271539)
    check("no_current_actual_failure",not any(n.startswith("actual/") and Path(n).name=="FAILURE.json" for n in IDENTITIES))
    run=obj("actual/RUN_RECEIPT.json")
    check("RUN_identity",run["admission"]["run"]=={"bytes":19511,"sha256":"5b8e79a030c9d8bb82c270681a1709cfc0bc530b9db6a99e634fd9f5718c1659"})
    sup=run["supervision"]
    check("zero_exit",sup["scientific_exit_code"]==0 and sup["passed"] is True and sup["scientific_timeout"] is False and sup["error"] is None)
    check("tree_quiescent",run["complete_tree_quiescent"] is sup["complete_tree_quiescent"] is sup["cleanup"]["complete"] is True and sup["leader_left_descendants"] is False and sup["adopted_descendants"]==[])
    check("single_launch",run["scientific_launch_attempted"] is run["scientific_process_created"] is True and run["automatic_retries"]==0 and run["old_unknown_requests_touched"] is False and run["primary"] is None and run["secondary"]==[])
    check("unknown_memory",run["aggregate_cgroup_memory_verified"] is False and run["aggregate_cgroup_memory_bytes"] is None)
    for name in ("RESOURCE_BEFORE.json","RESOURCE_AFTER.json"):
        v=obj("actual/science/"+name)
        check("resource."+name,len(v["affinity"])==1 and v["rlimit_as"]==[536870912]*2 and v["rlimit_fsize"]==[2097152]*2 and v["aggregate_memory_limit_verified"] is False)
    am=obj("actual/ARTIFACT_MANIFEST.json")
    for row in am["files_excluding_self"]: pin("actual/",row)
    names={p.relative_to(ROOT/"actual").as_posix() for p in (ROOT/"actual").rglob("*") if p.is_file()}
    check("actual_set",names=={r["path"] for r in am["files_excluding_self"]}|{"ARTIFACT_MANIFEST.json"} and len(names)==am["files_including_self"]==71)
    check("actual_bytes",sum(IDENTITIES["actual/"+n]["bytes"] for n in names)==am["bytes_including_self"]==313256)
    return {"candidate_calls":32,"reference_calls":9,"candidate_attempts":attempts,
            "candidate_terms":terms,"reference_operations":refops,"source_files":50,
            "science_files":66,"science_bytes":271539,"actual_files":71,"actual_bytes":313256,
            "original_files":153,"scientific_seconds":sup["scientific_seconds"],
            "transport_seconds_nested":run["elapsed_before_receipt"]}

def stop(signum,frame): raise TimeoutError("READ_ONLY_REVIEW_30_SECONDS")

def main():
    OUT.mkdir(parents=True,exist_ok=False)
    previous=signal.signal(signal.SIGALRM,stop)
    signal.alarm(30)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
    report={"schema":"hepta.uniformization.root-independent-actual-review.v3",
            "status":"RUNNING","reviewer":"ROOT","checks":CHECKS,"values":VALUES,
            "identities":IDENTITIES,"added_candidate_calls":0,"added_reference_calls":0,
            "added_fixture_calls":0,"added_models":0,"added_AST":0,
            "exact_saved_value_arithmetic":True,"full_matrix_exponential_recomputed":False}
    try:
        report["summary"]=review()
        report["status"]="PASS_FIXED_9P23R_UPPER_ENVELOPES"
    except BaseException as exc:
        report["status"]="REVIEW_FAILED"
        report["error"]={"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM,previous)
        report["total_read_bytes"]=READ_BYTES
        report["check_count"]=len(CHECKS)
        data=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
        if len(data)>2097152: raise RuntimeError("REPORT_CAP")
        with (OUT/"ROOT_ACTUAL_REVIEW_V3.json").open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"status":report["status"],"checks":len(CHECKS),
                          "report_bytes":len(data),"report_sha256":hashlib.sha256(data).hexdigest(),
                          "summary":report.get("summary"),
                          "failures":[x for x in CHECKS if not x["passed"]]},sort_keys=True))

if __name__=="__main__": main()
