from reduced import *
from native import compile_one
def variants(p):
    yield 'natural',p
    yield 'no_fail',dict(p,failure_probability=0.)
    q=dict(p,latency_price=.005,read_price=[.01]*6,read_delay=[1]*6,repair_price=.01)
    yield 'cheap',q
    yield 'clean',dict(q,failure_probability=0.)
    yield 'unreliable',dict(q,failure_probability=.1,reliability=[.6]*6)
    yield 'reliable',dict(q,failure_probability=.1,reliability=[.9]*6)

def run(n=256):
    counts={}
    for i,base in enumerate(worlds.sample(173459841,n,'dev')):
        for name,p in variants(base):
            c=counts.setdefault(name,Counter())
            strong=retime(p,baseline(p)[2])
            for w,t in deterministic(strong):
                size,d,x,stats,lo,hi=optimize(p,t)
                c[(size,d)]+=1
                if size<2: continue
                if hi>=EPS:
                    c['some']+=1
                    c['all']+=int(lo>=EPS)
                    c['one_closure']+=int(max(n for a,b,n in stats)>0)
                    c['stopped']+=int(max(a.n-b.n for a,b,n in stats)>0)
                    d,r=compile_one(p,x,'direct')
                    c['pass']+=int(d is not None)
                    if c['some']==1:
                        print(i,name,float(lo),float(hi),w,serial(singleton(t)),serial(singleton(x)),flush=True)
    print(counts)
if __name__=='__main__': run()
