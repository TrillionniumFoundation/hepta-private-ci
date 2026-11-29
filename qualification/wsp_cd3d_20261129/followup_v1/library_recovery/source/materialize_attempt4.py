import hashlib,json,os,resource,signal,stat,subprocess,time
from pathlib import Path
ROOT=Path("/home/qq/.local/share/hepta-research/wsp-library-source-cd3d-20261129-attempt4")
EXPECTED="4009eb07ca22df1a209cd19393f4bae05c15f873830ad168d67e8ab774131e26"
LIBRARY="libfile_fde3_f-3a139de0171c8191b325802f7c17f4e8_2a707b49f4e88191b36ca8a6f555e3a2"
DEST=ROOT/"Hepta_WSP_Actual_Checkpoint_20261128.zip"
def ident(path):
 h=hashlib.sha256()
 with open(path,"rb") as f:
  while True:
   b=f.read(1024*1024)
   if not b:break
   h.update(b)
 s=os.stat(path,follow_symlinks=False)
 return {"bytes":s.st_size,"sha256":h.hexdigest()}
assert not DEST.exists()
for name,size,digest in [
 ("library_file_transfer.py",22262,"beea79b7ae838ff9b9a190121c17d912fd31a1ef44463d8ee64546f5ee273e1c"),
 ("library_hosted_apps.py",15081,"147358d64f2d2c3da4cb48189b2f4090de2a424ed3694e27952803383d2e17e6"),
 ("transfer-v3-attempt4.private.json",973,"d120ba8579b9f1ebbc1c8072e2aee1ede0cb591d90f7b02134b519a82d6cb44d")]:
 assert ident(ROOT/name)=={"bytes":size,"sha256":digest}
 s=os.lstat(ROOT/name)
 assert stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid()
transfer_bytes=(ROOT/"transfer-v3-attempt4.private.json").read_bytes()
transfer=json.loads(transfer_bytes)
assert transfer["file_id"]=="file_000000000c6881f6b0e4ee8db818bac3"
assert transfer["library_file_id"]==LIBRARY and transfer["size_bytes"]==214990834 and str(transfer["current_version_number"])=="3"
assert transfer.get("download_url") and not transfer.get("workspace_path")
claim={"purpose":"exact retained Library V3 source recovery","version":3,"expected_bytes":214990834,"expected_sha256":EXPECTED,"model_execution":0,"training":0,"helper_invocations":1,"wall_seconds":1800,"attempt":4,"prior_attempts":"KNOWN_FAILED_TIMEOUT_AND_REAPED_V1_V2_V3_ROG_CHANGED_TO_AI395","prior_partial_bytes":[195035136,119799808,93323264]}
with open(ROOT/"MATERIALIZE_CLAIM_V4.json","x",encoding="utf-8") as f:json.dump(claim,f,indent=2,sort_keys=True);f.write("\n")
def limits():
 os.umask(0o077)
 resource.setrlimit(resource.RLIMIT_CPU,(90,90))
 resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
 resource.setrlimit(resource.RLIMIT_FSIZE,(240*1024*1024,240*1024*1024))
 resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
started=time.monotonic()
out=ROOT/"MATERIALIZE_STDOUT_V4.txt";err=ROOT/"MATERIALIZE_STDERR_V4.txt"
timed_out=False
with open(out,"xb") as stdout,open(err,"xb") as stderr:
 p=subprocess.Popen(["/usr/bin/python3",str(ROOT/"library_file_transfer.py"),"materialize",str(DEST),"--expected-sha256",EXPECTED],stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=limits)
 try:p.communicate(input=transfer_bytes,timeout=1800)
 except subprocess.TimeoutExpired:
  timed_out=True
  os.killpg(p.pid,signal.SIGTERM)
  try:p.communicate(timeout=5)
  except subprocess.TimeoutExpired:
   os.killpg(p.pid,signal.SIGKILL)
   p.communicate(timeout=5)
result={"host":"ai395","attempt":4,"helper_reaped":p.returncode is not None,"status":"FAILED","helper_exit_code":p.returncode,"timed_out":timed_out,"elapsed_seconds":time.monotonic()-started,"source_version":3,"source_file_id":transfer["file_id"],"library_file_id":LIBRARY,"destination":str(DEST),"stdout":ident(out),"stderr":ident(err),"model_execution":0,"training":0,"arrays_decoded":0}
if p.returncode==0 and not timed_out:
 s=os.lstat(DEST)
 assert stat.S_ISREG(s.st_mode) and not stat.S_ISLNK(s.st_mode)
 result["archive_identity"]=ident(DEST)
 result["library_id_xattr_matches"]=os.getxattr(DEST,"user.library-file-id").decode()==LIBRARY
 if result["archive_identity"]=={"bytes":214990834,"sha256":EXPECTED} and result["library_id_xattr_matches"]:
  result["status"]="PASS"
with open(ROOT/"MATERIALIZE_RESULT_V4.json","x",encoding="utf-8") as f:json.dump(result,f,indent=2,sort_keys=True);f.write("\n")
print(json.dumps(result,sort_keys=True))
raise SystemExit(0 if result["status"]=="PASS" else 1)
