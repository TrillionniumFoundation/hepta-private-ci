import hashlib,io,json,lzma,os,stat,sys,tarfile,time
from pathlib import Path
d=json.load(sys.stdin);start=time.perf_counter_ns();cpu=time.process_time_ns();out=Path(d["output"]);out.mkdir(exist_ok=False)
def ident(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(root,name,pin):
 p=Path(root)/name;a=p.lstat()
 assert p.resolve(strict=True)==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=2*1024*1024
 raw=p.read_bytes();b=p.lstat()
 assert all(getattr(a,k)==getattr(b,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns"))
 assert ident(raw)==pin
 return raw
def put(name,raw):
 assert len(raw)<=512000
 with (out/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return ident(raw)
def js(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
science={n:read(d["science_root"],n,pin) for n,pin in d["science"].items()}
aggregate={n:read(d["aggregate_root"],n,pin) for n,pin in d["aggregate"].items()}
assert len(science)==15 and len(aggregate)==5 and sum(map(len,science.values()))+sum(map(len,aggregate.values()))<10*1024*1024
groups={"CORE_COMMON.tar.xz":{n:b for n,b in science.items() if not any(n.startswith("science/"+str(s)+"/") for s in (7103,8207,9301))},"ROOT_AGGREGATION.tar.xz":aggregate}
for seed in (7103,8207,9301):groups["CORE_SEED_"+str(seed)+".tar.xz"]={n:b for n,b in science.items() if n.startswith("science/"+str(seed)+"/")}
inventory={};readbacks={}
for name,members in groups.items():
 buffer=io.BytesIO()
 with tarfile.open(fileobj=buffer,mode="w",format=tarfile.USTAR_FORMAT) as tar:
  for path,raw in sorted(members.items()):
   row=tarfile.TarInfo(path);row.size=len(raw);row.mode=0o600;row.mtime=0
   tar.addfile(row,io.BytesIO(raw))
 raw=lzma.compress(buffer.getvalue(),preset=3);inventory[name]=put(name,raw)
 with tarfile.open(fileobj=io.BytesIO(raw),mode="r:xz") as tar:
  rows=tar.getmembers();assert len(rows)==len(members) and all(v.isfile() for v in rows)
  actual={v.name:tar.extractfile(v).read(v.size+1) for v in rows}
  assert actual==members
 readbacks[name]={"archive":inventory[name],"members":{n:ident(b) for n,b in members.items()},"complete_content_readback_equal":True}
sr=json.loads(science["science/RESULT.json"]);dr=json.loads(science["science/DRIVER_RESULT.json"]);outer=json.loads(science["RESULT.json"]);ar=json.loads(aggregate["RESULT.json"])
def scalar_tree(value,depth=0):
 if depth>3:return None
 if isinstance(value,dict):
  return {k:scalar_tree(v,depth+1) for k,v in value.items() if not isinstance(v,(list,dict)) or any(w in k.lower() for w in ("cost","tim","cpu","resource","work","counter","elapsed"))}
 return value if value is None or isinstance(value,(str,int,float,bool)) else None
summary={"scope":"Full saved results and CE streams, with complete 401-file producer inventory; original large NPZ/traces remain at source and are not in these five archives","source_science_root":d["science_root"],"source_aggregate_root":d["aggregate_root"],"producer_source_publication":"dc8800f76bb1dc647f7d825b28bc947e488e0394","aggregate_source_publication":d["aggregate_publication"],"domain":"fixed_external_distribution_retest","real_holdout_qualified":False,"root_summary":ar["analysis"]["summaries"],"science_scalars":scalar_tree(sr),"driver_scalars":scalar_tree(dr),"outer_scalars":scalar_tree(outer),"science_top_keys":list(sr),"driver_top_keys":list(dr),"aggregate_cpu_ns":ar["cpu_before_seal_ns"],"aggregate_wall_ns":ar["wall_before_seal_ns"],"new_model_calls":0}
inventory["SUMMARY.json"]=put("SUMMARY.json",js(summary))
inventory["RAW_IDENTITIES.json"]=put("RAW_IDENTITIES.json",js({"science":d["science"],"aggregate":d["aggregate"]}))
inventory["ARCHIVE_READBACK.json"]=put("ARCHIVE_READBACK.json",js(readbacks))
inventory["ACTUAL_EXECUTION.json"]=put("ACTUAL_EXECUTION.json",js(d["actual"]))
inventory["package_saved_usps.py"]=put("package_saved_usps.py",d["source_code"].encode())
for n,pin in d["science"].items():assert read(d["science_root"],n,pin)==science[n]
for n,pin in d["aggregate"].items():assert read(d["aggregate_root"],n,pin)==aggregate[n]
inventory["PACKAGING.json"]=put("PACKAGING.json",js({"science_original_files":15,"aggregate_original_files":5,"source_bytes":sum(map(len,science.values()))+sum(map(len,aggregate.values())),"archive_count":5,"all_originals_unchanged":True,"all_archive_members_full_readback":True,"new_models":0,"new_interval_computations":0,"wall_before_record_ns":time.perf_counter_ns()-start,"cpu_before_record_ns":time.process_time_ns()-cpu}))
manifest=put("MANIFEST.json",js(inventory))
print(json.dumps({"passed":True,"files":inventory,"manifest":manifest,"new_models":0},sort_keys=True),flush=True)
