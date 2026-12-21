"""Exact scalar variation on frozen saved alias classes. No Actor, DP or optimizer."""
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict,Counter
import argparse,gzip,hashlib,json,resource,signal,time,sys,os,traceback
def sha(b):return hashlib.sha256(b).hexdigest()
def jb(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def need(x,m):
 if not x:raise ValueError(m)
def read(p,h=None,n=None):
 b=Path(p).read_bytes()
 if h:need(sha(b)==h,"SHA:"+str(p))
 if n is not None:need(len(b)==n,"SIZE:"+str(p))
 return b
def metrics(xs):
 n=len(xs);lo=min(xs);hi=max(xs);span=hi-lo
 if not span:return {"min":str(lo),"max":str(hi),"range":"0","necessary_linf_error":"0","minimum_sum_squared_error":"0"}
 sq=sum((x*x for x in xs),F(0))-sum(xs,F(0))**2/n
 need(sq>=0,"SSE_NONNEGATIVE")
 return {"min":str(lo),"max":str(hi),"range":str(span),"necessary_linf_error":str(span/2),"minimum_sum_squared_error":str(sq)}
def write(p,x):
 b=jb(x)
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def run(a,p,out):
 prior=Path(a.action_root);cr=Path(a.c_root);pins=p["inputs"]
 r=json.loads(read(prior/"output/RESULT.json",pins["action_audit_result_sha256"]))
 need(r["status"]=="COMPLETE","ACTION_AUDIT_COMPLETE")
 cb=read(prior/"output/DUPLICATE_CLASSES.jsonl.gz",pins["classes_sha256"])
 cs=[json.loads(l) for l in gzip.decompress(cb).splitlines()]
 need(len(cs)==pins["classes"] and sum(len(c["members"]) for c in cs)==pins["member_states"],"CLASS_DOMAIN")
 cm=json.loads(read(cr/"candidate/OUTPUT_MANIFEST.json",pins["c_manifest_sha256"]));cm={x["name"]:x for x in cm}
 by=defaultdict(list)
 for c in cs:
  need(c["scope"]=="within_world_equal_mask" and c["world_count"]==1,"FROZEN_CLASS_SCOPE")
  ix=c["case_axis_indices"][0];need(all(x[0]==ix and x[2]==c["mask"] for x in c["members"]),"CLASS_AXIS")
  by[ix].append(c)
 counts=Counter();witness=defaultdict(list);maxbounds={"V_star":F(0),"Q_star":F(0),"gap":F(0)}
 setvar=Counter();rows=0
 with (out/"CLASS_VALUE_VARIATION.jsonl.gz").open("xb") as rawout:
  with gzip.GzipFile(fileobj=rawout,mode="wb",mtime=0) as zipped:
   for ix,classes in sorted(by.items()):
    case=r["case_axis"][ix];name=case["output_name"]+"/C_OPTIMAL.json.gz";ent=cm[name]
    o=json.loads(gzip.decompress(read(cr/"candidate"/name,ent["sha256"],ent["bytes"])))
    need(len(o["values"])==case["states"],"STATE_AXIS")
    for c in classes:
     ids=[x[1] for x in c["members"]];mask=c["mask"];m={"V_star":metrics([F(o["values"][i]) for i in ids]),"Q_star":[],"gap":[]}
     for ac in range(6):
      if mask>>ac&1:
       m["Q_star"].append(metrics([F(o["q"][i][ac]) for i in ids]))
       m["gap"].append(metrics([F(o["gaps"][i][ac]) for i in ids]))
      else:m["Q_star"].append(None);m["gap"].append(None)
     varied={}
     for k in maxbounds:
      vals=[m[k]] if k=="V_star" else [x for x in m[k] if x is not None]
      varied[k]=any(F(x["range"])>0 for x in vals)
      if varied[k]:counts[k+"_varying_classes"]+=1;counts[k+"_varying_members"]+=len(ids)
      maxbounds[k]=max(maxbounds[k],*(F(x["necessary_linf_error"]) for x in vals))
     sv={}
     for col,t in enumerate(("all_optimal","e6_floor","r3_floor","max_e6_r3_floor"),start=3):
      sv[t]=len({x[col] for x in c["members"]})>1;setvar[t]+=int(sv[t])
     line={"X85_sha256":c["X85_sha256"],"case_axis_index":ix,"case_id":case["case_id"],"state_indices":ids,"mask":mask,
      "metrics":m,"varied":varied,"target_set_varies":sv,"different_state_fields":c["different_state_fields"]}
     for k,b in varied.items():
      if b and len(witness[k])<3:witness[k].append(line)
     zipped.write(jb(line));rows+=1;need(rawout.tell()<=33554432,"OUTPUT_CAP")
  rawout.flush();os.fsync(rawout.fileno())
 return {"status":"COMPLETE","classes":rows,"member_states":pins["member_states"],"variation_counts":dict(counts),
  "target_set_varying_class_counts":dict(setvar),"global_necessary_linf_bounds":{k:{"exact":str(v),"display":float(v)} for k,v in maxbounds.items()},
  "witnesses":dict(witness),"scope":"exact saved learned-law values on the frozen 11934 X85+mask classes",
  "does_not_infer_action_or_root_failure":True}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--protocol",required=True);ap.add_argument("--protocol-sha",required=True)
 ap.add_argument("--source-sha",required=True);ap.add_argument("--action-root",required=True);ap.add_argument("--c-root",required=True);ap.add_argument("--out",required=True)
 a=ap.parse_args();pr=read(a.protocol,a.protocol_sha);p=json.loads(pr);src=Path(__file__).read_bytes();need(sha(src)==a.source_sha,"SOURCE_PIN")
 out=Path(a.out);out.mkdir(exist_ok=False,mode=0o700)
 write(out/"FREEZE.json",{"protocol_sha256":sha(pr),"source_sha256":sha(src),"argv":sys.argv,"python":sys.version,"time_utc_seconds":time.time()})
 resource.setrlimit(resource.RLIMIT_CPU,(180,181));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
 def alarm(s,f):raise TimeoutError("WALL_180")
 signal.signal(signal.SIGALRM,alarm);signal.alarm(180);cpu=time.process_time();wall=time.monotonic()
 result={"status":"FAILED","new_Actor":0,"new_DP":0,"new_fit":0,"new_parameters":0,"new_samples":0}
 try:result.update(run(a,p,out))
 except BaseException as e:result["error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
 finally:
  signal.alarm(0);result.update(protocol_sha256=sha(pr),source_sha256=sha(src),cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
  write(out/"RESULT.json",result);files=[]
  for f in sorted(out.iterdir()):
   if f.is_file():b=f.read_bytes();files.append({"name":f.name,"bytes":len(b),"sha256":sha(b)})
  write(out/"OUTPUT_MANIFEST.json",files)
  print(json.dumps({k:v for k,v in result.items() if k!="witnesses"}))
 return 0 if result["status"]=="COMPLETE" else 1
if __name__=="__main__":raise SystemExit(main())
