"""Normal private-input entry template. No dispatch until final protocol binding.
The official process runner supplies the fixed resource envelope before import.
SUPERVISOR_RESULT is a same-process entry receipt, not a separate watchdog.
"""
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile
from io import BytesIO

sys.dont_write_bytecode=True
KEY="wsp601614-q147-native-final-rn32-original46686-20261220-v1"
PROTOCOL_SHA256="c5072471d25e1006b4d51cc0daee7caeb99f53dd3b8390132b1f9bc6698a38fd"
START_WALL=time.monotonic()

def need(ok,message):
 if not ok:raise ValueError(message)

def pin(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def encode(value):
 return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def write(path,raw):
 need(len(raw)<=4<<20,"official per-file size bound")
 with path.open("xb") as stream:
  stream.write(raw);stream.flush();os.fsync(stream.fileno())

def main():
 need(len(PROTOCOL_SHA256)==64 and all(c in "0123456789abcdef" for c in PROTOCOL_SHA256),
      "unbound template cannot create an execution")
 output=Path.cwd()/KEY
 output.mkdir()
 science=output/"scientific";science.mkdir()
 source=output/"source";source.mkdir()
 stage="entry_started";code=2;worker=None;actual=None;raw_protocol=None
 result={"scientific_key":KEY,"scientific_completed":False,
         "worker_import_started":False,"automatic_retry":False,
         "same_process_entry_receipt_not_an_independent_watchdog":True}
 try:
  root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
  stage="protocol_input_source_binding"
  raw_protocol=(root/"PROTOCOL_FROZEN.json").read_bytes()
  need(hashlib.sha256(raw_protocol).hexdigest()==PROTOCOL_SHA256,"frozen protocol")
  protocol=json.loads(raw_protocol)
  need(protocol["scientific_key"]==KEY and protocol["draft_not_runnable"] is False,
       "final protocol, not this source-only template")
  names={item["name"] for item in protocol["data_inputs"]}
  need(len(names)==8,"all eight immutable shared files")
  evidence=protocol["endpoint_evidence_input"]
  need(evidence["name"]=="ENDPOINT_EVIDENCE.zip","separate pinned final endpoint evidence")
  names.add(evidence["name"])
  names.update(("SOURCE_BUNDLE.zip","PROTOCOL_FROZEN.json"))
  need({p.name for p in root.iterdir()}==names,"exact eleven normal private inputs")
  for item in protocol["data_inputs"]+[evidence]:
   p=root/item["name"]
   need(p.name==item["name"] and p.is_file() and not p.is_symlink(),"regular input leaf")
   need(pin(p.read_bytes())=={k:item[k] for k in ("bytes","sha256")},"complete input SHA")
  need(len(names)==11 and sum((root/name).stat().st_size for name in names)==protocol["actual_private_input_bytes"]
       and protocol["actual_private_input_bytes"]<=8<<20
       and all((root/name).stat().st_size<=4<<20 for name in names),"normal actual input caps")
  bundle=root/"SOURCE_BUNDLE.zip"
  need(bundle.is_file() and not bundle.is_symlink()
       and pin(bundle.read_bytes())==protocol["source_bundle"],"complete source bundle")
  with zipfile.ZipFile(bundle) as archive:
   files=protocol["source_files"]
   expected={item["name"] for item in files}|{"SOURCE_MANIFEST.json"}
   need(len(expected)==len(files)+1 and len(archive.namelist())==len(expected)
        and set(archive.namelist())==expected,"only complete declared source members")
   need(json.loads(archive.read("SOURCE_MANIFEST.json"))["files"]==files,"source manifest")
   for item in files:
    name=item["name"];need(Path(name).name==name,"source leaf")
    raw=archive.read(name)
    need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"full reviewed source")
    write(source/name,raw)
  for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
               "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
   os.environ[name]="1"
  active=("native_endpoint_worker","load_shared_problem","exact_shared_final",
          "freeze_native_endpoint","endpoint_binding","exact_f32_round","shared_rows","shared_q147_codec",
          "runtime_guard","numpy")
  need(all(name not in sys.modules for name in active),"fresh scientific namespace")
  sys.path.insert(0,str(source.resolve()))
  stage="worker_import";result["worker_import_started"]=True
  worker=importlib.import_module("native_endpoint_worker")
  need(Path(worker.__file__).resolve()==(source/"native_endpoint_worker.py").resolve(),
       "only reviewed worker")
  protocol["_original_sha256"]=PROTOCOL_SHA256
  stage="scientific_worker"
  code=worker.run(root,protocol,science,START_WALL)
  actual=json.loads((science/"RESULT.json").read_text())
  need(code==actual["exit_code"],"worker return equals retained actual result")
  need((root/"PROTOCOL_FROZEN.json").read_bytes()==raw_protocol
       and pin(bundle.read_bytes())==protocol["source_bundle"],"protocol/source unchanged")
  result.update(scientific_completed=actual["scientific_completed"],worker_exit_code=code,
                worker_result=pin((science/"RESULT.json").read_bytes()))
  stage="worker_returned"
 except BaseException as exc:
  result.update(error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
  code=2
 finally:
  if worker is not None:
   result["last_known_worker_counts"]=dict(worker.COUNTS)
   result["last_known_worker_stage"]=dict(worker.LAST)
  result.update(exit_code=code,last_entry_stage=stage,
   process_CPU_before_archive=time.process_time(),wall_before_archive=time.monotonic()-START_WALL,
   closing_cost_not_yet_in_worker_or_entry_snapshots=True,
   actual_Actor_NDU_OOS_or_deployment_qualified=False)
  if actual is not None:
   result["worker_scientific_completed_observation"]=actual.get("scientific_completed",False)
  archive_pin=None
  try:
   write(science/"ENTRY_RESULT.json",encode(result))
   parts=[p for p in sorted(science.iterdir()) if p.is_file()]
   manifest={"scientific_key":KEY,"scientific_completed":result["scientific_completed"],
    "files":[{"path":p.name,**pin(p.read_bytes())} for p in parts],
    "whole_RESULT_and_entry_flags_required_for_scientific_claim":True,
    "all_partial_outputs_retained_without_retry":True}
   if raw_protocol is not None:
    manifest["protocol_raw"]={"path":"ADMITTED_PROTOCOL.json",**pin(raw_protocol)}
   buffer=BytesIO()
   with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in parts:z.writestr(p.name,p.read_bytes())
    if raw_protocol is not None:z.writestr("ADMITTED_PROTOCOL.json",raw_protocol)
    z.writestr("ARCHIVE_MANIFEST.json",encode(manifest))
   raw_archive=buffer.getvalue()
   write(output/"OUTPUTS.zip",raw_archive)
   archive_pin=pin(raw_archive)
  except BaseException as exc:
   result.update(archive_error_type=type(exc).__name__,archive_error=str(exc),
                 archive_traceback=traceback.format_exc())
   result["scientific_completed"]=False
   code=2
   # Preserve real partial files in place. This minimal receipt never pretends
   # to contain them and is only attempted when no archive file was created.
   if not (output/"OUTPUTS.zip").exists():
    try:
     buffer=BytesIO()
     with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_DEFLATED) as z:
      z.writestr("ARCHIVE_UNAVAILABLE.json",encode({
       "scientific_key":KEY,"complete_archive":False,
       "reason":str(exc),"partial_files_remain_in_scientific_directory":True,
       "scientific_execution_repeated":False}))
     write(output/"OUTPUTS.zip",buffer.getvalue())
     archive_pin=pin(buffer.getvalue())
    except BaseException as fallback_error:
     result["minimal_archive_error"]=str(fallback_error)
  result.update(exit_code=code,archive=archive_pin,
   archive_complete=archive_pin is not None and "archive_error" not in result,
   process_CPU_before_final_receipt=time.process_time(),
   wall_before_final_receipt=time.monotonic()-START_WALL,
   official_after_receipt_required_for_total_closing_cost=True)
  write(output/"SUPERVISOR_RESULT.json",encode(result))
  print(json.dumps({"key":KEY,"entry_exit_code":code,
   "scientific_completed":result["scientific_completed"],"archive":archive_pin,
   "last_stage":stage,"automatic_retry":False},sort_keys=True),flush=True)
 return code

if __name__=="__main__":
 raise SystemExit(main())
