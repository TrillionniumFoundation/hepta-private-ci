"""DRAFT complete-owner wait4; no numerical package, download or provider API."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

IDENTITY="wsp-public-adaround4-20261201-4cbd-v1"
BASE=Path("/tmp/hepta_public_adaround4_20261201_v1")
SOURCE=BASE/"package"


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def run(request_path,request_sha,outer_wall_started,progress):
    if progress:raise ValueError("fresh observer progress")
    raw=Path(request_path).read_bytes()
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=request_sha:
        raise ValueError("observer request")
    q=json.loads(raw)
    p_raw=(SOURCE/"OWNER_PROTOCOL.json").read_bytes()
    if len(p_raw)>131072 or pin(p_raw)!=q["owner_protocol"]:raise ValueError("owner protocol")
    p=json.loads(p_raw)
    if (q["request_id"]!=IDENTITY or p["request_id"]!=IDENTITY or
        p["status"]!="FROZEN_FOR_ONE_PUBLIC_ADAROUND4_CUDA_OWNER"):
        raise ValueError("DRAFT cannot dispatch")
    for name,expected in p["source_files"].items():
        if pin((SOURCE/name).read_bytes())!=expected:raise ValueError("observer source")
    if "ada_external_supervisor" in sys.modules:raise ValueError("preloaded supervisor")
    spec=importlib.util.spec_from_file_location("ada_external_supervisor",SOURCE/"execution/supervisor64.py")
    supervisor=importlib.util.module_from_spec(spec);spec.loader.exec_module(supervisor)
    remaining=1910-(time.monotonic()-outer_wall_started)
    if remaining<=0:raise TimeoutError("whole pre-dispatch wall")
    progress["owner_dispatch_attempted"]=True
    process=supervisor.supervise(
        [sys.executable,"-B",str(SOURCE/"execution/owner.py"),str(request_path),request_sha],
        BASE/"external",remaining,child_cpu=(1850,1855),cleanup_seconds=5)
    result={"schema":"hepta.adaround.external-wait4.v1","request_id":IDENTITY,
            "request_sha256":request_sha,"owner_process":process,
            "writer_closed":process["cleanup_certain"],
            "owner_final":None,"owner_final_pin":None,"qualified_before_export":False,
            "cost_scope":"Wait4 includes the complete owner and its waited science. Never add inner CPU again."}
    progress["returned_external_wait4"]=result
    supervisor.write(BASE/"EXTERNAL_PROCESS_RETURNED.json",{"request_id":IDENTITY,"process":process})
    if result["writer_closed"]:
        try:
            path=BASE/"owner/OWNER_FINAL.json"
            if path.exists():
                body=path.read_bytes()
                if len(body)>1048576:raise ValueError("bounded closed final")
                result["owner_final_pin"]=pin(body)
                result["owner_final"]=json.loads(body)
                result["qualified_before_export"]=bool(
                    process["child_exit_code"]==0 and not process["timed_out"] and
                    not process["unexpected_descendants"] and
                    result["owner_final"]["status"]=="SUCCEEDED" and
                    result["owner_final"]["process"]["cleanup_certain"] and
                    not result["owner_final"]["process"]["unexpected_descendants"])
        except BaseException as exc:
            result["owner_final_read_error"]={"type":type(exc).__name__,"message":str(exc)}
    supervisor.write(BASE/"EXTERNAL_WAIT4.json",result)
    return result
