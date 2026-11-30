"""Run only the three new public interface controls and retain their real cost."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

root=Path(__file__).resolve().parent
protocol=json.loads((root/"PROTOCOL.json").read_bytes())
for name,pin in protocol["source_files"].items():
    raw=(root/name).read_bytes()
    if dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())!=pin:
        raise ValueError("operational source admission")
    compile(raw,name,"exec")
for name in ("test_rebuild.py","run_controls.py"):
    compile((root/name).read_bytes(),name,"exec")
before=resource.getrusage(resource.RUSAGE_CHILDREN)
begun=time.monotonic()
run=subprocess.run([sys.executable,"-B","-u",str(root/"test_rebuild.py"),"-v"],
    cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=False)
after=resource.getrusage(resource.RUSAGE_CHILDREN)
(root/"CONTROL_TEST.log").write_bytes(run.stdout)
observations=[]
for line in run.stdout.decode().splitlines():
    if line.startswith("{"):
        item=json.loads(line)
        if "control" in item: observations.append(item)
receipt=dict(schema="hepta-selected-rebuild-interface-controls-v1",exit_code=run.returncode,
    tests_expected=3,completed_control_records=len(observations),observations=observations,
    actual_private_inputs=0,actual_models=0,provider_calls=0,original_science_calls=0,
    manufactured_work_is_real_and_reported=True,
    source_files=protocol["source_files"],
    test_source_sha256=hashlib.sha256((root/"test_rebuild.py").read_bytes()).hexdigest(),
    test_log=dict(bytes=len(run.stdout),sha256=hashlib.sha256(run.stdout).hexdigest()),
    waited_user_cpu=after.ru_utime-before.ru_utime,waited_system_cpu=after.ru_stime-before.ru_stime,
    wall_seconds=time.monotonic()-begun)
raw=(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode()
(root/"CONTROL_RECEIPT.json").write_bytes(raw)
print(run.stdout.decode(),end="")
print("CONTROL_RECEIPT "+json.dumps(receipt,sort_keys=True))
if run.returncode or len(observations)!=3:
    raise SystemExit(1)
