from pathlib import Path
import hashlib,json
here=Path(__file__).resolve().parent
names=["SPLIT_LOCK.json","STAGE_PLAN_ZH.md","WRITES.json","view_events.py","neuron.py","suite.py","score.py"]
b=(json.dumps({k:hashlib.sha256((here/k).read_bytes()).hexdigest() for k in names},sort_keys=True,indent=2)+"\n").encode()
p=here/"LOCK.json"
if not p.exists():
    with p.open("xb") as f:f.write(b)
if p.read_bytes()!=b:raise ValueError("frozen experiment changed")
print(hashlib.sha256(b).hexdigest())
