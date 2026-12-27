"""Exact reachable policy partition in the stored WAIT bias."""
from bridge import *
from dataclasses import dataclass
import math,heapq

LEFT=bitkey(-16.)
RIGHT=bitkey(16.)


def compare_point(dot,rival,action,k):
    s=dot+number(k)
    return s>rival or (s==rival and action>1)


def change_point(dot,rival,action):
    lo=LEFT;hi=RIGHT
    assert not compare_point(dot,rival,action,lo)
    assert compare_point(dot,rival,action,hi)
    while hi-lo>1:
        mid=(lo+hi)//2
        if compare_point(dot,rival,action,mid):hi=mid
        else:lo=mid
    return hi


def exact_metrics(pmf):
    # Lower CDF at 95%, with the upper endpoint of a quantile interval.
    subtotal=F()
    mean=calls=F()
    mass=Counter()
    for (x,c),p in pmf.items():
        assert isinstance(x,F)and isinstance(p,F)and p>0
        mass[-x]+=p
        mean+=p*x;calls+=p*c
    assert sum(mass.values())==1
    for v in sorted(mass):
        subtotal+=mass[v]
        if 20*subtotal>19:
            eta=v
            break
    hinge=sum((m*(v-eta) for v,m in mass.items()if v>eta),F())
    risk=eta+20*hinge
    return dict(mean=mean,calls=calls,risk=risk,J=mean-risk/4-calls/100,
                eta=eta,hinge=hinge)


def replay(g,action):
    # Independent path expansion, without merging equal physical states or
    # equal cumulative costs. Only terminal reward/call outcomes are merged.
    pmf=Counter()
    stack=[(0,0,F(0),F(1))]
    seen=set();fees=set();count=0
    while stack:
        i,t,cost,mass=stack.pop()
        assert mass>0 and t==g['ticks'][i]
        count+=1
        seen.add(i);fees.add((i,cost))
        a=action[i]
        assert g['masks'][i][a]
        if a==0:pmf[-cost,t+1]+=mass
        elif a in (4,5):
            for label,q in [(5,g['posterior'][i]),(4,1-g['posterior'][i])]:
                if q:pmf[(1 if label==a else -1)-cost,t+1]+=mass*q
        else:
            for p,j,fee in g['edges'][i][a]:
                if p:stack.append((j,t+1,cost+fee,mass*p))
    assert seen==set(action)and sum(pmf.values())==1
    return dict(pmf),count-len(fees),len(fees)-len(seen)


@dataclass(slots=True)
class Part:
    lo:int
    hi:int
    actions:dict
    pmf:dict
    metrics:dict


class Oracle:
    """One policy state can cross the WAIT boundary at most once."""
    def __init__(self,src,w,g,o):
        self.src=src;self.w=w;self.g=g;self.o=o
        self.model=w.Policy(src)
        self.tensor=tensors(src)
        self.rules={}
        self.data=Counter()

    def rule(self,i):
        if i in self.rules:return self.rules[i]
        s=self.o['states'][i];p=self.o['public']
        mask=self.g['masks'][i]
        assert tuple(map(bool,self.w.legal(p,s)))==tuple(map(bool,mask))
        prediction=self.model.predict(p,s)
        q=prediction['q']
        rival=max((j for j in range(6)if mask[j]and j!=1),key=lambda j:(q[j],-j))
        if not mask[1]:pivot=RIGHT+1
        else:
            m,g,t=self.model.represent(p,s)
            W,B,V,C=self.tensor
            vec=np.r_[t,m,g]
            dot=float((V@np.tanh(W@vec+B))[0])
            assert dot+float(C[0])==q[1]and all(math.isfinite(x)for x in q)
            pivot=change_point(dot,q[rival],rival)
            for k,a in ((pivot-1,rival),(pivot,1)):
                value=number(k)
                net=self.src['network']
                cur=dict(self.src,network=dict(net,b2=[value,*net['b2'][1:]]))
                test=self.w.Policy(cur).predict(p,s)
                assert test['q'][1]==dot+value
                assert test['q'][2:]==q[2:]
                assert self.w.argmax(test,mask)==a
                self.data['native_threshold_sides']+=1
                self.data['ties']+=int(test['q'][1]==q[rival])
        self.rules[i]=pivot,rival
        return self.rules[i]


class Policy:
    def __init__(self,oracle,key):
        self.oracle=oracle;self.key=key;self.cache={}

    def __getitem__(self,i):
        if i not in self.cache:
            k,a=self.oracle.rule(i)
            self.cache[i]=1 if self.key>=k else a
        return self.cache[i]


def parts(f,w,m,index):
    g,o,_=w.entries[f'{index:04d}']
    oracle=Oracle(m,w,g,o)
    counter=Counter()
    loc=LEFT
    result=[]
    while loc<=RIGHT:
        p=Policy(oracle,loc)
        pmf,hit=f.verify.forward(g,p,counter)
        assert hit==set(p.cache)
        other,multi,fees=replay(g,p.cache)
        assert pmf==other
        score=exact_metrics(pmf)
        assert score==f.verify.metrics(pmf)
        frontier=[oracle.rules[i][0]for i in hit if oracle.rules[i][0]>loc]
        end=min(frontier,default=RIGHT+1)-1
        assert loc<=end<=RIGHT
        if result:
            prev=result[-1]
            changed={s for s in hit&prev.actions.keys()if prev.actions[s]!=p.cache[s]}
            assert changed and all(p.cache[s]==1 and oracle.rules[s][0]==loc for s in changed)
            oracle.data['action_switches']+=len(changed)
            oracle.data['different_pmf']+=int(pmf!=prev.pmf)
            oracle.data['same_pmf']+=int(pmf==prev.pmf)
        result.append(Part(loc,end,p.cache,pmf,score))
        oracle.data.update(path_merges=multi,multi_fees=fees,observed=len(hit))
        loc=end+1
    assert result[0].lo==LEFT and result[-1].hi==RIGHT
    assert all(not g['masks'][i][1]or a!=1 for i,a in result[0].actions.items())
    assert all(not g['masks'][i][1]or a==1 for i,a in result[-1].actions.items())
    assert len(result)<=len(oracle.rules)+1
    key=bitkey(head(m)[0,48])
    ref=next(p for p in result if p.lo<=key<=p.hi)
    never=len(set(oracle.rules)-set(ref.actions))
    changes={p.lo for p in result[1:]}
    observed={k for k,a in oracle.rules.values()if k<=RIGHT}
    raw={oracle.rules[i][0]for i in ref.actions if oracle.rules[i][0]<=RIGHT}
    all_states=set(oracle.rules)
    repeats=sum(1 for i in all_states if sum(i in p.actions and
                (j==0 or i not in result[j-1].actions)for j,p in enumerate(result))>1)
    oracle.data.update(union=len(all_states),origin=len(ref.actions),new=never,
                    disjoint_visits=repeats,total_physical=g['n'],distinct_points=len(observed),
                    tested_pivots=sum(k<=RIGHT for k,a in oracle.rules.values()),
                    skipped_pivots=len(observed-changes),raw_misses=len(changes-raw),
                    raw_extras=len(raw-changes),local_changes=len(changes))
    assert changes<=observed
    return result,oracle.data


def all_parts(f,w,m,label):
    stored=pack(m)
    records=[];counter=Counter()
    base=bitkey(head(m)[0,48])
    source=[]
    events=Counter()
    for i in range(128):
        table,c=parts(f,w,m,i)
        records.append(table)
        source.append(next(p.pmf for p in table if p.lo<=base<=p.hi))
        events.update(p.lo for p in table[1:]);counter.update(c)
    uid=digest(pack([f.verify.encode(x)for x in source]))
    assert uid==RELEASED[label][1] and pack(m)==stored
    counter.update(simultaneous=sum(v>1 for v in events.values()),
                   peak_simultaneous=max(events.values()),global_segments=len(events)+1)
    print(label,dict(counter),flush=True)
    return records,dict(counter)


def models(f):
    return {'E6':f.parent,'Q46':f.q,'B17':f.b,'sum':combo(f)}


if __name__=='__main__':
    f,w=open_train()
    for tag,src in models(f).items():
        table,stats=all_parts(f,w,src,tag)
        save_local('count_'+tag+'.json',stats)
