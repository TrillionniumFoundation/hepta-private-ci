import time
started=time.monotonic()
import os,signal,resource
os.umask(0o077)
signal.signal(signal.SIGALRM,lambda *_:os._exit(124));signal.setitimer(signal.ITIMER_REAL,10)
resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
import hashlib,json,sys
from pathlib import Path
from fractions import Fraction as F
root=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-whole-interval-bd719729-20261231-v1")
out=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-whole-ray-saved-certificate-audit-bd7197-v1")
out.mkdir(mode=0o700,exist_ok=False)
def sha(b):return hashlib.sha256(b).hexdigest()
def write(n,b):
 with (out/n).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"path":n,"bytes":len(b),"sha256":sha(b)}
source=write("AUDIT_SOURCE.py",sys.orig_argv[-1].encode())
def read(n,size,digest):
 p=root/n;a=p.stat();b=p.read_bytes();z=p.stat()
 assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns)
 assert len(b)==size and sha(b)==digest
 return b
result_raw=read("actual_once/RESULT.json",4566,"df8d345d9f597cf0171547307a265df984665b147c68a19fd7e235f01bbab3a6")
cert=read("actual_once/ROW_CERTIFICATES.jsonl",6035327,"c0db3a0d44c53486816a385469a715e498e8784628ae427273a96beb31cff02a")
manifest_raw=read("actual_once/ARTIFACT_MANIFEST.json",392,"0d7829b253d11c7cfe83d6365147eb7893c90b9532d8c4d550c2f31794a94910")
result=json.loads(result_raw);manifest=json.loads(manifest_raw)
assert result["certificate_all_rows_pass"] is True and result["status"]=="completed_saved_only_analysis"
assert manifest["files"]==[{"bytes":len(result_raw),"path":"RESULT.json","sha256":sha(result_raw)},{"bytes":len(cert),"path":"ROW_CERTIFICATES.jsonl","sha256":sha(cert)}]
reps=("hcsn","ewma");families=("static_iid","markov_iid","forced_iid","static_long_shift","markov_high_hazard","double_switch")
params={"hcsn":("16629555/1073741824","8599727/536870912",358781),"ewma":("11354317/536870912","5706309/268435456",58302)}
seen=set();minimum={r:None for r in reps};location={};parsed=0;margins=0
for line in cert.splitlines():
 assert len(line)<16384
 r=json.loads(line);rep=r["representation"];i=r["index"]
 assert rep in reps and type(i) is int and 0<=i<1536 and (rep,i) not in seen
 seen.add((rep,i));g=i//256;pair=(i%256)//2;rid=2*(2026123100+100000*g+pair)+i%2
 assert r["row_id"]==rid and r["scenario"]==families[g]
 assert (r["a0_exact"],r["amax_exact"])==params[rep][:2]
 c=[]
 for name in ("combined_margin_a0_exact","combined_margin_amax_exact"):
  s=r[name];assert isinstance(s,str) and len(s)<=4096
  q=F(s);assert str(q)==s and q>0;c.append(q);margins+=1
 assert r["saved_max_strict_sign"] in (-1,1) and r["all_canonical_halfwords_proved"] is True
 assert r["unproved_means_counterexample"] is False and r["score_value_constancy_claimed"] is False
 assert r["minimum_over_entire_interval_endpoint"]==("a0" if c[0]<=c[1] else "amax")
 for ep,v in zip(("a0","amax"),c):
  if minimum[rep] is None or v<minimum[rep]:minimum[rep]=v;location[rep]=(rid,ep)
 parsed+=1
assert seen=={(r,i) for r in reps for i in range(1536)} and parsed==3072 and margins==6144
summary={}
for rep in reps:
 s=result["summaries"][rep]
 assert s["minimum_combined_margin_exact"]==str(minimum[rep])
 assert (s["minimum_combined_margin_row"],s["minimum_combined_margin_endpoint"])==location[rep]
 assert s["rows"]==s["proved_rows"]==1536 and s["unproved_rows"]==0 and s["unproved_row_ids"]==[]
 assert s["all_1536_binary_decisions_invariant"] and s["admissible_canonical_halfwords"]==params[rep][2]
 summary[rep]={"proved_rows":1536,"minimum_exact":str(minimum[rep]),"minimum_row":location[rep][0],"minimum_endpoint":location[rep][1],"canonical_halfwords":params[rep][2]}
report={"schema":"hepta.whole-ray.saved-certificate-audit.v1","review_pass":True,"original_result_sha256":sha(result_raw),"row_certificates_sha256":sha(cert),"rows_validated":parsed,"positive_exact_margins_validated":margins,"summaries":summary,"source":source,"scope":"Read and check completed certificate identities, positive rational margins and saved aggregate minima. Does not regenerate S/B/T or margins from EPS or HEAD.","new_q_or_affine_margins_computed":0,"score_native_model_reference_calls":0,"elapsed_before_fsync":time.monotonic()-started}
identity=write("RESULT.json",(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
assert time.monotonic()-started<10
signal.setitimer(signal.ITIMER_REAL,0)
print(json.dumps({"status":"PASS","result":identity,"elapsed_including_fsync":time.monotonic()-started,"producer_calls":0}),flush=True)
