"""Read only original pinned inputs; no SciPy, state generation or solver."""
from pathlib import Path
from fractions import Fraction
import gzip,hashlib,io,json,math,os
import numpy as np
ROOT=Path(__file__).resolve().parent
ORIGINAL=ROOT.parent
F=lambda x:Fraction.from_float(float(x))
PINS={"TRAIN_EPISODES.jsonl.gz":"4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea","TRAIN_FIELDS.npz":"4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06","ORIGINAL_CONSTRAINTS.json":"9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4","ORIGINAL_FIELDS.npz":"e74696c55170d88fe2bbf6de8f4940ef2e6dedb7f22a44fbf0e123bf9d8c5ec5","POSTERIOR_FIT_RESULT.json":"2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718","POSTERIOR_FIELDS.npz":"b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade","POSTERIOR_JOINT.npy":"d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358"}
FAILED_RESULT_SHA="8b8f70257b239a9d1622873a4f6ad23b81eb4961ee08f07e936cd6fb2c7b504d"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,message):
 if not ok:raise ValueError(message)
def pin(path,expected):
 raw=path.read_bytes();need(sha(raw)==expected,"Pin "+str(path));return raw
def write(path,value):
 b=(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
 temp=path.with_name(path.name+".pending")
 with temp.open("wb")as f:f.write(b);f.flush();os.fsync(f.fileno())
 temp.replace(path);return sha(b)
def jsonify(x):
 if isinstance(x,dict):return {str(k):jsonify(v)for k,v in x.items()}
 if isinstance(x,np.ndarray):return jsonify(x.tolist())
 if isinstance(x,(tuple,list)):return [jsonify(v)for v in x]
 if isinstance(x,np.generic):return jsonify(x.item())
 if isinstance(x,float)and not math.isfinite(x):return {"nonfinite":repr(x)}
 return x
def verify_freeze():
 freeze=json.loads((ROOT/"SOURCE_FREEZE.json").read_text())
 for n,h in freeze["source_sha256"].items():pin(ROOT/n,h)
 old=json.loads(pin(ORIGINAL/"science/RESULT.json",FAILED_RESULT_SHA))
 need(old["lp_call_attempts"]==1 and set(old["probes"])=={"hcsn"},"Exactly one original HCSN LP")
 need(old["probes"]["hcsn"]["solver_status"]==0 and old["probes"]["hcsn"]["solver_success"],"Saved HCSN solution")
 need(not(ORIGINAL/"science/ewma_LP_INPUT.json").exists(),"No original EWMA input/dispatch")
 need(not any(n.endswith("_joint_candidate")for n in old.get("field_array_sha256",{})),"Original candidate already exists")
 return old
def process_state():
 fields={}
 for line in Path("/proc/self/status").read_text().splitlines():
  if ":"in line:
   k,v=line.split(":",1)
   if k in ("VmSize","VmPeak","VmRSS","Threads"):fields[k]=v.strip()
 return dict(process_status=fields,thread_environment={k:os.environ.get(k)for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")},affinity=sorted(os.sched_getaffinity(0)))
def load_problem(name):
 need(name in ("hcsn","ewma"),"Named representation")
 raw={n:pin(ORIGINAL/"inputs"/n,h)for n,h in PINS.items()}
 rows=[json.loads(x)for x in gzip.decompress(raw["TRAIN_EPISODES.jsonl.gz"]).splitlines()]
 need(len(rows)==384 and all(x["split"]=="train"for x in rows),"Original TRAIN")
 old=json.loads(raw["ORIGINAL_CONSTRAINTS.json"]);fit=json.loads(raw["POSTERIOR_FIT_RESULT.json"])
 plan=old["probes"][name];saved=fit["probes"][name]
 fields=[np.load(io.BytesIO(raw[n]),allow_pickle=False)for n in ("TRAIN_FIELDS.npz","ORIGINAL_FIELDS.npz","POSTERIOR_FIELDS.npz")]
 prior24=np.array(fields[0][name+"_prior"],copy=True)
 need(prior24.dtype==np.dtype("<f4")and prior24.shape==(2,24),"Original F32 parent")
 need(np.isfinite(prior24).all()and np.array_equal(prior24[0],-prior24[1]),"Centered finite original parent")
 need(prior24.tobytes()==fields[1][name+"_prior"].tobytes()==fields[2][name+"_prior"][:,:24].tobytes(),"Parent bytes")
 prior=np.zeros((2,48),dtype="<f4");prior[:,:24]=prior24
 need(prior.tobytes()==fields[2][name+"_prior"].tobytes(),"Full parent bytes")
 q=np.load(io.BytesIO(raw["POSTERIOR_JOINT.npy"]),allow_pickle=False)
 need(q.shape==(384,24)and q.dtype==np.dtype("<f8")and sha(q.tobytes())=="e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d","Stored q")
 h24=np.asarray([x["features"][name]for x in rows],dtype="<f8");h=np.column_stack((h24,q))
 ids=np.asarray(plan["constraint_row_indices"],dtype=np.int64);signs=np.asarray(plan["constraint_signs"],dtype=np.int64);mu=np.asarray(plan["required_margins"],dtype="<f8")
 need(len(ids)==354 and len(set(ids.tolist()))==354 and np.isin(signs,(-1,1)).all()and [rows[int(i)]["row_id"]for i in ids]==plan["constraint_row_ids"],"354 original named constraints")
 need(plan["selected_seeds"]==[12010000,12010004,12010007,12010010],"Original selected targets")
 for left,right in (("constraint_row_indices","old_constraint_row_indices"),("constraint_row_ids","old_constraint_row_ids"),("constraint_signs","constraint_signs"),("constraint_roles","constraint_roles"),("required_margins","required_margins")):
  need(plan[left]==saved[right],"Unchanged "+left)
 need(all(i in plan["constraint_row_ids"]for i in (24220104,24220105)),"All wrong-parent-sign protections retained")
 rms=np.asarray(saved["rms"],dtype="<f8")
 need(np.array_equal(rms[:24],np.asarray(plan["rms"]))and np.array_equal(rms[24:],np.asarray(fit["probes"]["hcsn"]["rms"][24:])),"Original RMS")
 need(h24.shape==(384,24)and np.isfinite(h).all()and np.max(abs(h))<=1+2e-12 and np.all(q>0)and np.isfinite(rms).all()and np.all(rms>0),"Original bounded finite inputs")
 return dict(name=name,prior=prior,h=h,ids=ids,signs=signs,mu=mu,rms=rms,plan=plan)
def lp_arrays(p):
 h=p["h"];ids=p["ids"];signs=p["signs"];mu=p["mu"];rms=p["rms"];prior=p["prior"]
 w=[F(prior[1,j])-F(prior[0,j])for j in range(24)]
 old_rows=[];q_rows=[];rhs=[]
 for ix,sign,target in zip(ids,signs,mu):
  row=h[int(ix)];s=int(sign)
  old_rows.append([s*F(x)for x in row[:24]])
  q_rows.append([s*(F(row[24+2*j])-F(row[25+2*j]))for j in range(12)])
  parent=sum(F(row[j])*w[j]for j in range(24))
  rhs.append(F(float(1.1*target))-s*parent)
 costs=list(map(F,rms[:24]));costs=costs+costs+[F(rms[24+2*j])+F(rms[25+2*j])for j in range(12)]
 A=np.asarray([[float(x)for x in old]+[-float(x)for x in old]+[-float(x)for x in q]for old,q in zip(old_rows,q_rows)],dtype="<f8")
 b=-np.asarray([float(x)for x in rhs],dtype="<f8")
 return np.asarray([float(x)for x in costs],dtype="<f8"),A,b
