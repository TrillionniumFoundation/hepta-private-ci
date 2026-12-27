"""Post hoc existence checks only. No candidates flow back to the planner."""
from collateral import *


def audit(p,states,tree,frozen,audit_one=None):
    actor,proof=load(frozen)
    require(na.present(p,actor)==tree,'target tree')
    target,actions,labels=na.check(p,tree)
    actions.update({k:4+int(v) for k,v in labels.items()})
    gap=F(10)
    for k,a in actions.items():
        s=target[k]
        pred=actor.predict(p,s)
        protected(BASE.predict(p,s),pred)
        q=vector(pred['q'])
        gap=min(gap,min(q[a]-q[j] for j,v in enumerate(CTX.legal(p,s)) if v and j!=a))
    require(gap>=GAP,'margin')
    changed=set()
    selected=[audit_one] if audit_one is not None else sorted(states)
    for h in selected:
        s=states[h]
        x=BASE.predict(p,s)
        pred=actor.predict(p,s)
        protected(x,pred)
        if sc.action(p,s,x)!=sc.action(p,s,pred):
            changed.add(h)
    return changed,dict(archive=proof['archive'],words=proof['words'],l2=sqrt(float(F(proof['cost']))),
                        gap=float(gap),changes=len(changed))


def search(p,oldtree,g,states,existing,active,optional,required):
    cols=[columns(UNION)[j] for j in active]
    def append(z,h):
        s=states[h]
        pred=BASE.predict(p,s)
        return extend(z,p,s,pred,sc.action(p,s,pred))
    def solution(z):
        try:
            d,_=fit(z,active,GAP)
            return d
        except (RuntimeError,np.linalg.LinAlgError):
            return None
    # First test simultaneous protection on the complement of all certified
    # failures. Only violated constraints need to be appended.
    z=g
    added=[]
    probe=existing
    upper=len(required)+len(optional)
    record={}
    best=None
    for _ in range(50):
        changed,rec=audit(p,states,oldtree,probe)
        require(required<=changed and not set(added).intersection(changed),'graph consistency')
        if best is None or rec['changes']<best['changes']:
            best=rec
        upper=min(upper,len(changed))
        need=changed-required
        if not need:
            record=dict(status='feasible',witness=rec)
            break
        h=sorted(need)[0]
        added.append(h)
        z=append(z,h)
        probe=solution(z)
        if probe is None:
            y=propose(z,cols)
            if y:
                require(blocked(z,cols,y),'wrong lower certificate')
                record=dict(status='impossible',dual=y)
            else:
                record=dict(status='unresolved')
            break
    else:
        record=dict(status='unresolved')
    lower=len(required)+int(record['status']=='impossible')
    require(lower<=upper,'contradiction')
    record.update(steps=added,best=best,range=[lower,upper])
    free=[]
    if record['status']!='feasible':
        for h in sorted(optional):
            d=solution(append(g,h))
            if d is not None:
                changed,r=audit(p,states,oldtree,d,h)
                require(not changed,'individual preservation')
                free.append([h,r['archive'],r['words'],r['gap'],r['l2']])
    n=len(optional) if record['status']=='feasible' else len(free)
    return dict(mandatory=len(required),individual_protected=n,unresolved=len(optional)-n,
                joint=record,singles=free)


def run_joint():
    worlds,paths=routes()
    sparse=json.loads((HERE/'cardinal.json').read_bytes())['rows']
    indiv=json.loads((HERE/'collateral.json').read_bytes())['worlds']
    out={}
    for i in TARGET:
        p=worlds[i]
        route=paths[i]
        nodes=sc.first(p)
        tree=sc.target(nodes,route)
        on={sc.context.canonical(s) for s in na.check(p,tree)[0].values()}
        states={sha(k.encode()):s for k,s in graph(p)[0].items() if k not in on}
        g=Geometry(p,nodes,route)
        sparse_row=sparse[str(i)][str(GAP)]
        active=sparse_row['active']
        d,_=fit(g,active,GAP)
        changed,rec=audit(p,states,tree,d)
        require(rec['archive']==sparse_row['results']['direct']['record']['archive'],'frozen witness')
        rows=indiv[str(i)]['rows']
        require(changed=={r['key'] for r in rows},'scope')
        out[str(i)]={}
        for key,coords in [('subset',active),('full',list(range(151)))]:
            required={r['key'] for r in rows if r[key]}
            r=search(p,tree,g,states,d,coords,changed-required,required)
            out[str(i)][key]=r
            print(i,key,r['mandatory'],r['individual_protected'],r['unresolved'],
                  r['joint']['status'],r['joint']['range'],len(r['joint']['steps']),flush=True)
    return dict(rows=out,sources={k:sha((HERE/k).read_bytes()) for k in
                ('joint.py','collateral.json','DIAGNOSTIC.md')})


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    args=ap.parse_args()
    raw=pack(run_joint())+b'\n'
    dest=HERE/'joint.json'
    if args.check:
        require(raw==dest.read_bytes(),'mismatch')
    else:
        with dest.open('xb') as f:
            f.write(raw)
    print(len(raw),sha(raw))
