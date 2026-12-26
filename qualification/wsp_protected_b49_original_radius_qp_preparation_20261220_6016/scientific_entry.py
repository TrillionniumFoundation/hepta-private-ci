"""Venue-neutral entry for the single admitted protected2271 planning problem."""
import hashlib,json,os,runpy,sys,time,traceback,zipfile
from pathlib import Path
sys.dont_write_bytecode=True
KEY="wsp601614-belief49-protected2271-qp-20261220-v1"
PROTOCOL_SHA="d767e0ab94de7a0e06bc4bcdc0456f8daa336d7c6bf0165ab42e343691de58cb"
WORKER_SHA="bea5ce74f93b5bc0d3950c70aaa20565bfe6d89d36e7dab65c434623a9643161"
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
 original=Path.cwd().resolve();root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
 protocol=root/"PROTOCOL_FROZEN.json";worker=root/"protected_b49_qp.py"
 need(sha(protocol.read_bytes())==PROTOCOL_SHA and sha(worker.read_bytes())==WORKER_SHA,"frozen entry inputs")
 for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):os.environ[k]="1"
 out=original/KEY;out.mkdir(mode=0o700,exist_ok=False)
 science=out/"scientific";science.mkdir(mode=0o700)
 code=2;error=None;result=None;archive=None;start=time.monotonic()
 try:
  os.chdir(science);sys.argv=[str(worker),str(protocol),PROTOCOL_SHA]
  try:runpy.run_path(str(worker),run_name="__main__")
  except SystemExit as ex:code=0 if ex.code is None else int(ex.code)
  else:code=0
 except BaseException as ex:
  error={"type":type(ex).__name__,"message":str(ex),"traceback":traceback.format_exc()}
 finally:os.chdir(original)
 try:
  r=science/"RESULT.json"
  if r.is_file():
   need(r.stat().st_size<=131072,"bounded scientific result")
   result=json.loads(r.read_bytes());need(result["scientific_key"]==KEY,"original scientific identity")
  members={}
  for p in sorted(science.iterdir()):
   need(p.is_file() and not p.is_symlink() and p.stat().st_size<=4194304,"regular bounded output")
   members["scientific/"+p.name]=p.read_bytes()
  need(len(members)<=32 and sum(map(len,members.values()))<=8388608,"complete bounded output set")
  manifest=[{"path":n,"bytes":len(b),"sha256":sha(b)} for n,b in sorted(members.items())]
  members["ARCHIVE_MANIFEST.json"]=(json.dumps(manifest,sort_keys=True,separators=(",",":"))+"\n").encode()
  zpath=out/"OUTPUTS.zip"
  with zipfile.ZipFile(zpath,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
   for name,b in sorted(members.items()):z.writestr(name,b)
  need(zpath.stat().st_size<=4194304,"standard private output file cap")
  with zipfile.ZipFile(zpath) as z:
   need(set(z.namelist())==set(members),"all output members")
   for name,b in members.items():need(z.read(name)==b,"archive original member bytes")
  archive={"path":"OUTPUTS.zip","bytes":zpath.stat().st_size,"sha256":sha(zpath.read_bytes()),"members":len(members),"all_actual_output_bytes_verified":True}
 except BaseException as ex:
  error={"original":error,"retention":{"type":type(ex).__name__,"message":str(ex),"traceback":traceback.format_exc()}}
 completed=bool(code==0 and error is None and result and result.get("scientific_completed") is True and archive)
 record={"schema":"hepta.protected2271-qp-entry-result.v1","scientific_key":KEY,"scientific_completed":completed,
 "worker_exit_code":code,"scientific_status":None if result is None else result.get("status"),
 "ideal_protected2271_candidate_verified":bool(completed and result.get("ideal_protected2271_R4_eta_feasibility_verified")),
 "output_archive":archive,"entry_wall_seconds":time.monotonic()-start,"error":error,"automatic_retry":False,
 "actual_head_or_NDU_qualification":False,"deployment_eligible":False}
 data=(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode();need(len(data)<=65536,"bounded entry receipt")
 with (out/"ENTRY_RESULT.json").open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
 print(data.decode(),end="",flush=True)
 return 0 if completed else 2
if __name__=="__main__":sys.exit(main())
