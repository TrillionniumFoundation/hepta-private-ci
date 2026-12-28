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
KEY="wsp601614-q147-onecoord-family-original46686-20261220-v1"
PROTOCOL_SHA256="8b449cdc15a09c7f48710bb1209e7bd396c090c846a6e616ebe14417fd92e9bc"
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

def archive_scientific_parts(output, science, raw_protocol, key, completed):
    # ZIP_STORED and a raw-byte cap make collection independent of compression.
    parts = [p for p in sorted(science.iterdir()) if p.is_file()]
    need(len(parts) <= 40 and all(not p.is_symlink() for p in parts), "bounded original scientific files")
    originals = [{"path": p.name, **pin(p.read_bytes())} for p in parts]
    need(sum(p.stat().st_size for p in parts) <= 12 << 20, "complete raw12MiB bound")
    need(raw_protocol is not None and len(raw_protocol) <= 96 << 10, "full bounded admitted protocol")
    allowance = (4 << 20) - (128 << 10)
    groups, current, used = [], [], 0
    for path in parts:
        size = path.stat().st_size
        need(size <= allowance, "single scientific file leaves archive metadata headroom")
        if current and used + size > allowance:
            groups.append(current); current, used = [], 0
        current.append(path); used += size
    if current: groups.append(current)
    need(1 <= len(groups) <= 8, "fixed maximum eight complete archive parts")
    archived = []
    for index, group in enumerate(groups):
        manifest = {"scientific_key": key, "part_index": index, "part_count": len(groups),
                    "scientific_completed": completed,
                    "files": [{"path": p.name, **pin(p.read_bytes())} for p in group],
                    "protocol_raw": {"path": "ADMITTED_PROTOCOL.json", **pin(raw_protocol)},
                    "archive_method": "ZIP_STORED; no compression ratio assumption"}
        raw_manifest = encode(manifest)
        need(len(raw_manifest) <= 16 << 10, "part manifest bound")
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as z:
            for path in group: z.writestr(path.name, path.read_bytes())
            z.writestr("ADMITTED_PROTOCOL.json", raw_protocol)
            z.writestr("ARCHIVE_MANIFEST.json", raw_manifest)
        raw = buffer.getvalue()
        name = "OUTPUTS.%02d.zip" % index
        write(output / name, raw)
        need((output / name).read_bytes() == raw, "full retained archive part")
        archived.append({"path": name, **pin(raw), "scientific_files": [p.name for p in group]})
    flattened = [n for item in archived for n in item["scientific_files"]]
    need(flattened == [p.name for p in parts], "all raw science exactly once across archive parts")
    index = {"scientific_key": key, "archive_complete": True, "files": originals,
             "parts": archived, "admitted_protocol": pin(raw_protocol),
             "raw_scientific_bytes": sum(item["bytes"] for item in originals),
             "archive_bytes": sum(item["bytes"] for item in archived),
             "compressed": False, "whole_RESULT_and_entry_flags_required": True,
             "prior_scientific_state_not_changed": True, "automatic_retry": False}
    need(index["archive_bytes"] <= 14 << 20, "complete collection without compression dependency")
    write(output / "OUTPUT_ARCHIVE_INDEX.json", encode(index))
    return pin((output / "OUTPUT_ARCHIVE_INDEX.json").read_bytes()), archived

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
  evidence=protocol["baseline_evidence"]
  qualification=protocol["interval_qualification"]
  need(evidence["name"]=="ONE_COORDINATE_BASELINE.zip"
       and qualification["name"]=="RANK_BALL18_QUALIFICATION.zip","two separate completed evidence roles")
  names.update((evidence["name"],qualification["name"]))
  names.update(("SOURCE_BUNDLE.zip","PROTOCOL_FROZEN.json"))
  need({p.name for p in root.iterdir()}==names,"exact twelve normal private inputs")
  for item in protocol["data_inputs"]+[evidence,qualification]:
   p=root/item["name"]
   need(p.name==item["name"] and p.is_file() and not p.is_symlink(),"regular input leaf")
   need(pin(p.read_bytes())=={k:item[k] for k in ("bytes","sha256")},"complete input SHA")
  need(len(names)==12 and sum((root/name).stat().st_size for name in names)==protocol["actual_private_input_bytes"]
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
  active=("one_coordinate_worker","load_shared_problem","exact_shared_final",
          "freeze_coordinate_candidate","coordinate_binding","linear_coordinate_families","f32_coordinate_interval","rational_f32","exact_f32_round","shared_rows","shared_q147_codec",
          "runtime_guard","numpy")
  need(all(name not in sys.modules for name in active),"fresh scientific namespace")
  sys.path.insert(0,str(source.resolve()))
  stage="worker_import";result["worker_import_started"]=True
  worker=importlib.import_module("one_coordinate_worker")
  need(Path(worker.__file__).resolve()==(source/"one_coordinate_worker.py").resolve(),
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
  archives = []
  archive_index = None
  try:
   entry_receipt=encode(result)
   need(len(entry_receipt)<=64<<10,"reserved entry closing receipt")
   write(science/"ENTRY_RESULT.json",entry_receipt)
   archive_index, archives = archive_scientific_parts(output, science, raw_protocol, KEY,
                                                       result["scientific_completed"])
  except BaseException as exc:
   result.update(archive_error_type=type(exc).__name__,archive_error=str(exc),
                 archive_traceback=traceback.format_exc())
   result["scientific_completed"]=False
   code=2
   # Retain every completed raw file and archive prefix; never retry a part.
   if not (output/"OUTPUT_ARCHIVE_INDEX.json").exists():
    try:
     write(output/"OUTPUT_ARCHIVE_INDEX.json",encode({
       "scientific_key":KEY,"archive_complete":False,"reason":str(exc),
       "partial_files_remain_in_scientific_directory":True,
       "retained_archive_prefix":[{"path":p.name,**pin(p.read_bytes())}
           for p in sorted(output.glob("OUTPUTS.*.zip")) if p.is_file()],
       "scientific_execution_repeated":False,"automatic_retry":False}))
    except BaseException as fallback_error:
     result["archive_failure_receipt_error"]=str(fallback_error)
  result.update(exit_code=code,archive_index=archive_index,archive_parts=archives,
   archive_complete=archive_index is not None and "archive_error" not in result,
   process_CPU_before_final_receipt=time.process_time(),
   wall_before_final_receipt=time.monotonic()-START_WALL,
   waited_child_rusage_delta_required_for_total_process_cost=True)
  write(output/"SUPERVISOR_RESULT.json",encode(result))
  print(json.dumps({"key":KEY,"entry_exit_code":code,
   "scientific_completed":result["scientific_completed"],"archive_index":archive_index,
   "last_stage":stage,"automatic_retry":False},sort_keys=True),flush=True)
 return code

if __name__=="__main__":
 raise SystemExit(main())
