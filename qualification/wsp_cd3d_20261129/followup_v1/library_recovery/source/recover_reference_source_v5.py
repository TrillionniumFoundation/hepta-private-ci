import hashlib,json,os,re,resource,signal,stat,time,zipfile
signal.alarm(20)
resource.setrlimit(resource.RLIMIT_CPU,(10,10))
resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
from pathlib import Path
ROOT=Path("/home/qq/.local/share/hepta-research/wsp-library-source-cd3d-20261129-attempt4")
EXPECTED="d5a046e04c1cbbcde539250c49c1a5ab83e7d4a325cd18e0c2448c98330d7c0e"
mr=json.loads((ROOT/"MATERIALIZE_RESULT_V4.json").read_text())
assert mr["status"]=="PASS" and mr["archive_identity"]=={"bytes":214990834,"sha256":"4009eb07ca22df1a209cd19393f4bae05c15f873830ad168d67e8ab774131e26"}
archive=ROOT/"Hepta_WSP_Actual_Checkpoint_20261128.zip"
start=time.monotonic()
fd=os.open(archive,os.O_RDONLY|os.O_NOFOLLOW)
before=os.fstat(fd)
assert stat.S_ISREG(before.st_mode) and before.st_size==214990834
records=[];recovered=[];matched_payload=None
with os.fdopen(fd,"rb") as f:
 with zipfile.ZipFile(f,"r") as z:
  infos=z.infolist()
  assert len(infos)==3499
  names=[i.filename for i in infos]
  assert len(set(names))==len(names)
  candidates=[i for i in infos if not i.is_dir() and i.filename.endswith(".py") and "hepta_full_encoder_forward_v1" in i.filename]
  broader=[{"path":i.filename,"bytes":i.file_size} for i in infos if not i.is_dir() and i.filename.endswith(".py") and any(s in i.filename.lower() for s in ("full_encoder","numpy","reference","producer"))]
  manifests=[{"path":i.filename,"bytes":i.file_size} for i in infos if not i.is_dir() and ("hepta_full_encoder_forward_v1" in i.filename or "manifest" in i.filename.lower()) and i.filename.endswith((".json",".txt",".md"))]
  laya_candidates=[{"path":i.filename,"bytes":i.file_size} for i in infos if not i.is_dir() and ("laya" in i.filename.lower() or re.search(r"(^|[/_.-])(671|512|343)([/_.-]|$)",i.filename))]
  adapter_candidates=[{"path":i.filename,"bytes":i.file_size} for i in infos if not i.is_dir() and (i.file_size==9572 or (i.filename.endswith(".safetensors") and i.file_size<=65536))]
  top_manifests=[{"path":i.filename,"bytes":i.file_size} for i in infos if not i.is_dir() and "manifest" in i.filename.lower() and i.filename.count("/")<=2]
  assert len(candidates)<=64 and sum(i.file_size for i in candidates)<=8*1024*1024
  for i in candidates:
   assert 0<=i.file_size<=1024*1024 and not (i.flag_bits&1)
   assert not stat.S_ISLNK(i.external_attr >> 16)
   payload=z.read(i)
   digest=hashlib.sha256(payload).hexdigest()
   rec={"member":i.filename,"bytes":len(payload),"sha256":digest}
   records.append(rec)
   if digest==EXPECTED:
    matched_payload=payload
    recovered.append(rec)
  after=os.fstat(f.fileno())
  assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
if recovered:
 target=ROOT/"recovered_full_encoder_reference_d5a046.py"
 with open(target,"xb") as out:out.write(matched_payload)
 os.chmod(target,0o600)
 for rec in recovered:rec["recovered_path"]=str(target)
result={"status":"FOUND_EXACT_SOURCE" if recovered else "NO_EXACT_SOURCE_IN_FIRST_BOUNDED_SCOPE","archive":mr["archive_identity"],"archive_members":len(infos),"prior_manifest_count_claim":3498,"prior_v4_failed_before_member_payload_read":True,"scope":"all .py members with hepta_full_encoder_forward_v1 in name","source_candidates_hashed":records,"recovered":recovered,"broader_source_candidates":broader[:96],"broader_source_candidate_count":len(broader),"manifest_candidates":manifests[:96],"manifest_candidate_count":len(manifests),"elapsed_seconds":time.monotonic()-start,"model_execution":0,"arrays_decoded":0,"forward":0,"training":0,"archive_extracted":False,"laya671_metadata_candidates":laya_candidates[:128],"laya671_metadata_candidate_count":len(laya_candidates),"small_adapter_metadata_candidates":adapter_candidates[:128],"small_adapter_metadata_candidate_count":len(adapter_candidates),"top_level_manifest_candidates":top_manifests[:32]}
with open(ROOT/"REFERENCE_SOURCE_RECOVERY_RESULT_V5.json","x",encoding="utf-8") as f:json.dump(result,f,indent=2,sort_keys=True);f.write("\n")
print(json.dumps(result,sort_keys=True))
