"""Learn local progress, local quote value and a sparse directed scheduler on train only."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from random import Random
import os
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np
from world import Action,Environment,View,FILTERS,KINDS,canonical,require

Q=1<<24
SEED=437916
PASSES=4
ARMS=('cells','packed','single','no_graph','no_value','cut','random_route','random',
      'rule_direct','rule_connection','rule_mode_today','rule_mode_tomorrow')

def local(v,a):
    """No hidden state. Keep attempted, excluded and premature submit candidates."""
    if a.kind=='F':
        return (int(v.n is not None),int(v.n==len(v.records)),
                int(any(v.pending(i) for i in v.records)))
    return (int(v.seen(a)),int(a.kind in 'UB' or v.eligible(a.i)),
            int(a.kind in 'DC' and a.i in v.winners))

def market(v,a):
    b=v.records[a.i]
    return (len(b.original),a.shift,b.cabin,min(b.group,3),min(b.cap//200,5))

def pooled(v,a,z):
    # A single ridge score, without a per-operator table or a support mask.
    k=a.kind
    probe=k in 'DC'
    x=market(v,a) if probe else (0,0,'',0,0)
    return (1,*(int(k==r) for r in KINDS),*(int(v.last==r) for r in 'S' + ''.join(KINDS)),
            *((*z,0,0,0) if k!='F' else (0,0,0,*z)),
            int(probe and x[0]==1),int(probe and x[0]==2),x[1],
            *(int(x[2]==r) for r in ('economy','basic_economy','business')),x[3],x[4],
            *(int(k==r and x[0]==n and x[1]==t) for r in 'DC' for n in (1,2) for t in (0,1)))

def vote(table,k,flag):
    table[k][0]+=int(flag)
    table[k][1]+=1

def qfrac(a,b):return round(Fraction(a*Q,b))

def solve(t):
    return {k:qfrac(y,n) for k,(y,n) in t.items()}

def collect(env):
    # Only training users. Separate physical reads for profile, details and four offers.
    x=View('all')
    a=Action('U')
    x.accept(a,env.read(x,a))
    for i in range(x.n):
        a=Action('B',i)
        x.accept(a,env.read(x,a))
        if x.eligible(i):
            for k in 'DC':
                for s in (0,1):
                    a=Action(k,i,s)
                    x.accept(a,env.read(x,a))
    return x

def sample(v,allrows):
    # Counterfactual decline in certificate deficit. All still-possible bookings contribute
    # before their contents are revealed. Unresolved negatives need a full four-way proof.
    holes={i:sum(Action(k,i,t) not in v.observations for k in 'DC' for t in (0,1))
           for i,b in allrows.records.items() if i not in v.winners and
           allrows.eligible(i) and v.segment in ('all',b.category)}
    debt=int(v.n is None)+allrows.n-len(v.records)+sum(holes.values())
    for a in v.candidates():
        k=a.kind
        answer=None
        reduction=0
        if k=='F':reduction=int(debt==0)
        elif not v.seen(a):
            if k=='U':
                answer=allrows.n
                reduction=1
            elif k=='B':
                answer=allrows.records[a.i]
                reduction=1
            elif a.i in holes:
                answer=allrows.observations[a]
                reduction=holes[a.i] if answer else 1
        yield a,int(reduction>0),answer

def train(data,methods,ids):
    rng=Random(SEED)
    activ=defaultdict(lambda:[0,0])
    coarse=defaultdict(lambda:[0,0])
    fine=defaultdict(lambda:[0,0])
    edges=Counter()
    joins=Counter()
    widths=Counter()
    x,y=[],[]
    nread=0
    for uid in ids:
        bank=collect(Environment(data,methods,uid))
        nread+=1+bank.n+len(bank.observations)
        for a,w in bank.observations.items():
            m=market(bank,a)
            vote(coarse,(a.kind,m[:2]),w is not None)
            vote(fine,(a.kind,m),w is not None)
        for segment in FILTERS:
            for _ in range(PASSES):
                v=View(segment)
                while True:
                    useful=[]
                    for a,g,obs in sample(v,bank):
                        k=a.kind
                        z=local(v,a)
                        vote(activ,(k,z),g)
                        x.append(pooled(v,a,z))
                        y.append(g+int(g and k in 'DC' and obs is not None)/8)
                        if g:
                            useful.append((a,obs))
                            joins[v.last+k]+=1
                    a,obs=rng.choice(useful)
                    widths[len(useful)]+=1
                    edges[v.last+a.kind]+=1
                    if a.kind=='F':break
                    v.accept(a,obs)
    active=solve(activ)
    require(set(active.values())=={0,Q},'ambiguous local progress')
    # Hierarchical shrinkage toward the empirical mode by original leg count and shift.
    prior={k:Fraction(w+1,n+2) for k,(w,n) in coarse.items()}
    hit={k:round(Q*(w+4*prior[k[0],k[1][:2]])/(n+4)) for k,(w,n) in fine.items()}
    back={k:round(Q*p) for k,p in prior.items()}
    den=Counter()
    for key,n in edges.items():den[key[0]]+=n
    weight={key:qfrac(n,den[key[0]]) for key,n in edges.items()}
    # Positive support is learned from all helpful counterfactuals, including untaken bids.
    for key in joins:weight.setdefault(key,0)
    X=np.asarray(x,dtype=np.float64)
    W=np.linalg.solve(X.T@X+np.eye(X.shape[1]),X.T@np.asarray(y))
    single=tuple(int(i) for i in np.rint(W*Q))
    cut=max((k for k in joins if k[0] in 'BDC' and k[1] in 'DC' and k[0]!=k[1]),
            key=lambda k:(edges[k],k))
    learned=dict(active=active,hit=hit,back=back,weight=weight,single=single,cut=cut)
    counts=dict(users=len(ids),episodes=len(ids)*len(FILTERS)*PASSES,
                physical_reads=nread,counterfactual_rows=len(y),states=sum(edges.values()),
                productive_candidate_histogram=dict(sorted(widths.items())),
                transition_counts=dict(sorted(edges.items())),support=dict(sorted(joins.items())),
                support_size=len(joins),possible_pairs=25,selected_cut=cut,
                fit_slots={k:len(v) for k,v in learned.items() if k!='cut'},
                quote_buckets={k[0]+str(k[1][0])+str(k[1][1]):v for k,v in coarse.items()})
    return learned,counts

def export(model):
    def encode(table):
        return [[list(key) if isinstance(key,tuple) else key,value] for key,value in sorted(table.items())]
    return {k:encode(v) if type(v)==dict else v for k,v in model.items()}

def seedof(segment,j):
    return int.from_bytes(sha256(canonical([SEED,segment,j])).digest()[:8],'little')

def strong_rule(v,arm):
    if v.n is None:return Action('U')
    for i in range(v.n):
        if i not in v.records:return Action('B',i)
    for i in range(v.n):
        if not v.pending(i):continue
        mode='DC' if len(v.records[i].original)==1 else 'CD'
        order={'rule_direct':'DC','rule_connection':'CD'}.get(arm,mode)
        for k in order:
            for t in ((1,0) if arm=='rule_mode_tomorrow' else (0,1)):
                a=Action(k,i,t)
                if not v.seen(a):return a
    return Action('F')

def local_bid(model,v,a,arm):
    k=a.kind
    progress=model['active'].get((k,local(v,a)),0)
    premium=0
    if k in 'DC' and arm!='no_value':
        m=market(v,a)
        premium=model['hit'].get((k,m),model['back'].get((k,m[:2]),Q//2))
    return progress+premium//8

def packed_score(model,v,a):
    # Central equivalent written separately. It scores each candidate in a single head.
    k=a.kind
    edge=v.last+k
    if edge not in model['weight']:return -1
    y=model['weight'][edge]//64+model['active'].get((k,local(v,a)),0)
    if k in 'DC':
        m=market(v,a)
        q=model['hit'].get((k,m))
        if q is None:q=model['back'].get((k,m[:2]),Q//2)
        y+=q//8
    return y

def pick(model,v,arm,rng):
    if arm.startswith('rule_'):return strong_rule(v,arm),0,0
    candidates=list(v.candidates())
    if arm=='random':return rng.choice(candidates),len(candidates),0
    if arm=='single':
        w=model['single']
        return max(candidates,key=lambda a:sum(t*b for t,b in zip(w,pooled(v,a,local(v,a))))),len(candidates),0
    if arm=='packed':
        a=max(candidates,key=lambda a:packed_score(model,v,a))
        return (a if v.last+a.kind in model['weight'] else None),len(candidates),0
    # In-process local bidding. One top proposal per reachable role. The coordinator
    # sees only an integer score, a canonical tie key and a bound action per role.
    bids={}
    scored=0
    for i,a in enumerate(candidates):
        edge=v.last+a.kind
        if arm=='cut' and edge==model['cut']:continue
        if arm not in ('no_graph','random_route') and edge not in model['weight']:continue
        local_score=local_bid(model,v,a,arm)
        scored+=1
        packet=(local_score,-i,a)
        if a.kind not in bids or packet>bids[a.kind]:bids[a.kind]=packet
    if not bids:return None,scored,0
    if arm=='random_route':
        return rng.choice(list(bids.values()))[-1],scored,len(bids)
    def rank(packet):
        local_score,tie,a=packet
        bias=0 if arm=='no_graph' else model['weight'][v.last+a.kind]//64
        return local_score+bias,tie
    return max(bids.values(),key=rank)[-1],scored,len(bids)
