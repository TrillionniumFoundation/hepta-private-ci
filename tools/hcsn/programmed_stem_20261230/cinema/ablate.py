"""Remove the two changed physical columns while retaining the new parsing and graph code."""
from pathlib import Path
import sys,json
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from scene import *
from head import factors,physical_score,request
import numpy as np
def run(folder):
    g=basic(load(folder,'kb.txt'),None,None)
    m=Head()
    old=m.w.copy()
    for i in (0,4):old[i,:,16]=old[i,:,2]
    assert h(old.tobytes())=='a544cf5509c1865c7b65af9fdaa1a5963402717394391a17ad9f34401b8d8839'
    count=int((old!=m.w).sum())
    old_scores=np.stack([physical_score(factors(2048,30,16),w) for w in old])
    rows=np.argwhere(((old_scores>0)!=(m.scores>0)).any(0)).tolist()
    assert count==32 and rows==[[7,16]]
    assert m.decode([request(2048,30,16,w,m.x[7],m.y[16]) for w in old])==()
    assert m.predict((7,16))[0]==(17,)
    out=dict(before=h(old.tobytes()),after=h(m.w.tobytes()),floats=count,
             bytes=sum(a!=b for a,b in zip(old.tobytes(),m.w.tobytes())),events=rows,by={})
    for i in (1,2,3):
        questions=raw(folder,f'{i}_dev.txt').decode().splitlines()
        for mode,marked in [('plain',False),('marked',True)]:
            name=mode+str(i)
            z=Counter()
            for line in questions:
                q,gold=line.split('\t')
                x=g.read(q,m,marked)
                first=x['value']
                previous=() if x['selected']==(7,16) else first
                a,b=set(previous)==set(gold.split('|')),set(first)==set(gold.split('|'))
                z.update(n=1,old=int(a),new=int(b),gain=int(b and not a),loss=int(a and not b),
                         changed=int(previous!=first))
            assert z['new']==json.loads((D/'DEV1.json').read_bytes())['by'][name]['summary']['correct']
            z['prior_pipeline']=json.loads((D/'DEV0.json').read_bytes())['by'][name]['summary']['correct']
            out['by'][name]=z
    print(json.dumps(out,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(Path(sys.argv[1]))
