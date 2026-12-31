"""Old panel retention and constructive new failures, separate from the address upper bound."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import json,sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from role import (D,E,BASE,ACTIVE,d,h,pf,Readout,need,flag,load,execute)
from analysis import witness
import numpy as np

def probes():
    cases=defaultdict(list)
    for box,noun in [('jar','coins'),('tray','counters'),('room','stamps'),('shelf','books')]:
        for a,b in [('2','1'),('23','5'),('90','37'),('2048','812'),('17.5','0.5')]:
            left=f'A {box} now has {a} {noun}. '
            right=f' How many {noun} were there initially?'
            incoming=f'{b} were added to the {box} from the store.'
            outgoing=f'{b} were added to the store from the {box}.'
            need(incoming!=outgoing)
            tokens=lambda x:Counter(re.findall('[a-z]+|[0-9]+',x))
            need(tokens(incoming)==tokens(outgoing))
            for key,phrase,target in [
                ('gain',f'{b} were added.',F(a)-F(b)),
                ('incoming',incoming,F(a)-F(b)),
                ('outgoing',outgoing,F(a)+F(b)),
                ('active',f'A porter added {b}.',F(a)-F(b)),
                ('synonym',f'{b} were deposited.',F(a)-F(b)),
                ('negative',f'{b} were not added.',F(a)),
                ('other_subject',f'{b} were added to the store.',F(a)),
                ('indirect_source',f'{b} were added to the store from the blue {box}.',F(a)+F(b))]:
                cases[key].append((left+phrase+right,target))
    return cases

def control(model,old):
    examples=probes()
    text,answer=witness()
    examples['original']=[(text,F(answer))]
    output={}
    for name,records in examples.items():
        texts=[z[0] for z in records]
        arms={k:execute(model,texts,k) for k in ['never','bag','passive','role']}
        need(arms['role']==execute(model,texts,'role',True))
        need(arms['never']==execute(old,texts,'role'))
        counts={}
        for k,rows in arms.items():
            scores=np.array([0 if p[0] is None else 1 if F(p[0])==target else -4
                            for p,(_,target) in zip(rows,records,strict=True)],dtype='i1')
            counts[k]=d.score(scores)
        output[name]=dict(scores=counts,triggered={k:sum(flag(t,k) for t in texts) for k in arms},
            reached=sum(any(z[:2]==[5,5] for z in p[2]) for p in arms['role']),
            stream=h(d.pack(arms)))
    return output

def panels(work):
    p=Readout((work/'confluence/child.u8').read_bytes(),BASE)
    r=load(work/'confluence')
    results=json.loads((D/'BOUNDS.json').read_bytes())
    paths,_,views=d.inputs(work)
    out={}
    for src,texts in views.items():
        old=results['panels'][src]
        base=execute(p,texts,'never')
        role=execute(r,texts)
        passive=execute(r,texts,'passive')
        direct=execute(r,texts,'role',True)
        need(base==execute(p,texts,'role') and role==direct)
        need(h(d.pack(base))==old['streams']['joint'])
        state=d.ag.state if src=='CO' else d.grade_new.state
        labels=d.reveal(src,paths[src])
        def score(values):
            return np.array([{'Y':1,'X':-4,'-':0}[state(v[0],t)]
                             for v,t in zip(values,labels,strict=True)],dtype='i1')
        before=score(base)
        info={}
        for arm,values in [('role',role),('passive',passive)]:
            after=score(values)
            info[arm]=dict(stream=h(d.pack(values)),scores=d.score(after),
                        changes=sum(u!=v for u,v in zip(values,base,strict=True)),
                        flags=sum(flag(t,arm) for t in texts),transitions=d.flows(before,after),
                        lost_correct=int(((before==1)&(after!=1)).sum()),
                        new_wrong=int(((before!=-4)&(after==-4)).sum()))
        out[src]=dict(baseline=d.score(before),baseline_stream=h(d.pack(base)),direct_exact=True,
                      disabled_exact=True,arms=info)
    return dict(model=r.digest,reused_panels=out,manufactured=control(r,p))

if __name__=='__main__':
    if not __debug__:raise ValueError('requires assertions')
    print(json.dumps(panels(Path(sys.argv[1])),sort_keys=True,indent=1))
