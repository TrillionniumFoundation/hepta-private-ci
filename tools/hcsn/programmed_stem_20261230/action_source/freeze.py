import hashlib,json
from pathlib import Path
home=Path(__file__).resolve().parent
files=["PLAN_ZH.md","ORDERS.json","origin.py","mobile.py","Viewer.java","run_source.py",
       "../action_receipt/LOCK.json"]
raw=json.dumps({k:hashlib.sha256((home/k).read_bytes()).hexdigest() for k in files},
               indent=2,sort_keys=True)+"\n"
dest=home/"LOCK.json"
if not dest.exists():
    with dest.open("x") as f:f.write(raw)
if dest.read_text()!=raw:raise ValueError("source drift")
print(hashlib.sha256(raw.encode()).hexdigest())
