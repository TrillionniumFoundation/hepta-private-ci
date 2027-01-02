"""Seal the specified protocol/source, then execute each declared probe once."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
SOURCES=("field.py","finite_difference.py","probes.py","run.py")
PROTOCOL="LOGIT_THEORY_PROTOCOL.json"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def record(path):
    return {"bytes":path.stat().st_size,"sha256":digest(path)}

def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+"\n")

def prepare():
    frozen=HERE/"frozen"
    frozen.mkdir(exist_ok=False)
    records={}
    for filename in (PROTOCOL,)+SOURCES:
        path=HERE/filename
        shutil.copyfile(path,frozen/filename)
        records[filename]=record(path)
    manifest={"schema":"hepta.logit-theory.frozen-source.v1",
              "prepared_utc":datetime.now(timezone.utc).isoformat(),
              "declared_probe_executions_before_freeze":0,"files":records}
    write(frozen/"manifest.json",manifest)
    print(json.dumps({"status":"prepared","manifest_sha256":digest(frozen/"manifest.json"),
                      "source_files":len(SOURCES)},indent=2))

def check_frozen():
    manifest=json.loads((HERE/"frozen/manifest.json").read_text())
    for name,expected in manifest["files"].items():
        if record(HERE/name)!=expected or record(HERE/"frozen"/name)!=expected:
            raise RuntimeError("frozen source/input mismatch: "+name)
    return manifest

def execute():
    frozen=check_frozen()
    output=HERE/"run_0001"
    output.mkdir(exist_ok=False)
    descriptor=os.open(output/"started.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,"w") as stream:
        json.dump({"started_utc":datetime.now(timezone.utc).isoformat(),"pid":os.getpid()},stream)
    started_wall,started_cpu=time.perf_counter(),time.process_time()
    report={"schema":"hepta.logit-theory.independent-diagnostic-result.v1",
            "status":"running","started_utc":datetime.now(timezone.utc).isoformat(),
            "protocol_sha256":digest(HERE/PROTOCOL),"frozen_manifest_sha256":digest(HERE/"frozen/manifest.json"),
            "source_sha256":{k:v["sha256"] for k,v in frozen["files"].items()},"stages":{},
            "training_performed":False,"scientific_run_index":1,
            "interpretation":"High-precision numerical finite differences and linear reconstruction; not outward interval guarantees."}
    try:
        import mpmath as mp
        config=json.loads((HERE/PROTOCOL).read_text())
        mp.mp.dps=config["precision_decimal_digits"]
        sys.path.insert(0,str(HERE))
        import field,finite_difference,probes
        for module in (field,finite_difference,probes):
            if Path(module.__file__).resolve()!=HERE/(module.__name__+".py"):
                raise RuntimeError("unexpected imported diagnostic source")
        report["environment"]={"python":sys.version,"platform":platform.platform(),
                               "mpmath":mp.__version__,"decimal_precision":mp.mp.dps,"execution":"single-process CPU"}
        def serial(value):
            if isinstance(value,mp.mpf):
                return mp.nstr(value,config["output_decimal_digits"])
            if isinstance(value,mp.matrix):
                return [[serial(value[i,j]) for j in range(value.cols)] for i in range(value.rows)]
            if isinstance(value,dict):
                return {key:serial(item) for key,item in value.items()}
            if isinstance(value,(list,tuple)):
                return [serial(item) for item in value]
            return value
        functions=(("pde",probes.pde_probe),("reconstruction",probes.reconstruction_probe),
                   ("conditioning",probes.conditioning_probe),("singularity",probes.singularity_probe),
                   ("capacity",probes.capacity_probe),("objective",probes.objective_probe))
        for name,function in functions:
            tick,cpu=time.perf_counter(),time.process_time()
            result=function(config)
            result["wall_seconds"]=time.perf_counter()-tick
            result["cpu_seconds"]=time.process_time()-cpu
            report["stages"][name]=serial(result)
            write(output/"checkpoint.json",report)
        passed=all(check for stage in report["stages"].values() for check in stage["checks"].values())
        report["status"]="all_predeclared_checks_passed" if passed else "predeclared_checks_failed"
        report["checks"]={name:stage["checks"] for name,stage in report["stages"].items()}
    except Exception as error:
        report["status"]="unexpected_failure"
        report["failure"]={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    try:
        check_frozen()
        report["frozen_source_and_input_unchanged"]=True
    except Exception as error:
        report["status"]="source_identity_failure"
        report["frozen_source_and_input_unchanged"]=False
        report["identity_error"]=str(error)
    report.update(finished_utc=datetime.now(timezone.utc).isoformat(),
                  wall_seconds_after_initial_identity_check=time.perf_counter()-started_wall,
                  cpu_seconds_after_initial_identity_check=time.process_time()-started_cpu)
    write(output/"result.json",report)
    write(output/"result_manifest.json",{"result":record(output/"result.json"),
          "protocol":record(HERE/PROTOCOL),"source_files":frozen["files"]})
    print(json.dumps({"status":report["status"],"checks":report.get("checks"),
                      "wall_seconds":report["wall_seconds_after_initial_identity_check"],
                      "result_sha256":digest(output/"result.json")},ensure_ascii=False,indent=2))
    return 0 if report["status"]=="all_predeclared_checks_passed" else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("prepare","run"))
    args=parser.parse_args()
    if args.action=="prepare": prepare()
    else: raise SystemExit(execute())

