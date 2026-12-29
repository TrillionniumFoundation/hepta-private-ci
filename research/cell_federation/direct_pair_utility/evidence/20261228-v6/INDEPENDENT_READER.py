import gzip,hashlib,json,os,pathlib,stat,subprocess,tarfile,time
R=pathlib.Path("/Users/qianqi/hepta-f83-continuation-20261227")
O=R/"direct-independent-delivery-check-v1";O.mkdir(exist_ok=False);started=time.time_ns()
def sha(b):return hashlib.sha256(b).hexdigest()
def raw(path,expected=None,size=None):
 p=pathlib.Path(path);a=p.lstat();assert stat.S_ISREG(a.st_mode) and a.st_nlink==1,str(p)
 b=p.read_bytes();z=p.lstat()
 assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 if expected:assert sha(b)==expected,str(p)
 if size is not None:assert len(b)==size,str(p)
 return b
def save(name,value):
 with (O/name).open("x") as f:json.dump(value,f,indent=2,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
def check_tar(archive,expected,manifest,rows_key,name_key,path_key,count):
 b=raw(archive,expected);rows=manifest[rows_key];assert len(rows)==count
 records={r[name_key]:r for r in rows};assert len(records)==len(rows)
 for n in records:
  p=pathlib.PurePosixPath(n);assert not p.is_absolute() and ".." not in p.parts and str(p)==n
 total=0;seen=set()
 with tarfile.open(archive,"r:gz") as t:
  for member in t:
   assert member.isfile() and member.name in records and member.name not in seen,member.name
   seen.add(member.name);r=records[member.name];data=t.extractfile(member).read()
   assert len(data)==r["bytes"]==member.size and sha(data)==r["sha256"]
   assert data==raw(r[path_key],r["sha256"],r["bytes"]);total+=len(data)
 assert seen==set(records)
 return {"archive":str(archive),"bytes":len(b),"sha256":expected,"member_count":len(seen),"original_bytes":total,"all_original_bytes_equal":True}
archives=[]
for v,expected,count in [
 ("v3","b506795b43b9fa78fa98801414f496b4c0e2352b7c0797d225c827a024f5041c",3921),
 ("v5","6e49b46d53355bae96716645819631e4e5d8d3614b9972dc318b48870a7fe8c3",443),
 ("v6","99ad0548a6d7595dc7bcba9127849eb441219508d63645334129c7efe6bf8deb",289)]:
 d=R/f"direct-pair-evidence/{v}-original-seal";m=json.loads(raw(d/"ORIGINAL_MANIFEST.json"))
 archives.append(check_tar(d/f"DIRECT_PAIR_{v.upper()}_ORIGINALS.tar.gz",expected,m,"files","member","path",count))
 save("ARCHIVE_PREFIX_"+v+".json",archives)
d=R/"direct-pair-delivery-v2"
compressed=raw(d/"SUPPLEMENT_ORIGINAL_MANIFEST.json.gz","0de35f8e67e14f0295e060120037f0cf500740d6c8c71ded9564da87a216b463",167987)
smraw=gzip.decompress(compressed);assert sha(smraw)=="2253f47814fade8501879ba4afa8a8a3d2401e074bd419d4f953072dd7596513"
sm=json.loads(smraw)
archives.append(check_tar(d/"DIRECT_PAIR_SOURCE_STYLE_AND_COMMIT_ORIGINALS.tar.gz","c5acb89cf3df0d7aa7376a67375108ee09aed20983e6586ec8b94123cf9eec6d",sm,"members","name","original",3995))
save("ARCHIVES.json",archives)
w=R/"work-direct-pair";git=lambda *a:subprocess.check_output(["git",*a],cwd=w,timeout=60)
assert git("rev-parse","HEAD").decode().strip()=="56ccc49c1ac10cff0a28dc45923754bc88f9ac84"
idx=json.loads(raw(d/"DELIVERY_INDEX.json","c9802f7b892435c2c80c19dbc0dfc3891aa5e2ddac23cc2f2562fe86a88c306a",5376))
relative="research/cell_federation/direct_pair_utility/evidence/20261228-v6/"
for row in idx["payloads"]:
 b=raw(row["path"],row["sha256"],row["bytes"]);assert b==raw(w/relative/row["filename"])
 assert b==git("show","HEAD:"+relative+row["filename"])
ib=raw(d/"DELIVERY_INDEX.json");assert ib==git("show","HEAD:"+relative+"DELIVERY_INDEX.json")
mapping=json.loads(raw(R/"direct-pair-evidence/source-commits-v2/SOURCE_COMMITS.json","a44d5bb5a452252bef6121355a6c52504ea26e015e8e933ca4787f99ee7f6f29",105542))
assert len(mapping["commits"])==29 and len(mapping["final_source_files"])==39
prior=mapping["initial_head"]
for row in mapping["commits"]:
 commit=row["commit"]
 assert row["parent"]==prior and git("rev-parse",commit+"^").decode().strip()==prior
 assert git("rev-parse",commit+"^{tree}").decode().strip()==row["after_tree"]
 assert row["command"]["exit_code"]==0 and row["changed_lines"]<=(800 if row["ordinal"]>=26 else 500)
 for item in row["source_mapping"]:
  b=git("show",commit+":"+item["path"]);expected=item["after"]
  assert len(b)==expected["bytes"] and sha(b)==expected["sha256"]
  assert b==raw(item["retained_original"],expected["sha256"],expected["bytes"])
 prior=commit
assert prior==mapping["final_head"]
for row in mapping["final_source_files"]:
 b=raw(w/row["path"],row["sha256"],row["bytes"]);assert b==git("show","HEAD:"+row["path"])
missing=R/"direct-pair-evidence/controls-v6/test_D08_missing_wait4_is_not_complete_cost/case/host-archive/command-0003/owned"
assert not (missing/"wait4.json").exists() and not (missing/"wait4.complete").exists()
cost=json.loads(raw(R/"direct-pair-evidence/v6-readback/D08_CLAIM_COST_READBACK.json","7cc34a3ef70a552d5102bbe491ee19b7c998e799512e3ca12aaf3ba1f2130dd1",5476))
assert cost["old_unknown_tail_retained"] is True and cost["production_reward_authorized"] is False
assert cost["actual_inventory"]["arm_starts"]=={"Parent":1,"Candidate":0} and cost["actual_inventory"]["observer_attempts"]==0
assert cost["in_run_before_after_claim_and_original_assertions"]["new_owned_processes"]==0
assert cost["actual_recovery_cost"]["phase_complete"] is False
save("READBACK.json",{"accepted":True,"archives":archives,"normal_source_commits":29,"final_source_files":39,"evidence_git_files":9,
 "source_head":mapping["final_head"],"evidence_head":"56ccc49c1ac10cff0a28dc45923754bc88f9ac84",
 "original_v3_error_and_v5_failure_retained":True,"d08_missing_wait4_still_missing":True,"d08_unknown_tail_retained":True,
 "all_registered_gates_passed":False,"production_reward_authorized":False,"no_reexecution":True,
 "started_unix_ns":started,"finished_unix_ns":time.time_ns()})
print(json.dumps({"accepted":True,"archive_members":sum(x["member_count"] for x in archives),"source_commits":29,"output":str(O)}))
