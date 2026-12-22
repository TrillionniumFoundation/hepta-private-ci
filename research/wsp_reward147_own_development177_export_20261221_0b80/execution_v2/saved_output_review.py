"""Read-only verification of completed export outputs; no model, DP or solver."""
from pathlib import Path
import collections,hashlib,json,os,resource,signal,sys,time,zlib
ROOT=Path("/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1")
OUT=ROOT/"export_once"
wall=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(10,11))
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(256*1024,256*1024))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
os.umask(0o077)
signal.alarm(15)
assert os.getpriority(os.PRIO_PROCESS,0)>=15
review=ROOT/"saved_output_review_v1"
review.mkdir(mode=0o700,exist_ok=False)
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def save(n,x):
 b=(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 assert len(b)<=256*1024
 with (review/n).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
save("START.json",dict(scope="saved-export-only, no scientific recomputation",single_CPU=sorted(os.sched_getaffinity(0))))
manifest_raw=(OUT/"OUTPUT_MANIFEST.json").read_bytes()
assert pin(manifest_raw)==dict(bytes=96498,sha256="7fa5bc6ef1fde7390510a49777c67382e48e9a5e5d93cc5d693ecbe3d1012c26")
manifest=json.loads(manifest_raw)
names=set()
bytes_total=0
for e in manifest:
 name=e["name"];p=Path(name)
 assert not p.is_absolute() and ".." not in p.parts and name not in names
 names.add(name)
 f=OUT/name
 assert f.is_file() and not f.is_symlink() and f.stat().st_nlink==1
 b=f.read_bytes();assert pin(b)=={k:e[k] for k in ("bytes","sha256")}
 bytes_total+=len(b)
actual={p.relative_to(OUT).as_posix() for p in OUT.rglob("*") if p.is_file()}
assert actual==names|{"OUTPUT_MANIFEST.json"}
index_raw=(OUT/"CASE_INDEX.json").read_bytes()
assert pin(index_raw)==dict(bytes=24963,sha256="f2ff30585139283f3ae98fb0e1180ac0fc0000a787eb4ac0ea37c4855e58bc44")
index=json.loads(index_raw);assert len(index)==177
hist=collections.Counter();zero=0;rows=0;states=0;per=[]
case_ids=set()
for i,e in enumerate(index):
 assert e["name"]==f"development_{i:03d}/OWN_SAFE_INPUTS.json.gz"
 assert e in manifest
 raw=(OUT/e["name"]).read_bytes();d=zlib.decompressobj(16+zlib.MAX_WBITS)
 b=d.decompress(raw,16*1024**2+1)
 assert len(b)<=16*1024**2 and d.eof and not d.unconsumed_tail and not d.unused_data
 c=json.loads(b);assert c["ordinal"]==i and c["output_name"]==f"development_{i:03d}" and c["group"]=="development177"
 assert c["case_id"] not in case_ids;case_ids.add(c["case_id"])
 assert c["all_parent_anchors_exact"] and c["all_zero_deltas_feasible"]
 assert not c["actual_new_head_or_winner_checked"] and not c["new_policy_evaluation_or_DP"]
 n=c["states"];states+=n
 assert all(len(c[k])==n for k in ("masks","canonical_parent_values","own_posterior_exact","normalized_own_edges","raw_row_mass_sums","canonical_parent_Q","canonical_advantage"))
 z=0;h=collections.Counter()
 for r in c["safe_halfspaces"]:
  a0=r["anchor"];a=r["unsafe_action"];assert a!=a0
  expected=[]
  if 1<=a0<=3:expected.append([a0-1,1])
  if 1<=a<=3:expected.append([a-1,-1])
  assert r["blocks"]==expected
  assert len({x[0] for x in expected})==len(expected)
  h[str(len(expected))]+=1
  if not expected:z+=1
 hist.update(h);zero+=z;rows+=len(c["safe_halfspaces"])
 per.append(dict(ordinal=i,case_id=c["case_id"],states=n,constraint_rows=len(c["safe_halfspaces"]),zero_norm_rows=z,block_count_histogram=dict(h),saved_input=pin(raw)))
assert states==76984 and rows==179890
result=dict(complete=True,output_manifest=pin(manifest_raw),case_index=pin(index_raw),
 verified_output_files=len(manifest)+1,verified_output_bytes=bytes_total+len(manifest_raw),
 cases=177,states=states,constraint_rows=rows,zero_norm_rows=zero,
 nonzero_norm_rows=rows-zero,block_count_histogram=dict(hist),
 zero_norm_reason="phi bias is exactly one; distinct nonempty head blocks cannot cancel; exactly empty blocks have zero normal",
 per_case=per,Actor=0,head_forward=0,DP=0,LP=0,new_candidate=0,source_output_data_unchanged=True,
 CPU_before_result=time.process_time(),wall_before_result=time.monotonic()-wall)
result_pin=save("RESULT.json",result)
print(json.dumps(dict(complete=True,result=result_pin,cases=177,states=states,constraint_rows=rows,zero_norm_rows=zero,nonzero_norm_rows=rows-zero,block_count_histogram=dict(hist),verified_output_files=len(manifest)+1,verified_output_bytes=bytes_total+len(manifest_raw),CPU_after_fsync=time.process_time(),wall_after_fsync=time.monotonic()-wall)),flush=True)
signal.alarm(0)
