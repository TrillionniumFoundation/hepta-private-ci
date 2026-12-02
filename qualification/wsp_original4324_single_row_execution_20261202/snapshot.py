"""Pin existing current128 trace files for the new study; no neural calls or DP."""
from pathlib import Path
import hashlib
import json
import os
import stat
import sys
import time

RESULT_SHA = "c21ab95b73bf096faf04162014795e7b1a84bdea8285db4dcf44a66900208368"
PACKAGE_MANIFEST_SHA = "18e9373e46fd32b231daad3dab614f2acb46c8051b67cc391a5fc439dc7113c3"
NORM_RESULT_SHA = "d4d973628f41ed00c1c47ec7bb3dc0cbb4a5e9d4232f63cab5e63124e4582c78"


def read(path, expected=None):
    info=path.lstat()
    assert stat.S_ISREG(info.st_mode) and info.st_nlink==1 and not path.is_symlink()
    raw=path.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    assert expected is None or digest==expected, str(path)
    return raw, {"bytes":len(raw),"sha256":digest}


def main():
    cpu,wall=time.process_time(),time.monotonic()
    trace=Path(sys.argv[1]);norm=Path(sys.argv[2]);destination=Path(sys.argv[3])
    assert trace.is_absolute() and norm.is_absolute() and destination.is_absolute()
    raw,_=read(trace/"evidence_v1/PACKAGE_MANIFEST.private.json",PACKAGE_MANIFEST_SHA)
    package=json.loads(raw);package_by_member={x["member"]:x for x in package["members"]}
    assert len(package_by_member)==len(package["members"])
    def pinned(relative):
        raw,item=read(trace/relative,package_by_member["current/"+relative]["sha256"])
        assert item["bytes"]==package_by_member["current/"+relative]["bytes"]
        return raw,dict(item,path=relative)
    raw,manifest_pin=pinned("execution_v1/MANIFEST.json");manifest=json.loads(raw)
    raw,result_pin=pinned("execution_v1/RESULT.json");assert result_pin["sha256"]==RESULT_SHA
    result=json.loads(raw);assert result["actual_requests"]==131 and result["matched_states"]==59256
    assert result["strict_native08_word_parity"] and not result["source_changes"] and not result["runtime_changes"] and not result["input_changes"]
    raw,input_pin=pinned("execution_v1/INPUT_MANIFEST.private.json");inputs=json.loads(raw)
    for k in ("bytes","sha256"):assert input_pin[k]==manifest["INPUT_MANIFEST.private.json"][k]
    _,checkpoint=pinned("inputs/original_checkpoint.json")
    _,base=pinned("inputs/base4324.safetensors")
    raw,norm_pin=read(norm/"execution_v1/RESULT.json",NORM_RESULT_SHA);norm_result=json.loads(raw)
    assert norm_result["row_selected"] is None and norm_result["beta_selected"] is None
    worlds=[];total=0;implementation=None
    for ordinal in range(128):
        assert time.monotonic()-wall<120 and time.process_time()-cpu<60
        raw,trace_pin=pinned(f"execution_v1/native/world_{ordinal:03}.json")
        native=json.loads(raw)
        states=len(native["rows"]);total+=states
        if implementation is None:implementation=native["implementation_sha256"]
        assert native["implementation_sha256"]==implementation
        _,bounds=pinned(f"execution_v1/comparisons/world_{ordinal:03}.BOUNDS.private.npz")
        _,public=pinned(f"inputs/world_{ordinal:03}.public.json")
        for k in ("bytes","sha256"):
            assert trace_pin[k]==manifest[f"native/world_{ordinal:03}.json"][k]
            assert bounds[k]==manifest[f"comparisons/world_{ordinal:03}.BOUNDS.private.npz"][k]
            assert public[k]==inputs[f"world_{ordinal:03}.public.json"][k]
        assert native["public_sha256"]==[public["sha256"]]
        worlds.append({"ordinal":ordinal,"states":states,"trace":trace_pin,"bounds":bounds,"public":public})
    assert total==59256
    result={"schema":"hepta.original4324.single-row.current128-input-snapshot.v1",
        "trace_root":str(trace),"package_manifest_sha256":PACKAGE_MANIFEST_SHA,
        "result":result_pin,"manifest":manifest_pin,"input_manifest":input_pin,
        "checkpoint":checkpoint,"base_overlay":base,"trace_implementation_sha256":implementation,
        "norm_root":str(norm),"norm_result":norm_pin,"worlds":worlds,
        "new_neural_calls":0,"new_DP_calls":0,"new_worlds":0,
        "cpu_seconds_before_serialization":time.process_time()-cpu,
        "wall_seconds_before_serialization":time.monotonic()-wall}
    raw=(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    with destination.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({"status":"CURRENT128_INPUTS_PINNED","bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"worlds":128,"states":total,"new_neural_calls":0}),flush=True)

if __name__=="__main__":main()

