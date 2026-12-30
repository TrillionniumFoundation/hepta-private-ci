"""Default verification requires no HIA compiler. Pass --deps for a native rebuild, edit and replay."""
import argparse,tempfile
from functools import lru_cache
from audit import audit,one,literal
from barrier import report
from solver import read,GUARD
from run import exercise,lock
from repair import repair
from native import Kernel,ROOT,sha,generate
from teach import load
from world import pack,dump
def retained(relax):
    rows=one(read(GUARD/'PROGRAMS.json')['s5'])
    alt=[rows[x+16*j] for x in range(16) for j in range(7)]
    protect=sum(1<<i for i,(out,n) in enumerate(alt) if out is not None)
    expired=[sum(1<<i for i,(out,n) in enumerate(alt) if n<=d) for d in range(7)]
    masks=[[(1<<(7*(q+1)))-1 ^ sum(1<<(7*x+j) for x in range(16)) for q in range(15)] for j in range(1,7)]
    # An extra obligation is carried only until the first query at t=0. On firing it becomes
    # an ordinary slot requirement on (x=4, slot=d+1), reducible to a single extra bit.
    @lru_cache(None)
    def search(d,u,extra):
        if not u:return 0
        if (u.bit_length()-1)//7==((u&-u).bit_length()-1)//7:return (u&protect).bit_count()
        score=0 if not extra else -1000
        if d==6 or (not relax and expired[d]&u):return score
        for q in range(15):
            yes=u&masks[d][q]
            must=extra
            if extra==-1:
                must=(1<<(7*4+d+1)) if q==0 else -1
            if must==-1:
                a,b=(-1,0) if q>=4 else (0,-1)
            else:
                assert not must or must&u
                a,b=yes&must,must&~yes
            v=search(d+1,yes,a)+search(d+1,u^yes,b)
            score=max(v,score)
        return score
    x=search(0,(1<<112)-1,-1)
    n=search.cache_info().currsize
    search.cache_clear()
    return dict(maximum=x,states=n)
def basic():
    lock()
    assert (ROOT/'policy.hepta').read_bytes()==generate()
    assert sha(generate())==read(ROOT/'BUILD.json')['source']
    assert pack(audit())==(ROOT/'AUDIT.json').read_bytes()
    assert report()==read(ROOT/'BARRIER.json')
    z=read(ROOT/'REPAIR.json')
    w=load(z['bank'])
    assert literal(w,4,0,0)[0]==4
    prev=one(read(GUARD/'PROGRAMS.json')['s5'])[:112]
    now=one(w)[:112]
    assert all(a[1]>=b[1] for a,b in zip(prev,now))
    n=sum(a[0]!=None and b[0]!=None for a,b in zip(prev,now))
    results=dict(hard=retained(False),relaxed=retained(True))
    assert results['hard']['maximum']==n==z['optimum'][1]
    return results
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--deps',type=lambda s:ROOT.joinpath(s).resolve())
    args=p.parse_args()
    for n,h in read(ROOT/'MANIFEST.json').items():assert sha((ROOT/n).read_bytes())==h
    assert basic()==read(ROOT/'BOUND.json')
    print('Literal paths, witness, slot and relaxation upper bounds matched',flush=True)
    if args.deps:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            k=Kernel(args.deps,tmp)
            assert pack(exercise(k))==(ROOT/'RECORD.json').read_bytes()
            assert pack(repair(k))==(ROOT/'REPAIR.json').read_bytes()
        print('Native HIA replay and exact physical edits matched',flush=True)
if __name__=='__main__':main()
