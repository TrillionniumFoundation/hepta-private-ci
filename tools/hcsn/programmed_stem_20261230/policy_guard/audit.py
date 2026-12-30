"""Independent scalar recursion with class-major storage, and literal replay of all active commands."""
from functools import lru_cache
from itertools import combinations
from protocol import *
from teach import load
def literal(words):
    res=[]
    for x in range(16):
        for slot in range(7):
            i=1
            path=[]
            while True:
                w=words[i]
                possible={a for a in range(16) if sum(int((a<=t)!=v) for t,v in path)<=1}
                assert x in possible
                if w&16384:
                    out=((w>>9)&15 if w&8192 else None)
                    assert (out==x)==(possible=={x})
                    assert (out is not None)==(len(possible)==1)
                    assert bool(w&32768)==bool(out is not None and 0<slot<=len(path))
                    res.append((out,len(path),tuple(path)))
                    break
                assert len(path)<6 and len(possible)>1
                q=(w//16 if w&256 else w)%16
                assert q<15 and bool(w&256)==any(t==q for t,v in path)
                y=int((q>=x)^(len(path)+1==slot))
                path.append((q,y))
                i=i+i+y
    return res
# Seven consecutive bits per class. Each successful clean case has reward 114, faulty cases 1.
UNIT=673
HITS=sum(1<<(7*i) for i in range(16))
MASKS=[[(1<<(7*q))-1 ^ (HITS<<k) for q in range(1,16)] for k in range(1,7)]
def merit(profile):
    return sum(UNIT*((114 if k%7==0 else 1) if o is not None else 0)-n for k,(o,n,p) in enumerate(profile))
def alternate(profile):
    required=sum(1<<k for k,(o,n,p) in enumerate(profile) if o is not None)
    expired=[sum(1<<k for k,(_,n,p) in enumerate(profile) if n<=h) for h in range(7)]
    @lru_cache(None)
    def search(u,d):
        if not u:return 0
        if (u.bit_length()-1)//7==((u&-u).bit_length()-1)//7:
            return UNIT*(u.bit_count()+113*(u&HITS).bit_count())
        best=None if u&required else 0
        if u&expired[d]:return best
        for yes in MASKS[d]:
            plus=u&yes
            v=search(plus,d+1)
            if v is None:continue
            w=search(u-plus,d+1)
            if w is None:continue
            score=v+w-u.bit_count()
            if best is None or score>best:best=score
        return best
    result=search((1<<112)-1,0)
    n=search.cache_info().currsize
    search.cache_clear()
    return dict(value=result,visited=n)
def pairs(old,child):
    counter={}
    for i,j in combinations(range(112),2):
        if old[i][2]!=old[j][2]:continue
        for key,k in [('saving',1),('coverage',0)]:
            if key in counter:continue
            v,w=child[i][k],child[j][k]
            if k==0 and (v==None)==(w==None):continue
            if v==w:continue
            counter[key]=dict(worlds=[divmod(i,7),divmod(j,7)],old=old[i],alternatives=[child[i],child[j]])
    return counter
def audit():
    programs=read(ROOT/'PROGRAMS.json')
    profiles={k:literal(w) for k,w in programs.items()}
    for i,b in enumerate(read(ROOT/'BANKS.json')):
        k='old' if not i else 's%d'%i
        assert load(b)==programs[k]
        if i>0:
            end=profiles['s5']
            for p,q,r in zip(profiles['s%d'%(i-1) if i>1 else 'old'],profiles[k],end,strict=True):
                assert p[1]>=q[1]>=r[1]
                assert (p[0]!=None)<=(q[0]!=None)<=(r[0]!=None)
    assert profiles['s5']==profiles['best_compatible']==profiles['no_logs']
    bounds={}
    for src,dst in [('old','s5'),('uniform','uniform'),('greedy','greedy'),('free','unconstrained')]:
        p=profiles[src] if src!='free' else [(None,6,())]*112
        y=alternate(p)
        assert y['value']==merit(profiles[dst])
        bounds[src]=y
    old=profiles['old']
    return dict(paths=len(profiles)*112,distinct_old_classes=len({z[0] for z in old}-{None}),
                bounds=bounds,indistinguishable=pairs(old,profiles['s5']))
if __name__=='__main__':
    z=audit()
    dump(ROOT/'AUDIT.json',z)
    print(z)
