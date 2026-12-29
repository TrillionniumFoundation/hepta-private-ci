"""Independent rational review of saved intervals; no model replay."""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal,localcontext
import json,hashlib,gzip
D=Path("/home/qian-qi/hepta-cell-hia-r2-f8053/root-interval-endpoints-v1")
p=D/"rog_run_0001/interval_update_result.json";raw=p.read_bytes()
assert hashlib.sha256(raw).hexdigest()=="db53ad00119cd7238f2503ad28de0bd3e0fe3b61be311c2d4a6f7245f8740e4c"
result=json.loads(raw)
assert result["ok"] and len(result["records"])==12 and len(result["endpoints"])==12
checks=0
def require(value):
 global checks
 checks+=1
 if not value:raise AssertionError("saved interval/input identity mismatch")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def bounds(x):return F(x["lower"]),F(x["upper"])
manifest=json.loads((D/"FROZEN_REQUESTS.json").read_text())
endpoint_inputs={}
for spec in manifest:
 b=gzip.decompress((D/(spec["name"]+".gz")).read_bytes())
 require(len(b)==spec["bytes"] and sha(b)==spec["sha256"]);v=json.loads(b)
 for parameters in ("parameters_before","parameters_after"):
  obj={"parameters":v[parameters],"rows":v["rows"],"initial_state":v["initial_state"],"targets":v["targets"]}
  identity=sha(canonical(obj));require(identity in result["endpoints"]);endpoint_inputs[identity]=obj
require(set(endpoint_inputs)==set(result["endpoints"]))
for identity,obj in endpoint_inputs.items():
 end=result["endpoints"][identity]["result"];targets=obj["targets"];heads=end["heads"]
 require(len(heads)==len(targets))
 lo,hi=F(0),F(0)
 for event,target in zip(heads,targets):
  require(len(event)==len(target)==28)
  for value,wanted in zip(event,target):
   a,b=bounds(value);require(a<=b);c=F(wanted,1<<40);a-=c;b-=c
   lo+=F(0) if a<=0<=b else min(a*a,b*b);hi+=max(a*a,b*b)
 lo/=2*len(targets);hi/=2*len(targets)
 a,b=bounds(end["loss"]);require(a<=lo<=hi<=b)
 require(len(end["state"])==256)
 for state in end["state"]:
  a,b=bounds(state);require(a<=b and F(state["width_upper"])>=b-a)
positive=[];zero=0
for row in result["records"]:
 require(row["ok"])
 old=bounds(result["endpoints"][row["before_endpoint_id"]]["result"]["loss"])
 new=bounds(result["endpoints"][row["after_endpoint_id"]]["result"]["loss"])
 declared=bounds(row["continuous_reduction"])
 require(declared[0]<=old[0]-new[1] and declared[1]>=old[1]-new[0])
 if row["zero_rate_identity"]:
  require(row["before_endpoint_id"]==row["after_endpoint_id"] and row["native_reduction_q40_decimal"]=="0")
  zero+=1
 else:
  require(declared[0]>0 and int(row["native_reduction_q40_decimal"])>=32);positive.append(declared[0])
require(zero==2 and len(positive)==10)
with localcontext() as ctx:
 ctx.prec=90
 minimum=str(Decimal(min(positive).numerator)/Decimal(min(positive).denominator))
report={"schema":"hepta.native-update.exact-rational-interval-review.v1","passed":True,
"assertions":checks,"endpoint_input_identities":len(endpoint_inputs),"strict_positive_updates":len(positive),
"zero_step_identities":zero,"minimum_proved_continuous_decrease_lower":minimum,
"minimum_lower_rational":{"numerator":str(min(positive).numerator),"denominator":str(min(positive).denominator)},
"artifact_sha256":sha(raw),"artifact_bytes":len(raw),"scientific_model_replays":0,
"scope":"Exact rational recomputation of recorded head-to-loss enclosures and endpoint reductions, plus every original input identity. Does not independently re-execute the transcendental forward model."}
(D/"EXACT_RATIONAL_INTERVAL_REVIEW.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
(D/"INTERVAL_RESULT.json.gz").write_bytes(gzip.compress(raw,mtime=0))
print(json.dumps(report));print(json.dumps({"compressed_bytes":(D/"INTERVAL_RESULT.json.gz").stat().st_size,"compressed_sha256":sha((D/"INTERVAL_RESULT.json.gz").read_bytes())}))
