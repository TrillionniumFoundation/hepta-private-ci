"""Setup for the published development panel. First argument is the prior directory."""
from pathlib import Path
import sys
OUT=Path(__file__).resolve().parent
if len(sys.argv)>1 and Path(sys.argv[1]).is_dir():
    DEP=Path(sys.argv.pop(1)).resolve()
else:
    DEP=OUT.parent/'e6_library_capacity'
assert DEP.is_dir() and (DEP/'source.py').is_file()
sys.path.insert(0,str(DEP))
from source import *
from smaller import certificate,assemble,check_gap
from search import feasible,priority
from swap import dist
from steer import concat,solve4,system4,pack,deficit
from itertools import combinations
assert HERE==DEP
assert digest(DEP/'frontier.json')=='bd054c64fc09fe77339436245fc5761de3ca1927c7fecaa2fc30e40a62027922'
def save(name,value,mode):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    assert len(raw)<84000
    p=OUT/name
    if mode=='run':
        with p.open('xb') as f:
            f.write(raw)
    elif mode=='verify':
        assert p.read_bytes()==raw
    else:
        assert mode=='dev'
    print(name,tag(value),len(raw),flush=True)
def get(name):
    return json.loads((OUT/name).read_text())

def rawdelta(row):
    return np.frombuffer(bytes.fromhex(row['delta']),dtype='<f8').copy()
