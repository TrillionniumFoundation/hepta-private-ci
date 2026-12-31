"""Independent read-only reconstruction of published finite results; no solver/model imports."""
import ast, base64, hashlib, io, json, math, re, struct, time, zipfile
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SRC=ROOT/"source"
PREFIX="research/decentralized_cell_continual_20261229_b949/"
def require(v,m):
    if not v: raise ValueError(m)
def sha(b): return hashlib.sha256(b).hexdigest()
def blob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def read(p): return json.loads(p.read_text())
def zjson(z,n): return json.loads(z.read(n))
def npy(b):
    require(b[:6]==b"\x93NUMPY","npy magic")
    ver=b[6:8]; start=10 if ver==b"\x01\0" else 12
    require(ver in (b"\x01\0",b"\x02\0"),"npy version")
    length=struct.unpack("<H" if start==10 else "<I",b[8:start])[0]
    h=ast.literal_eval(b[start:start+length].decode("latin1"))
    require(set(h)=={"descr","fortran_order","shape"} and not h["fortran_order"],"npy header")
    fmt={"<f8":"d","<f4":"f","<i8":"q","|i1":"b","|u1":"B"}[h["descr"]]
    count=math.prod(h["shape"]);body=b[start+length:]
    require(len(body)==struct.calcsize("<"+str(count)+fmt),"npy body length")
    values=struct.unpack("<"+str(count)+fmt,body)
    require(all(math.isfinite(x) for x in values),"finite original arrays")
    return h,values,body
def arr(z,n): return npy(z.read(n+".npy"))
def dot(a,b): return sum((x*y for x,y in zip(a,b)),F(0))
started=time.perf_counter()
identities=read(ROOT/"IDENTITIES.json")
for f in identities:
    b=(SRC/f["path"].removeprefix(PREFIX)).read_bytes()
    require(len(b)==f["bytes"] and sha(b)==f["sha256"] and blob(b)==f["git_blob"],"original identity "+f["path"])
result={"original_files_checked":len(identities),"new_model_calls":0,"new_solver_calls":0,"new_rust_tests":0,"archives":[]}
for directory,count,expected_hash in [
    ("integration/cell_bundle_journal_20261230/qualification_632d43a/terminal",18,"9a0c73eff33668af2c16732f37f6495c32deaf12d9fbbbc210f3d7650fb85b1d"),
    ("integration/external_mcp_observation_20261230/qualification_19c13aa/terminal",32,None)]:
    p=SRC/directory; b=(p/"ORIGINAL_ARTIFACT.zip").read_bytes(); z=zipfile.ZipFile(io.BytesIO(b))
    require(len(z.namelist())==len(set(z.namelist()))==count and z.testzip() is None,"archive CRC/distinct count")
    if expected_hash: require(sha(b)==expected_hash,"journal zip hash")
    for n in z.namelist():require(z.read(n)==(p/"original"/n).read_bytes(),"archive exact copy "+n)
    result["archives"].append({"path":directory,"members":count,"bytes":len(b),"sha256":sha(b),"exact_original_copies":True})
    summary=read(p/"original/SUMMARY.json"); run=read(p/"ACTUAL_RUN.json")
    require(summary["locks_before"]==summary["locks_after"],"lockfiles unchanged")
    total=0; stages=[]
    for cp in sorted((p/"original").glob("*.cases.json")):
        command=read(cp.with_name(cp.name.replace(".cases.json",".json")))
        raw=(cp.parent/command["log_file"]).read_bytes()
        require(len(raw)==command["log_bytes"] and sha(raw)==command["log_sha256"],"command log binding")
        require(command["source_sha"]==command["tested_sha"]==summary["tested_source"]["commit"],"source binding")
        require(command["returncode"]==0 and command["command_exit_code"]==0 and not command["timed_out"],"actual command success")
        require(command["before"]==command["after"] and not command["before"]["dirty"],"test source unchanged")
        text=raw.decode()
        passes=re.findall(r"^\s*PASS\s+\[\s*[0-9.]+s\]\s+(\S+)\s+(\S+)\s*$",text,re.M)
        starts=re.findall(r"^\s*Starting (\d+) tests? across (\d+) binar(?:y|ies)",text,re.M)
        summaries=re.findall(r"^\s*Summary \[\s*[0-9.]+s\] (\d+) tests? run: (\d+) passed, (\d+) skipped\s*$",text,re.M)
        require(len(starts)==len(summaries)==1,"single named test run")
        n=int(starts[0][0]);require(n==len(passes)==int(summaries[0][0])==int(summaries[0][1]),"complete pass count")
        require(len(set(passes))==n and not re.search(r"^\s*(FAIL|TIMEOUT|ABORT|LEAK)",text,re.M),"no failed/repeated tests")
        cases=read(cp)
        if "expected" in cases:
            require({v for _,v in passes}==set(cases["expected"]) and len(cases["expected"])==n,"named expected cases")
            require({b for b,_ in passes}=={cases["expected_binary"]},"expected binary")
        else:
            require(cp.name=="06-native-model-only.cases.json" and n==1 and cases["passed"] is False,"known singular postprocess refusal")
            require(passes==[("codex-hepta-agentd::native_public_mcp_projection","actual_model_only_native_capture_replays_empty_mcp_and_refuses_cancelled_use")],"exact singular case")
        total+=n;stages.append({"stage":cp.name,"actual_passes":n,"original_parser_pass":cases["passed"],"log_sha256":sha(raw)})
    key="journal" if count==18 else "agentd"
    require(total==(13 if key=="journal" else 27),"fixed native count")
    result[key]={"actual_passes":total,"stages":stages,"original_summary_status":summary["status"],"postprocess":summary["admissions"]["postprocess"],"postprocess_changes_retested":summary["postprocess_changes_retested"]}
    if key=="journal":
        require(summary["admissions"]["postprocess"]=={"fix":"passed","fmt":"passed"},"journal scoped postprocess")
        require(sha((p/"original/POSTPROCESS.patch").read_bytes())==summary["derivative_identity"]["patch"]["sha256"],"journal derivative patch")
    else:
        require(summary["status"]=="failed_or_incomplete" and summary["admissions"]["postprocess"]=={},"original workflow failure preserved")
        require((p/"original/POSTPROCESS.patch").stat().st_size==0 and (p/"original/POSTPROCESS_NOT_STARTED.json").is_file(),"no agentd postprocess")
w=SRC/"diagnostics/task_training_correct_only_20261231_v1/run1"
b=(w/"RUN1_ORIGINALS.zip").read_bytes();z=zipfile.ZipFile(io.BytesIO(b));index=read(w/"ORIGINAL_FILE_INDEX.json")
require(sha(b)=="a3959b4e1307b0da732b92a0b0557aebf504a16186f56c57edbeb5d6d5f7c51c","weak archive hash")
require(len(z.namelist())==len(set(z.namelist()))==22 and z.testzip() is None,"weak archive CRC/count")
for entry in index["files"]:
    raw=z.read(entry["path"]);require(len(raw)==entry["bytes"] and sha(raw)==entry["sha256"] and blob(raw)==entry["git_blob"],"weak member identity")
for f in (w/"selected_originals").rglob("*"):
    if f.is_file():require(f.read_bytes()==z.read(f.relative_to(w/"selected_originals").as_posix()),"weak selected exact copy")
strong_meta=read(ROOT/"STRONG_PARENT_ARCHIVE.json");strong_raw=base64.b64decode(strong_meta["content"])
require(sha(strong_raw)=="525a1109ae13fb08c833ca53d41110110296a9d59bd26def6c8a1f0f7e62bd61" and blob(strong_raw)==strong_meta["sha"],"strong parent archive")
parent=zipfile.ZipFile(io.BytesIO(strong_raw)); proofs=[]
for rep in ("hcsn","ewma"):
    prefix="diagnostic/"+rep
    inputs=zipfile.ZipFile(io.BytesIO(z.read(prefix+"_INPUTS.npz")))
    previous=zipfile.ZipFile(io.BytesIO(parent.read(prefix+"_INPUTS.npz")))
    for name in ("H","prior","RMS"):require(inputs.read(name+".npy")==previous.read(name+".npy"),"identical original array "+name)
    hh,hf,_=arr(inputs,"H");pp,pf,_=arr(inputs,"prior");ss,sf,_=arr(inputs,"RMS")
    require(hh["shape"]==(384,24) and pp["shape"]==(2,24) and ss["shape"]==(24,),"fixed input shape")
    h=[list(map(F,hf[i*24:(i+1)*24])) for i in range(384)]
    scale=list(map(F,sf));w0=[F(y)-F(x) for x,y in zip(pf[:24],pf[24:])]
    indices=list(arr(inputs,"selected_indices")[1]);signs=list(arr(inputs,"signs")[1]);labels=list(arr(inputs,"labels")[1])
    old_indices=list(arr(previous,"selected_indices")[1]);removed=[i for i in old_indices if i not in indices]
    require(len(indices)==332 and len(old_indices)==354 and len(removed)==22,"correct-only scope")
    old_scores=[dot(row,w0) for row in h]
    require(all(i>=128 and (1 if old_scores[i]>0 else -1)!=labels[i] for i in removed),"only old incorrect dynamic rows removed")
    require([i for i in old_indices if i not in removed]==indices,"unchanged retained order")
    proof=zjson(z,prefix+"_EXACT_DUAL.json");solver=zjson(z,prefix+"_SOLVER_ORIGINAL.json")
    weights=[-F(float.fromhex(x["float_hex"])) for x in solver["ineqlin"]["marginals"]["values"][:332]]
    require(weights==list(map(F,proof["weights"])) and min(weights)>=0,"unmodified solver dual")
    c=[[s*x/r for x,r in zip(h[i],scale)] for i,s in zip(indices,signs)]
    rhs=dot(weights,[F(1,10000)-s*old_scores[i] for i,s in zip(indices,signs)])
    columns=[sum((lam*row[j] for lam,row in zip(weights,c)),F(0)) for j in range(24)]
    support=max(map(abs,columns));gap=rhs-4*support
    require(list(map(str,columns))==proof["column_sums"] and str(rhs)==proof["weighted_rhs"] and str(gap)==proof["contradiction_gap"],"exact dual reconstruction")
    require(support>0 and str(rhs/support)==proof["lower_bound_l1"] and (gap>0)==proof["proved_budget_infeasible"],"exact bound status")
    ch,cf,_=npy(z.read(prefix+"_CANDIDATE.npy"))
    require(ch["shape"]==(2,24) and ch["descr"]=="<f4","stored candidate dtype/shape")
    f0=list(map(F,cf[:24]));f1=list(map(F,cf[24:]));require(all(x==-y for x,y in zip(f0,f1)),"stored centered field")
    wc=[y-x for x,y in zip(f0,f1)]
    norm=sum((abs(r*(v-old)) for r,v,old in zip(scale,wc,w0)),F(0))
    check=zjson(z,prefix+"_STORED_F32_CHECK.json");require(str(norm)==check["stored_metric"],"exact stored norm")
    gamma=F(51,2**53-51);tiny=F(100,2**1074);bad=exact_bad=0
    for i,s,record in zip(indices,signs,check["rows"]):
        score=dot(h[i],wc);error=gamma*sum((abs(x*y) for x,a,b in zip(h[i],f0,f1) for y in (a,b)),F(0))+tiny
        lower=s*score-error
        require(str(score)==record["exact_score"] and str(error)==record["evaluation_error_bound"] and str(lower)==record["certified_signed_lower"],"stored row exact values")
        require((lower>=F(1,10000))==record["margin_pass"],"margin decision")
        bad+=lower<F(1,10000);exact_bad+=s*score<F(1,10000)
    require(bad==exact_bad==(22 if rep=="hcsn" else 12),"all rejected original rows")
    require(check["accepted"] is False and (norm<=4)==check["metric_pass"],"rejected candidates preserved")
    proofs.append({"representation":rep,"exact_lower_bound":str(rhs/support),"approx_lower_bound":float(rhs/support),"strict_gap":str(gap),"budget_infeasibility_proved":gap>0,"actual_f32_norm":str(norm),"approx_f32_norm":float(norm),"margin_failures":bad,"exact_margin_failures":exact_bad,"removed_old_wrong_dynamic":removed})
result["correct_only"]={"archive_sha256":sha(b),"archive_members":22,"representations":proofs}
result["elapsed_seconds"]=time.perf_counter()-started
result["status"]="all_saved_result_checks_passed"
(ROOT/"ROOT_VERIFICATION.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({"status":result["status"],"original_files":len(identities),"journal_passes":13,"agentd_passes":27,"agentd_original_workflow_success":False,"weak_margins_rejected":[22,12],"elapsed_seconds":result["elapsed_seconds"],"new_solver_calls":0,"new_rust_tests":0}))

