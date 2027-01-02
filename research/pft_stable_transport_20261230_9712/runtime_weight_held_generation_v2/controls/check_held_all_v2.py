"""Run unchanged 24 controls then ten separately reported retention controls; SOURCE_ONLY."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--worker-root",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    output=Path(args.output)
    os.umask(0o077)
    output.mkdir(mode=0o700,exist_ok=False)
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    report={"schema":"pft.held34-interface-controls.v2","status":"entered",
        "original_protocol_and_delivery_controls":24,"additional_raw_retention_controls":10,
        "planned":34,"passed":0,"stages":[],"errors":[],
        "helper_launches":0,"native_calls":0,"model_calls":0,"geometry_queries":0,
        "scope":"24 original bodies unchanged; 10 new file/pipe-retention cases are reported separately"}
    def audit(event, values):
        if event.startswith("socket.") or event in ("subprocess.Popen","os.system",
                "os.fork","os.forkpty","os.exec","os.posix_spawn"):
            raise RuntimeError("NO_CHILD_OR_NETWORK_IN_CONTROLS")
    sys.addaudithook(audit)
    saved_argv=list(sys.argv)
    try:
        import check_held_protocol
        import check_raw_retention_v2
        stages=[("original24",check_held_protocol.main,"CONTROLS.json",262144),
                ("raw_retention10",check_raw_retention_v2.main,"RAW_RETENTION_CONTROLS.json",1<<20)]
        for name,call,result_name,cap in stages:
            row={"name":name,"started":True,"returned":False}
            report["stages"].append(row)
            stage=output/name
            stdout=output/(name+".stdout")
            stderr=output/(name+".stderr")
            sys.argv=[name,"--worker-root",args.worker_root,"--output",str(stage)]
            with stdout.open("x",encoding="utf-8") as out, stderr.open("x",encoding="utf-8") as err:
                with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
                    rc=call()
                out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
            row.update(returned=True,return_code=rc)
            raw=(stage/result_name).read_bytes()
            if len(raw)>cap or stdout.read_bytes()!=raw or rc!=0:
                raise RuntimeError("CONTROL_STAGE_RESULT_OR_RETURN")
            value=json.loads(raw)
            row["result"]={"path":str(stage/result_name),"bytes":len(raw),
                           "sha256":hashlib.sha256(raw).hexdigest()}
            row["stdout_equals_result"]=True
            if name=="original24":
                if not (value["status"]=="controls_passed" and value["planned"]==value["passed"]==24 and
                        len(value["controls"])==24 and all(x["pass"] for x in value["controls"]) and
                        sum(x["returned"] is True for x in value["controls"])==15 and
                        sum(x["returned"] is False for x in value["controls"])==9 and
                        all(value[k]==0 for k in ("helper_launches","native_calls","model_calls","geometry_queries"))):
                    raise RuntimeError("ORIGINAL_24_RESULT")
                row.update(passed=24,returned_cases=15,expected_refusals=9)
            else:
                if not (value["status"]=="raw_retention_controls_passed" and
                        value["planned"]==value["passed"]==10 and len(value["controls"])==10 and
                        all(x["pass"] for x in value["controls"]) and
                        all(value[k]==0 for k in ("process_launches","helper_calls","ELF_calls","model_calls","geometry_queries"))):
                    raise RuntimeError("ADDITIONAL_RAW_10_RESULT")
                row.update(passed=10,aborts_examined=10,actual_helper_or_wait4=False)
            report["passed"]+=row["passed"]
        if report["passed"]!=34:
            raise RuntimeError("CONTROL_TOTAL")
        report["status"]="controls_passed"
    except BaseException as exc:
        report["status"]="controls_failed"
        report["errors"].append({"type":type(exc).__name__,"message":str(exc),
                                "traceback":traceback.format_exc()})
    finally:
        sys.argv=saved_argv
    raw=json.dumps(report,ensure_ascii=True,sort_keys=True,indent=2,allow_nan=False).encode()+b"\n"
    if len(raw)>262144:
        raise RuntimeError("COMBINED_RESULT_CAP")
    with (output/"CONTROLS_V2.json").open("xb") as stream:
        if stream.write(raw)!=len(raw):
            raise RuntimeError("COMBINED_SHORT_WRITE")
        stream.flush();os.fsync(stream.fileno())
    sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
    return 0 if report["status"]=="controls_passed" else 1

if __name__=="__main__":
    raise SystemExit(main())
