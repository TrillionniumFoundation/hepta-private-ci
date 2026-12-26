from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import gzip,hashlib,json,os,resource,sys
resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20));resource.setrlimit(resource.RLIMIT_CPU,(30,35))
if hasattr(sys,"set_int_max_str_digits"):sys.set_int_max_str_digits(0)
R=Path("<STUDY_RUN_ROOT>")
O=Path("<DIAG_OUTPUT_ROOT>");O.mkdir(exist_ok=False)
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def wire(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def put(n,b):
 with (O/n).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return ident(b)
d=json.loads(sys.stdin.buffer.read());put("SOURCE.py",d["source"].encode())
protocol={"schema":"hepta.lsq159.saved-root-decomposition.v1","scope":"posthoc arithmetic on original128TRAIN worlds/teacher receipts only",
 "TRAIN_RESULT":{"bytes":46006,"sha256":"e774263a4d56488f55d7257960514bcd6c841f79be7acf3ab31c476520a62891"},
 "TRAIN_SEALED":{"bytes":59919,"sha256":"6271754b04bc044c992357d96781cac2e56d4581ad9d4a6ffb6cf29641303b4a"},
 "teacher_contract":"eta1, current call1/100, root fee0, terminal actions0/4/5; posterior original F64 word interpreted exactly",
 "new_worlds":0,"new_DP":0,"new_PMF":0,"new_heads_or_models":0,"new_fits_or_TEST":0,
 "statistics":"all128 original root values; no data selection; original terminal/free/restricted comparisons",
 "limits":{"CPU_soft":30,"CPU_hard":35,"AS_bytes":512<<20}}
put("PROTOCOL.json",wire(protocol));checked={}
def read(p,pin):
 b=p.read_bytes();assert ident(b)==pin,("PIN",str(p));checked[str(p)]=pin;return b
seal=json.loads(read(R/"train/SEALED.json",protocol["TRAIN_SEALED"]))
res=json.loads(read(R/"train/RESULT.json",protocol["TRAIN_RESULT"]))
assert res["completed"] is True and res["evidence"]["worlds"]==128 and len(res["evidence"]["teacher_diagnostics"])==128
rows=[]
for ordinal in range(128):
 name=f"worlds/{ordinal:04d}"
 diag=json.loads(read(R/"train"/(name+".teacher.json"),seal["files"][name+".teacher.json"]))
 raw=read(R/"train"/(name+".json.gz"),seal["files"][name+".json.gz"])
 world=json.loads(gzip.decompress(raw))
 assert diag["world"]==ordinal and diag["world_file"]==seal["files"][name+".json.gz"]
 s=world["states"][0];assert s["tick"]==0 and s["charges"]==0 and not s["terminal"]
 post=F(world["raw_learned_law"]["posterior"][0]);assert 0<=post<=1
 ts=bytes.fromhex(diag["terminal_choices_hex"]);rs=bytes.fromhex(diag["restricted_actions_hex"]);fs=bytes.fromhex(diag["unrestricted_actions_hex"])
 assert len(ts)==len(rs)==len(fs)==diag["nodes"] and ts[0] in (0,4,5)
 terminal={0:F(-1,100),4:1-2*post-F(1,100),5:2*post-1-F(1,100)}
 restricted=F(diag["restricted_root_value"]);free=F(diag["unrestricted_root_value"])
 fixed=terminal[ts[0]];best=max(terminal.values())
 assert free>=restricted>=fixed and free>=best
 assert free-restricted==F(diag["lost_terminal_freedom_root_gap"])
 root_gap=restricted-fixed;free_gap=free-best
 rows.append({"world":ordinal,"root_posterior":str(post),"root_fixed_terminal_action":ts[0],
  "root_restricted_action":rs[0],"root_free_action":fs[0],"restricted_root_value":str(restricted),
  "unrestricted_root_value":str(free),"fixed_root_terminal_value":str(fixed),"best_root_terminal_value":str(best),
  "restricted_continuation_option_gain":str(root_gap),"free_continuation_option_gain":str(free_gap),
  "lost_terminal_freedom_root_gap":str(free-restricted),"root_fixed_terminal_numeric_loss":str(best-fixed),
  "target_rounding_bound":diag["max_exact_residual_to_f64_error"],
  "rounded_action_changes":diag["restricted_teacher_actions_changed_by_residual_F64_rounding"],
  "nodes":diag["nodes"],"legal_targets":diag["target_words"]})
def stats(key):
 values=[F(r[key]) for r in rows];total=sum(values,F())
 return {"min":str(min(values)),"max":str(max(values)),"mean":str(total/128),"sum":str(total),
  "positive":sum(v>0 for v in values),"zero":sum(v==0 for v in values),"negative":sum(v<0 for v in values),
  "min_approx":float(min(values)),"max_approx":float(max(values)),"mean_approx":float(total/128)}
fields=("restricted_root_value","unrestricted_root_value","fixed_root_terminal_value","best_root_terminal_value",
 "restricted_continuation_option_gain","free_continuation_option_gain","lost_terminal_freedom_root_gap","root_fixed_terminal_numeric_loss")
agg={k:stats(k) for k in fields}
for path,pin in checked.items():assert ident(Path(path).read_bytes())==pin,("AFTER_CHANGED",path)
result={"completed":True,"source":ident(d["source"].encode()),"protocol":ident(wire(protocol)),
 "original_inputs":checked,"input_files_unchanged":True,"rows":rows,"aggregate":agg,
 "root_action_counts":{k:dict(sorted(Counter(r[k] for r in rows).items())) for k in ("root_fixed_terminal_action","root_restricted_action","root_free_action")},
 "scope_limits":["No student score or student occupancy was computed.","No row-MSE or norm certificate was rederived.",
 "Learned fixed-eta teacher values are not true-CVaR constrained optima or independent-law certificates.",
 "Terminal freedom gap is not the minimum error over the 159-parameter class."],
 "new_DP":0,"new_PMF":0,"new_models":0,"new_fits":0,"new_TEST":0}
rp=put("RESULT.private.json",wire(result))
public={"completed":True,"worlds":128,"original_TRAIN_RESULT":protocol["TRAIN_RESULT"],
 "private_result":rp,"aggregate":{k:{kk:vv for kk,vv in v.items() if kk not in ("min","max","sum","mean")} for k,v in agg.items()},
 "root_action_counts":result["root_action_counts"],"scope_limits":result["scope_limits"],
 "original_inputs_before_after":True,"new_DP":0,"new_PMF":0,"new_models":0,"new_fits":0,"new_TEST":0}
pp=put("PUBLIC_FACTS.json",wire(public));print(json.dumps({"private_result":rp,"public_facts":pp,"summary":public},sort_keys=True))
