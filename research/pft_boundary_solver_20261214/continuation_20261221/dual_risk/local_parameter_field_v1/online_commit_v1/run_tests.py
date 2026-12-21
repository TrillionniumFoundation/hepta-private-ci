"""One fixed, bounded synthetic run after the source manifest is published."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sqlite3
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_support import Checks, persist
from test_cases import (reservation_race, eta_reservation_race, cas_race, duplicate_race,
                        exact_and_identity, rejection_and_payload)
from test_crashes import crash_boundaries, reader_visibility

GROUPS = (reservation_race, eta_reservation_race, cas_race, duplicate_race, exact_and_identity,
          rejection_and_payload, crash_boundaries, reader_visibility)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--expected-manifest-sha256",required=True)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent
    work,out=Path(args.work_dir),Path(args.output)
    if work.exists() or out.exists():
        raise RuntimeError("FRESH_RUN_DIRECTORIES_REQUIRED")
    work.mkdir(parents=True)
    out.mkdir(parents=True)
    start,cpu=time.monotonic(),time.process_time()
    a=Checks()
    result={"schema":"online_commit_research_test_v1","completed":False,
            "all_checks_passed":False,"source_manifest_sha256":args.expected_manifest_sha256,
            "model_calls":0,"training_calls":0,"real_panel_reads":0,
            "scope":"single-host synthetic consistency; no statistical-bound validation",
            "software":{"python":sys.version.split()[0],"sqlite":sqlite3.sqlite_version},
            "groups":[],"failures":[]}
    persist(work/"STARTED.json",{"expected_manifest_sha256":args.expected_manifest_sha256})
    try:
        raw=(source/"SOURCE_MANIFEST.json").read_bytes()
        if hashlib.sha256(raw).hexdigest()!=args.expected_manifest_sha256:
            raise ValueError("SOURCE_MANIFEST_MISMATCH")
        manifest=json.loads(raw)
        for name,identity in manifest["files"].items():
            data=(source/name).read_bytes()
            if len(data)!=identity["bytes"] or hashlib.sha256(data).hexdigest()!=identity["sha256"]:
                raise ValueError("SOURCE_FILE_MISMATCH:"+name)
        for group in GROUPS:
            t=time.monotonic()
            try:
                group(work,a)
                status={"group":group.__name__,"passed":True}
            except BaseException as exc:
                raw_error=traceback.format_exc()
                with open(work/(group.__name__+".failure.txt"),"x") as f:
                    f.write(raw_error)
                error={"group":group.__name__,"type":type(exc).__name__,
                       "message":str(exc).replace(str(work),"<work>").replace(str(source),"<source>")}
                result["failures"].append(error)
                status={"group":group.__name__,"passed":False,"error":error}
            status["wall_seconds"]=time.monotonic()-t
            result["groups"].append(status)
            persist(work/(group.__name__+".completed.json"),status)
        a.check("19 actual spawned process receipts",len(a.processes)==19,len(a.processes))
        result["completed"]=True
        result["all_checks_passed"]=not result["failures"] and all(c["passed"] for c in a.records)
    except BaseException as exc:
        with open(work/"RUN_FAILURE.txt","x") as f:
            f.write(traceback.format_exc())
        result["failures"].append({"group":"run","type":type(exc).__name__,
                                   "message":str(exc).replace(str(work),"<work>").replace(str(source),"<source>")})
    finally:
        result["wall_seconds"]=time.monotonic()-start
        result["parent_cpu_seconds"]=time.process_time()-cpu
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        result["child_cpu_seconds"]=usage.ru_utime+usage.ru_stime
        result["checks"]=a.records
        result["checks_passed"]=sum(bool(c["passed"]) for c in a.records)
        result["checks_total"]=len(a.records)
        result["processes"]=a.processes
        persist(out/"RESULTS.json",result)
        persist(out/"STATE_DUMPS.json",a.states)
        files={}
        for p in sorted(out.iterdir()):
            raw=p.read_bytes()
            files[p.name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        persist(out/"PUBLIC_ARTIFACTS.json",{"schema":"online_commit_public_v1","files":files})
    print(json.dumps({k:result[k] for k in ("completed","all_checks_passed","checks_passed",
                                          "checks_total","wall_seconds","parent_cpu_seconds",
                                          "child_cpu_seconds")},sort_keys=True))
    return 0 if result["all_checks_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
