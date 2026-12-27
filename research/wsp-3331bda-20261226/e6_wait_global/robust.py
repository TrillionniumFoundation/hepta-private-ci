"""Exact erosion of superlevel sets in the ordered binary64 domain."""
from mix import *
from itertools import groupby


def at(key):return F(number(key))


def ceil_word(x,strict=False):
    v=float(x)
    if F(v)<x or (strict and F(v)==x):v=math.nextafter(v,math.inf)
    return bitkey(-0. if v==0 else v)


def floor_word(x,strict=False):
    v=float(x)
    if F(v)>x or (strict and F(v)==x):v=math.nextafter(v,-math.inf)
    return bitkey(0. if v==0 else v)


def runs(items,approved,value):
    start=None
    for p,ok in zip(items,approved,strict=True):
        if ok and p.val.J>=value:
            if start is None:start=p.lo
            stop=p.hi
        elif start is not None:
            yield start,stop
            start=None
    if start is not None:yield start,stop


def shrink(block,domain,r):
    # Membership is tested against the closest *forbidden* machine words.
    # The centre must protect both ends of the full real box as well.
    x,y=domain
    a,b=block
    left=max(ceil_word(x+r),ceil_word(at(a-1)+r,True))
    right=min(floor_word(y-r),floor_word(at(b+1)-r,True))
    if left<=right:return (left,right)
    return None


def minimum_inside(items,allowed,k,r):
    a=ceil_word(at(k)-r)
    b=floor_word(at(k)+r)
    rows=[p for idx,p in enumerate(items)if p.lo<=b and p.hi>=a]
    assert rows and all(ok for p,ok in zip(items,allowed,strict=True)if p.lo<=b and p.hi>=a)
    return min(p.val.J for p in rows),len(rows)


def solve(items,allowed,domain,radius):
    assert radius>=0 and domain[0]<=domain[1]
    levels=sorted(set(p.val.J for p,a in zip(items,allowed,strict=True)if a))
    def candidates(z):
        for block in runs(items,allowed,z):
            y=shrink(block,domain,radius)
            if y:yield y
    low=-1;high=len(levels)
    while high>low+1:
        mid=(low+high)//2
        if next(candidates(levels[mid]),None):low=mid
        else:high=mid
    if low<0:return None
    value=levels[low]
    spans=list(candidates(value))
    if low+1<len(levels):assert not list(candidates(levels[low+1]))
    a,b=max(spans,key=lambda q:at(q[1])-at(q[0]))
    chosen=bitkey(float((at(a)+at(b))/2))
    chosen=min(b,max(chosen,a))
    assert domain[0]<=at(chosen)-radius<=at(chosen)+radius<=domain[1]
    worst,n=minimum_inside(items,allowed,chosen,radius)
    assert worst==value
    return dict(worst=value,k=chosen,span=(a,b),pieces=n,components=len(spans))


def local_protection(items,base,anchor):
    yes=[True]*len(items)
    ref=base.val
    return dict(free=yes,per_J=[p.worst>=0 for p in items],
        components=[p.flags['worse_any']==0 for p in items],
        mix_components=[p.val.mean>=ref.mean and p.val.risk<=ref.risk
                        and p.val.calls<=ref.calls for p in items],
        old_support=[p.flags['more']==0 for p in items],
        preserve_target=[p.flags['lost_anchors']==0 for p in items],
        target_8=[p.flags['plan']==8 for p in items],
        commits=[p.flags['lost_commit']==0 for p in items],
        anchored_per_J=[p.worst>=0 and p.flags['lost_anchors']==0 for p in items],
        anchored_components=[p.flags['worse_any']==0 and p.flags['lost_anchors']==0 for p in items])


def optimum(items,allowed,source,unit,low,high,kind='mix'):
    pairs=[(i,p)for i,(p,ok)in enumerate(zip(items,allowed,strict=True))
            if ok and p.lo<=high and p.hi>=low]
    if not pairs:return None
    base=locate(items,source)
    def grade(p):
        if kind=='mix':return p.val.J
        if kind=='local':return p.local
        if kind=='first':return p.first
        raise ValueError(kind)
    best=max(grade(p)for i,p in pairs)
    selected=[(i,p)for i,p in pairs if grade(p)==best]
    def endpoints(p):return max(p.lo,low),min(p.hi,high)
    i,p=max(selected,key=lambda v:at(endpoints(v[1])[1])-at(endpoints(v[1])[0]))
    a,b=endpoints(p)
    u,v=at(a)-at(source),at(b)-at(source)
    return dict(index=i,feasible=len(pairs),tied=len(selected),lo=float(u),hi=float(v),
        lo_exact=str(u),hi_exact=str(v),left_tail=(a==LEFT),right_tail=(b==RIGHT),
        width=float(v-u),J=(p.val.J-base.val.J)/unit,mean=(p.val.mean-base.val.mean)/unit,
        risk=(base.val.risk-p.val.risk)/unit,calls=(base.val.calls-p.val.calls)/unit,
        worst=float(p.worst),local=p.local/unit,first=(p.first-base.first)/unit,
        last=(p.last-base.last)/unit,flags=p.flags)


def frontier(items,base,unit):
    pairs=[]
    top=None
    for x,rows in groupby(sorted(items,key=lambda t:t.worst,reverse=True),lambda t:t.worst):
        best=max(p.val.J for p in rows)
        if top is None or best>top:
            pairs.append([float(x),(best-base.val.J)/unit])
            top=best
    return pairs


def envelope(items,source,unit,protection):
    ref=locate(items,source)
    domain=at(source)-1,at(source)+1
    out={}
    for name in ('free','per_J','components','anchored_per_J'):
        allowed=protection[name]
        entries=[]
        for b in (None,32,30,28,26,24,22,20,18,16,14,12,10,8,6,4):
            r=F(1,2**b)if b is not None else F(0)
            state=solve(items,allowed,domain,r)
            m=dict(b=b,feasible=state is not None)
            if state:
                k=state['k'];q=locate(items,k)
                m.update(worst=(state['worst']-ref.val.J)/unit,centre=(q.val.J-ref.val.J)/unit,
                    shift=float(at(k)-at(source)),covered=state['pieces'],
                    width=float(at(state['span'][1])-at(state['span'][0])),blocks=state['components'])
            entries.append(m)
        for a,b in zip(entries,entries[1:]):
            if b['feasible']:assert a['feasible']and b['worst']<=a['worst']
        out[name]=entries
    return out


def plan(items,tables,w,U,bias,anchor):
    ref=locate(items,bias)
    masks=local_protection(items,ref,anchor)
    masks['plan_pmf']=[all(locate(seq,p.lo).pmf==w.ideal[f'{i:04d}']
                 for i,seq in enumerate(tables))for p in items]
    lo=ceil_word(at(bias)-1);hi=floor_word(at(bias)+1)
    best={k:optimum(items,keep,bias,U,lo,hi) for k,keep in masks.items()}
    best['entire']=optimum(items,masks['free'],bias,U,LEFT,RIGHT)
    for k in ('first','local'):best[k]=optimum(items,masks['free'],bias,U,lo,hi,k)
    cloud=frontier([p for p in items if p.lo<=hi and p.hi>=lo],ref,U)
    robust=envelope(items,bias,U,masks)
    for tag,rows in robust.items():assert rows[0]['worst']==best[tag]['J']
    grids={}
    for n in (16,128,1024,4096,'powers'):
        if n=='powers':
            tests=[F(0)]+[F(j,2**k)for j in (1,-1)for k in range(41)]
        else:tests=[F(2*i-n,n)for i in range(n+1)]
        reached=[locate(items,bitkey(float(at(bias)+x)))for x in tests]
        top=max(reached,key=lambda p:p.val.J)
        grids[str(n)]=dict(calls=len(tests),distinct=len(set(p.lo for p in reached)),
          gain=(top.val.J-ref.val.J)/U,worse=top.flags['J_worse'])
    return dict(best=best,robust=robust,pareto=cloud,grids=grids)
