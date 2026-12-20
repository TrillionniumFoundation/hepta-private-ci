"""Persist binary-read metadata and pass normal chunks to ROOT's frozen byte receiver."""
import json
import subprocess
import sys
from pathlib import Path
BASE=Path(__file__).resolve().parent
REMOTE="/home/qian-qi/HeptaRuntimeTasks/ndu-fixed677d-promise-real-tree-v1/run_01/"
EXPECTED=json.loads((BASE/"actual_carrier/COLLECTION.json").read_bytes())["files"]
record=json.loads(sys.argv[1])
attempt=record["attempt_id"]
assert type(attempt) is int and 1<=attempt<=100000
request=record["request"]
assert request["host"]=="desktop" and request["path"].startswith(REMOTE)
name=request["path"][len(REMOTE):]
assert name in EXPECTED and ".." not in Path(name).parts
assert request["offset"]>=0 and request["offset"]%65536==0 and request["limit"]==65536
folder=BASE/"readback_receiver_records"
folder.mkdir(exist_ok=True)
def save(suffix,value):
    p=folder/(f"{attempt:06d}."+suffix+".json")
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True)+"\n").encode()
    if p.exists():
        assert p.read_bytes()==raw,str(p)
    else:
        with p.open("xb") as stream:
            assert stream.write(raw)==len(raw)
normal=record["normal_tool_response"]
if not normal:
    save("transport",record)
    print(json.dumps({"attempt_id":attempt,"normal_tool_response":False,"local_helper_called":False}))
    raise SystemExit(0)
item=record["item"]
assert item["path"]==request["path"] and item["offset"]==request["offset"]
if request["offset"]:
    assert item["version"]==request["expected_version"]
metadata={k:v for k,v in item.items() if k!="data_base64"}
save("transport",{k:v for k,v in record.items() if k!="item"}|{"returned_chunk_metadata":metadata})
result=subprocess.run([sys.executable,str(BASE/"accept_readback.py"),json.dumps(item,separators=(",",":"))],
                      capture_output=True,text=True,check=False)
save("local_accept",{"returncode":result.returncode,"stdout":result.stdout,"stderr":result.stderr,
                     "helper":"accept_readback.py","no_scientific_source_imports":True})
print(json.dumps({"attempt_id":attempt,"normal_tool_response":True,"local_helper_returncode":result.returncode,
                  "helper_stdout":result.stdout,"helper_stderr":result.stderr}))
raise SystemExit(result.returncode)
