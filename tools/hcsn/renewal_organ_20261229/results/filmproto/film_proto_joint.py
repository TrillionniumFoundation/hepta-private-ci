"""Frozen typed eight-neighbor margin arm, closed over three protection panels."""
from pathlib import Path
from collections import Counter
import sys,json,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_proto_input import *
from film_proto_bias import protect,screens
from film_proto_graph import graph_table,apply_filter,decide_arms,build_exceptions,crossover


def density(A,tmp,sub,roles):
    typed=np.array([v[0] for v in roles])
    mask=(tmp[:,None]!=tmp[None,:])&(sub[:,None]!=sub[None,:])
    cost=np.where(mask,A,INF)
    floor=cost.min(axis=1,keepdims=True)
    check(np.all(floor<INF),'need independent calibration samples')
    residual=np.where(typed[:,None]==typed[None,:],cost-floor,INF)
    k=min(8,len(A))
    return np.partition(np.minimum(residual,Q//8),k-1,axis=0)[:k].sum(axis=0)//(2*k)


def panels(tmp):
    n=len(tmp)
    return (np.ones((n,n),bool),~np.eye(n,dtype=bool),tmp[:,None]!=tmp[None,:])


def fit(pack,roles,subjects,templates,index,memo,check_full=False):
    """Only fit rows and prototype columns enter all sums and inequalities."""
    A,tie,x=pack
    ix=np.ix_(index,index)
    T=templates[index];B=A[ix];order=tie[ix]
    desired=density(B,T,subjects[index],roles[index])
    memory=screens(B,order,T,'strong')
    b=protect(memory,desired)
    keep=set()
    for allow in panels(T):
        orig=decide_arms(pack,roles,index,index,None,allow)
        p,u,ok=orig
        check(np.all(ok),'original')
        keep.update((int(i),str(w)) for i,w in zip(u,roles[p]) if not memo[i,w])
        if check_full:
            after=decide_arms(pack,roles,index,index,b,allow)
            check(np.array_equal(p,after[0]) and np.array_equal(u,after[1]),'old retention')
            check(all(memo[i,w] or (i,w) in keep for i,w in zip(u,roles[p])),'old guard')
    return desired,b,keep


def predict(cands,context,domains,roles,graph,weight,memory,nonempty=True):
    """Public forward. No supervision, sample identities or outcome labels.
    Context columns and role vocabulary must match the fitted order."""
    pack=reduce(cands,context,domains,roles)
    idx=np.arange(len(context));cols=np.arange(len(roles))
    first=decide_arms(pack,roles,idx,cols,weight)
    check(np.all(first[2]),'untyped')
    if not nonempty:return first[:2]
    memo=graph_table(graph,cands['ids'],roles)
    second=apply_filter(cands,context,domains,roles,memo)
    other=decide_arms(second,roles,idx,cols,weight)
    return crossover(first,other,memo,roles,memory)[:2]


def scores(arm,y,sub,held,g):
    p,x,valid=arm;check(np.all(valid),'eligibility')
    topic=(x==sub[held])
    role=(y[p]==y[held])
    point=topic&role
    # Graph projection only. There is no answer corpus.
    same=np.array([respond(g,s,q)==respond(g,r,u)
         for s,q,r,u in zip(x,y[p],sub[held],y[held])])
    return np.stack((topic,role,point,same))


def run_one(data,pack,second,memo,groups):
    sub,tmp,y,dom,g=data
    results=Counter()
    errors={}
    rows=np.arange(len(sub))
    initial=np.zeros((4,len(rows)),bool)
    held_scores={}
    for f in sorted(set(groups)):
        fitrows=rows[groups!=f];held=rows[groups==f]
        desired,b,keep=fit(pack,y,sub,tmp,fitrows,memo,True)
        results['protected_comparisons']+=3*len(fitrows)
        results['refits']+=1
        results['weights_total']+=len(b)
        results['weights_limited']+=int((b!=desired).sum())
        results['exception_pairs']+=len(keep)
        base=decide_arms(pack,y,held,fitrows)
        goal=decide_arms(pack,y,held,fitrows,desired)
        guard=decide_arms(pack,y,held,fitrows,b)
        alt=decide_arms(second,y,held,fitrows)
        edited=decide_arms(second,y,held,fitrows,b)
        rescue=crossover(base,alt,memo,y,keep)
        cross=crossover(guard,edited,memo,y,keep)
        arms=dict(nearest=base,requested=goal,safe=guard,rescue=rescue,both=cross)
        results['new_unknown_class']+=sum(v not in set(y[fitrows]) for v in y[held])
        results['guard_changed_address']+=int(np.sum(guard[0]!=base[0]))
        results['rescue_only_calls']+=sum(not memo[i,p] and (i,p) not in keep for i,p in zip(base[1],y[base[0]]))
        results['both_rescue_calls']+=sum(not memo[i,p] and (i,p) not in keep for i,p in zip(guard[1],y[guard[0]]))
        for name,arm in arms.items():
            seen=held_scores.setdefault(name,np.zeros((4,len(rows)),bool))
            seen[:,held]=scores(arm,y,sub,held,g)
        initial[:,held]=held_scores['nearest'][:,held]
    out={}
    for name,hit in held_scores.items():
        out[name]=dict(topic=int(hit[0].sum()),route=int(hit[1].sum()),
           pair=int(hit[2].sum()),graph_projection=int(hit[3].sum()),
           gain=int((hit[2]&~initial[2]).sum()),loss=int((~hit[2]&initial[2]).sum()),
           graph_gain=int((hit[3]&~initial[3]).sum()),graph_loss=int((~hit[3]&initial[3]).sum()))
    check(out['rescue']['loss']==out['rescue']['graph_loss']==0,'empty dominance')
    check(np.all(held_scores['safe'][2]<=held_scores['both'][2]),'auxiliary rescue')
    return dict(counts=results,arms=out)


def bind_pack(data,ev,v):
    sub,tmp,y,dom,g=data
    cand,ctx=bind(ev,v)
    pack=reduce(cand,ctx,dom,y)
    memo=graph_table(g,cand['ids'],y)
    second=apply_filter(cand,ctx,dom,y,memo)
    return pack,second,memo


def audit(book,utter,rules,dictionary,evidence):
    data=load(book,utter,rules,dictionary)
    sub,tmp,y,dom,g=data
    results={}
    for v in VIEWS:
        pack,second,memo=bind_pack(data,evidence,v)
        groups=dict(template5=grouped(tmp),entity5=grouped(sub))
        if v=='mixed':groups.update(template=tmp,entity=sub)
        results[v]={k:run_one(data,pack,second,memo,u) for k,u in groups.items()}
        if v=='mixed':
            desired,b,keep=fit(pack,y,sub,tmp,np.arange(len(y)),memo,True)
            results[v]['full']=dict(weights=len(b),entries_changed=int(np.count_nonzero(b)),
                projected=int(np.sum(desired!=b)),exceptions=len(keep),retained=3*len(y))
    return dict(views=results,scope='training projection only; graph output is a deterministic surrogate')


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),indent=2,sort_keys=True))
