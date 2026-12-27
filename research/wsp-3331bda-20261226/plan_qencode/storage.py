"""Local gzip round trip, including an explicit optional raw-input readout."""
from cases import *
from geometry import (Geometry,columns,GAMMAS,CAP,NOISE,sq_interval,dot,vector,stringify)
from minimal import TARGET,EXTRA,UNION
from diagnose import directions
from math import sqrt
import argparse


class Adapter:
    """Only for an explicitly extended schema. One flat raw coordinate per link."""
    def __init__(self,actor,links):
        self.core=actor
        self.links=links
        require(len(set(k for k,v in self.links))==len(self.links),'duplicate wiring')

    def predict(self,p,s):
        pred=self.core.predict(p,s)
        if not self.links:
            return pred
        x=np.r_[CTX.public_features(p,s),pred['mass'],pred['bank']]
        q=list(pred['q'])
        for k,v in self.links:
            require(type(k) is int and 0<=k<255 and np.isfinite(v),'direct inputs')
            q[k//85+1]+=v*float(x[k%85])
        return dict(pred,q=q)


def evaluate(p,nodes,route,g,extra,d):
    require(len(d)==147+len(extra) and tuple(sorted(extra))==tuple(extra),'layout')
    d=np.asarray(d,dtype=float)
    require(np.isfinite(d).all(),'finite')
    expected=BASE_WORDS.copy()
    step=d[:147].reshape(3,49)
    before=expected[:3]
    before[step!=0]+=step[step!=0]
    network=dict(na.MODEL['network'],w2=expected[:,:48].tolist(),b2=expected[:,48].tolist())
    model=dict(na.MODEL,network=network)
    if extra:
        model['raw_q_links_v1']=[[int(k),float(v)] for k,v in zip(extra,d[147:],strict=True)]
    compressed=na.encoded(model)
    reread=na.codec.decode(compressed)
    links=reread.pop('raw_q_links_v1',[])
    require([int(k) for k in extra]==[k for k,v in links] and [v for k,v in links]==d[147:].tolist(),'links')
    require(na.encoded(na.restore(reread))==na.CLEAN,'restoration')
    core=CTX.deploy['NumpyPolicy'](reread)
    actual=np.column_stack((core.network['w2'],core.network['b2']))
    require(actual.tobytes()==expected.tobytes() and actual[3].tobytes()==BASE_WORDS[3].tobytes(),'base actor')
    delta=[F(v)-F(x) for v,x in zip(actual[:3].flat,BASE_WORDS[:3].flat,strict=True)]
    delta.extend(F(v) for k,v in links)
    cost=dot(delta,delta)
    require(cost<=1,'error proof domain')
    indices=columns(extra)
    tree=sc.target(nodes,route)
    states,actions,labels=na.check(p,tree)
    actions.update({k:4+int(v) for k,v in labels.items()})
    actor=Adapter(core,links)
    margin=F(100)
    changes=[]
    confusion=[]
    stored={}
    for k,a in actions.items():
        out=actor.predict(p,states[k])
        old=nodes[k][1]
        q=out['q']
        require(out['belief']==old['belief'] and q[4:]==old['q'][4:] and q[0]==old['q'][0],
                'immutable channel')
        require(np.array_equal(out['mass'],old['mass']) and np.array_equal(out['bank'],old['bank']),
                'unchanged state features')
        stored[k]=vector(q)
        pick=sc.action(p,states[k],out)
        if pick!=nodes[k][2]:
            changes.append(k)
        if pick!=a:
            confusion.append([k,a,pick])
        for j,ok in enumerate(CTX.legal(p,states[k])):
            if ok and j!=a:
                margin=min(margin,stored[k][a]-stored[k][j])
    errors=[]
    for h,(k,a,j) in enumerate(g.meta):
        row=[g.matrix[h][i] for i in indices]
        ideal=dot(row,delta)/g.common-F(g.offset[h],g.scale)
        observed=stored[k][a]-stored[k][j]
        errors.append(abs(ideal-observed))
    require(max(errors)<=NOISE,'rounding premise')
    complete=na.present(p,actor)==tree
    require(complete==(not confusion),'target execution')
    if complete:
        require(tuple(sorted(changes))==tuple(sorted(route)),'other action change')
    passed=cost<=CAP**2 and complete and margin>=GAMMAS[1]
    if not extra and cost<=CAP**2:
        step4=np.zeros((4,49))
        step4[:3]=step
        ok,record=na.certify(p,tree,step4)
        require(ok==passed and record['archive']==sha(compressed) and F(record['cost'])==cost,'official agreement')
    return dict(words=sum(x!=0 for x in delta),old_words=sum(x!=0 for x in delta[:147]),
              new_words=sum(x!=0 for x in delta[147:]),wiring=[[int(k//85+1),int(k%85),v] for k,v in links if v],
              l2=sqrt(float(cost)),stored=sq_interval(cost),cost=str(cost),within=cost<=CAP**2,
              max_error=float(max(errors)),min_gap=float(margin),actions_only_at=changes,
              failures=confusion,complete=complete,pass_within_schema=passed,archive=sha(compressed),
              restored=True,protected_states=len(states))


def small_solve(g,extra,active,method='direct'):
    cols=columns(extra)
    selected=[cols[i] for i in active]
    A=g.A[:,selected]
    b=g.g+na.MARGIN
    sizes=np.linalg.norm(A,axis=1)
    live=sizes>0
    if np.any((~live)&(b>0)):
        return None
    try:
        x,note=na.solve(A[live]/sizes[live,None],b[live]/sizes[live],method)
    except (RuntimeError,np.linalg.LinAlgError):
        return None
    if (not np.isfinite(x).all() or np.linalg.norm(x)>float(CAP)-2**-32
        or np.min(A@x-b)<-na.MARGIN/2):
        return None
    out=np.zeros(len(cols))
    out[active]=x
    return out


def prune(g,extra):
    solution=small_solve(g,extra,list(range(147+len(extra))))
    require(solution is not None,'starting point')
    active=np.flatnonzero(solution).tolist()
    tried=0
    while True:
        cand=[]
        for j in active:
            trial=[k for k in active if k!=j]
            z=small_solve(g,extra,trial)
            tried+=1
            if z is not None:
                cand.append((float(np.linalg.norm(z)),j,z))
        if not cand:
            break
        best=min(cand,key=lambda t:t[:2])
        solution=best[2]
        active=np.flatnonzero(solution).tolist()
    return solution,active,tried


def analyze(p,route,i):
    nodes=sc.first(p)
    g=Geometry(p,nodes,route)
    def report(extra,d):
        return evaluate(p,nodes,route,g,extra,d)
    result={'unchanged':report((),np.zeros(147))}
    for mode in ('direct','bp'):
        raw,scaled,info=directions(p,nodes,route,mode)
        out=report((),scaled)
        unbounded=report((),raw)
        require(not out['complete'] and unbounded['complete'] and not unbounded['within'],'scaling')
        result[mode]=dict(clipped=out,raw=unbounded,solver=info)
    for j,m in enumerate(GAMMAS):
        # A small headroom addresses rounding. The result is still outside
        # the approved radius. It is only an upper bound on required radius.
        optimum=g.minimum(columns([]),m+NOISE)
        witness=report((),list(map(float,optimum.real)))
        require(witness['complete'] and witness['min_gap']>=m and not witness['within'],'bracket')
        lower=g.minimum(columns([]),m-NOISE)
        result['radius_'+str(j)]=dict(necessary=sq_interval(lower.cost),upper=witness)
    extra=EXTRA[i]
    ideal=g.minimum(columns(extra),GAMMAS[2])
    extension=report(extra,list(map(float,ideal.real)))
    require(extension['pass_within_schema'] and extension['words']<=147,'architecture relaxation')
    result['extended_kkt']=dict(target=ideal.report(),saved=extension)
    for mode in ('direct','bp'):
        d=small_solve(g,extra,list(range(147+len(extra))),mode)
        if d is None:
            result['extended_'+mode]=None
        else:
            result['extended_'+mode]=report(extra,d)
    reduced,active,tried=prune(g,extra)
    slim=report(extra,reduced)
    require(slim['pass_within_schema'],'pruning failed')
    result['sparse']=dict(trials=tried,active=active,saved=slim)
    bp=small_solve(g,extra,active,'bp')
    result['sparse']['bp']=report(extra,bp) if bp is not None else None
    # The identical wiring of four links works on both; each actor separately
    # sets the unused entries to zero. Costs are measured against the zero extension.
    shared=np.r_[reduced[:147],[reduced[147+extra.index(j)] if j in extra else 0. for j in UNION]]
    union=report(UNION,shared)
    require(union['pass_within_schema'] and union['cost']==slim['cost'],'shared structure')
    result['shared']=union
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    args=ap.parse_args()
    worlds,plans=routes()
    rows={}
    for i in TARGET:
        trials=analyze(worlds[i],plans[i],i)
        rows[str(i)]=trials
        print(i,'words',trials['sparse']['saved']['words'],'tried',trials['sparse']['trials'],flush=True)
    report=dict(rows=rows,sources={p:sha((HERE/p).read_bytes()) for p in
                ('storage.py','diagnose.py','geometry.py','cases.py','minimal.py','proof.json')})
    raw=pack(report)+b'\n'
    path=HERE/'storage.json'
    if args.check:
        require(path.read_bytes()==raw,'repeat')
    else:
        with path.open('xb') as f:
            f.write(raw)
    print(len(raw),sha(raw))
