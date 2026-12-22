import ast,hashlib,json,math,os,struct,time,zipfile
from pathlib import Path
task=Path("/home/qian-qi/hepta-identical-feature-batch-d01ae8c518bc-v2")
root=task/"execution-bundle-v1";run=root/"execution-v1";out=task/"readback-v1"
os.sched_setaffinity(0,{5})
out.mkdir(exist_ok=False);cpu0=time.process_time();wall0=time.monotonic()
checks=[];errors=[];costs=[]
def ck(name,yes,detail=None):
 checks.append({"name":name,"passed":bool(yes),"detail":detail})
 if not yes:errors.append(name)
def sha(b):return hashlib.sha256(b).hexdigest()
def readj(p):return json.loads(p.read_bytes())
def write(p,value):
 b=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"path":p.name,"bytes":len(b),"sha256":sha(b)}
try:
 freeze=readj(root/"EXECUTION_FREEZE.json")
 ck("freeze_identity",sha((root/"EXECUTION_FREEZE.json").read_bytes())=="45ed7382eaa112d4376ccc6d1a227e7fa8c67a6499b32da06c437bd806f0acd2")
 for r in freeze["files"]:
  p=root/r["path"];b=p.read_bytes()
  ck("source."+r["path"],not p.is_symlink() and p.stat().st_nlink==1 and len(b)==r["bytes"] and sha(b)==r["sha256"])
 manifest=readj(run/"OUTPUT_MANIFEST.json");expected={r["path"]:r for r in manifest["files"]}
 actual={str(p.relative_to(run)) for p in run.rglob("*") if p.is_file() and p.name!="OUTPUT_MANIFEST.json"}
 ck("complete_output_roster",actual==set(expected))
 for rel,r in expected.items():
  p=run/rel;b=p.read_bytes()
  ck("output."+rel,not p.is_symlink() and p.stat().st_nlink==1 and len(b)==r["bytes"] and sha(b)==r["sha256"])
 total=sum(p.stat().st_size for p in run.rglob("*") if p.is_file())
 ck("actual_output_with_manifest_le_16MiB",total<=16777216,{"bytes":total})
 launch=readj(run/"LAUNCH_RESULT.json")
 ck("launcher_succeeded",launch["status"]=="succeeded" and launch["failure"] is None and launch["core_status"]=="passed")
 ck("sources_pre_post",launch["source_before"]["all_equal"] and launch["source_after"]["all_equal"] and launch["runtime_before_qualified"] and launch["runtime_after_qualified"])
 counters=readj(run/"COUNTS.json");stages=readj(run/"STAGES.json")
 expect=readj(root/"plan/QUALIFICATION_EXPECTATIONS_V2.json")
 for family in ("v1_counts","v2_counts"):
  for key,value in expect[family].items():ck("count."+key,counters["kernel_counts"].get(key,0)==value)
 ck("count_gate",counters["count_gate_entered"] and counters["count_gate_completed"])
 ck("stages",len(stages)==112 and sum(s["status"]=="ok" for s in stages)==104 and sum(s["status"]=="expected_rejection" for s in stages)==8)
 ck("state_comparisons",counters["state_comparisons"]==21)
 ck("all_four_cells",counters["completed_cells"]==[4,5,6,7] and not counters["source_errors"])
 ck("v2_attempts",counters["v2_arithmetic_attempts"]==24603 and counters["unexecuted_over_budget_attempts"]==1)
 groups=(("data.K",529),("data.q",23),("data.c",1),("total.K",529),("total.q",23),("total.c",1),("P",441),("v",21),("R",42),("S",4),("t",2),("C",1))
 pairs=[("cell%d/original"%cell,cell,"original") for cell in (4,5,6,7)]+[("cell4/"+kind,4,kind) for kind in ("weighted","prior","zero")]
 for prefix,cell,kind in pairs:
  a=(run/prefix/"reference/STATE.exactbin").read_bytes();b=(run/prefix/"v2/STATE.exactbin").read_bytes()
  ck(prefix+".complete_numeric_bytes_equal",a==b)
  for tag in ("reference","v2"):
   raw=(run/prefix/tag/"STATE.exactbin").read_bytes();identity=readj(run/prefix/tag/"STATE_IDENTITY.json")
   header=b"HEPTA-SCHUR-IDENTICAL-Q2\0";ck(prefix+"."+tag+".header",raw.startswith(header));pos=len(header)
   for name,n in groups:
    h=hashlib.sha256()
    for _ in range(n):
     start=pos;sign=raw[pos];nn,nd=struct.unpack_from("<II",raw,pos+1);pos+=9
     if sign>1 or not 1<=nn<=2048 or not 1<=nd<=2048:raise ValueError("exact scalar extent/sign")
     num=raw[pos:pos+nn];den=raw[pos+nn:pos+nn+nd];pos+=nn+nd
     if len(num)!=nn or len(den)!=nd or not any(den):raise ValueError("exact scalar truncation/zero denominator")
     if (nn>1 and num[0]==0) or (nd>1 and den[0]==0) or (sign and not any(num)):raise ValueError("noncanonical exact scalar")
     h.update(raw[start:pos])
    ck(prefix+"."+tag+"."+name,identity["numeric"][name]=={"sha256":h.hexdigest(),"exact_scalar_count":n})
   ck(prefix+"."+tag+".no_trailing_bytes",pos==len(raw))
  members=readj(run/prefix/"v2/MEMBERS.json")
  ck(prefix+".full_2560_members",len(members)==2560 and len({m["key"] for m in members})==2560)
  aggregates=readj(run/prefix/"AGGREGATE.json")
  ck(prefix+".no_synthetic_mean_member",aggregates["mean_observation_constructed"] is False and aggregates["all_original_members_retained"] is True and aggregates["group_size"]==8)
 for cell in (4,5,6,7):
  for mask in range(4):
   original=(root/("reference/cell_%d/mask_%d/COEFFICIENTS.f64le"%(cell,mask))).read_bytes()
   for tag in ("reference","identical"):
    actual=(run/("cell_%d/cell%d_%s_mask_%d.f64le"%(cell,cell,tag,mask))).read_bytes()
    ck("cell%d.%s.mask%d.original_coefficients"%(cell,tag,mask),len(actual)==184 and actual==original)
 for kind in ("weighted","prior"):
  a=(run/("cell4/"+kind+"/reference_FIT.json")).read_bytes();b=(run/("cell4/"+kind+"/v2_FIT.json")).read_bytes()
  ck(kind+".complete_fit_bytes_equal",a==b)
  fit=json.loads(a);ck(kind+".four_face_complete",fit["complete"] and fit["status"]=="ok" and len(fit["records"])==4)
  for rec in fit["records"]:
   mask=rec["exact"]["mask"];raw=bytes.fromhex(rec["rounded"]["coefficients_le"]["bytes_hex"])
   for tag in ("reference","v2"):
    ck(kind+"."+tag+".mask%d.coefficients"%mask,(run/("cell4/"+kind+"/"+tag+"_mask%d.f64le"%mask)).read_bytes()==raw and len(raw)==184)
 stage_by={s["label"]:s for s in stages}
 for cell in (4,5,6,7):
  full=stage_by["cell%d.full_factor"%cell];batch=stage_by["cell%d.batch"%cell];ident=stage_by["cell%d.identical"%cell]
  singles=[stage_by["cell%d.append%d"%(cell,i)] for i in range(8)]
  costs.append({"cell":cell,"full_factor":{"cpu_seconds":full["cpu_seconds"],"wall_seconds":full["wall_seconds"],"arithmetic_attempts":full["arithmetic_attempts"]},"woodbury8":{"cpu_seconds":batch["cpu_seconds"],"wall_seconds":batch["wall_seconds"],"arithmetic_attempts":batch["arithmetic_attempts"]},"identical8":{"cpu_seconds":ident["cpu_seconds"],"wall_seconds":ident["wall_seconds"],"arithmetic_attempts":ident["arithmetic_attempts"]},"sequential8":{"cpu_seconds":sum(s["cpu_seconds"] for s in singles),"wall_seconds":sum(s["wall_seconds"] for s in singles),"arithmetic_attempts":sum(s["arithmetic_attempts"] for s in singles)}})
 events=[json.loads(line) for line in (run/"EVENTS.jsonl").read_text().splitlines()]
 failed=[r for r in events if r["kind"]=="check" and not r["value"]["passed"]]
 ck("all_recorded_checks_pass",not failed and sum(r["kind"]=="check" for r in events)==counters["checks"])
except BaseException as exc:
 errors.append(type(exc).__name__+": "+str(exc))
finally:
 files=[]
 files.append(write(out/"READBACK_CHECKS.json",checks))
 files.append(write(out/"STAGE_COST_COMPARISONS.json",costs))
 report={"status":"passed" if not errors else "failed","checks":len(checks),"failed_checks":errors,"scope":"saved-byte and result-metadata independent readback, no solver/model","new_models":0,"new_solvers":0,"cpu_seconds_before_final_receipt":time.process_time()-cpu0,"wall_seconds_before_final_receipt":time.monotonic()-wall0,"repeated_timing_trials":0,"readback_affinity":sorted(os.sched_getaffinity(0))}
 files.append(write(out/"READBACK_RESULT.json",report))
 write(out/"READBACK_MANIFEST.json",{"files":files,"self_excluded":True})
 print(json.dumps(report,sort_keys=True))
if errors:raise SystemExit(1)
