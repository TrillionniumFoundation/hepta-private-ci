"""Post-confirmation quantization audit of the fixed probes. No retuning."""
from study import NAMES,probes,load,anonymize,np,HERE,digest
from harness import actor,record,json
import integer,tempfile
from itertools import product


def keys(center,bits):
    # All exact nearest grid values, with both endpoints included at a tie.
    d=1<<(integer.S-bits)
    lo=(center-integer.COST+d//2-1)//d
    hi=(center+integer.COST+d//2)//d
    assert np.all((hi>=lo)&(hi-lo<=1))
    return lo,hi


def duplicate(data):
    code=np.ascontiguousarray(data).view('V24').reshape(-1)
    idx=np.argsort(code)
    same=np.flatnonzero(code[idx[:-1]]==code[idx[1:]])
    if not len(same):return None
    return int(idx[same[0]]),int(idx[same[0]+1])


def classify(center,bits):
    lo,hi=keys(center,bits)
    sure=np.flatnonzero(np.all(lo==hi,axis=1))
    pair=duplicate(lo[sure])
    if pair:
        a,b=map(int,sure[list(pair)])
        assert np.array_equal(lo[a],hi[b]) and np.array_equal(hi[a],lo[b])
        return dict(status='collision',pair=[a,b],record=lo[a].tolist())
    extra=[]
    for choice in product((0,1),repeat=3):
        if not any(choice):continue
        choose=np.array(choice,dtype=np.int64)
        active=(hi-lo>=choose).all(axis=1)
        extra.append(lo[active]+choose)
    grid=np.concatenate([lo,*extra])
    if duplicate(grid):return dict(status='unresolved')
    return dict(status='unique',additional=len(grid)-len(center))


def main():
    controls=probes()[0]
    summary={}
    with tempfile.TemporaryDirectory(dir=HERE)as folder:
        exe=integer.build(folder)
        for key in NAMES:
            cfg,pin=load(key)
            t,g,T,secret=anonymize(cfg,NAMES.index(key))
            x,_,_=record(actor(cfg),controls,secret['bus'])
            report,c,sign=integer.certify(exe,t,x,controls)
            assert np.min(abs(sign))>3000
            cells=[classify(c,n)for n in range(25)]
            summary[key]=dict(hash=pin,status=cells)
    common=[n for n in range(25)if all(r['status'][n]['status']=='unique' for r in summary.values())]
    impossible=[n for n in range(25)if any(r['status'][n]['status']=='collision'for r in summary.values())]
    return dict(results=summary,all_unique=common,at_least_one_collision=impossible,
                files={s:digest(s)for s in ('precision.py','seal.json','results.json')})


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
