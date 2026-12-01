"""Independent wait4 around the complete CIFAR owner; no private/model imports."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

IDENTITY="wsp-public-cifar-five-arm-20261201-4cbd-v1"
BASE=Path("/tmp/hepta_public_cifar5_20261201_v1")
SOURCE=BASE/"package"

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def run(request_path,request_sha,outer_wall_started,progress):
    if progress:
        raise ValueError("fresh observer progress")
    raw=Path(request_path).read_bytes()
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=request_sha:
        raise ValueError("observer original request")
    q=json.loads(raw)
    p_raw=(SOURCE/"OWNER_PROTOCOL.json").read_bytes()
    if pin(p_raw)!=q["owner_protocol"]:
        raise ValueError("observer protocol identity")
    p=json.loads(p_raw)
    if (q["request_id"]!=IDENTITY or p["request_id"]!=IDENTITY
            or p["status"]!="FROZEN_FOR_ONE_PUBLIC_CIFAR_ORDINARY_EXECUTION"):
        raise ValueError("observer frozen one identity")
    for name,expected in p["source_files"].items():
        if pin((SOURCE/name).read_bytes())!=expected:
            raise ValueError("observer source identity")
    if "cifar_external_supervisor" in sys.modules:
        raise ValueError("unexpected observer supervisor")
    spec=importlib.util.spec_from_file_location("cifar_external_supervisor",SOURCE/"execution/supervisor_science.py")
    supervisor=importlib.util.module_from_spec(spec);spec.loader.exec_module(supervisor)
    remaining=655-(time.monotonic()-outer_wall_started)
    if remaining<=0:
        raise TimeoutError("whole pre-dispatch wall")
    progress["owner_dispatch_attempted"]=True
    process=supervisor.supervise(
        [sys.executable,"-B",str(SOURCE/"execution/owner.py"),str(request_path),request_sha],
        BASE/"external",remaining,child_cpu=(510,515),cleanup_seconds=3)
    result={"schema":"hepta.cifar5.external-wait4.v1","request_id":IDENTITY,
        "request_sha256":request_sha,"owner_process":process,"owner_final":None,
        "owner_final_pin":None,"qualified_before_export":False,
        "cost_scope":"This wait4 includes the complete owner and its waited science. Do not add inner science CPU again.",
        "writer_closed":process["cleanup_certain"] and not process["unexpected_descendants"]}
    progress["returned_external_wait4"]=result
    supervisor.write(BASE/"EXTERNAL_PROCESS_RETURNED.json",{"request_id":IDENTITY,"process":process})
    # An outer unknown outcome is not permission to inspect a potentially live writer.
    if result["writer_closed"]:
        try:
            final_path=BASE/"owner/OWNER_FINAL.json"
            if final_path.exists():
                raw=final_path.read_bytes()
                if len(raw)>1048576: raise ValueError("bounded closed owner final")
                result["owner_final_pin"]=pin(raw)
                result["owner_final"]=json.loads(raw)
                result["qualified_before_export"]=bool(
                    process["child_exit_code"]==0
                    and result["owner_final"]["status"]=="SUCCEEDED"
                    and result["owner_final"]["process"]["cleanup_certain"]
                    and not result["owner_final"]["process"]["unexpected_descendants"])
        except BaseException as exc:
            result["owner_final_observation_error"]={"type":type(exc).__name__,"message":str(exc)}
    supervisor.write(BASE/"EXTERNAL_WAIT4.json",result)
    return result
