from pathlib import Path
import hashlib,json
home=Path(__file__).resolve().parent
files=['PLAN_ZH.md','source.py','calc.py','inbox.py','flow.py','../table_bridge/wire.py',
       '../table_bridge/PAYLOAD.base64','../action_mobile_state/LOCK.json']
raw=json.dumps({k:hashlib.sha256((home/k).read_bytes()).hexdigest() for k in files},
               indent=2,sort_keys=True)+"\n"
dest=home/'LOCK.json'
if not dest.exists():
    with dest.open('x') as f:f.write(raw)
if dest.read_text()!=raw:raise ValueError("changed")
print(hashlib.sha256(raw.encode()).hexdigest())
