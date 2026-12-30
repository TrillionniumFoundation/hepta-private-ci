from pathlib import Path
import json,hashlib
p=Path(__file__).resolve().parent
items=["FIELD.json","JOBS.json","PLAN_ZH.md","actor.py","bench.py","office.py","stock.py","surface.py","../hia_theta.py"]
f=p/"LOCK.json"
b=(json.dumps({name:hashlib.sha256((p/name).read_bytes()).hexdigest() for name in items},sort_keys=True,indent=2)+"\n").encode()
if not f.exists():
    with f.open("xb") as out:out.write(b)
if b!=f.read_bytes():raise ValueError("file drift")
print(hashlib.sha256(b).hexdigest())
