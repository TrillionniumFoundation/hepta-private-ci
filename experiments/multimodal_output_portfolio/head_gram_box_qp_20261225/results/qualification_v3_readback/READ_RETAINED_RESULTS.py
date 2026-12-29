"""Read completed Gram v3 originals; verify saved equations, never solve a QP."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile

COMMIT="9853c919861cb223abc1ef2dffc80f935bb1002a"
SOURCE="6126771d471b13348dfa08a779dc9113f5d1ac195999a30b677547eb13595a5c"
EXECUTOR="d557e3afdc9c6dba5a19672e4d65a9764a4664b33043e40e3086ca8740ebd241"
ZIP_SHA="abf6b8af99e4217aec1f612be55d887d52992a1403d946140a5a95b1f076a547"
SCIENCE_MANIFEST="a46ff60d71cab8502e73b2d9809e9f2523823184b696d0d16227a35b96c81817"
PREFIX="experiments/multimodal_output_portfolio/head_gram_box_qp_20261225/results/qualification_v3_readback/"
CHECKS=[]
def check(ok,label):
    if not ok: raise AssertionError(label)
    CHECKS.append(label)
def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def encoded(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def save(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
def tool(raw):
    check(raw.get("isError") is not True,"actual tool non-error")
    return raw["structuredContent"] if raw.get("structuredContent") is not None else json.loads("".join(x["text"] for x in raw["content"] if x["type"]=="text"))
def j(raw):return json.loads(raw)
def exact(x):
    if isinstance(x,dict) and set(x)=={"numerator_hex","denominator_hex"}:
        p,q=int(x["numerator_hex"],16),int(x["denominator_hex"],16)
        value=F(p,q)
        check(format(value.numerator,"x")==x["numerator_hex"] and format(value.denominator,"x")==x["denominator_hex"],"canonical exact retained rational")
        return value
    if isinstance(x,dict):return {k:exact(v) for k,v in x.items()}
    if isinstance(x,list):return [exact(v) for v in x]
    return x
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def witness(pb,d,lam,w):
    n,m=len(pb["g"]),len(pb["a"])
    check(len(d)==n and len(lam)==m,"retained KKT dimensions")
    hd=[dot(row,d) for row in pb["h"]]
    slacks=[b-dot(row,d) for row,b in zip(pb["a"],pb["b"])]
    residual=[pb["g"][i]-hd[i]-sum((lam[k]*pb["a"][k][i] for k in range(m)),F(0)) for i in range(n)]
    products=[x*y for x,y in zip(lam,slacks)]
    gain=dot(pb["g"],d);metric=dot(d,hd);objective=gain-metric/2
    expected={"slacks":slacks,"stationarity":residual,"multipliers":lam,"complementarity":products,
        "direction":d,"linear_gain":gain,"metric_square":metric,"objective":objective,
        "exact_zero_direction":all(x==0 for x in d)}
    check(all(w[k]==v for k,v in expected.items()),"retained KKT arithmetic identities")
    return all(x>=0 for x in slacks+lam) and not any(residual) and not any(products) and gain>=metric>=0 and objective>=0
def verify_solution(raw):
    value=exact(raw)
    check(value["type"]=="Solution" and value["problem"]["type"]=="Problem","retained actual Solution record")
    check(witness(value["problem"],value["direction"],value["multipliers"],value["witness"]),"retained successful primal-dual KKT")
    return value
def verify_manifest(data,prefix,filename,sha,count):
    raw=data[prefix+filename];check(ident(raw)["sha256"]==sha,prefix+"manifest SHA")
    manifest=j(raw);files=manifest["files"]
    check(len(files)==count,prefix+"payload count")
    check({k[len(prefix):] for k in data if k.startswith(prefix)}==set(files)|{filename},prefix+"exact member set")
    for name,record in files.items():check(ident(data[prefix+name])==record,prefix+name+" exact SHA")
    return manifest

def main(args):
    started=time.monotonic();root=Path(args.root).resolve(strict=True)
    out=root/"first_qualification_v3_readback_v1"
    if out.exists():raise FileExistsError("Fixed output exists; no automatic retry")
    out.mkdir(mode=0o700)
    try:
        own=Path(__file__).read_bytes();check(ident(own)["sha256"]==args.reader_sha256,"fixed reader SHA")
        evraw=Path(args.evidence).read_bytes();check(ident(evraw)["sha256"]==args.evidence_sha256,"fixed evidence SHA")
        ev=j(evraw);status=tool(ev["status"]);logs=tool(ev["logs"])
        check(status["job_id"]==logs["job_id"]=="1a2b02b96fd-d253-2b4ce","same original job")
        check(status["state"]=="succeeded" and status["exit_code"]==0 and not status["timed_out"] and not status["cancelled"] and not status["automatic_retry"],"original authoritative exit0")
        check(status["output_complete"] and status["output_durable"],"original durable complete logs")
        for name,n in (("stdout",419),("stderr",0)):
            s=logs[name]
            check(s["offset"]==0 and s["next_offset"]==s["size"]==n and s["eof"],"original full "+name)
            check(bytes.fromhex(s["bytes_hex"])==s["text"].encode(),"original "+name+" text/raw equality")
            check(not status["log_truncated"][name] and status["log_errors"][name] is None and status["log_synced"][name],"original untruncated "+name)
        outer_return=j(logs["stdout"]["text"])
        check(outer_return["success"] is True and outer_return["errors"]==[],"original outer returned success")
        original=root/"first_qualification_v3";archive=root/"first_qualification_v3.original.zip"
        zraw=archive.read_bytes()
        check(ident(zraw)=={"bytes":512138,"sha256":ZIP_SHA},"original full ZIP SHA")
        with zipfile.ZipFile(archive) as z:
            names=z.namelist()
            check(len(names)==len(set(names))==107 and z.testzip() is None,"107 unique CRC-checked original members")
            check(all(not n.startswith("/") and ".." not in Path(n).parts and not n.endswith("/") for n in names),"safe original archive members")
            data={n:z.read(n) for n in names}
        outer_manifest=j(data["FILE_MANIFEST.json"])
        check(outer_manifest["inventory_errors"]==[] and len(outer_manifest["files"])==106,"106 original payload declarations")
        check(set(data)==set(outer_manifest["files"])|{"FILE_MANIFEST.json"},"exact original archive set")
        for name,raw in data.items():
            path=original/name
            check(not path.is_symlink() and path.read_bytes()==raw,"archive/extracted original "+name)
            if name!="FILE_MANIFEST.json":check(ident(raw)==outer_manifest["files"][name],"outer member SHA "+name)
        bindings=[]
        check(len(ev["git_sources"])==22,"22 actual Git source readbacks")
        for item in ev["git_sources"]:
            returned=item["response"];check(returned.get("isError") is not True,"Git source non-error")
            g=returned["structuredContent"];raw=g["content"].encode()
            sha=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            check(g["encoding"]=="utf-8" and g["sha"]==sha and raw==data[item["archive_path"]],"actual fixed Git source "+item["archive_path"])
            bindings.append({"git_path":item["git_path"],"archive_path":item["archive_path"],"git_blob":sha,**ident(raw)})
        verify_manifest(data,"source_snapshot/","SOURCE_MANIFEST.json",SOURCE,16)
        verify_manifest(data,"executor_snapshot/","EXECUTOR_MANIFEST.json",EXECUTOR,4)
        sm=verify_manifest(data,"science/","FILE_MANIFEST.json",SCIENCE_MANIFEST,78)
        check(sm["finalization_errors"]==[],"science manifest no finalization errors")
        plan=j(data["executor_snapshot/PLAN_FIXED.json"]);protocol=j(data["source_snapshot/PROTOCOL.json"])
        admission=j(data["science/ADMISSION.json"]);process=j(data["science/PROCESS.json"])
        execution=j(data["EXECUTION.json"]);controls=j(data["CHILD_CONTROLS_READBACK.json"])
        result=j(data["science/data/RESULT.json"]);before=j(data["science/data/QUALIFICATION_BEFORE_FINAL_CHECK.json"])
        check(admission["published_commit"]==result["published_commit"]==execution["published_commit"]==COMMIT,"actual scientific commit binding")
        check(admission["source_manifest"]==result["source_manifest"]==execution["source_manifest"]==SOURCE and execution["executor_manifest"]==EXECUTOR,"actual scientific manifest binding")
        check(admission["actual_limits"]==admission["requested_limits"]==plan["child_limits"] and len(admission["affinity"])==1,"actual CPU/memory/affinity")
        check(admission["python"]=="3.14.4" and admission["implementation"]=="CPython" and admission["python_sha256"]==plan["python_sha256"] and set(admission["thread_variables"].values())=={"1"},"actual frozen Python and threads")
        check(process["status"]=="PASSED" and process["error"] is None and process["finalization_errors"]==[],"science actual terminal")
        check(execution["child_returncode"]==0 and execution["qualification_passed"] and not execution["timed_out"] and not execution["automatic_retry"] and execution["errors"]==[],"outer checked child terminal")
        check(controls["result"]==result and controls["process"]==process and controls["admission"]==admission and controls["manifest"]==ident(data["science/FILE_MANIFEST.json"]),"actual outer child-control readback")
        check({k:v for k,v in result.items() if k not in ("role","source_manifest","published_commit","elapsed_seconds")}==before,"pre-final-check original identical result")
        check(result["passed"] and result["fixed_cases"]==49 and result["successful_column_solves"]==103 and result["independent_reference_counts"]["face_attempts"]==213,"actual49/103/213 result")
        check(result["new_model_calls"]==result["new_head_training_updates"]==result["retained_input_reads"]==0,"zero models/training/retained inputs")
        child_stdout=j(data["stdout.bin"])
        check(data["stderr.bin"]==b"" and child_stdout=={"passed":True,"fixed_cases":49,"work_counts":result["work_counts"]},"child complete stdout/RESULT match")
        journal=data["science/data/journal.jsonl"]
        check(journal.endswith(b"\n"),"complete newline-terminated journal")
        events=[j(line) for line in journal.splitlines()]
        check(all(e["sequence"]==i for i,e in enumerate(events)),"all journal sequence indices")
        event_counts=Counter(e["event"] for e in events)
        cases={name[len("science/data/case_"):-5]:j(raw) for name,raw in data.items() if name.startswith("science/data/case_") and name.endswith(".json")}
        check(len(cases)==49 and event_counts["qualification_case_before_assert"]==49,"49 actual retained case records")
        case_events=[e for e in events if e["event"]=="qualification_case_before_assert"]
        check(len({e["fields"]["name"] for e in case_events})==49,"49 unique original case identities")
        for e in case_events:check(e["fields"]["record"]==cases[e["fields"]["name"]],"case file/journal exact return "+e["fields"]["name"])
        planned_names=set(result["passed_names"])|{"reject_"+x for x in result["refused_names"]+result["consumer_refused_names"]}|{"limit_"+x for x in result["resource_names"]}
        check(set(cases)==planned_names,"case matrix complete, including all refusals")
        solutions=[]
        small_names=[];known_names=[];head_names=[]
        for name,record in cases.items():
            if "solution" in record:
                sol=verify_solution(record["solution"]);solutions.append(sol)
                check(record["problem"]==record["solution"]["problem"],"declared problem and returned owner "+name)
                check(j(data["science/data/solver_"+name+".json"])==record["solution"],"saved raw solver/case "+name)
                if "independent_reference" in record:
                    reference=exact(record["independent_reference"])
                    check(sol["direction"]==reference[0] and sol["witness"]["objective"]==reference[1],"saved independent face agreement "+name)
                    small_names.append(name)
                else:
                    expected=exact(record["known_optimum"]);given=exact(record["independent_given_kkt"])
                    check(sol["direction"]==expected and all(x>=0 for x in given["primal"]+given["dual"]) and not any(given["stationarity"]) and not any(given["complementarity"]),"saved independent given KKT "+name)
                    known_names.append(name)
            elif name in ("head42","head_collapse"):
                head_names.append(name);head=record["direction"]
                check(j(data["science/data/solver_"+name+".json"])==head,"saved full head/case equality")
                check(head["geometry"]["request"]==record["request"] and len(head["columns"])==42,"full head declared owner and42 columns")
                g=exact(head["geometry"]);matrix=exact(head["direction"])
                check(matrix==exact(record["independent_rank1_solution"]),"saved independent rank1 head direction "+name)
                request=record["request"];rows=[[F.from_float(float.fromhex(w)) for w in row] for row in request["x_words"]]
                weights=exact(request["weights"]);theta=[[F.from_float(float.fromhex(w)) for w in row] for row in request["theta_words"]]
                gradient=[[F.from_float(float.fromhex(w)) for w in row] for row in request["gradient_words"]]
                h=[[sum((r*x[i]*x[k] for r,x in zip(weights,rows)),F(0))+(F(1,64) if i==k else 0) for k in range(9)] for i in range(9)]
                check(g["x"]==rows and g["theta"]==theta and g["gradient"]==gradient and g["h"]==h,"saved geometry bound to exact declared words "+name)
                for index,column in enumerate(head["columns"]):
                    sol=verify_solution(column);solutions.append(sol);pb=sol["problem"]
                    check(pb["identity"]==request["identity"]+"/column/"+str(index) and pb["h"]==h and pb["g"]==[gradient[i][index] for i in range(9)],"column canonical head geometry")
                    a=[];b=[]
                    for i in range(9):
                        row=[F(int(i==k)) for k in range(9)];radius=F(2 if i==8 else 1)
                        a.extend((row,[-x for x in row]));b.extend((radius-theta[i][index],radius+theta[i][index]))
                    for row in rows:a.extend((row,[-x for x in row]));b.extend((F(1,2),F(1,2)))
                    check(pb["a"]==a and pb["b"]==b and sol["direction"]==[matrix[i][index] for i in range(9)],"column declared box/trust and aggregate direction")
                proposal=exact(record["proposal"])
                check(proposal["status"]=="proposed" and len(proposal["proposals"])==3,"3 original head proposals")
                for p,alpha in zip(proposal["proposals"],(F(1,2),F(1,4),F(1,8))):
                    check(p["alpha"]==alpha and p["status"]==("candidate_collapsed" if name=="head_collapse" else "admissible"),"original proposal statuses")
                    candidate=[[F.from_float(float.fromhex(w)) for w in row] for row in p["candidate_words"]]
                    delta=[[candidate[i][k]-theta[i][k] for k in range(42)] for i in range(9)]
                    changes=[[sum((x[i]*delta[i][k] for i in range(9)),F(0)) for k in range(42)] for x in rows]
                    saved=p["checks"]
                    check(saved["delta"]==delta and saved["logit_changes_as_exact_saved_words"]==changes,"saved post-conversion candidate geometry")
                    check(saved["box_feasible"]==all(abs(candidate[i][k])<=F(2 if i==8 else 1) for i in range(9) for k in range(42)) and saved["exact_saved_x_trust_feasible"]==all(abs(x)<=F(1,2) for row in changes for x in row),"saved candidate exact box/trust flags")
        check(len(solutions)==103 and len(small_names)==12 and len(known_names)==7 and len(head_names)==2,"103 actual saved solution equations validated")

        resource_at=next(i for i,e in enumerate(events) if e["event"]=="resource_case_attempt")
        main_events=events[:resource_at]
        main_counts=Counter(e["event"] for e in main_events)
        check(main_counts["column_started"]==112 and main_counts["column_finished"]==112 and main_counts["column_solution_before_return"]==103 and main_counts["column_failed"]==9,"main column lifecycle112/103/9")
        finishes=[e["fields"] for e in main_events if e["event"]=="column_finished"]
        check(sum(x["completed"] for x in finishes)==103,"actual completed main columns")
        pb_by_id={};linear_pending={};linear_checked=0;ldl_checked=0;kkt_good=0;kkt_bad=0
        last_main_counts=None
        face_statuses=Counter()
        accepted_faces=defaultdict(list)
        all_face_records={}
        for event in events:
            name,raw=event["event"],event["fields"]
            if name=="problem_admitted":
                value=exact(raw);pb_by_id[value["identity"]]={k:value[k] for k in ("identity","h","g","a","b")}
                lower,diagonal=value["positive_ldl"];n=len(diagonal)
                check(all(x>0 for x in diagonal),"saved positive LDL diagonal")
                check([[sum((lower[i][k]*diagonal[k]*lower[t][k] for k in range(n)),F(0)) for t in range(n)] for i in range(n)]==value["h"],"saved LDL factors reconstruct original H")
                ldl_checked+=1
            elif name=="linear_system_before_solve":
                check(raw["label"] not in linear_pending,"one saved linear problem per label")
                linear_pending[raw["label"]]=raw
            elif name=="linear_returned":
                original_linear=exact(linear_pending.pop(raw["label"]))
                value=exact(raw["value"])
                check([dot(row,value) for row in original_linear["matrix"]]==original_linear["rhs"],"saved linear return satisfies its original matrix")
                linear_checked+=1
            elif name=="linear_singular":
                linear_pending.pop(raw["label"],None)
            elif name=="kkt_returned_before_assert":
                record=exact(raw["record"]);pb=pb_by_id[raw["identity"]]
                good=witness(pb,record["direction"],record["multipliers"],record)
                kkt_good+=int(good);kkt_bad+=int(not good)
            elif name=="independent_face_returned":
                value=exact(raw);pb=pb_by_id[value["identity"]];record=value["record"]
                face_statuses[record["status"]]+=1
                returned=record["linear_solution"]
                if returned is not None:
                    indices=record["indices"];n=len(pb["g"]);d,lam=returned[:n],returned[n:]
                    matrix=[row+[pb["a"][t][i] for t in indices] for i,row in enumerate(pb["h"])]
                    matrix.extend([pb["a"][i]+[F(0)]*len(indices) for i in indices])
                    rhs=pb["g"]+[pb["b"][i] for i in indices]
                    check([dot(row,returned) for row in matrix]==rhs,"saved reference face linear equation")
                    primal=all(dot(row,d)<=b for row,b in zip(pb["a"],pb["b"]))
                    dual=all(x>=0 for x in lam)
                    check(record["primal_feasible"]==primal and record["dual_feasible"]==dual,"saved reference face feasibility flags")
                    if record["status"]=="exact_kkt_face":
                        objective=dot(pb["g"],d)-dot(d,[dot(row,d) for row in pb["h"]])/2
                        check(primal and dual and record["objective"]==objective,"saved accepted reference face objective")
                        accepted_faces[value["identity"]].append([d,objective])
                    else:check(record["status"]=="not_kkt" and not(primal and dual),"saved rejected face classification")
                else:check(record["status"]=="singular_face","saved singular face has null return")
            elif name=="independent_all_faces_returned":
                value=exact(raw);all_face_records[value["identity"]]=value["record"]
                check(value["record"]["accepted"]==accepted_faces[value["identity"]] and bool(value["record"]["accepted"]),"complete saved accepted-face list")
                check(all(x==value["record"]["accepted"][0] for x in value["record"]["accepted"]),"all accepted reference optima agree")
        for e in main_events:
            if isinstance(e["fields"].get("counts"),dict):last_main_counts=e["fields"]["counts"]
        check(last_main_counts==result["work_counts"],"last main Work snapshot/RESULT equality")
        check(not linear_pending and linear_checked==197,"197 original linear returns, no new solve")
        check(kkt_good==187 and kkt_bad==1 and main_counts["kkt_returned_before_assert"]==188,"188 saved KKT attempts include one intentional consumer rejection")
        check(sum(face_statuses.values())==213 and len(all_face_records)==12,"213 actual saved reference faces and12 completions")
        for name in result["refused_names"]:
            case=cases["reject_"+name]
            check(case["exception"]["type"]=="Invalid","expected input refusal "+name)
        for name in result["consumer_refused_names"]:
            case=cases["reject_"+name]
            check(case["exception"]["type"]=="Invalid" and case["completed_solves_unchanged"] and case["active_head_after_failure"] is None,"intentional consumer forged-output refusal "+name)
            check(case["counts_after"]["columns_completed"]==case["counts_before"]["columns_completed"],"consumer does not re-solve")
            check(case["work_delta"]=={k:case["counts_after"][k]-v for k,v in case["counts_before"].items()} and case["work_delta"]["arithmetic_attempts"]>0,"failed consumer actually charged")
        resources={}
        resource_counts={k:0 for k in result["work_counts"]}
        for name in result["resource_names"]:
            case=cases["limit_"+name];counts=case["separate_work_counts"]
            check(case["exception"]["type"]=="Limited" and case["active_column_after_failure"] is None and case["active_head_after_failure"] is None,"expected resource boundary "+name)
            resources[name]=case
            for key,value in counts.items():
                resource_counts[key]=max(resource_counts[key],value) if key=="max_integer_bits_seen" else resource_counts[key]+value
        head0=resources["head_work"];bits=resources["head_weight_sum_bits"]
        check(head0["specific_pre_column_boundary"] and head0["separate_work_counts"]["arithmetic_attempts"]==1 and head0["separate_work_counts"]["float_parses"]==head0["separate_work_counts"]["columns_started"]==0,"zero-head-cap first counted attempt before execution")
        check(bits["specific_pre_column_boundary"] and bits["separate_work_counts"]["arithmetic_attempts"]==2 and bits["separate_work_counts"]["max_integer_bits_seen"]==32764 and bits["separate_work_counts"]["float_parses"]==bits["separate_work_counts"]["columns_started"]==0,"second executed addition rejected at32764bits before parses/columns")
        weights=exact(j(data["science/data/intermediate_weight_inputs.json"]))
        check(len(weights["request"]["weights"])==4 and all(max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=16384 for x in weights["request"]["weights"]),"saved4weight inputs individually within limit")
        bit_events=[e["fields"] for e in events if e["event"]=="work_refused" and e["fields"].get("bits")==32764]
        check(len(bit_events)==1 and int(bit_events[0]["denominator_hex"],16).bit_length()==32764 and int(bit_events[0]["numerator_hex"],16).bit_length()==16383,"retained over-budget result words")
        conversion=exact(cases["nonzero_cast_underflow"])
        check(all(x!=0 for row in conversion["input"] for x in row) and len(conversion["returned"]["nonzero_coordinates_rounded_to_zero"])==378 and all(x==0 for row in conversion["returned"]["cast"] for x in row),"378 nonzero exact coordinates explicitly underflow")
        check(cases["candidate_box_reject"]["checks"]["box_feasible"] is False and cases["candidate_box_reject"]["checks"]["exact_saved_x_trust_feasible"] is False,"saved box rejection")
        check(cases["candidate_trust_reject"]["checks"]["box_feasible"] is True and cases["candidate_trust_reject"]["checks"]["exact_saved_x_trust_feasible"] is False,"saved trust rejection")
        check(not any(x in sys.modules for x in ("qp_active_set","qp_linear","qp_face_reference","qualify_qp","head_qp_bridge","numpy","torch")),"no QP/scientific source imported")
        combined={k:(max(v,resource_counts[k]) if k=="max_integer_bits_seen" else v+resource_counts[k]) for k,v in result["work_counts"].items()}
        summary={"schema":"hepta.gram-v3.readback.v1","status":"verified_retained_results","source_commit":COMMIT,
            "source_manifest":SOURCE,"executor_manifest":EXECUTOR,"original_archive":ident(zraw),
            "science_manifest":ident(data["science/FILE_MANIFEST.json"]),"actual_original_exit":0,
            "fixed_cases":49,"original_case_journal_pairs":49,"saved_solution_kkt_checked":103,
            "saved_linear_equations_checked":linear_checked,"saved_positive_LDL_reconstructions":ldl_checked,
            "saved_kkt_events":{"valid":kkt_good,"intentional_consumer_failure":kkt_bad},
            "reference_faces":dict(face_statuses),"main_work_counts":result["work_counts"],
            "separate_resource_work_counts_aggregated":resource_counts,"main_plus_resource_work_counts":combined,
            "reference_wrapper_counts":result["independent_reference_counts"],
            "counter_scope":"Saved attempted-work snapshots and event lifecycle; no independent re-execution of every arithmetic operation. REF_COUNTS excludes direct fixture/known_check Fraction expressions.",
            "original_journal":{"records":len(events),**ident(journal)},
            "actual_original_child_wall_seconds":result["elapsed_seconds"],
            "actual_original_outer_before_archive_wall_seconds":execution["outer_elapsed_seconds"],
            "new_qp_solves":0,"new_reference_face_enumerations":0,"new_model_calls":0,"new_training_updates":0,
            "readback_operations":"Hash/CRC/JSON, canonical exact saved-word parsing, direct substitution into retained linear/KKT/LDL equations and fixed comparisons. No optimization or transcendental evaluation.",
            "not_neural_training_or_NDU_optimality":True,"future_training_columns_unexecuted":1344,
            "reader":ident(own),"evidence":ident(evraw),"checks_before_packaging":len(CHECKS)}
        public=out/"public";public.mkdir()
        save(public/"RESULT_READBACK.json",encoded(summary))
        save(public/"RESULT.original.json",data["science/data/RESULT.json"])
        save(public/"CASE_MATRIX.json",encoded({"cases":[{"name":e["fields"]["name"],"file":ident(data["science/data/case_"+e["fields"]["name"]+".json"]),"journal_sequence":e["sequence"]} for e in case_events]}))
        save(public/"RESOURCE_BOUNDARIES.json",encoded(resources))
        save(public/"SOURCE_BINDINGS.json",encoded({"commit":COMMIT,"files":bindings}))
        save(public/"SCIENCE_FILE_MANIFEST.original.json",data["science/FILE_MANIFEST.json"])
        save(public/"ARCHIVE_CHECK.json",encoded({"original_archive":ident(zraw),"crc_verified":True,"original_directory_bytes_equal":True,"files":{k:ident(v) for k,v in sorted(data.items())}}))
        save(public/"READ_RETAINED_RESULTS.py",own)
        save(public/"SCIENTIFIC_SCOPE_ZH.md",ev["analysis_text"].encode())
        save(out/"ALL_READONLY_CHECKS.json",encoded(CHECKS))
        packed={k:v for k,v in data.items() if k.startswith(("science/","source_snapshot/","executor_snapshot/"))}
        packed["original_outer_FILE_MANIFEST.json"]=data["FILE_MANIFEST.json"]
        for path in public.iterdir():packed["readback/"+path.name]=path.read_bytes()
        packed["readback/ALL_READONLY_CHECKS.json"]=(out/"ALL_READONLY_CHECKS.json").read_bytes()
        packed["MANIFEST.json"]=encoded({"files":{k:ident(v) for k,v in sorted(packed.items())},"scope":"Unchanged original scientific snapshots and new readonly evidence; operator transport omitted."})
        newzip=out/"SCIENTIFIC_ORIGINALS.zip"
        with zipfile.ZipFile(newzip,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for k,v in sorted(packed.items()):z.writestr(k,v)
        with zipfile.ZipFile(newzip) as z:
            check(z.testzip() is None and set(z.namelist())==set(packed) and len(z.namelist())==len(packed),"new archive CRC and membership")
            for k,v in packed.items():check(z.read(k)==v,"new archive original byte equality "+k)
        newraw=newzip.read_bytes()
        zipmeta={**ident(newraw),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(newraw)).encode()+b"\0"+newraw).hexdigest(),
            "payload_files":len(packed)-1,"manifest_members":len(packed),"every_member_checked":True,"original_archive_unchanged":ident(archive.read_bytes())==ident(zraw)}
        save(public/"GIT_ARCHIVE.json",encoded(zipmeta))
        items=[{"path":PREFIX+p.name,"content":p.read_text()} for p in sorted(public.iterdir())]
        groups=[];part=[]
        for item in items:
            trial=part+[item]
            if len(encoded({"files":trial}))>55000 and part:
                path=out/("PUBLICATION_GROUP_"+str(len(groups)+1).zfill(2)+".json");save(path,encoded({"files":part}))
                groups.append({"name":path.name,**ident(path.read_bytes()),"file_count":len(part)});part=[item]
            else:part=trial
            check(len(encoded({"files":part}))<=55000,"publication group bounded")
        if part:
            path=out/("PUBLICATION_GROUP_"+str(len(groups)+1).zfill(2)+".json");save(path,encoded({"files":part}))
            groups.append({"name":path.name,**ident(path.read_bytes()),"file_count":len(part)})
        handoff={"status":"verified_retained_results","root":str(out),"reader":ident(own),
            "science_file_manifest":ident(data["science/FILE_MANIFEST.json"]),"original_archive":ident(zraw),
            "git_archive":{"name":newzip.name,**zipmeta},"groups":groups,"publication_prefix":PREFIX,
            "public_files":[{"path":x["path"],**ident(x["content"].encode())} for x in items],
            "readonly_checks":len(CHECKS),"new_scientific_calls":0}
        save(out/"HANDOFF.json",encoded(handoff))
        save(out/"READBACK_PROCESS.json",encoded({"status":"completed","wall_seconds":time.monotonic()-started,"new_qp_model_training_calls":0,"automatic_retry":False}))
        save(out/"READBACK_MANIFEST.json",encoded({"files":{p.relative_to(out).as_posix():ident(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}}))
        print(json.dumps({"status":"verified_retained_results","checks":len(CHECKS),"handoff":ident((out/"HANDOFF.json").read_bytes()),"wall_seconds":time.monotonic()-started}),flush=True)
        return 0
    except BaseException as error:
        value={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),"checks_completed":len(CHECKS),"new_qp_model_training_calls":0}
        try:save(out/"READBACK_FAILURE.json",encoded(value))
        except BaseException as secondary:print(repr(secondary),file=sys.stderr,flush=True)
        print(json.dumps(value),file=sys.stderr,flush=True)
        return 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--evidence",required=True)
    p.add_argument("--evidence-sha256",required=True);p.add_argument("--reader-sha256",required=True)
    raise SystemExit(main(p.parse_args()))
