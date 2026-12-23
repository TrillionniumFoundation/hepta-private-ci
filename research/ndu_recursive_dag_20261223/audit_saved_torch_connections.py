"""Saved-record arithmetic only. No Torch/NumPy/backend or scientific replay."""
import argparse,hashlib,io,json,math,os,stat,struct,traceback,zipfile
from pathlib import Path
ATOL,RTOL=2e-12,2e-11
NAMES=("dag_all_parameters_shared_child_and_tensor_alias",
       "two_carry_steps_proxy_rewards_to_recursive_ndu","ndu_torch_summary")
BODY={"U_0":(4,1),"bias_0":(4,),"U_1":(4,4),"bias_1":(4,)}
SHAPES={"state":(2,2,4,2),"held0":(2,1),"held1":(2,1),**BODY}
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def need(ok,msg):
 if not ok:raise ValueError(msg)
def parse(b):
 def pairs(rows):
  d={}
  for k,v in rows:
   need(k not in d,"duplicate JSON key");d[k]=v
  return d
 def bad(v):raise ValueError("nonfinite JSON "+v)
 return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def read(p):
 p=Path(p);a=p.lstat()
 need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=4<<20,"bounded regular input")
 b=p.read_bytes();z=p.lstat()
 fields=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
 need(len(b)==a.st_size and all(getattr(a,k)==getattr(z,k) for k in fields),"input changed")
 return b
def put(p,b):
 with p.open("xb") as f:
  os.fchmod(f.fileno(),0o600);need(f.write(b)==len(b),"short write");f.flush();os.fsync(f.fileno())
def fields(v,t):
 need(isinstance(v,dict) and set(v)=={"type","fields"} and v["type"]==t,"saved dataclass "+t)
 return v["fields"]
def scalar(v):
 need(type(v) in (int,float) and math.isfinite(v),"finite scalar")
 return float(v)
def array(v,shape=None):
 need(isinstance(v,dict) and set(v)=={"dtype","shape","words_hex","sha256"},"array descriptor")
 need(v["dtype"]=="<f8" and type(v["shape"]) is list,"F64 saved words")
 need(all(type(n) is int and n>=0 for n in v["shape"]),"array shape")
 if shape is not None:need(tuple(v["shape"])==tuple(shape),"expected array shape")
 n=math.prod(v["shape"]);need(n<=1000000,"array word cap")
 raw=bytes.fromhex(v["words_hex"]);need(len(raw)==8*n and ident(raw)["sha256"]==v["sha256"],"array length/hash")
 values=struct.unpack("<"+"d"*n,raw)
 need(all(math.isfinite(x) for x in values),"finite array")
 return values,raw
def scan(v,counts):
 if isinstance(v,dict):
  if set(v)=={"dtype","shape","words_hex","sha256"}:
   vals,_=array(v);counts["arrays"]+=1;counts["words"]+=len(vals)
  else:
   for x in v.values():scan(x,counts)
 elif isinstance(v,list):
  for x in v:scan(x,counts)
 elif type(v) is float:need(math.isfinite(v),"finite JSON float")
def close(a,b,label,report):
 need(len(a)==len(b),label+" shape")
 delta=[abs(x-y) for x,y in zip(a,b)]
 need(all(math.isfinite(x) for x in (*a,*b)),label+" finite")
 need(all(d<=ATOL+RTOL*max(abs(x),abs(y)) for d,x,y in zip(delta,a,b)),label+" comparison")
 report[label]={"coordinates":len(a),"max_absolute_error":max(delta,default=0.),
 "max_scaled_error":max((d/(ATOL+RTOL*max(abs(x),abs(y))) for d,x,y in zip(delta,a,b)),default=0.)}
def flatten(pb,slots):
 rows={fields(row,"NodeGradient")["key"]:fields(row,"NodeGradient") for row in fields(pb,"Pullback")["nodes"]}
 out=[]
 for s in slots:
  r=rows[s["node"]][s["field"]]
  if s["action"]>=0:r=r[s["action"]]
  if s["edge"]>=0:r=r[s["edge"]]
  out.append(scalar(r))
 return out
def tape_value(tape):return scalar(fields(fields(tape,"Tape")["nodes"][-1],"_Local")["value"])
def slots_from_tape(tape):
 nodes=[fields(fields(r,"_Local")["node"],"Node") for r in fields(tape,"Tape")["nodes"]]
 out=[]
 for node in sorted(nodes,key=lambda n:n["key"]):
  for f in ("c","gamma","kappa"):out.append({"node":node["key"],"field":f,"action":-1,"edge":-1})
  for ai,act in enumerate(node["actions"]):
   act=fields(act,"Action");out.append({"node":node["key"],"field":"policy_logits","action":ai,"edge":-1})
   for ei,_ in enumerate(act["edges"]):
    for f in ("r","beta","kernel_logits"):out.append({"node":node["key"],"field":f,"action":ai,"edge":ei})
 return out
def run(raw):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  ns=z.namelist();expected={"records/"+n+".json" for n in NAMES}|{"stdout.original.txt","stderr.original.txt","TERMINAL.json","RETURN_VALUE.json","FILE_MANIFEST.json"}
  need(len(ns)==len(set(ns))==8 and set(ns)==expected,"complete eight-member DAG archive")
  need(sum(i.file_size for i in z.infolist())<=3<<20 and z.testzip() is None,"CRC/raw bound")
  files={n:z.read(n) for n in ns}
 manifest=parse(files["FILE_MANIFEST.json"])
 need(manifest["schema"]=="combined-complete-original-files-v1","archive schema")
 need(set(manifest["files"])==expected-{"FILE_MANIFEST.json"},"exact inner namespace")
 for n,w in manifest["files"].items():need(ident(files[n])==w,"member identity")
 terminal=parse(files["TERMINAL.json"]);summary=parse(files["records/"+NAMES[2]+".json"])
 need(terminal["executed"] is True and terminal["passed"] is True and terminal["error"] is None and terminal["emitted"]==list(NAMES),"original successful terminal")
 need(files["RETURN_VALUE.json"]==files["records/"+NAMES[2]+".json"],"summary original bytes")
 need(summary["passed"] is True and summary["checks"]==2 and summary["observations"]==[{"name":n,"passed":True} for n in NAMES[:2]],"summary checks")
 for k in ("old_six_three_sixteen_suites_called","model_or_dataset_loaded","optimizer_called","kappa_optimized","discrete_codec_derivative_claimed"):
  need(summary[k] is False,"scope field "+k)
 counts={"arrays":0,"words":0};report={}
 records=[]
 for n in NAMES[:2]:
  r=parse(files["records/"+n+".json"]);need(r["name"]==n and r["passed"] is True,"record name/pass")
  need(all(v is True for v in r["data"]["comparisons"].values()),"original comparisons")
  scan(r,counts);records.append(r["data"])
 a=records[0];layout=fields(a["layout"],"Layout")
 slots=[fields(s,"Slot") for s in layout["slots"]]
 need(len(slots)==45 and slots==slots_from_tape(a["reference_tape"]),"all45 fixed slots")
 ef,_=array(a["expected_flat"],(45,));actual,_=array(a["actual_flat"],(45,))
 need(struct.pack("<45d",*flatten(a["reference_pullback"],slots))==array(a["expected_flat"])[1],"pullback flatten original words")
 close(actual,ef,"first_all45_slot_gradients",report)
 source,target=a["alias_source_slot"],a["alias_target_slot"]
 need(type(source) is int and type(target) is int and 0<=source<45 and 0<=target<45 and source!=target,"alias indices")
 need(slots[source]=={"node":"leaf","field":"r","action":0,"edge":0} and slots[target]=={"node":"root","field":"c","action":-1,"edge":-1},"alias fixed slots")
 alias=list(ef);alias[source]+=alias[target];alias[target]=0.
 close(array(a["expected_alias"],(45,))[0],alias,"saved_alias_sum",report)
 close(array(a["actual_alias"],(45,))[0],alias,"native_alias45_gradients",report)
 params,_=array(a["parameters"],(45,));original,_=array(a["original"],(45,))
 need(all(params[i]==original[source if i==target else i] for i in range(45)),"actual input alias values")
 terminal_slots=a["terminal_beta_slots"]
 need(terminal_slots==layout["terminal_beta_indices"] and all(actual[i]==0 for i in terminal_slots),"terminal structural zeros")
 k0=next(i for i,s in enumerate(slots) if s=={"node":"leaf","field":"kappa","action":-1,"edge":-1})
 need(actual[k0]<0 and a["shared_child_incoming_edges"]==3 and a["root_cotangent"]==.625,"kappa/shared-child/seed")
 close(array(a["actual_value"],())[0],[tape_value(a["reference_tape"])],"first_value",report)
 b=records[1];p0,p1=[fields(x,"CarryPullback") for x in b["reference_carry_pullbacks"]]
 t0,t1=[fields(x,"CarryTransition") for x in b["reference_transitions"]]
 need(array(t0["final"],(2,2,4,2))[1]==array(t1["initial"],(2,2,4,2))[1],"fullF64 state carried")
 for name in SHAPES:
  actual,_=array(b["actual"][name],SHAPES[name]);expected,_=array(b["expected"][name],SHAPES[name])
  close(actual,expected,"second_"+name+"_gradient",report)
  if name in BODY:wanted=[x+y for x,y in zip(array(p0["parameters"][name],BODY[name])[0],array(p1["parameters"][name],BODY[name])[0])]
  else:wanted=array((p0["initial"] if name=="state" else p0["held_input"] if name=="held0" else p1["held_input"]),SHAPES[name])[0]
  close(expected,wanted,"saved_shared_chain_"+name,report)
 need(any(array(b["expected"]["U_0"])[0]) and any(array(b["expected"]["U_1"])[0]),"nonzero drive/coupling VJP")
 for name,tr in (("middle",t0),("final",t1)):
  close(array(b["actual_"+name],(2,2,4,2))[0],array(tr["final"],(2,2,4,2))[0],"second_"+name,report)
 slots2=slots_from_tape(b["reference_tape"])
 need(len(slots2)==21,"two-level slots")
 ep,_=array(b["expected_ndu_slots"],(21,))
 need(struct.pack("<21d",*flatten(b["reference_ndu_pullback"],slots2))==array(b["expected_ndu_slots"])[1],"second saved pullback flatten")
 close(array(b["actual_ndu_slots"],(21,))[0],ep,"second_ndu21_slot_gradients",report)
 s0=slots2.index({"node":"root","field":"r","action":0,"edge":0});s1=slots2.index({"node":"tail","field":"r","action":0,"edge":0})
 w0,w1=[array(w,(2,2,4,2))[0] for w in b["proxy_weights"]]
 close(array(p1["terminal"],(2,2,4,2))[0],[ep[s1]*w for w in w1],"saved_final_seed",report)
 close(array(p0["terminal"],(2,2,4,2))[0],[x+ep[s0]*w for x,w in zip(array(p1["initial"])[0],w0)],"saved_middle_seed",report)
 for i,(t,w) in enumerate(((t0,w0),(t1,w1))):
  reward=math.fsum(x*y for x,y in zip(array(t["final"])[0],w))
  close([scalar(b["reference_rewards"][i])],[reward],"saved_proxy_reward%d"%i,report)
  close(array(b["actual_rewards"][i],())[0],[scalar(b["reference_rewards"][i])],"actual_proxy_reward%d"%i,report)
 close(array(b["actual_ndu_value"],())[0],[tape_value(b["reference_tape"])],"second_ndu_value",report)
 return {"schema":"saved-dag-torch-connection-readback-v1","passed":True,
  "record_count":3,"checks":2,"array_integrity":counts,"comparisons":report,
  "actual_unique_gradient_coordinates":175,"tolerance":{"atol":ATOL,"rtol":RTOL},
  "ML_imports":0,"scientific_reexecution":False,"backend_forward_or_VJP_recomputed":False,
  "scope":"Saved Torch/reference consistency and elementary alias/chain arithmetic; not an independently implemented nonlinear backend or physical VJP."}
def main():
 p=argparse.ArgumentParser();p.add_argument("--archive",required=True);p.add_argument("--sha256",required=True);p.add_argument("--output",required=True);a=p.parse_args()
 out=Path(a.output);out.mkdir(mode=0o700)
 put(out/"AUDITOR.py",Path(__file__).read_bytes());put(out/"REQUEST.json",enc(vars(a)))
 try:
  raw=read(a.archive);need(ident(raw)["sha256"]==a.sha256,"external original archive SHA")
  result=run(raw);need(read(a.archive)==raw,"original archive after equality")
  result["original_archive"]=ident(raw);put(out/"READBACK.json",enc(result))
  print(json.dumps({"passed":True,"original_archive":ident(raw),"report":ident(enc(result))},sort_keys=True))
 except BaseException:
  put(out/"FAILURE.original.txt",traceback.format_exc().encode());raise
if __name__=="__main__":main()
