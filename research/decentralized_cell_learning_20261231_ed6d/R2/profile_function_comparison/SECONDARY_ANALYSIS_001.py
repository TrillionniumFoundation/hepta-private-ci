import csv,json,hashlib,math,struct,time,resource
from pathlib import Path
from fractions import Fraction as F
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912));resource.setrlimit(resource.RLIMIT_CPU,(20,25))
root=Path("/home/qian-qi/work/hepta-profile-function-ed6d");run=root/"execution_linux_001";old=Path("/home/qian-qi/work/hepta-readout-objective-ed6d/repo/research/readout_objective_alignment_20261231/confirmation_001")
pins={"fit":"5324f573875483c4e0c9d84e015e7def822230a4f10ef426803be68f1089b7f0","development":"c55e2b5c3e4c0386c13859fc33f1329680b0c8cbf60298b6fb3922270fafc74b","official_test":"71f747fe7fe9a10088a7752f80137756a03b47d23cb0917cd40099b6bcf5c8d3"}
result=json.loads((run/"RUN_RESULT.json").read_text());raw=(root/"inputs_001/initializer.f64le").read_bytes();assert hashlib.sha256(raw).hexdigest()=="a009c7ad20d62c2f179f429fa87ac59add1a40bd5bfb8432aa4a48a2d186e0e9";w=struct.unpack("<166d",raw)
t=time.monotonic();out={"schema":"hepta.profile.secondary-readout.v1","model_forwards":0,"training_steps":0,"input_hashes":{},"secondary_tolerance_frozen":1e-10,"margin_and_linear_relation_analysis":"posthoc deterministic analysis of frozen outputs; no new qualification gate","splits":{}}
for name,n in [("fit",256),("development",1495),("official_test",3498)]:
 oldbytes=(old/(name+".csv")).read_bytes();newbytes=(run/(name+".csv")).read_bytes()
 assert hashlib.sha256(oldbytes).hexdigest()==pins[name];assert hashlib.sha256(newbytes).hexdigest()==result["splits"][name]["paired"]["csv"]["sha256"]
 out["input_hashes"][name]={"old":pins[name],"new":hashlib.sha256(newbytes).hexdigest()}
 a=list(csv.DictReader(oldbytes.decode().splitlines()));b=list(csv.DictReader(newbytes.decode().splitlines()));assert len(a)==len(b)==n
 df=dl=linear=0.;changed=certified=0;flips=[]
 for left,right in zip(a,b):
  assert (left["sample"],left["label"])==(right["sample"],right["label"])
  oldf=[float(left["f"+str(i)]) for i in range(8)];rf=[float(right["rf"+str(i)]) for i in range(8)];af=[float(right["af"+str(i)]) for i in range(8)]
  oldl=[float(left["l"+str(i)]) for i in range(10)];rl=[float(right["rl"+str(i)]) for i in range(10)];al=[float(right["al"+str(i)]) for i in range(10)]
  df=max(df,max(abs(x-y) for x,y in zip(oldf,rf)));dl=max(dl,max(abs(x-y) for x,y in zip(oldl,rl)))
  ap=max(range(10),key=lambda i:al[i]);rp=max(range(10),key=lambda i:rl[i]);op=max(range(10),key=lambda i:oldl[i]);changed+=op!=rp
  ranked=sorted(range(10),key=lambda i:(-al[i],i));margin=F(al[ranked[0]])-F(al[ranked[1]]);delta=max(abs(F(x)-F(y)) for x,y in zip(al,rl))
  if margin>2*delta:certified+=1;assert ap==rp
  if ap!=rp:flips.append({"sample":int(right["sample"]),"label":int(right["label"]),"absorbing":ap,"reflected":rp,"margin":float(margin),"twice_delta":float(2*delta)})
  for c in range(10):linear=max(linear,abs((rl[c]-al[c])-math.fsum(w[76+i*10+c]*(rf[i]-af[i]) for i in range(8))))
 assert hashlib.sha256((old/(name+".csv")).read_bytes()).hexdigest()==pins[name]
 out["splits"][name]={"samples":n,"old_reflected_feature_max_error":df,"old_reflected_logit_max_error":dl,"old_reflected_decision_changes":changed,"within_original_tolerance":max(df,dl)<=1e-10,"exact_binary_score_margin_bound_holds_rows":certified,"rows_not_covered_by_bound":n-certified,"absorbing_to_reflected_decision_changes":flips,"common_head_linear_relation_max_residual":linear}
out["wall_seconds"]=time.monotonic()-t;out["ru_maxrss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
with (root/"SECONDARY_ANALYSIS_001.json").open("x") as f:json.dump(out,f,sort_keys=True,indent=2)
print(json.dumps(out,sort_keys=True))
