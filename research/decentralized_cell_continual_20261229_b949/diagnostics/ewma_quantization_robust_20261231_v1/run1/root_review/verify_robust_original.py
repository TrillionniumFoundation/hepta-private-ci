"""Read-only independent verification of the first accepted fixed EWMA F32 field."""
import ast,hashlib,io,json,math,struct,time,zipfile
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parent
P=ROOT/"source/research/decentralized_cell_continual_20261229_b949/diagnostics/ewma_quantization_robust_20261231_v1/run1"
def require(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def load(z,n):return json.loads(z.read(n))
def npy(raw):
    require(raw[:6]==b"\x93NUMPY","NPY magic")
    version=raw[6:8];require(version in (b"\x01\0",b"\x02\0"),"NPY version")
    start=10 if version==b"\x01\0" else 12
    size=struct.unpack("<H" if start==10 else "<I",raw[8:start])[0]
    h=ast.literal_eval(raw[start:start+size].decode("latin1"))
    require(set(h)=={"descr","fortran_order","shape"} and not h["fortran_order"],"NPY header")
    code={"<f8":"d","<f4":"f","<i8":"q","|i1":"b"}[h["descr"]]
    fmt="<"+str(math.prod(h["shape"]))+code;body=raw[start+size:]
    require(len(body)==struct.calcsize(fmt),"NPY size")
    values=struct.unpack(fmt,body);require(all(math.isfinite(x) for x in values),"finite words")
    return h,values
def array(z,n):return npy(z.read(n+".npy"))
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
start=time.perf_counter()
raw=(P/"RUN1_ORIGINALS.zip").read_bytes()
require(sha(raw)=="8488d6ac7048c4e39f849bd2785e3b8ea2fe89df6f697d721fd2250b0dbd6687","fixed archive")
z=zipfile.ZipFile(io.BytesIO(raw));require(len(z.namelist())==len(set(z.namelist()))==18 and z.testzip() is None,"all18 CRC")
index=json.loads((P/"ORIGINAL_FILE_INDEX.json").read_text())
for item in index["files"]:
    b=z.read(item["path"])
    require(sha(b)==item["sha256"] and len(b)==item["bytes"] and blob(b)==item["git_blob"],"original member "+item["path"])
for path in (P/"selected_originals").rglob("*"):
    if path.is_file():require(path.read_bytes()==z.read(path.relative_to(P/"selected_originals").as_posix()),"selected original")
wrapper=load(z,"WRAPPER_RESULT.json")
require(wrapper["source_commit"]=="687d94368dc7e49eee058c616ee7b5d22574699c" and wrapper["returncode"]==0 and not wrapper["timed_out"],"fixed execution")
for k in ("source","input","runtime"):require(wrapper[k+"_before"]==wrapper[k+"_after"],"unchanged "+k)
require(wrapper["source_manifest_unchanged"] and wrapper["within_absolute_budget"],"source and budget")
science=load(z,"diagnostic/RESULT.json")
require(science["counts"]=={"lp_started":1,"lp_returned":1,"new_core_calls":0},"one LP")
require(science["exact_controls"]["exact_controls"]==3 and science["quantization_controls"]["controls"]==3,"six original controls")
inputs=zipfile.ZipFile(io.BytesIO(z.read("diagnostic/ewma_INPUTS.npz")))
old_zip=zipfile.ZipFile("/home/agent/hepta-next-results-review/source/diagnostics/task_training_correct_only_20261231_v1/run1/RUN1_ORIGINALS.zip")
old=zipfile.ZipFile(io.BytesIO(old_zip.read("diagnostic/ewma_INPUTS.npz")))
for n in ("H","prior","RMS","labels","selected_indices","signs","row_ids"):
    require(inputs.read(n+".npy")==old.read(n+".npy"),"unchanged original "+n)
hh,hf=array(inputs,"H");ph,pf=array(inputs,"prior");sh,sf=array(inputs,"RMS")
require(hh["shape"]==(384,24) and ph["shape"]==(2,24) and sh["shape"]==(24,),"frozen shape")
h=[list(map(F,hf[i*24:(i+1)*24])) for i in range(384)]
prior=[F(y)-F(x) for x,y in zip(pf[:24],pf[24:])];scale=list(map(F,sf))
indices=list(array(inputs,"selected_indices")[1]);signs=list(array(inputs,"signs")[1]);ids=list(array(inputs,"row_ids")[1])
contract=load(z,"diagnostic/ewma_CONTRACT.json")
require(len(indices)==332 and len(set(indices))==332 and contract["row_ids"]==ids and contract["signs"]==signs,"complete named rows")
require([contract["roles"].count(n) for n in ("static_original_correct","dynamic_original_correct","static_selected_repair")]==[90,234,8],"fixed row roles")
dh,df=npy(z.read("diagnostic/ewma_DECISION.npy"));require(dh["shape"]==(73,),"73 decision words")
decision=list(map(F,df));w,d,weight_abs=decision[:24],decision[24:48],decision[48:72];sigma=decision[72]
solver=load(z,"diagnostic/ewma_SOLVER_ORIGINAL.json")
require([F(float.fromhex(x["float_hex"])) for x in solver["x"]["values"]]==decision,"unmodified original decision")
u=F(1,2**24);eta=F(1,2**149);gamma=F(51,2**53-51);tau=F(100,2**1074);kappa=u+gamma*(1+u)
residuals=[];a=[];b=[]
for i,s in zip(indices,signs):
    row=[-s*x for x in h[i]]+[F(0)]*24+[kappa*abs(x) for x in h[i]]+[F(1)]
    rhs=-F(1,10000)-(1+gamma)*eta*sum(map(abs,h[i]))-tau
    a.append(row);b.append(rhs)
for direction in (1,-1):
    for j in range(24):
        row=[F(0)]*73;row[j]=F(direction);row[24+j]=-1
        a.append(row);b.append(direction*prior[j])
for direction in (1,-1):
    for j in range(24):
        row=[F(0)]*73;row[j]=F(direction);row[48+j]=-1
        a.append(row);b.append(F(0))
a.append([F(0)]*24+scale+[u*s for s in scale]+[F(0)]);b.append(4-eta*sum(scale))
require(len(a)==429,"429 exact inequalities")
ah,af=array(inputs,"A_ub");bh,bf=array(inputs,"b_ub")
require(ah["shape"]==(429,73) and list(af)==[float(v) for row in a for v in row] and list(bf)==[float(v) for v in b],"original numerical proposal matrix")
residuals=[dot(row,decision)-rhs for row,rhs in zip(a,b)]
proposal=load(z,"diagnostic/ewma_EXACT_ROBUST_PROPOSAL.json")
require([str(v) for v in residuals]==proposal["residuals"],"all429 exact residuals")
require(sum(v>0 for v in residuals)==proposal["positive_residual_count"]==34 and not proposal["exact_robust_lp_point_feasible"],"nonfeasible robust numerical point preserved")
candidate_raw=z.read("diagnostic/ewma_CANDIDATE.npy")
require(sha(candidate_raw)=="13e9ebaa410d06a0bc81bf9d9558cafdc5f7780218312eef895832d1c2bafe30","fixed actual candidate")
ch,cf=npy(candidate_raw);require(ch["shape"]==(2,24) and ch["descr"]=="<f4","stored F32 layout")
f0=list(map(F,cf[:24]));f1=list(map(F,cf[24:]));require(all(x==-y for x,y in zip(f0,f1)),"actual centering")
wc=[y-x for x,y in zip(f0,f1)];quant=load(z,"diagnostic/ewma_QUANTIZATION_CHECK.json")
for j,record in enumerate(quant["coordinates"]):
    error=abs(wc[j]-w[j]);bound=u*abs(w[j])+eta
    require(record["raw"]==str(w[j]) and record["stored"]==str(wc[j]) and record["error"]==str(error) and record["bound"]==str(bound),"actual quantization reconstruction")
    require(error<=bound and record["passed"],"quantization bound")
    require(F(struct.unpack("<f",struct.pack("<f",df[j]/2))[0])*2==wc[j],"independent F32 transport")
norm=sum((abs(s*(x-y)) for s,x,y in zip(scale,wc,prior)),F(0));require(norm<=4,"actual original budget")
scores=[dot(row,wc) for row in h]
errors=[gamma*sum((abs(x*y) for x,a0,a1 in zip(row,f0,f1) for y in (a0,a1)),F(0))+tau for row in h]
actual_h,actual_f=npy(z.read("diagnostic/ewma_ACTUAL_SCORES.npy"));require(actual_h["shape"]==(384,),"all actual readouts")
require(all(abs(F(v)-s)<=e for v,s,e in zip(actual_f,scores,errors)),"all384 actual F64 readouts enclosed")
check=load(z,"diagnostic/ewma_STORED_F32_CHECK.json");require(len(check["rows"])==332,"all332 original checks")
minimum=None
for i,s,identity,record in zip(indices,signs,ids,check["rows"]):
    lower=s*scores[i]-errors[i]
    require(lower>=F(1,10000),"original margin")
    require(record["row_id"]==identity and record["sign"]==s and record["exact_score"]==str(scores[i]) and record["evaluation_error_bound"]==str(errors[i]) and record["certified_signed_lower"]==str(lower),"original row reconstruction")
    require(record["margin_pass"] and record["actual_score_inside_bound"],"original accepted flag")
    minimum=lower if minimum is None else min(minimum,lower)
require(check["accepted"] and str(norm)==check["stored_metric"],"original acceptance")
labels=list(array(inputs,"labels")[1]);old_scores=[dot(row,prior) for row in h]
old_pred=[1 if x>0 else -1 for x in old_scores];pred=[1 if x>0 else -1 for x in scores]
require(all(abs(x)>e for x,e in zip(scores,errors)),"all training signs separated from zero")
counts={}
for name,ii in (("static",range(128)),("dynamic",range(128,384))):
    counts[name]={"rows":len(ii),"correct_before":sum(old_pred[i]==labels[i] for i in ii),"correct_after":sum(pred[i]==labels[i] for i in ii),
        "repairs":sum(old_pred[i]!=labels[i] and pred[i]==labels[i] for i in ii),"losses":sum(old_pred[i]==labels[i] and pred[i]!=labels[i] for i in ii),
        "prediction_changes":sum(old_pred[i]!=pred[i] for i in ii)}
counts["target_rows_correct"]=sum(pred[i]==labels[i] for i,role in zip(indices,contract["roles"]) if role=="static_selected_repair")
original_result=load(z,"diagnostic/ewma_RESULT.json");require(counts==original_result["training_classification"],"exact training counts")
report={"source_commit":wrapper["source_commit"],"result_commit":"576f0fc6709891914a7a4b2e26c306393c1fe70d","status":"ACTUAL_F32_ORIGINAL_332_CONTRACT_ACCEPTED",
"candidate_sha256":sha(candidate_raw),"archive_sha256":sha(raw),"original_archive_members":18,
"actual_norm_exact":str(norm),"actual_norm_approx":float(norm),"minimum_original_margin_lower_exact":str(minimum),"minimum_original_margin_lower_approx":float(minimum),
"all332_original_margins":True,"all384_actual_f64_readouts_enclosed":True,"all24_quantization_bounds":True,
"exact_robust_lp_point_feasible":False,"exact_robust_positive_residuals":34,"maximum_exact_robust_residual_approx":float(max(residuals)),
"proposed_sigma_is_not_an_exact_lower_bound":True,"training_classification":counts,"original_wrapper_seconds":wrapper["wrapper_seconds_before_receipt"],
"root_new_lp_calls":0,"root_new_core_calls":0,"root_new_head_matmul_calls":0,"root_new_Rust_tests":0,"root_elapsed_seconds":time.perf_counter()-start,
"scope":"Finite original training contract on the saved representation only; no new calibration/holdout decoding or global quality claim."}
(ROOT/"ROBUST_ROOT_VERIFICATION.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({k:report[k] for k in ["status","actual_norm_approx","minimum_original_margin_lower_approx","exact_robust_positive_residuals","root_elapsed_seconds","root_new_lp_calls"]}))

