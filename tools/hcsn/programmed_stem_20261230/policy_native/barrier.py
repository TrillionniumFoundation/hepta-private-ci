"""Independent 112-atom feasibility test with one extra deterministic path. No HIA import needed."""
from functools import lru_cache
from audit import one
from solver import GUARD,read
def barrier(relaxed=False,require_extra=True):
    # Class-major bit order. Blocks of 7 encode each class's original call-position worlds.
    rows=one(read(GUARD/'PROGRAMS.json')['s5'])
    profile=[rows[x+16*j] for x in range(16) for j in range(7)]
    mandatory=sum(1<<i for i,(out,n) in enumerate(profile) if out is not None)
    expired=[sum(1<<i for i,(out,n) in enumerate(profile) if n<=d) for d in range(7)]
    masks=[[(1<<(7*(q+1)))-1 ^ sum(1<<(7*x+j) for x in range(16)) for q in range(15)] for j in range(1,7)]
    attempts=[]
    @lru_cache(None)
    def feasible(d,u,status):
        # 0 = off the special path, 1 = class 4 with threshold 0 not yet fired, 2 = already fired.
        if not u:
            assert not status
            return True
        if (u.bit_length()-1)//7==((u&-u).bit_length()-1)//7:
            if status:assert (u.bit_length()-1)//7==4
            return True
        if not (u&mandatory) and not status:return True
        if d==6 or (not relaxed and expired[d]&u):return False
        for q in range(15):
            yes=u&masks[d][q]
            no=u^yes
            yflag=nflag=0
            if status:
                trigger=(q==0 and status==1)
                if (4<=q)^trigger:yflag=2 if trigger else status
                else:nflag=2 if trigger else status
            y=feasible(d+1,yes,yflag)
            n=feasible(d+1,no,nflag) if d==0 or y else False
            if d==0:attempts.append([q,y,n])
            if y and n:return True
        return False
    value=feasible(0,(1<<112)-1,int(require_extra))
    n=feasible.cache_info().currsize
    feasible.cache_clear()
    return dict(possible=value,states=n,root=attempts)
def report():
    return {k:barrier(*v) for k,v in [('old_only',(False,False)),('add_class4_threshold0',(False,True)),
                                      ('relax_deadlines',(True,True))]}
if __name__=='__main__':
    from protocol import dump
    from native import ROOT
    r=report()
    print(r)
    dump(ROOT/'BARRIER.json',r)
