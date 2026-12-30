import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
files=["PROTOCOL_ZH.md","StateActivity.java","StateTest.java","votes.py","exercise.py",
       "../action_mobile_read/LOCK.json"]
raw=json.dumps({k:hashlib.sha256((root/k).read_bytes()).hexdigest() for k in files},
               sort_keys=True,indent=2)+"\n"
if not (root/"LOCK.json").exists():
    with (root/"LOCK.json").open("x") as f:f.write(raw)
if (root/"LOCK.json").read_text()!=raw:raise ValueError("source drift")
print(hashlib.sha256(raw.encode()).hexdigest())
