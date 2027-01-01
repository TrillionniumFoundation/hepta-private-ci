import hashlib,json,os,resource,stat,struct,sys,time,zipfile
from fractions import Fraction as F
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(60,65))
resource.setrlimit(resource.RLIMIT_AS,(536870912,)*2)
resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,)*2)
os.umask(0o077);began=time.monotonic();payload=json.load(sys.stdin)
run=Path(payload["run"]);prep=Path(payload["preparation"]);out=Path(payload["collection"])
out.mkdir(exist_ok=False)
def sha(b):return hashlib.sha256(b).hexdigest()
def js(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def save(p,b):
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
checks=0
def require(value,message):
 global checks
 checks+=1
 if not value:raise RuntimeError(message)
def get(p):return json.loads(p.read_bytes())
def u32(b,o):return struct.unpack_from("<I",b,o)[0]
def unsigned(b,o,n):return int.from_bytes(b[o:o+4*n],"little")
def signed(b,o):
 s=u32(b,o);v=unsigned(b,o+4,176)
 require(s in (0,1) and not(s and v==0),"noncanonical sign")
 return -v if s else v
try:
 require(payload["original_terminal"]["state"]=="succeeded" and payload["original_terminal"]["exit_code"]==0 and payload["original_terminal"]["terminal_publication_confirmed"] is True,"original outer terminal")
 for n,w in payload["expected"].items():
  b=(run/n).read_bytes();require(dict(bytes=len(b),sha256=sha(b))==w,"changed original identity: "+n)
 for root in (run,prep):
  require(not any(p.is_file() and any(x in p.name for x in ("FAILURE","EXCEPTION")) for p in root.rglob("*")),"retained failure exists")
 mb=(prep/"FRAME_MANIFEST.private.json").read_bytes();require(dict(bytes=len(mb),sha256=sha(mb))==payload["manifest"],"frozen manifest")
 m=json.loads(mb);r=get(run/"RUN_RESULT.private.json");closed=get(run/"CLOSED.json")
 for part,items in (("frozen_request",m["materialized"]),("bridge_source",m["frozen_sources"])):
  for name,want in items.items():
   b=(prep/part/name).read_bytes();require(dict(bytes=len(b),sha256=sha(b))==want,"frozen input/source changed")
 require(r["status"]=="passed_fixed_full_frame_owner_qualification","original status")
 require((r["compiler_emissions"],r["reference_cases"],r["admission_native_calls"],r["owned_native_calls"],r["total_native_calls"])==(2,6,6,1,7),"actual counts")
 require(closed["service_close_returned"] is True and closed["journal_closed"] is True,"service/journal closure")
 require(closed["owner_observation"]["completed_invocations"]==1 and closed["owner_observation"]["pending_invocations"]==[] and closed["owner_close"]["closed"] is True,"owner closure")
 require((run/"stderr.txt").stat().st_size==0,"stderr not empty")
 w=run/"native_attempt_01";c=w/"calls/0001"
 receipt=get(c/"RECEIPT.json");acquired=get(w/"ACQUIRED.json")
 require(receipt["generation"]==acquired["generation"] and receipt["artifact"]==acquired["artifact"] and receipt["status"]=="returned" and receipt["values"]==[0] and receipt["termination_confirmed"] is True,"owned original receipt")
 require(len(receipt["buffers"])==3,"buffer count")
 actual=[]
 for i,item in enumerate(receipt["buffers"]):
  b=(c/("returned_"+str(i)+".bin")).read_bytes();metadata=get(c/("returned_"+str(i)+"_METADATA.json"))
  require(item["argument"]==i and item["kind"]==("readbuf","readbuf","mutbuf")[i] and item["byte_length"]==len(b) and item["sha256"]==sha(b) and item["artifact"]["sha256"]==sha(b),"retained buffer identity")
  expected=dict(lease=acquired["id"],generation=acquired["generation"],artifact=acquired["artifact"],function="integer_mass_bellman",argument=i,termination_confirmed=True)
  require(all(metadata.get(k)==v for k,v in expected.items()),"original metadata binding")
  actual.append(b)
 require(actual[0]==(prep/"frozen_request/config.bin").read_bytes() and actual[1]==(prep/"frozen_request/query.bin").read_bytes(),"readonly bytes")
 data=actual[2]
 require(dict(bytes=len(data),sha256=sha(data))==m["expected_normal_output"],"normal complete output identity")
 require(data[:4]==b"BMO1" and [u32(data,x) for x in (4,8,12,1464,1468,1472,1480,1484,1488,1492)]==[1,176,132,0,3,0,1,0,49152,0],"ABI header")
 paths=get(prep/"frozen_request/PATH_NODES.json")["path_nodes"]
 frames=get(w/"FULL_FRAME_READBACK.json");require(len(frames["nodes"])==15 and len(paths)==15,"path count")
 masses={0:(1,1)};coords={0:(0,3)};ranks={};result_nodes=[]
 for i in range(15):
  off=1536+i*5184;k,h=coords[i];s0,s1=masses[i];total=s0+s1;scale=65536**(2*h);den=64*scale*total
  require(u32(data,off)==1 and u32(data,off+4)==0 and u32(data,off+8)==h,"frame visited/phase/depth")
  mm=[unsigned(data,off+x,132) for x in (64,592)]
  require(mm==[s0,s1] and unsigned(data,off+1120,132)==total and unsigned(data,off+4480,176)==scale,"exact integer mass/scale")
  value=signed(data,off+1648);best=signed(data,off+2356);obs=signed(data,off+3064);upper=signed(data,off+3772)
  action=u32(data,off+16);rank=u32(data,off+20);ranks[i]=rank
  child=[u32(data,off+x) for x in (24,28)]
  raw=dict(index=i,first=0,depth=h,reason=u32(data,off+12),action=action,rank=rank,
    children=None if child==[4294967295]*2 else child,masses=mm,total=total,
    scaled_value=value,best_terminal=best,observation=obs,observation_upper=upper,scale=scale)
  def pair(x):return [x.numerator,x.denominator]
  qs=[pair(F(s0,total)),pair(F(s1,total)),pair(F(obs,den)) if h else None]
  expected=paths[i]
  require(expected["path_index"]==i and expected["coordinates"]==[k,h],"frozen coordinate map")
  require(qs==expected["q"] and pair(F(value,den))==expected["value"] and action==expected["action"],"exact rational node oracle")
  require(best==64*scale*max(s0,s1) and u32(data,off+32)==(0 if s0>=s1 else 1),"terminal score/tie")
  require(expected["action_mask"]==[True,True,h>0],"h0 action mask")
  if h:
   require(raw["reason"]==(6 if action==2 else 7),"stop priority reason")
   require(upper==(64*scale-scale)*total,"observation upper bound")
   for positive in (0,1):
    j=2*i+1+positive;e0=49152 if positive else 16384;e1=65536-e0
    masses[j]=(s0*65536*e0,s1*65536*e1);coords[j]=(k-1+2*positive,h-1)
  else:require(raw["reason"]==2 and obs==0 and upper==0,"unavailable observation")
  if action<2:require(rank==action and child==[4294967295]*2,"terminal rank")
  else:
   require(h>0 and rank==2+child[0]*(2,6,38,1446)[h-1]+child[1],"observation rank")
  f=frames["nodes"][i]
  require(f["raw_native_frame"]==raw and f["coordinates_from_frozen_path_map"]==[k,h] and f["normalized_actual_q"]==qs and f["normalized_actual_value"]==expected["value"],"retained frame matches binary integer decode")
  result_nodes.append(dict(path_index=i,head_row_id=expected["head_row_id"],coordinates=[k,h],q=qs,value=expected["value"],action=action))
 for i,row in enumerate(result_nodes):
  if row["action"]==2:
   off=1536+i*5184
   require([u32(data,off+x) for x in (24,28)]==[ranks[2*i+1],ranks[2*i+2]],"original child ranks")
 require([u32(data,x) for x in (1444,1448,1452,1456,1460)]==[15,14,0,0,0],"counters")
 require(F(signed(data,16),unsigned(data,724,176)*2)==F(413,512) and u32(data,1428)==2,"committed root")
 require(len({tuple(x["coordinates"]) for x in result_nodes})==10,"unique coordinates")
 strict=r["build"]["admission"]["strict_reference_and_snapshot_checks"]
 require(strict["reference_steps"]==dict(baseline=[6663754,807,2445],candidate=[6663754,807,2445]),"original step vectors")
 require(strict["all_three_external_buffer_digests_agree"] is True and strict["rejected_output_unchanged"] is True,"retained admission checks")
 readback=dict(schema="hepta.finite-bulk-frame.read-only-custody-check.v1",status="passed",checks=checks,
  full_frame_binary_integer_decode=True,Fraction_node_comparison=True,path_nodes=15,unique_coordinates=10,
  nodes=result_nodes,output_sha256=sha(data),original_execution_repeated=False,
  collector_imports_of_candidate_or_Hepta=0,collector_native_calls=0,collector_VM_cases=0,
  scope="Post-run read-only comparison of retained original binary, exact JSON integers, frozen head path map and owner receipts. No new native execution.")
 readback_bytes=js(readback);save(out/"READBACK.private.json",readback_bytes)
 source_paths={};members={};total=0
 for ns,root in (("run",run),("preparation",prep)):
  for directory,dirs,files in os.walk(root,followlinks=False):
   for name in dirs:require(not (Path(directory)/name).is_symlink(),"symlink directory")
   for name in sorted(files):
    p=Path(directory)/name;s=p.lstat();require(stat.S_ISREG(s.st_mode) and s.st_nlink==1,"nonregular/multilink")
    b=p.read_bytes();total+=len(b);require(total<=33554432 and len(members)<512,"archive raw budget")
    name=ns+"/"+p.relative_to(root).as_posix();source_paths[name]=p;members[name]=dict(bytes=len(b),sha256=sha(b))
 inventory=Path(m["read_only_original_preparation"])/"evidence/SOURCE_TRACKED_MANIFEST.json"
 b=inventory.read_bytes();require(dict(bytes=len(b),sha256=sha(b))==m["source_inventory"],"compiler inventory")
 source_paths["COMPILER_SOURCE_TRACKED_MANIFEST.json"]=inventory
 members["COMPILER_SOURCE_TRACKED_MANIFEST.json"]=dict(bytes=len(b),sha256=sha(b));total+=len(b)
 extra={"ORIGINAL_RUNTIME_RECEIPTS.private.json":js(payload["runtime_receipts"]),"READBACK.private.json":readback_bytes,"COLLECTION_SCRIPT.py":payload["collector_source"].encode()}
 for name,b in extra.items():members[name]=dict(bytes=len(b),sha256=sha(b));total+=len(b)
 require(total<=33554432,"total raw budget")
 pid=get(run/"RUN_INTENT.json")["pid"]
 state=dict(schema="hepta.finite_bulk.frame_private_collection.v1",original_job_id=payload["original_terminal"]["job_id"],
  original_outer_exit_code=0,original_failure_absent=True,original_parent_pid=pid,
  original_pid_number_present_at_collection=(Path("/proc")/str(pid)).exists(),
  original_execution_repeated=False,collector_HIA_calls=0,collector_native_calls=0,
  raw_file_count=len(source_paths),raw_bytes=total,members=members)
 manifest=js(state);archive=out/"FINITE_BULK_FRAME_R1_PRIVATE.zip"
 with archive.open("xb") as rawout:
  with zipfile.ZipFile(rawout,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
   for n,p in sorted(source_paths.items()):
    b=p.read_bytes();require(dict(bytes=len(b),sha256=sha(b))==members[n],"source changed during archive");z.writestr(n,b)
   for n,b in extra.items():z.writestr(n,b)
   z.writestr("EVIDENCE_MANIFEST.private.json",manifest)
  rawout.flush();os.fsync(rawout.fileno())
 for n,p in source_paths.items():require(dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes()))==members[n],"source changed after archive")
 with zipfile.ZipFile(archive) as z:
  require(z.testzip() is None and len(z.namelist())==len(members)+1,"ZIP CRC/count")
  for n,want in members.items():
   b=z.read(n);require(dict(bytes=len(b),sha256=sha(b))==want,"ZIP hash")
  require(z.read("EVIDENCE_MANIFEST.private.json")==manifest,"ZIP manifest")
 result=dict(status="collected_original_full_frame_run",archive=str(archive),archive_bytes=archive.stat().st_size,
  archive_sha256=sha(archive.read_bytes()),members=len(members)+1,member_hashes_verified=len(members),
  raw_file_count=len(source_paths),raw_bytes=total,manifest_sha256=sha(manifest),
  readback=dict(bytes=len(readback_bytes),sha256=sha(readback_bytes),checks=readback["checks"]),
  original_pid_number_present_at_collection=state["original_pid_number_present_at_collection"],
  elapsed_before_collection_result_seconds=time.monotonic()-began,original_run_reexecutions=0,
  collector_native_calls=0,collector_VM_cases=0)
 save(out/"COLLECTION_RESULT.private.json",js(result))
 fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
 print(json.dumps(result,sort_keys=True),flush=True)
except BaseException as error:
 try:save(out/"COLLECTION_FAILURE.private.json",js(dict(status="failed",type=type(error).__name__,message=str(error),checks=checks,original_run_reexecutions=0)))
 except BaseException:pass
 raise
