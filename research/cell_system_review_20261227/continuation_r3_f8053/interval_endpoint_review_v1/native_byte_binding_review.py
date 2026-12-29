"""Independent byte binding of all frozen native-update interval inputs."""
from pathlib import Path
import sys,json,struct,hashlib
root=Path("/home/qian-qi/hepta-cell-hia-r2-f8053/credit_update_v1/runs/qualify_0001")
out=Path("/home/qian-qi/hepta-cell-hia-r2-f8053/root-interval-endpoints-v1")
specs=json.load(sys.stdin)
sha=lambda b:hashlib.sha256(b).hexdigest()
Q=1<<40;checks=0;records=[]
def require(ok):
 global checks
 checks+=1
 if not ok:raise AssertionError("raw native/request binding mismatch")
def vector(a,b):
 require(len(a)==len(b))
 for x,y in zip(a,b):require(type(y) is int and x==y)
for spec in specs:
 raw=(root/"interval_requests"/spec["name"]).read_bytes()
 require(len(raw)==spec["bytes"] and sha(raw)==spec["sha256"])
 d=json.loads(raw);case=d["case"]
 ib=(root/(case+".request.bin")).read_bytes();ob=(root/(case+".output.bin")).read_bytes()
 require(sha(ib)==d["request_sha256"] and sha(ob)==d["output_sha256"])
 require(len(ib)%8==0 and len(ob)==121767*8)
 iw=struct.unpack("<"+"q"*(len(ib)//8),ib);ow=struct.unpack("<"+"q"*121767,ob)
 n=len(d["rows"])
 require(1<=n<=16 and len(iw)==54117+61*n)
 vector(iw[:8],[4,n,64,2,32,28,37212,40])
 vector(ow[:8],[3,n,64,2,32,28,37212,40])
 vector(iw[8:37220],d["parameters_before"])
 vector(iw[37220:37476],d["initial_state"])
 vector(iw[37220:37476],[Q//2]*256)
 for t,(reset,features) in enumerate(d["rows"]):
  vector(iw[37476+33*t:37476+33*(t+1)],[reset]+features)
 e=37476+33*n
 vector(iw[e:e+16640],[0]*16640)
 flat=[v for row in d["targets"] for v in row]
 require(len(d["targets"])==n and all(len(row)==28 for row in d["targets"]))
 vector(iw[e+16640:e+16640+n*28],flat)
 require(iw[-1]==int(d["rate_q40_decimal"]))
 vector(ow[67657:104869],d["parameters_after"])
 vector(ow[104869:105125],[Q//2]*256)
 vector(ow[105125:121765],[0]*16640)
 require(ow[67656]==int(d["native_loss_before_q40_decimal"]))
 require(ow[121765]==int(d["native_loss_after_q40_decimal"]))
 changed=0
 for index,(before,after) in enumerate(zip(d["parameters_before"],d["parameters_after"])):
  if before!=after:
   changed+=1;require(18752<=index<27072)
  else:require(before==after)
 require(changed==ow[121766])
 rate=iw[-1];decrease=ow[67656]-ow[121765]
 require((rate==0 and changed==0 and decrease==0) or (rate>0 and changed>0 and decrease>=32))
 records.append({"case":case,"passed":True,"json_sha256":sha(raw),"native_request_sha256":sha(ib),
 "native_output_sha256":sha(ob),"request_bytes":len(ib),"output_bytes":len(ob),
 "changed_parameters":changed,"native_decrease_q40_decimal":str(decrease),"rate_q40_decimal":str(rate)})
require(len(records)==12)
report={"schema":"hepta.native-update.independent-byte-binding.v1","passed":True,
"records":records,"scalar_and_structural_assertions":checks,"model_executions":0,
"parameter_coordinates_checked_each_side":37212,"frozen_parameter_complement_unchanged":True,
"scope":"Byte binding and actual fixed-point acceptance only; continuous objective proof is a separate evaluation."}
(out/"ABI_BOUND_INPUT_REVIEW.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print(json.dumps(report))
