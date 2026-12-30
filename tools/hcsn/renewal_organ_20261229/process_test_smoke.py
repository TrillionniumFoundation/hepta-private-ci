import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_test import run,digest
d=Path(sys.argv[1])
c=Path(sys.argv[2])
w=Path(sys.argv[3])
b=d.read_bytes()
assert digest(b)=='4abd2bc218ff1486b77652088b7ae5142ce15ef94c222a1ecb9cf861f9d7334c'
with (w/'clean').open('xb')as f:
 for z in map(json.loads,b.splitlines()):
  z.pop('states')
  f.write((json.dumps(z)+'\n').encode())
s=run(w/'clean',c,w/'scratch',digest((w/'clean').read_bytes()))
print(json.dumps(s,sort_keys=True,indent=1))
