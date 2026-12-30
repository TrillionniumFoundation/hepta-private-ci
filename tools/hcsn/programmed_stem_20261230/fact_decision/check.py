"""Second reconstruction. Examine only path and input queries. Validate all 21 x 2048 readout signs."""
from pathlib import Path
import json,sys,hashlib,base64,zlib,itertools,functools
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'stem_capacity')]
from bank import compile_layout,physical,events
from features import Basis,sha,pack
def load_head(h):
    raw=zlib.decompress(base64.b64decode(h['zlib_f32'],validate=True))
    assert len(raw)==8192 and sha(raw)==h['sha256']
    return np.frombuffer(raw,'<f4')
def extract(weights):
    # Every address via a separate first-event state and the corresponding complete second-step gate.
    n=16
    x,y=events(n)
    state,gate,scale=physical(compile_layout(2048,30,n),2048,x,y)
    result={}
    for k,w in weights['heads'].items():
        mat=load_head(w)
        scores=scale*((state.astype(np.float64)*mat)@gate.T.astype(np.float64))
        assert abs(scores).min()>.94
        result[k]=scores>0
        assert int((scores<=0).sum())==w['price']
    return result
def verify(src,out,signals,decisions,tag):
    groups=json.loads((src/(tag+'_batch.json')).read_bytes())
    basis=Basis(groups)
    # Direct scan over all available groups. No subset generator or edit bit-vector used here.
    unique=[]
    for g in groups:
        e,skip=basis.lex.encode(g)
        if not skip and all(len(c)==1 for c in e.values()):unique.append(e)
    @functools.lru_cache(None)
    def alt(path):
        table={(a,r):(y,) for a,r,y in path}
        return max((len(e) for e in unique if e.items()<=table.items() and
          all(e.get(ar,basis.parent.get(ar))==v for ar,v in table.items())),default=0)
    x=json.loads((signals/(tag+'_input.json')).read_bytes())
    ans=json.loads((out/(tag+'_answers.json')).read_bytes())
    control=json.loads((decisions/(tag+'_decisions.json')).read_bytes())
    heads=extract(json.loads((D/'WEIGHTS.json').read_bytes()))
    assert heads.keys()==control.keys()
    n=count=0
    for j,(sample,t) in enumerate(zip(ans,x,strict=True)):
        p,d=sample['bound']
        assert (t is None)==(p['agree'] is None)
        if t is not None:
            path=tuple(map(tuple,d['winner']))
            m=alt(path)
            assert (int(m>0)+2*(m>1)+4*(m==len(path))+8*(d['terminals']==1))==t[0]
            count+=1
        for k,scores in heads.items():
            assert control[k][j]==(0 if t is None else int(scores[tuple(t)]))
            n+=1
    return dict(paths=alt.cache_info().currsize,inspected=count,signals=len(x),scores=2048*len(heads),decisions=n)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    a=list(map(Path,sys.argv[1:]))
    print(json.dumps({tag:verify(*a,tag) for tag in ['dev','new']},sort_keys=True,indent=1))
