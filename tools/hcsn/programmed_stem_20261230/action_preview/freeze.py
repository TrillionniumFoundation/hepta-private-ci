from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parent
old=root.parent/"action_bridge"
files=["PLAN_ZH.md","CONTRACT.json","audit.py","live.py"]
prior=json.loads((old/"LOCK.json").read_text())
for k,h in prior.items():
    if hashlib.sha256((old/k).read_bytes()).hexdigest()!=h:raise ValueError("old sources changed")
if hashlib.sha256((old/"RESULTS.json").read_bytes()).hexdigest()!="894737c5e7f475c06490540b4f65d27c67f8291d6e01989f3cb3601d7118859a":
    raise ValueError("independent reference changed")
files+=["../action_bridge/"+name for name in [*prior,"LOCK.json","RESULTS.json"]]
data=(json.dumps({k:hashlib.sha256((root/k).read_bytes()).hexdigest() for k in files},sort_keys=True,indent=2)+"\n").encode()
lock=root/"LOCK.json"
if not lock.exists():
    with lock.open("xb") as f:f.write(data)
if lock.read_bytes()!=data:raise ValueError("locked")
print(hashlib.sha256(data).hexdigest())
