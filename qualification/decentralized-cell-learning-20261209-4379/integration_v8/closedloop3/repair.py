"""Post hoc growth policy. No deployment-time target or reward is used to add an edge."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from world import View,Environment,D,BUDGET,FILTERS,KINDS,canonical,load,require
from reference import Relational
from learners import Q,train,export,local_bid
from run import frozen,save

def certificate(model):
    checked=0
    for k in KINDS:
        for z in product((0,1),repeat=3):
            reference=(1,1,0) if k=='F' else (0,1,0)
            require(model['active'].get((k,z),0)==Q*int(z==reference),'progress certificate')
            checked+=1
    for t in ('hit','back','weight'):
        require(all(0<=x<=Q and type(x)==int for x in model[t].values()),'score bound')
    return dict(states=checked,least_productive=Q,largest_unproductive=Q//8+Q//64,
                margin=Q-Q//8-Q//64)

class Scheduler:
    def __init__(self,m,policy):
        self.model=m
        self.policy=policy
        self.edges=dict(m['weight'])
        if policy in ('empty_grow','broadcast'):self.edges.clear()
        if policy.startswith('without_'):del self.edges[policy.split('_')[1]]
        self.new=[]
        self.stats=Counter()
        self.path=sha256()
    def choose(self,v):
        # A business-process edge can be re-proposed because all workers still exist.
        c=list(v.candidates())
        for miss in (False,True):
            top={}
            for i,a in enumerate(c):
                edge=v.last+a.kind
                if (edge not in self.edges)!=miss:continue
                score=local_bid(self.model,v,a,'cells')
                self.stats['scored']+=1
                entry=(score+self.edges.get(edge,0)//64,-i,a)
                if a.kind not in top or entry>top[a.kind]:top[a.kind]=entry
            self.stats['bids']+=len(top)
            if miss:self.stats['broadcasts']+=1
            if top and max(top.values())[0]>=Q:
                a=max(top.values())[-1]
                if miss and self.policy not in ('warm_fallback','broadcast'):
                    key=v.last+a.kind
                    self.edges[key]=0
                    self.new.append(key)
                return a
        raise AssertionError('no positive signal')
    def live(self,env,segment):
        v=View(segment)
        seq=[]
        while True:
            a=self.choose(v)
            if a.kind=='F':break
            require(not v.seen(a),'repeat')
            require(len(seq)<BUDGET,'out of read budget')
            v.accept(a,env.read(v,a))
            seq.append(a)
        self.path.update(canonical([len(seq),seq]))
        return v.answer(),seq
    def grade(self,truth,answer,calls):
        status=truth.grade(answer,calls)
        upper=1+truth.n+4*len(truth.offers)
        n=len(calls)
        require(status=='ok' and truth.floor<=n<=upper,'failed theorem check')
        self.stats.update(tasks=1,success=1,floor=truth.floor,reads=n,max_certificate_reads=upper,
                          normalized=n/truth.floor,connect_reads=sum(a.kind=='C' for a in calls))
        self.stats['largest_upper']=max(self.stats['largest_upper'],upper)
    def result(self):
        c=self.stats
        return dict(**c,path_sha256=self.path.hexdigest(),final_edge_count=len(self.edges),
                    added=self.new,mean_ratio=c['normalized']/c['tasks'],ratio=c['reads']/c['floor'])

def exercise():
    frozen()
    data,parts,methods=load()
    model,c=train(data,methods,parts['train'])
    require(json.loads(canonical(dict(training=c,values=export(model))))==
            json.loads((D/'MODEL.json').read_text()),'model drift')
    proof=certificate(model)
    ref=Relational(data)
    out={}
    modes=['warm_grow','warm_fallback','empty_grow','broadcast']
    modes+=['without_'+e for e in sorted(model['weight'])]
    for part in ('train','dev','test','extra'):
        routers={k:Scheduler(model,k) for k in modes}
        empty_profiles=0
        for uid in parts[part]:
            env=Environment(data,methods,uid)
            for segment in FILTERS:
                runs={k:router.live(env,segment) for k,router in routers.items()}
                truth=ref.solve(uid,segment)
                if segment=='all':empty_profiles+=int(truth.n==0)
                for k,router in routers.items():router.grade(truth,*runs[k])
        out[part]=dict(empty_profiles=empty_profiles,variants={k:w.result() for k,w in routers.items()})
        print(part,empty_profiles,[(k,w.stats['reads'],w.stats['bids'],w.new)
              for k,w in list(routers.items())[:4]],flush=True)
    return dict(proof=proof,streams=out)

if __name__=='__main__':save('REPAIR.json',exercise())
