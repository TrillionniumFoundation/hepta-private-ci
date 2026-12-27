"""Policy graph construction first. Both scoring laws see the same frozen plans."""
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
import pairs as e
from pairs import CTX,np,check
from itertools import product

STATS=['flips','clean_plan_mismatch','root_mismatch','belief_mae','legal_q_mae',
       'flag_count','changed_features','states','legal_q_count']
COMPONENTS=['J','R','CVaR95','calls','fee','hit','read','repair','submit']
LAWS=['own','independent']
GATES=['adapter','routed','permute']
SCALE=800

def variants(tag):
    base=['zero','paper','soft','free','gradient','distill','margin','routed','adapter']
    return base+({'threshold':['permute'],'clock':[],'drive':['rebuilt']}[tag])

def arms():
    for tag,mode in product(e.SLICES,['clean','fault']):
        for method in variants(tag):
            yield tag,mode,method

def get_actors(records):
    return {tag:{k:e.Actor(e.json.loads(e.gzip.decompress(b))) for k,b in val.items()}
                   for tag,val in records.items()}

class Plans:
    def __init__(self,p,actors):
        self.p=p
        self.actors=actors
        self.states={}
        self.mask={}
        self.root=self.add(CTX.initial(p))
        self.cache={}
        self.edges={}
        self.views={}
        self.raw={}

    def add(self,s):
        key=e.context.canonical(s)
        if key not in self.states:
            self.states[key]=s
            self.mask[key]=np.asarray(CTX.legal(self.p,s))
        return key

    def children(self,key,a):
        if (key,a) not in self.edges:
            s=self.states[key]
            bits=(None,) if CTX.due_request(self.p,s,a) is None else (-1,0,1)
            self.edges[key,a]=tuple(self.add(e.child(self.p,s,a,b)) for b in bits)
        return self.edges[key,a]

    def encode(self,tag,mode,key):
        if key not in self.raw:
            self.raw[key]=e.view(e.BASE,self.p,self.states[key])
        x=self.raw[key]
        cache=self.views
        if (tag,mode,key) not in cache:
            s=self.states[key]
            z,flag,obj=e.distort(tag,self.p,s,x,mode=='fault')
            check(mode=='fault' or not flag,'false detection')
            recovered=e.recover(tag,self.p,s,z,flag,obj)
            check(np.array_equal(x,recovered),'unrecognized fault')
            check(set(np.flatnonzero(z!=x))<=set(e.SLICES[tag]),'slice mismatch')
            cache[tag,mode,key]=z,flag,recovered
        return cache[tag,mode,key]

    def infer(self,arm,key):
        tag,mode,method=arm
        s=self.states[key]
        z,flag,recovered=self.encode(tag,mode,key)
        if method=='adapter':
            z,method=recovered,'zero'
        if method=='rebuilt':
            z,method=e.view(e.TABLES[mode=='fault'][2],self.p,s),'zero'
        if method=='routed':
            method='free' if flag else 'zero'
        if method=='permute' and not flag:
            method='zero'
        idx=(None if method=='zero' else tag,method,key,z.tobytes())
        if idx not in self.cache:
            q=e.read(self.actors[tag][method],self.p,s,z)
            self.cache[idx]=q,e.action(q,self.mask[key])
        return self.cache[idx]

    def walk(self,arm):
        actions={}
        def rec(k):
            if k not in actions:
                actions[k]=a=self.infer(arm,k)[1]
                if a not in e.STOP:
                    for nxt in self.children(k,a):
                        rec(nxt)
        rec(self.root)
        return actions

    def policies(self):
        baseline=('threshold','clean','zero')
        original=self.walk(baseline)
        plans=[]
        stats=[]
        for arm in arms():
            tag,mode,method=arm
            act=self.walk(arm)
            n=flips=flag_count=changed=0
            belief=cont=0.
            for k,a in original.items():
                base=self.infer(baseline,k)[0]
                q,b=self.infer(arm,k)
                mask=self.mask[k][1:4]
                diff=abs(q-base)
                n+=int(sum(mask))
                flips+=int(a!=b)
                belief+=diff[5]/2
                cont+=diff[1:4][mask].sum()
                z,flag,_=self.encode(tag,mode,k)
                flag_count+=int(flag)
                changed+=int(not np.array_equal(z,self.raw[k]))
            check(bool(flips)==(act!=original),'common-prefix mismatch')
            if method=='adapter' or (mode=='clean' and method in GATES):
                check(act==original and not belief and not cont,'adapter or clean route')
            stats.append([flips,int(act!=original),int(act[self.root]!=original[self.root]),
                          belief,cont,flag_count,changed,len(original),n])
            plans.append(tuple(sorted(act.items())))
        return plans,np.asarray(stats)

def load_scoring():
    raw=e.json.loads(e.gzip.decompress(e.FILE.read_bytes()))['nominal_raw']
    return (e.LAW,e.context.load_independent(raw,31))

def payoff(t,oracle,plan):
    """Exact probability and cost recursion using protocol binary64 payoffs."""
    actions=dict(plan)
    dist=defaultdict(F)
    sums=[F(0)]*6
    def rec(k,mass,fee,reads,repairs):
        s=t.states[k]
        a=actions[k]
        check(t.mask[k][a] and reads==3-s['budget'] and 0<=reads<=3,'illegal')
        if a in e.STOP:
            p=F(0)
            if a==0:
                dist[-fee]+=mass
            else:
                p=F(oracle.posterior(s))
                if a==4:
                    p=1-p
                check(0<=p<=1,'posterior')
                dist[1-fee]+=mass*p
                dist[-1-fee]+=mass*(1-p)
            for idx,v in enumerate([s['tick']+1,fee,p,reads,repairs,int(a!=0)]):
                sums[idx]+=mass*v
            return
        nxt=t.edges[k,a]
        weights=[F(1)]
        if len(nxt)>1:
            tick=s['tick']
            pred=oracle.belief(s)@oracle.transitions[tick]@oracle.emissions[tick]
            f=t.p['failure_probability']
            raw=[F(f),*[F(float((1-f)*v)) for v in pred]]
            total=sum(raw)
            check(abs(total-1)<F(1,10**11) and min(raw)>=0,'transition')
            weights=[v/total for v in raw]
        for sub,weight in zip(nxt,weights,strict=True):
            if weight:
                diff=F(t.states[sub]['charges']-s['charges'])
                rec(sub,mass*weight,fee+diff,reads+int(a==2),repairs+int(a==3))
    rec(t.root,F(1),F(0),0,0)
    check(sum(dist.values())==1 and 1<=sums[0]<=7 and min(dist.values())>=0,'mass')
    check(sum(r*p for r,p in dist.items())==2*sums[2]-sums[5]-sums[1],'gross vs costs')
    return dist,sums

def compact(dist,sums,verify=False):
    hist=defaultdict(float)
    for r,p in dist.items():
        unit=round(r*SCALE)
        check(abs(F(unit,SCALE)-r)<=F(1,10**12),'unexpected fee resolution')
        hist[unit]+=float(p)
    row=(dict(hist),list(map(float,sums)))
    if verify:
        reference=e.worlds.summary.metrics(dist,sums[0],F(0))
        result=pool([row],np.ones((1,1)))[0]
        for a,b in zip(result,['J','mean','pooled_CVaR95','calls']):
            check(abs(a-float(reference[b]))<2.e-12,'pooled crosscheck')
    return row

def world(p,actors,laws,verify=False):
    t=Plans(p,actors)
    plans,stats=t.policies()
    unique=list(dict.fromkeys(plans))
    idx={v:i for i,v in enumerate(unique)}
    scores=[]
    for law in laws:
        oracle=CTX.Oracle(p,law,e.MODEL['confusion'])
        scores.append([compact(*payoff(t,oracle,plan),verify) for plan in unique])
    return dict(values=scores,lookup=[idx[v] for v in plans],audit=stats,
                plan_sha=e.sha(e.pack([e.sha(e.pack(v)) for v in plans])))

def pool(values,weights):
    blocks=weights.shape[1]
    n=len(values)//blocks
    check(n>0 and n*blocks==len(values),'block count')
    units=sorted(set().union(*(v[0] for v in values)))
    index={x:i for i,x in enumerate(units)}
    r=np.asarray(units,dtype=float)/SCALE
    groups=np.zeros((blocks,len(units)))
    for i,(hist,stats) in enumerate(values):
        for u,m in hist.items():
            groups[i//n,index[u]]+=m/n
    dist=weights@groups
    means=dist@r
    cum=dist.cumsum(axis=1)
    check(np.max(abs(cum[:,-1]-1))<1.e-11,'pooling')
    tail=-np.clip(.05-(cum-dist),0,dist)@r/.05
    rest=weights@np.asarray([v[1] for v in values]).reshape(blocks,n,6).mean(axis=1)
    objective=means-.25*tail-.01*rest[:,0]
    return np.column_stack((objective,means,tail,rest))

def weights(blocks=16):
    rng=np.random.default_rng(e.BOOT)
    counts=rng.multinomial(blocks,np.ones(blocks)/blocks,size=2048)
    return np.vstack((np.ones(blocks),counts))/blocks

def interval(a,b):
    d=a-b
    return [float(d[0]),*map(float,np.quantile(d[1:],[.025,.975]))]

def report(rows,blocks=16):
    w=weights(blocks)
    audit=sum(r['audit'] for r in rows)
    mapping=list(arms())
    out={}
    paths=e.sha(e.pack([r['plan_sha'] for r in rows]))
    for i,arm in enumerate(mapping):
        flips,plans,root,belief,q,flag,changed,count,n=audit[i]
        out['/'.join(arm)]={'diagnostics':[int(flips),int(plans),int(root),belief/count,q/n if n else 0.,
                                              int(flag),int(changed),int(count),int(n)]}
    for li,law in enumerate(LAWS):
        pooled={}
        for i,arm in enumerate(mapping):
            data=[r['values'][li][r['lookup'][i]] for r in rows]
            summary=pool(data,w)
            pooled[arm]=summary[:,0].copy()
            out['/'.join(arm)][law]=summary[0].tolist()
        original=pooled['threshold','clean','zero']
        for arm,v in pooled.items():
            tag,mode,method=arm
            summary=out['/'.join(arm)]
            summary[law+'_vs_zero']=interval(v,pooled[tag,mode,'zero'])
            summary[law+'_vs_clean']=interval(v,original)
            if method in ['gradient','distill','paper','free','adapter']:
                summary[law+'_vs_soft']=interval(v,pooled[tag,mode,'soft'])
    return dict(plan_sha=paths,blocks=blocks,n=len(rows),unique_plans=sum(len(r['values'][0]) for r in rows),
                diagnostics=STATS,columns=COMPONENTS,intervals=['delta','p025','p975'],rows=out)
