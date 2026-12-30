"""Anonymous finite-roster audit. Python standard library except optional local collector.
Never export an individual item or group. No label-dependent selection.
"""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
import json

KEYS=('origin','ordered_4','pair_4','winner_4')
NAMES=('B','A','P','W','askA','askP','askW','AP','PA','AW','APW')
COST={'B':0,'A':1,'P':1,'W':1,'askA':1,'askP':1,'askW':1,'AP':2,'PA':2,'AW':2,'APW':3}
CHOICES={'askA':(1,),'askP':(2,),'askW':(3,),'AP':(1,2),'PA':(2,1),'AW':(1,3),'APW':(1,2,3)}
QUERY=10 # hundredths per requested correctness bit
TICKS=1
def check(v,why):
    if not v:raise ValueError(why)

def menu(p,policy):
    return tuple(dict.fromkeys(p[i] for i in CHOICES[policy] if p[i]!=p[0]))

def action(p,policy,answer):
    """Frozen choices. Ask only whether the proposed label is correct.
    `answer` is a callback taking a class ID and returning a single boolean.
    """
    if policy not in CHOICES:return p[NAMES.index(policy)],0
    count=0
    for j in menu(p,policy):
        count+=1
        if answer(j):return j,count
    return p[0],count

def score(p,y):
    result={}
    for policy in NAMES:
        guess,t=action(p,policy,lambda c:c==y)
        win=int(guess==y and p[0]!=y)
        loss=int(guess!=y and p[0]==y)
        result[policy]=(win,loss,t,100*(win-2*loss)-COST[policy]-QUERY*t)
    return result

def contrasts():
    return ([(x,'B') for x in NAMES[1:]]+
            [('P','A'),('A','W'),('P','W'),('askA','askP'),('askP','askW'),
             ('askA','askW'),('AP','askA'),('PA','askP'),('AP','PA'),('AW','askA'),('APW','askA')])

def worst_extra():
    # All possible equality patterns of four outputs and a unique true class.
    vals=[score(p,y) for p in product(range(5),repeat=4) for y in range(5)]
    return {(i,j):min(v[i][-1]-v[j][-1] for v in vals) for i,j in contrasts()}

def summarize(iv):
    lo=(iv*TICKS).__floor__()
    return [lo,-(-iv*TICKS).__floor__()]

def profile(group_z,zmin):
    # Base weights n_g/N and 1/G. For fixed local tilt l, minimize the
    # weighted total by moving l units from the upper to lower half.
    triples=[]
    for values in group_z:
        n=len(values);k=n//2;ordered=sorted(values)
        spread=sum(ordered[n-k:])-sum(ordered[:k])
        triples.append((n,sum(ordered),spread))
    out={}
    # (balanced within-group radius, external unmodeled fraction).
    for l,e in ((0,0),(5,0),(20,0),(0,1),(5,1)):
        numer=[(1000-e)*(100*a-l*b)+e*n*100*zmin for n,a,b in triples]
        # x/(100*1000*100)=guaranteed group total in utility units
        total=sum(numer); abs_total=sum(map(abs,numer))
        r=[F(x,t[0]) for x,t in zip(numer,triples)]
        out[str(l)+'_'+str(e)]=dict(item_sum=total,item_abs=abs_total,
                                   equal_sum_q=summarize(sum(r)),equal_abs_q=summarize(sum(map(abs,r))))
    return dict(min_external_hundredths=zmin,signed=out,
                paid_group_counts=[sum((v>0)-(v<0)==sign for n,v,b in triples) for sign in (1,0,-1)])

def aggregate(v,y,who,indices):
    group=defaultdict(list)
    totals={tag:[0,0,0,0] for tag in NAMES}
    sizes=[0,0,0]
    alternative_loss=0
    union_sizes=[0]*4; union_loss=0; multi_win=0; potential=0; all_candidates=0; possible=0; all_gain=0
    # All returned figures are symmetric totals, independent of any group identifier.
    for i in indices:
        p=tuple(int(v[key][i]) for key in KEYS)
        ans=int(y[i]); check(all(0<=t<10 for t in p+(ans,)),'class range')
        m=len(menu(p,'AP'));sizes[m]+=1
        alternative_loss+=int(bool(m) and p[0]==ans)
        alternatives=menu(p,'APW')
        union_sizes[len(alternatives)]+=1
        union_loss+=int(bool(alternatives) and ans==p[0])
        multi_win+=int(len(alternatives)>1 and ans==alternatives[0])
        potential+=int(ans in alternatives)
        pool=set(int(v[key][i]) for key in v)
        pool.discard(p[0])
        possible+=int(len(pool)>0)
        all_gain+=int(ans in pool)
        all_candidates+=len(pool)
        results=score(p,ans)
        zs={}
        for tag,val in results.items():
            totals[tag]=[x+u for x,u in zip(totals[tag],val)]
            zs[tag]=val[-1]
        group[int(who[i])].append(zs)
    n=sum(sizes)
    comparisons={}
    for (i,j),zmin in worst_extra().items():
        contrasts_ij=[[z[i]-z[j] for z in values] for values in group.values()]
        comparisons[i+'-'+j]=profile(contrasts_ij,zmin)
    # Group oracle upper bound, assuming the same paid policy per group.
    # The number omits all work of obtaining the oracle's information.
    def ceiling(names):
        return dict(groups_hundredths=sum(max(sum(z[k] for z in values) for k in names)
                                       for values in group.values()),
                    items_hundredths=sum(max(z[k] for k in names)
                                        for values in group.values() for z in values))
    return dict(n=n,groups=len(group),union_sizes=union_sizes,union_loss=union_loss,
                first_multi_win=multi_win,all_gains=potential,pool_all_labels=all_candidates,
                pool_changed=possible,pool_win=all_gain,pool_arms=len(v),size_square_sum=sum(len(u)**2 for u in group.values()),
                total=totals,menu_sizes=sizes,origin_correct_with_alternative=alternative_loss,
                comparisons=comparisons,ceilings=dict(raw=ceiling(NAMES[:4]),all=ceiling(NAMES)))
