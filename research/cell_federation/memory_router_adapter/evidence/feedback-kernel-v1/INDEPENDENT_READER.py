import hashlib,json,os,pathlib,stat,time,zipfile
R=pathlib.Path("/Users/qianqi/hepta-f83-continuation-20261227");D=R/"hcsn-runs/memory-feedback-kernel-seal-v1"
O=R/"feedback-kernel-independent-delivery-check-v1";O.mkdir(exist_ok=False);started=time.time_ns()
def sha(b):return hashlib.sha256(b).hexdigest()
def read(path,expected=None,size=None):
 p=pathlib.Path(path);a=p.lstat();assert stat.S_ISREG(a.st_mode) and a.st_nlink==1,str(p)
 b=p.read_bytes();z=p.lstat()
 assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 if expected:assert sha(b)==expected,str(p)
 if size is not None:assert len(b)==size,str(p)
 return b
def save(name,value):
 with (O/name).open("x") as f:json.dump(value,f,indent=2,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
mraw=read(D/"ARCHIVE_MANIFEST.json","f92a18786a0f72cb8a5bc8c14aee46c8ccb1a02cc4864aa4ebacb3193f870313",77565)
manifest=json.loads(mraw);rows={r["path"]:r for r in manifest["members"]};assert len(rows)==226
b=read(D/"EVIDENCE.zip","e56a4860396eeecd734c4a9182ba8fa6e0c9e507fdf28cf2a26db690ec3ef425",11033001)
total=0
with zipfile.ZipFile(D/"EVIDENCE.zip") as z:
 names=z.namelist();assert len(names)==len(set(names))==227 and set(names)==set(rows)|{"ARCHIVE_MANIFEST.json"}
 assert z.read("ARCHIVE_MANIFEST.json")==mraw
 for name,row in rows.items():
  p=pathlib.PurePosixPath(name);assert not p.is_absolute() and ".." not in p.parts and str(p)==name
  member=z.read(name);assert len(member)==row["bytes"] and sha(member)==row["sha256"]
  assert member==read(row["original_path"],row["sha256"],row["bytes"]);total+=len(member)
summary=json.loads(read(D/"RESULT_SUMMARY.json","14eaeff19d4dbed6b7e9ac498acc401623923ebe94741e5c81da447318f766d3",15283))
assert summary["status"]=="passed" and len(summary["cases"])==8 and all(c["passed"] for c in summary["cases"])
assert summary["actual_readouts"]==8 and summary["new_host_cell_or_hia_calls"]==0 and summary["semantic_utility_measured"] is False
for api in ("artifact_from_bytes","port_from_bytes","raw_predict_q12"):
 assert summary["actual_counts"][api]=={"requests":8,"returns":8,"successes":8}
result={"accepted":True,"archive_bytes":len(b),"archive_sha256":sha(b),"member_count":227,"payload_count":226,"payload_bytes":total,
 "eight_registered_cases_passed":True,"actual_raw_predictions":8,"actual_outer_api_requests":24,"host_cell_calls":0,"hia_calls":0,
 "all_archive_members_equal_originals":True,"no_reexecution":True,"started_unix_ns":started,"finished_unix_ns":time.time_ns()}
save("READBACK.json",result);print(json.dumps(result))
