"""One normal private-input child; only the frozen worker may perform the declared science."""
import hashlib,json,os,resource,runpy,sys,time,traceback,zipfile
from pathlib import Path
sys.dont_write_bytecode=True
ENTRY_WALL0=time.monotonic()
KEY="wsp601614-protected2271-adam-b49-20261220-v1"
WORKER_SHA="923d0484b2de14205d50b8d443edd3f609c42c0a18239e2df8433e931afea669"
PROTOCOL_SHA="52b11cd3c961a3da2c2acf40e666dc81b236dd4098a063a78163883f49265ac4"
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
 os.environ[key]="1"
root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
attestation=json.loads(Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).read_bytes())
if attestation["router_binding"]["task_id"]!=KEY:raise ValueError("original task identity required")
worker=root/"train_b49_adam.py";protocol=root/"PROTOCOL_FROZEN.json"
if hashlib.sha256(worker.read_bytes()).hexdigest()!=WORKER_SHA or hashlib.sha256(protocol.read_bytes()).hexdigest()!=PROTOCOL_SHA:
 raise ValueError("frozen worker/protocol bytes required")
work=Path.cwd().resolve();out=work/"scientific";out.mkdir(mode=0o700,exist_ok=False);code=2;error=None
try:
 os.chdir(out);sys.argv=[str(worker),str(protocol),PROTOCOL_SHA]
 runpy.run_path(str(worker),run_name="__main__");code=0
except SystemExit as exc:
 code=exc.code if type(exc.code) is int else 2
except BaseException as exc:
 error=type(exc).__name__;traceback.print_exc();code=2
finally:
 os.chdir(work)
 files=sorted(out.iterdir())
 if len(files)>64 or any(not p.is_file() or p.is_symlink() or p.stat().st_size>4194304 for p in files):
  raise ValueError("bounded regular scientific outputs required")
 if sum(p.stat().st_size for p in files)>8388608:raise ValueError("total scientific output cap")
 with zipfile.ZipFile(work/"SCIENTIFIC_OUTPUTS.zip","x",compression=zipfile.ZIP_DEFLATED) as archive:
  for path in files:archive.write(path,"scientific/"+path.name)
 archive_raw=(work/"SCIENTIFIC_OUTPUTS.zip").read_bytes()
 if len(archive_raw)>4194304:raise ValueError("compressed output file cap")
 usage=resource.getrusage(resource.RUSAGE_SELF)
 receipt={"schema":"hepta.protected2271-adam-entry-receipt.v1","scientific_key":KEY,
  "worker_sha256":WORKER_SHA,"protocol_sha256":PROTOCOL_SHA,"worker_returncode":code,"entry_error_type":error,
  "scientific_files":len(files),"output_archive_bytes":len(archive_raw),
  "output_archive_sha256":hashlib.sha256(archive_raw).hexdigest(),"worker_result_available":(out/"RESULT.json").is_file(),
  "process_cpu_user_seconds":usage.ru_utime,"process_cpu_system_seconds":usage.ru_stime,
  "process_cpu_total_seconds_before_final_receipt":usage.ru_utime+usage.ru_stime,
  "process_maxrss_KiB":usage.ru_maxrss,"entry_wall_seconds_excluding_initial_imports":time.monotonic()-ENTRY_WALL0,
  "parent_kernel_or_controller_CPU_included":False,"candidate_adoption_claimed_by_entry":False,"automatic_retry":False}
 with (work/"ENTRY_RECEIPT.json").open("x") as f:json.dump(receipt,f,sort_keys=True,separators=(",",":"));f.write("\n");f.flush();os.fsync(f.fileno())
 print(json.dumps(receipt,sort_keys=True),flush=True)
sys.exit(code)
