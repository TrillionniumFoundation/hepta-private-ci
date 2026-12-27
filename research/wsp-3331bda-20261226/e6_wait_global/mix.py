"""Joint world sweep. Integer PMF masses and separate per-world scoring."""
from pieces import *
from bisect import bisect_right


@dataclass(frozen=True,slots=True)
class Value:
    J:int
    mean:int
    risk:int
    calls:int
    eta:F

    @classmethod
    def frozen(cls,metrics,unit):
        vals=[units(metrics[k],unit)for k in ('J','mean','risk','calls')]
        return cls(*vals,metrics['eta'])


def units(x,unit):
    div,rem=divmod(unit,x.denominator)
    assert not rem
    return div*x.numerator


class Scale:
    def __init__(self,tables):
        P=X=1
        loss=set()
        for table in tables:
            for item in table:
                for (x,c),p in item.pmf.items():
                    P=math.lcm(P,p.denominator)
                    X=math.lcm(X,x.denominator)
                    loss.add(-x)
        self.P=P;self.X=X;self.U=100*128*P*X
        self.values=sorted((int(k*X)for k in loss),reverse=True)
        self.pos={v:j for j,v in enumerate(self.values)}

    def scaled(self,pmf):
        for (x,c),p in pmf.items():
            ix=-x.numerator*(self.X//x.denominator)
            units=p.numerator*(self.P//p.denominator)
            yield self.pos[ix],c,units


class Pool:
    def __init__(self,scale,n):
        self.unit=scale;self.whole=n*scale.P
        self.mass=[0]*len(scale.values)
        self.sum=self.calls=self.total=0

    def add(self,changes):
        for (j,c),p in changes.items():
            self.mass[j]+=p
            self.total+=p
            self.calls+=p*c
            self.sum-=self.unit.values[j]*p

    def value(self):
        D=self.whole
        assert self.total==D
        den=D*self.unit.X
        left=D
        weighted=0
        for v,q in zip(self.unit.values,self.mass,strict=True):
            assert q>=0
            take=min(left,20*q)
            weighted+=take*v
            left-=take
            if not left:
                eta=F(v,self.unit.X)
                break
        assert not left
        scale=self.unit.U//den
        assert scale in (100,200)
        mean=self.sum*scale;calls=self.calls*scale*self.unit.X
        risk=weighted*scale
        return Value(mean-risk//4-calls//100,mean,risk,calls,eta)


def deltas(scale,new,old=None):
    updates=Counter()
    for j,c,n in scale.scaled(new.pmf):updates[j,c]+=n
    if old is not None:
        for j,c,n in scale.scaled(old.pmf):updates[j,c]-=n
    return updates


def flags(part,ref,anchors,targets):
    a,b=part.actions,ref.actions
    v,u=part.metrics,ref.metrics
    t=Counter()
    t['J_worse']=int(v['J']<u['J'])
    t['mu_worse']=int(v['mean']<u['mean'])
    t['risk_worse']=int(v['risk']>u['risk'])
    t['calls_worse']=int(v['calls']>u['calls'])
    t['worse_any']=int(any(t.values()))
    t['J_better']=int(v['J']>u['J'])
    t['worlds']=int(part.pmf!=ref.pmf)
    t['lost_anchors']=sum(a.get(i)!=target for i,target in anchors.items())
    t['plan']=sum(a.get(i)==target for i,target in targets.items())
    t['more']=len(set(a)-set(b));t['removed']=len(set(b)-set(a))
    t['switches']=sum(a[i]!=b[i]for i in set(a)&set(b))
    t['lost_commit']=sum(a.get(i)!=r for i,r in b.items()if r>=4)
    return t


@dataclass(slots=True)
class Segment:
    lo:int
    hi:int
    val:Value
    first:int
    last:int
    local:int
    worst:F
    flags:dict


def locate(items,key):
    p=bisect_right(items,key,key=lambda x:x.lo)-1
    assert p>=0 and items[p].lo<=key<=items[p].hi
    return items[p]


def average(items):
    pool=defaultdict(F)
    for item in items:
        for a,q in item.pmf.items():pool[a]+=q/len(items)
    return dict(pool)


def paired_value(f,tables,key,unit):
    records=[locate(table,key)for table in tables]
    return Value.frozen(f.verify.metrics(average(records)),unit)


def schedule(f,tables,b0):
    scale=Scale(tables)
    n=len(tables)
    assert n==128
    joint=Pool(scale,n)
    groups=[Pool(scale,64),Pool(scale,64)]
    baseline=[locate(seq,b0)for seq in tables]
    want=[{} for i in baseline]
    for k,val in f.edits.items():
        world,kind,row=k.split(':')
        want[int(world)][int(row)]=val
    keep=[{j:val for j,val in h.items()if p.actions.get(j)==val}
          for p,h in zip(baseline,want,strict=True)]
    events=defaultdict(list)
    for i,table in enumerate(tables):
        for part in table:events[part.lo].append((i,part))
    active=[None]*n
    items=sorted(events)
    flags_now=Counter()
    J=[F()]*n
    local=[0]*n
    r=[]
    stats=Counter()
    witness=hashlib.sha256()
    distinct=hashlib.sha256()
    for j,key in enumerate(items):
        movement=Counter()
        for i,new in events[key]:
            old=active[i]
            change=deltas(scale,new,old)
            movement.update(change)
            groups[i//64].add(change)
            joint.add(change)
            if old is not None:flags_now.subtract(flags(old,baseline[i],keep[i],want[i]))
            flags_now.update(flags(new,baseline[i],keep[i],want[i]))
            active[i]=new
            J[i]=new.metrics['J']-baseline[i].metrics['J']
            local[i]=units(J[i],scale.U//n)
            data=pack([i,new.lo,new.hi,sorted(new.actions.items()),f.verify.encode(new.pmf)])
            witness.update(data)
        assert all(x>=0 for x in flags_now.values())
        stop=(items[j+1]-1 if j+1<len(items)else RIGHT)
        t=joint.value()
        a,b=[g.value()for g in groups]
        assert a.mean+b.mean==2*t.mean and a.calls+b.calls==2*t.calls
        if j:
            stats['mix_change']+=int(any(movement.values()))
            stats['J_change']+=int(t.J!=r[-1].val.J)
            stats['same_joint_different_actions']+=int(not any(movement.values()))
        piece=Segment(key,stop,t,a.J,b.J,sum(local),min(J),dict(flags_now))
        r.append(piece)
        distinct.update(pack([key,stop,[hex(x)for x in (t.J,t.mean,t.calls,t.risk,
                       piece.first,piece.last,piece.local)],str(t.eta),str(piece.worst),piece.flags]))
    ref=locate(r,b0)
    assert ref.local==0 and ref.worst==0
    assert ref.flags['worlds']==ref.flags['switches']==ref.flags['removed']==ref.flags['more']==0
    stats.update(anchors=sum(map(len,keep)),eta_values=len(set(p.val.eta for p in r)),
        J_values=len(set(p.val.J for p in r)),worst_disagrees=sum(
        p.worst>=0 and p.val.J<ref.val.J for p in r),local_disagrees=sum(
        (p.local>0 and p.val.J<ref.val.J)or(p.local<0 and p.val.J>ref.val.J)for p in r))
    # Independent rational checks of jump-adjacent points and the optimum.
    indices=set(np.linspace(0,len(r)-1,17,dtype=int).tolist())
    for j in (r.index(ref),max(range(len(r)),key=lambda i:r[i].val.J)):
        indices.update(k for k in [j-1,j,j+1]if 0<=k<len(r))
    for j in indices:
        assert paired_value(f,tables,r[j].lo,scale.U)==r[j].val
    report=dict(stats)
    report.update(checked=len(indices),P_bits=scale.P.bit_length(),X_bits=scale.X.bit_length(),
                  losses=len(scale.values),world_digest=witness.hexdigest(),
                  segment_digest=distinct.hexdigest())
    return r,report,scale.U


if __name__=='__main__':
    f,w=open_train()
    for k,m in models(f).items():
        tab,c=all_parts(f,w,m,k)
        b0=bitkey(head(m)[0,48])
        items,info,U=schedule(f,tab,b0)
        base=locate(items,b0)
        print(k,info,'greatest',(max(p.val.J for p in items)-base.val.J)/U,flush=True)
        save_local('mix_'+k+'.json',info)
        del items,tab
