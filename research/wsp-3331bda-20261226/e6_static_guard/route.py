"""Public decisions first; settlement and independent-law access live in score.py."""
from shared import (np,F,CTX,BASE,MODEL,CLEAN,encoded,tag,singleton,common,
                 clock,first,target,check,try_bias,survey,Counter,GAP,present,
                 action,reload_actor,serial)
from library import SETUPS
from scene import integrate,compile_q,OWN,b

SAFE=SETUPS+('prune',)
ARMS=('base','raw','fosd','compiled')+SAFE

class Registry:
    def __init__(self,book):
        self.offsets={}
        self.actors={}
        for k in SETUPS:
            z=book['arms'][k]
            self.offsets[k]=z['offsets']
            assert 1<=len(self.offsets[k])<=8
            for d,info in zip(self.offsets[k],z['archives'],strict=True):
                if d not in self.actors:
                    self.actors[d],stored=reload_actor(common(d))
                assert self.identity(d)==info['archive']
                assert info['words']==3 and F(info['cost'])<=F(25,64)
        assert encoded(MODEL)==CLEAN

    def identity(self,d):
        a=self.actors[d].network
        model=dict(MODEL,network=dict(MODEL['network'],
                  w2=a['w2'].tolist(),b2=a['b2'].tolist(),w1=a['w1'].tolist(),b1=a['b1'].tolist()))
        from hashlib import sha256
        return sha256(encoded(model)).hexdigest()

    def verify(self,book):
        assert encoded(MODEL)==CLEAN
        for k in SETUPS:
            for d,item in zip(self.offsets[k],book['arms'][k]['archives'],strict=True):
                assert self.identity(d)==item['archive']

def link(old,new):
    """Exact eventwise dominance. Return None for unsafe stopping or changed actions."""
    leaves={row.path:row for row in new}
    table=[]
    covered=set()
    for r in old:
        endpoints=[leaves[r.path[:k]] for k in range(len(r.path)+1) if r.path[:k] in leaves]
        if len(endpoints)!=1:
            return None
        q=endpoints[0]
        if r.q!=q.q or r.fee<q.fee or r.n<q.n:
            return None
        covered.add(q)
        table.append(q)
    return tuple(table) if len(covered)==len(new)==len(leaves) else None

def physical(p,actor,expected):
    if present(p,actor)!=expected:
        return None
    states,actions,labels=check(p,expected)
    actions.update({k:4+int(v) for k,v in labels.items()})
    smallest=10.
    for h,a in actions.items():
        q=actor.predict(p,states[h])['q']
        valid=CTX.legal(p,states[h])
        adv=q[a]-max(q[j] for j,ok in enumerate(valid) if ok and j!=a)
        smallest=min(smallest,float(adv))
    return smallest if smallest>=GAP else None

def early(h,nodes,useful):
    if h in useful:
        return [h]
    return [k for child in nodes[h][4] for k in early(child,nodes,useful)]

def fosd(p,nodes):
    # Mirrors the existing conditional FOSD rule. Its J proxy equals
    # mean gain + call gain / 100 under FOSD (choose the largest loss knot).
    parent,stop,edges,reach=integrate(p,nodes,OWN)
    optimum={}
    for h in nodes:
        keep=F(0)
        keys=()
        for child,w in edges.get(h,()):
            z,m=optimum[child]
            keep+=w*z
            if w:
                keys+=m
        if h in edges and b.fosd(parent[h],stop[h]):
            gain=b.mean(stop[h])-b.mean(parent[h])+(b.calls(parent[h])-b.calls(stop[h]))/100
            if gain>keep:
                optimum[h]=gain,(h,)
                continue
        optimum[h]=keep,keys
    return optimum[()][1]

def plan(p,bank,counts,elapsed):
    t=clock()
    nodes=first(p)
    labels=target(nodes,())
    check(p,labels)
    counts['nodes']+=len(nodes)
    table,savings=survey(p,nodes)
    arms=dict(base=singleton(labels))
    info={}
    elapsed['structure']+=clock()-t
    for k in SETUPS:
        t=clock()
        choices=try_bias(bank.offsets[k],table,savings)
        chosen=labels
        proof=dict(offset=None,lower='0',calls='0')
        for d,z,cut in sorted(choices,key=lambda r:-r[1]):
            counts[k+'_attempts']+=1
            wanted=target(nodes,cut)
            actual=physical(p,bank.actors[d],wanted)
            if actual is None or link(labels,wanted) is None:
                counts[k+'_denied']+=1
                continue
            chosen=wanted
            amount=sum(savings[h][0] for h in cut)
            calls=sum(savings[h][1] for h in cut)
            assert amount>0 and calls>0 and amount+calls/100==z
            proof=dict(offset=d,lower=str(amount),calls=str(calls),gap=actual)
            counts[k+'_hits']+=1
            break
        arms[k]=singleton(chosen)
        info[k]=proof
        elapsed[k]+=clock()-t
    t=clock()
    best=target(nodes,early((),nodes,savings))
    arms['prune']=singleton(best)
    above=link(labels,best)
    assert above is not None
    for k in SETUPS:
        match=link(labels,arms[k][0][1])
        assert all(a.fee<=z.fee and a.n<=z.n for a,z in zip(above,match,strict=True))
    elapsed['prune']+=clock()-t
    t=clock()
    raw=present(p,bank.actors[bank.offsets['single'][0]])
    check(p,raw)
    arms['raw']=singleton(raw)
    counts['raw_not_dominant']+=int(link(labels,raw) is None)
    elapsed['raw']+=clock()-t
    t=clock()
    stops=fosd(p,nodes)
    theory=target(nodes,stops)
    arms['fosd']=singleton(theory)
    counts['fosd_targets']+=int(bool(stops))
    counts['fosd_not_dominant']+=int(link(labels,theory) is None)
    elapsed['fosd']+=clock()-t
    t=clock()
    ok=False
    if stops:
        ok,note=compile_q(p,nodes,stops,'direct')
        counts['compiled_pass']+=int(ok)
        if not ok:
            counts['compiled_fail_'+note['reason']]+=1
    arms['compiled']=singleton(theory if ok else labels)
    elapsed['compiled']+=clock()-t
    assert set(arms)==set(ARMS)
    return arms,info

def run_panel(panel,bank):
    counts=Counter()
    cpu=Counter()
    tasks=[]
    decisions=[]
    for p in panel:
        a,note=plan(p,bank,counts,cpu)
        tasks.append((a,note))
        decisions.append([tag({k:serial(t) for k,t in a.items()}),note])
    status=dict(total=len(tasks),public=tag(panel),plans=tag(decisions),counts=counts,
        routes={k:[bank.offsets[k].index(z[k]['offset'])+1 if z[k]['offset'] else 0
                   for a,z in tasks] for k in SETUPS})
    return tasks,status,{k:v/1e9 for k,v in cpu.items()}
