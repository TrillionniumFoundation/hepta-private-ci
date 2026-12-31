"""Check exact edit invariance across two JS runtimes. Reverify the local obstruction."""
from pathlib import Path
import hashlib,json,sys,subprocess,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pf_minimum_physical as ref
from collections import Counter
import numpy as np
if not __debug__:
    raise ValueError('assertions required')
p=subprocess.run(['node','pf_minimum.cjs'],capture_output=True,timeout=600,check=True)
a=json.loads(ref.pinned(Path('pf_minimum.json'),ref.CANONICAL))
b=json.loads(p.stdout)
d=[]
def compare(x,y,key):
    if type(x) is not type(y) and not (isinstance(x,(int,float)) and isinstance(y,(int,float))):
        raise ValueError(key)
    if isinstance(x,dict):
        assert x.keys()==y.keys()
        for k in x:compare(x[k],y[k],key+'_'+k)
    elif isinstance(x,list):
        for i,(u,v) in enumerate(zip(x,y,strict=True)):compare(u,v,key+'_'+str(i))
    elif x!=y:d.append((key,x,y))
compare(a,b,'')
counts=Counter()
max_abs={}
for key,x,y in d:
    s=re.sub('[0-9]+','#',key)
    counts[s]+=1
    if s=='_obstruction_multipliers_#':
        assert int(x)>0 and int(y)>0
    elif s=='_obstruction_inversePerturbationBounds_#':
        assert 0<x<1 and 0<y<1
    elif s in ('_obstruction_fastHidden_#_#','_records_#_consumer_inputDrift'):
        assert abs(x-y)<=2**-40
    elif s in ('_records_#_consumer_minimumSigned','_records_#_priorMargin','_records_#_nearestMargin'):
        assert (x>=.25)==(y>=.25) and abs(x-y)<1e-8
    else:
        raise ValueError(key)
    if not isinstance(x,str):
        max_abs[s]=max(abs(x-y),max_abs.get(s,0))
o=b['obstruction']
M=(np.array(o['fastHidden'])*np.array(o['y'])[:,None])[o['ids']]
lam=list(map(int,o['multipliers']))
verify=ref.load(Path(sys.argv[1]),ref.VERIFY).verify_linear_infeasibility
p0=verify(M,np.full(8,.125),lam)
assert p0['verified']
lam[0]+=1
assert not verify(M,np.full(8,.125),lam)['verified']
print(json.dumps(dict(node=subprocess.check_output(['node','--version']).decode().strip(),
    node_bytes=len(p.stdout),node_digest=hashlib.sha256(p.stdout).hexdigest(),archive=ref.CANONICAL,
    count=len(d),changes=counts,bounds=max_abs,records=len(a['records']),
    same_weights=True,proof=p0['argument_sha256'],bad_multiplier_rejected=True),sort_keys=True))
