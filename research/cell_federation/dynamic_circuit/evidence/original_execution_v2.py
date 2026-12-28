#!/usr/bin/env python3
"""Freeze reviewed exact circuit sources and run the one finite control command."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
if sys.flags.optimize != 0:
    raise RuntimeError("Python assertion optimization must be disabled")
R=Path("/Users/qianqi/hepta-f83-continuation-20261227")
O=R/"exact-circuit-execution-v2"
FILES={
"dynamic-circuit-tracking-v1.md":"0298e0e2a5c9122b28e7bc9d90aba513eb6e0e6dc6eb09c573d05c5457f64e8a",
"cell-birth-retirement-v1.md":"62373e381cdd312dabecb6ec05faa29d366fdbdd96914c3af348bba3e9adfc5a",
"exact-circuit-controls-v1.py":"ad806fe5927c32149f243083cf01ca075600656e3d2357e26f8122ff4d9efc4e",
"exact-circuit-controls-protocol-v1.md":"c56c16b05a22a561387f04c88de5d16b1fe508bd03ac7bd517b2e25ac68aae8f",
"dynamic-circuit-tracking-v2.md":"c27d130d5c37adcbed6089a83d6f094b339b81432bf435dc2c6f3b9851862b3c",
"cell-birth-retirement-v2.md":"c7afae92b46cb7d0cbd9de86ddbb74f27548292000dba3e43c1e6cfab60a4a32",
"exact-circuit-controls-v2.py":"5d9498ca4784cce4e9e5df7b74f97bad41d3d51ee6c140386387a1f85c5d4153",
"exact-circuit-controls-protocol-v2.md":"706d74e4d62f87198e698dc569fe3655f6477e7e4d325f50e57d1d4ca453331e"}
def sha(b): return hashlib.sha256(b).hexdigest()
def save(path,data):
    with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
def js(path,value):save(path,(json.dumps(value,sort_keys=True,indent=2)+"\n").encode())
before={}
for name,expected in FILES.items():
    p=R/name;assert p.is_file() and not p.is_symlink() and p.stat().st_nlink==1
    raw=p.read_bytes();assert sha(raw)==expected,name
    before[name]=raw
O.mkdir()
(O/"source").mkdir()
for name,raw in before.items():save(O/"source"/name,raw)
argv=["/opt/homebrew/bin/python3",str(O/"source/exact-circuit-controls-v2.py"),"--out",str(O/"run")]
js(O/"FREEZE.json",{"sources":[{"name":n,"bytes":len(b),"sha256":sha(b)} for n,b in before.items()],
    "argv":argv,"retries":0,"four_finite_controls":True,"production_adoptions":0,
    "python_optimize":sys.flags.optimize,"prior_v1_execution_count":0})
env=dict(os.environ);env.update(PYTHONDONTWRITEBYTECODE="1",PYTHONOPTIMIZE="0")
start=time.time_ns();mono=time.monotonic_ns()
with (O/"stdout.log").open("xb") as out,(O/"stderr.log").open("xb") as err:
    child=subprocess.Popen(argv,cwd=O,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err)
    pid,status,usage=os.wait4(child.pid,0);child.returncode=os.waitstatus_to_exitcode(status)
receipt={"argv":argv,"pid":pid,"exit_code":child.returncode,"wait_status":status,
    "started_unix_ns":start,"finished_unix_ns":time.time_ns(),"whole_command_wall_ns":time.monotonic_ns()-mono,
    "wait4_user_cpu_seconds":usage.ru_utime,"wait4_system_cpu_seconds":usage.ru_stime,
    "raw_maxrss":usage.ru_maxrss,"automatic_retry":False,"model_calls":0,
    "source_unchanged":all((R/n).read_bytes()==b and (O/"source"/n).read_bytes()==b for n,b in before.items())}
for name in ("stdout.log","stderr.log"):
    b=(O/name).read_bytes();receipt[name]={"bytes":len(b),"sha256":sha(b)}
if (O/"run/FINISH.json").is_file():
    raw=(O/"run/FINISH.json").read_bytes();finish=json.loads(raw)
    receipt["original_finish"]={"bytes":len(raw),"sha256":sha(raw),"accepted":finish["accepted"]}
receipt["accepted"]=child.returncode==0 and receipt["source_unchanged"] and receipt.get("original_finish",{}).get("accepted",False)
js(O/"RECEIPT.json",receipt);print(json.dumps(receipt,sort_keys=True))
if not receipt["accepted"]:raise SystemExit(1)
