"""Finite structural envelopes. Offline identity with all 5040 normalized permutations."""
from pathlib import Path
import sys,os,json,itertools,hashlib
BASE=Path(os.environ.get('AV_PERIOD_DEPS',Path(__file__).resolve().parent)).resolve()
sys.path.insert(0,str(BASE))
if hashlib.sha256((BASE/'chooser_gate.py').read_bytes()).hexdigest()!='1323cda0cc181a330c2e642e743a17ea049002f4cf5ffefa480bb46192d2ebf0':
    raise ValueError('chooser identity')
import chooser_gate as g
ID=tuple(range(7))
def make():
    counts=[0,0]
    pairs=[]
    for child in itertools.permutations(ID):
        bounds=[]
        for a in (0,1):
            honest=g.simulate(ID,a,child)
            q=[honest]+[g.simulate(ID,a,child,i+1) for i in range(honest)]
            counts[a]+=len(q)
            bounds.extend((min(q),max(q)))
        pairs.append(bounds)
    return dict(paths=counts,bounds=pairs)
if __name__=='__main__':
    print(json.dumps(make(),separators=(',',':')))
