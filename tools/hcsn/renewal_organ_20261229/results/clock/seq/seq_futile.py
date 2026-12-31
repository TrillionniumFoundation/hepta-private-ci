"""Independent finite tail tests for seq_room. Synthetic input only."""
from pathlib import Path
import sys,json,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seq_e import Gate
from seq_room import fastest_extra

def run():
    legal=[(w-r,r)for r in range(3)for w in range(3-r)]
    samples=[]
    for pre,remain in (([(2,0)]*409,4), ([(2,0)]*408,4),
                       ([(0,0)]*500+[(2,0)]*14,4), ([(0,0)]*500,4),
                       ([(2,0)]*413,0)):
        gate=Gate(1)
        for x in pre:gate.feed(*x)
        before=gate.report()
        target=fastest_extra(gate,remain)
        if gate.report()!=before:raise RuntimeError('state changed')
        minima=[None]*3
        count=0
        for seq in itertools.product(legal,repeat=remain):
            # Independent step via a direct integer shift and product, no seq_e.step.
            hits=[None if h is None else 0 for h in gate.hits]
            states=list(gate.data)
            for n,(g,r)in enumerate(seq,1):
                for i,x in enumerate(((256*g-1),(16-256*r))):
                    if hits[i]is not None:continue
                    total=0
                    result=[]
                    for k,(old,e)in enumerate(states[i],1):
                        y=old*(131072+(x<<(8-k)))//131072
                        while y<(1<<60):y*=2;e-=1
                        while y>=(1<<61):y//=2;e+=1
                        result.append((y,e))
                        total+=y*(1<<max(0,e-gate.b-3))//(1<<max(0,gate.b+3-e))
                    states[i]=result
                    if total>=gate.t:hits[i]=n
            for i,v in enumerate(hits+[None if None in hits else max(hits)]):
                if v is not None and(minima[i]is None or v<minima[i]):minima[i]=v
            count+=1
        if tuple(minima)!=target:raise ArithmeticError('futility mismatch')
        samples.append(dict(prefix=gate.n,remaining=remain,legal_tails=count,minima=minima))
    spent=[]
    for n in (384,412,413,65536):
        gate=Gate(1)
        spent.append(dict(n=n,bounds=fastest_extra(gate,n)))
    gate=Gate(1)
    for _ in range(4096):gate.feed(-2,2)
    remaining=fastest_extra(gate,65536-4096)
    return dict(exhaustive=samples,fresh=spent,negative_4096_of_65536=remaining)

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2))
