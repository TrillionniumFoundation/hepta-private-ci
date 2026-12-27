"""Robust service floors via exact supporting lines of the fixed-hinge control problems."""
import sys
from pathlib import Path
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent/'e6_terminal_dp'))
from exact import *

FLOORS=tuple(map(F,('0','1/4','1/2','3/4','9/10','19/20','99/100','1')))
SEED=1081341217
FIXED='098ab43462b4ab9329d86a1c52fe7ca17e7b348003760801a466d551cc88c87f'
def write(name,z):
    b=raw(z)
    with (DIR/name).open('xb') as f:f.write(b)
    print(name,len(b),sha(b),flush=True)

def hull(lines):
    # intercept a = unrestricted value, slope b = mandatory minus unrestricted.
    # For equal slopes keep greatest intercept, then smaller eta.
    ordered=sorted(lines,key=lambda t:(t[1],-t[0],t[2]))
    left=[]
    chain=[]
    for line in ordered:
        a,b,e=line
        if chain and chain[-1][1]==b:continue
        while chain:
            u,v,z=chain[-1]
            cross=F(u-a,b-v)
            if len(chain)==1 or cross>left[-1]:break
            chain.pop()
            left.pop()
        left.append(cross if chain else None)
        chain.append(line)
    knots=sorted({F(0),F(1)}|{x for x in left[1:] if 0<x<1})
    return knots

def design():
    assert digest(HERE/'design.json')==FIXED
    old=json.loads((HERE/'design.json').read_bytes())
    assert old['source']==digest(HERE/'exact.py')
    samples=sample(FIT,64)
    batch=samples['plain']+samples['stress']
    assert tag(batch)==old['panels']
    shapes=[graph(p)[0] for p in batch]
    cuts=sorted({c+d for g in shapes for h,c,p,m in g for d in (-S,0,S)})
    den=len(shapes)*DEN[-1]
    scores=[[-e*(den//(4*S))]*2 for e in cuts]
    for g in shapes:
        for z,(a,b) in zip(scores,bulk(g,cuts),strict=True):
            z[0]+=a
            z[1]+=b
    assert sha(raw([cuts,scores]))==old['grid']
    lines=[(a,b-a,e) for e,(a,b) in zip(cuts,scores,strict=True)]
    assert max(b for a,b,e in lines)<=0
    def select(r):
        vals=[a*r.denominator+b*r.numerator for a,b,e in lines]
        mx=max(vals)
        i=vals.index(mx)
        return dict(eta=cuts[i],ties=vals.count(mx),value=str(F(mx,den*r.denominator)),
                    J=float(F(mx,den*r.denominator)))
    knots=hull(lines)
    chosen={str(x):select(x) for x in FLOORS}
    ranges=[]
    for x,y in zip(knots,knots[1:]):
        m=select((x+y)/2)
        e=m['eta']
        a,b,_=lines[cuts.index(e)]
        # A line maximal at both endpoints is maximal on their whole closed interval.
        for r in (x,y):assert F(select(r)['value'])==(a+b*r)/den
        ranges.append(dict(eta=e,intercept=str(F(a,den)),slope=str(F(b,den)),lo=str(x),hi=str(y)))
    assert all(chosen[str(k)]['eta']==old['arms'][k]['eta'] for k in (0,1))
    report=dict(frozen=FIXED,grid=old['grid'],code=digest(DIR/'theta.py'),protocol=digest(DIR/'PROTOCOL.zh.md'),
        seed=SEED,n=1024,rates=chosen,intervals=ranges,endpoints={str(x):select(x) for x in knots})
    print([(k,v['eta'],v['J']) for k,v in chosen.items()],len(ranges))
    write('floors.json',report)
if __name__=='__main__':design()
