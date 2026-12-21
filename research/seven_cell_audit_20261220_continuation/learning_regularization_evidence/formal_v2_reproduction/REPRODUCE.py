"""Fresh deterministic reproduction after the original local execution host went offline.
Same sealed source/protocol/seeds. This is not new independent confirmation and
does not restore or replace the old platform-dependent checkpoints or receipts.
"""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback

BASE=Path("/home/qian-qi/hepta-seven-cell-4f93-ordinary26")
ROOT=BASE/"regularization_v2_reproduction"
SOURCE_PIN="5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331"
ENTRY=ROOT/"source/research/seven_cell_audit_20261220_continuation/learning_regularization/run.py"
LOG=BASE/"recovery_logs"
LOG.mkdir(exist_ok=False)
START=time.monotonic_ns()
CPU=resource.getrusage(resource.RUSAGE_CHILDREN)
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def save(path,value):
    raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    with path.open("xb") as stream: stream.write(raw)
    return hashlib.sha256(raw).hexdigest()
assert digest(ROOT/"SOURCE_MANIFEST.json")==SOURCE_PIN
protocol=json.loads((ROOT/"PROTOCOL.json").read_text())
assert protocol["case_count"]==24 and protocol["seeds"]==list(range(2026122201,2026122209))
metadata={
 "schema":"hepta.regularization-v2.recovery.v1",
 "mode":"deterministic_reproduction_of_sealed_protocol",
 "original_data_status":"unavailable_in_offline_local_environment",
 "original_results_replaced":False,
 "new_independent_confirmation":False,
 "parameter_tuning":False,
 "source_pin":SOURCE_PIN,
 "source_publication_commit":"11ff7131961e1ced5de05c59c79c6e90e90f82e1",
 "recovered_from_repository_commit":"83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a",
 "source_files":141,
 "source_manifest_exactly_matches_original":True,
 "python":sys.version,"platform":platform.platform(),
 "execution_started_unix_ns":time.time_ns(),
 "parallel_fit_processes":4,
 "fit_partitions":[list(range(i,i+6)) for i in range(0,24,6)],
 "threads_per_process":1,
 "automatic_retry":False,
 "script_sha256":digest(Path(__file__)),
 "cost_accounting":"original phase receipts plus separate aggregate recovery wall/child CPU; includes all reproduced arms",
}
save(BASE/"RECOVERY_PROTOCOL.json",metadata)
def run(phase,indices=None,fit_pin=None,calibration_pin=None):
    label=phase if indices is None else phase+"-"+"-".join(map(str,indices))
    args=[sys.executable,"-B",str(ENTRY),"--phase",phase,"--root",str(ROOT),"--source-pin",SOURCE_PIN]
    if indices is not None: args+=["--indices",",".join(map(str,indices))]
    if fit_pin: args+=["--fit-pin",fit_pin]
    if calibration_pin: args+=["--calibration-pin",calibration_pin]
    started=time.monotonic_ns()
    with (LOG/(label+".stdout.log")).open("xb") as out,(LOG/(label+".stderr.log")).open("xb") as err:
        proc=subprocess.run(args,cwd=BASE,stdout=out,stderr=err,check=False)
    result={"phase":phase,"indices":indices,"exit_code":proc.returncode,"wall_ns":time.monotonic_ns()-started,"argv":args,"stdout_sha256":digest(LOG/(label+".stdout.log")),"stderr_sha256":digest(LOG/(label+".stderr.log"))}
    save(LOG/(label+".receipt.json"),result)
    print(json.dumps(result),flush=True)
    if proc.returncode: raise RuntimeError("retained failed phase: "+label)
    return result
results=[]
try:
    results.append(run("fixture"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(run,"fit",list(range(i,i+6))) for i in range(0,24,6)]
        failures=[]
        for future in concurrent.futures.as_completed(futures):
            try: results.append(future.result())
            except Exception as exc: failures.append(repr(exc))
        if failures: raise RuntimeError(failures)
    results.append(run("seal-fit"))
    fit_pin=digest(ROOT/"FIT_SEAL.json")
    results.append(run("calibrate",fit_pin=fit_pin))
    calibration_pin=digest(ROOT/"CALIBRATION_SEAL.json")
    results.append(run("confirm",fit_pin=fit_pin,calibration_pin=calibration_pin))
    cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
    value={**metadata,"status":"completed","fit_pin":fit_pin,"calibration_pin":calibration_pin,"result_pin":digest(ROOT/"RESULT.json"),"protocol_sha256":digest(ROOT/"PROTOCOL.json"),"source_pin_after":digest(ROOT/"SOURCE_MANIFEST.json"),"wall_ns":time.monotonic_ns()-START,"child_user_cpu_seconds":cpu.ru_utime-CPU.ru_utime,"child_system_cpu_seconds":cpu.ru_stime-CPU.ru_stime,"completed_phases":results}
    assert value["source_pin_after"]==SOURCE_PIN
    pin=save(BASE/"RECOVERY_RESULT.json",value)
    print(json.dumps({"status":"completed","recovery_result_pin":pin,"fit_pin":fit_pin,"calibration_pin":calibration_pin,"result_pin":value["result_pin"],"wall_ns":value["wall_ns"]}),flush=True)
except BaseException as exc:
    save(BASE/"RECOVERY_FAILURE.json",{"error":repr(exc),"traceback":traceback.format_exc(),"wall_ns":time.monotonic_ns()-START,"completed_phases":results,"automatic_retry":False})
    raise
