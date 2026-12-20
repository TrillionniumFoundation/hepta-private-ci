"""Register at most two read requests locally before dispatch; no remote call."""
import json,sys
from pathlib import Path
BASE=Path(__file__).resolve().parent
REMOTE="/home/qian-qi/HeptaRuntimeTasks/ndu-fixed677d-promise-real-tree-v1/run_01/"
EXPECTED=json.loads((BASE/"actual_carrier/COLLECTION.json").read_bytes())["files"]
rows=json.loads(sys.argv[1])
assert isinstance(rows,list) and 1<=len(rows)<=2
directory=BASE/"readback_receiver_records"
directory.mkdir(exist_ok=True)
for row in rows:
    number=row["attempt_id"];request=row["request"]
    assert type(number) is int and 1<=number<=100000
    assert request["host"]=="desktop" and request["path"].startswith(REMOTE)
    name=request["path"][len(REMOTE):]
    assert name in EXPECTED and ".." not in Path(name).parts
    assert type(request["offset"]) is int and 0<=request["offset"]<EXPECTED[name]["bytes"]
    assert request["offset"]%65536==0 and request["limit"]==65536
    if request["offset"]:
        prior=BASE/"readback_chunks"/name/"000000000.json"
        assert json.loads(prior.read_bytes())["version"]==request["expected_version"]
    value={"state":"PLANNED_BEFORE_TOOL_DISPATCH_NOT_A_REMOTE_SUCCESS_CLAIM",
           "maximum_parallel_reads":2,"receiver":"/root/promise_finalize_v3",**row}
    data=(json.dumps(value,ensure_ascii=False,sort_keys=True)+"\n").encode()
    path=directory/(f"{number:06d}.request.json")
    if path.exists():
        assert path.read_bytes()==data
    else:
        with path.open("xb") as out: assert out.write(data)==len(data)
print(json.dumps({"registered_requests":len(rows),"remote_calls":0}))
