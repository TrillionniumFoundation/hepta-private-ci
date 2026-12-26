"""One isolated qualification or saved-law diagnostic with retained failure prefix."""
import time
ENTERED = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import write_json, report_error
from outer_support import checked_manifest, record

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role",choices=("qualify","diagnose"),required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--qualification-root",type=Path)
    parser.add_argument("--qualification-manifest-sha256")
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True,exist_ok=False)
    passed,error,rec,finalization_errors = False,None,None,[]
    try:
        here = Path(__file__).resolve().parent
        checked_manifest(here,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol = json.loads((here/"PROTOCOL.json").read_bytes())
        expected = protocol["python"]
        if (not sys.flags.isolated or not sys.flags.no_site or sys.implementation.name!="cpython"
                or sys.version.split()[0]!=expected["python_version"]
                or str(Path(sys.executable).resolve())!=expected["resolved_executable"]
                or record(Path(sys.executable).resolve())["sha256"]!=expected["executable_sha256"]):
            raise ValueError("fixed actual isolated interpreter")
        cfg = protocol["resources"]
        role = cfg[args.role]
        requested = {"CPU":role["cpu"],"AS":[cfg["address_space_bytes"]]*2,
            "FSIZE":[cfg["file_size_bytes"]]*2,"NOFILE":[cfg["descriptor_limit"]]*2,"CORE":[0,0]}
        for name,limits in requested.items():
            resource.setrlimit(getattr(resource,"RLIMIT_"+name),limits)
        actual = {name:list(resource.getrlimit(getattr(resource,"RLIMIT_"+name))) for name in requested}
        available = sorted(os.sched_getaffinity(0))
        if not available:
            raise ValueError("one available CPU")
        os.sched_setaffinity(0,{available[0]})
        affinity = sorted(os.sched_getaffinity(0))
        write_json(root/"ADMISSION.json",{"role":args.role,"source_commit":args.source_commit,
            "source_manifest":args.source_manifest,"python":sys.version,
            "executable":str(Path(sys.executable).resolve()),"requested_limits":requested,
            "actual_limits":actual,"affinity":affinity,"nice":os.getpriority(os.PRIO_PROCESS,0),
            "numpy_or_torch_imported":any(x in sys.modules for x in ("numpy","torch"))})
        if actual!=requested or len(affinity)!=1 or os.getpriority(os.PRIO_PROCESS,0)!=cfg["nice"]:
            raise ValueError("actual fixed resource readback")
        def expired(*unused):
            raise TimeoutError("fixed phase wall alarm")
        signal.signal(signal.SIGALRM,expired)
        signal.alarm(role["wall_alarm"])
        data = root/"data"
        data.mkdir(mode=0o700)
        from recorder import Recorder
        rec = Recorder(data)
        if args.role=="qualify":
            if args.qualification_root is not None or args.qualification_manifest_sha256 is not None:
                raise ValueError("qualification has no retained-law or qualification inputs")
            from qualify import qualify
            result = qualify(rec)
        else:
            if args.qualification_root is None or args.qualification_manifest_sha256 is None:
                raise ValueError("completed matching qualification required")
            from qualification_admission import admit_qualification
            qualification = admit_qualification(args.qualification_root,
                args.qualification_manifest_sha256,args.source_commit,args.source_manifest)
            rec.event("qualification_admitted",qualification["manifest"])
            from diagnose import diagnose
            result = diagnose(rec,protocol,data)
        result.update(role=args.role,source_commit=args.source_commit,source_manifest=args.source_manifest,
                      phase_wall_seconds=time.monotonic()-ENTERED)
        write_json(data/"RESULT.json",result)
        passed = result.get("passed") is True
    except BaseException as failure:
        error = {"type":type(failure).__name__,"message":str(failure),"traceback":traceback.format_exc()}
        try:
            write_json(root/"FAILURE.json",error)
        except BaseException as secondary:
            report_error(finalization_errors,"failure_record",secondary)
    finally:
        signal.alarm(0)
        if rec is not None:
            try:
                write_json(root/"LAST_JOURNAL_EVENT.json",rec.last_event)
            except BaseException as secondary:
                report_error(finalization_errors,"last_journal_event",secondary)
            try:
                rec.close()
            except BaseException as secondary:
                report_error(finalization_errors,"journal_close",secondary)
        try:
            write_json(root/"PROCESS.json",{"role":args.role,
                "status":"PASSED" if passed and error is None and not finalization_errors else "FAILED",
                "error":error,"wall_seconds":time.monotonic()-ENTERED,
                "finalization_errors":list(finalization_errors)})
        except BaseException as secondary:
            report_error(finalization_errors,"process_record",secondary)
        files = {}
        try:
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    files[str(path.relative_to(root))]=record(path)
        except BaseException as secondary:
            report_error(finalization_errors,"inventory",secondary)
        try:
            write_json(root/"FILE_MANIFEST.json",{"files":files,"finalization_errors":list(finalization_errors)})
        except BaseException as secondary:
            report_error(finalization_errors,"manifest_record",secondary)
    return 0 if passed and error is None and not finalization_errors else 1

if __name__=="__main__":
    raise SystemExit(main())
