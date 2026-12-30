"""One additional threshold-dependent obligation. Maximize retained S5 slot answers under its original deadlines."""
import sys,tempfile
from functools import lru_cache
from native import Kernel,ROOT,ensure,TAG
from solver import profiles,read,GUARD,encode,independent,decode,saved_profile
from protocol import dump,accepted,table,feature_fault
from teach import Cell,bits,undo,load
from develop import install
def repair(k):
    programs=read(GUARD/'PROGRAMS.json')
    current=programs['s5']
    old=table(current)
    allmask=(1<<112)-1
    required=accepted(old)
    deadlines=[sum(1<<i for i,z in enumerate(old) if z['calls']<=d) for d in range(7)]
    step=sum(1<<(16*j) for j in range(7))
    split=[[step*((1<<(t+1))-1)^(65535<<(16*(h+1))) for t in range(15)] for h in range(6)]
    def follow(d,s,status,t):
        left=s&split[d][t]
        hit=status==1 and t==0
        out=(4<=t)^hit
        v=2 if hit else status
        return (left,v if out else 0),(s^left,0 if out else v)
    def sole(s):
        if not s:return None
        x=((s&-s).bit_length()-1)%16
        return x if s&(step<<x)==s else None
    index={}
    visited=0
    @lru_cache(None)
    def value(d,s,status):
        nonlocal visited
        if not s:
            ensure(not status)
            return TAG
        x=sole(s)
        if x!=None:
            ensure(not status or x==4)
            return encode(0,(s&required).bit_count(),0)
        decline=0 if status else encode(0,0,673*s.bit_count())
        if d==6 or deadlines[d]&s:return decline
        children=[]
        for t in range(15):
            for u,a in follow(d,s,status,t):
                children.append(value(d+1,u,a))
        got=k.choose(s.bit_count(),decline,children)
        ensure(got==independent(s.bit_count(),decline,children))
        visited+=1
        index[d,s,status]=got[1]
        return got[0]
    optimum=decode(value(0,allmask,1))
    tokens=[0]*128
    def emit(d,s,status,used,i):
        if not s:return
        action=index.get((d,s,status),0)
        if not action:
            x=sole(s)
            tokens[i]=(2<<20)+(32 if x==None else x+16*int(not s&65535))
            return
        t=action-1
        ensure(t<15)
        tokens[i]=(1<<20)+(used<<4)+t
        for y,(u,a) in zip((1,0),follow(d,s,status,t)):
            emit(d+1,u,a,used|1<<t,2*i+y)
    emit(0,allmask,1,0,1)
    candidate=k.rewrite(current,current,tokens,2048)
    w=candidate['weights']
    rows=table(w)
    metrics=saved_profile(old,rows)
    got=feature_fault(w,4,0)
    assert got['pred']==4 and metrics['slower']==0
    check=(0,(accepted(rows)&required).bit_count(),sum(z['calls']+673*int(z['pred']==None) for z in rows))
    assert optimum==check
    c=Cell(2048)
    _,init=install(c,current)
    child,tx=install(c,w)
    ensure(child['flips']==candidate['fee'] and load(child)==w)
    reverse=k.rewrite(w,w,candidate['restore'],candidate['fee'],True)
    undo(c,*tx)
    ensure(bits(c)[0]==reverse['weights']==current)
    undo(c,*init)
    return dict(optimum=optimum,visits=visited,slots=metrics,witness=got,tokens=tokens,bank=child,
                dropped=[(i%16,i//16) for i in range(112) if (required&~accepted(rows))>>i&1],
                feature=saved_profile(profiles(current,True)[112:],profiles(w,True)[112:]),
                old_dual=saved_profile(profiles(programs['old'],True),profiles(w,True)))
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        z=repair(Kernel(sys.argv[1],tmp))
        dump(ROOT/'REPAIR.json',z)
        print({k:v for k,v in z.items() if k not in ('bank','tokens')})
