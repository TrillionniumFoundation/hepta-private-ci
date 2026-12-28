"""Candidate actions and confidence for every uniquely winning service, before cutting."""
import numpy as np

from circuit_bid import decision,propose,schedules
from feedback_experts import MODE,encode,experts
from massive_panel import digest,require
from reserve_gate import remap
from reserve_trial import support


def vote(rows):
    answer=[]
    for row in rows.tolist():
        answer.append(max(row,key=row.count))
    return np.array(answer,dtype=np.int64)


def properties(q,menus,bid,dev):
    ref=(bid["config"]["validation"] if dev else bid["summary"])[MODE]
    return project(q,menus,bid,q["v" if dev else "z"],q["val" if dev else "test"],ref["decisions"])


def project(q,menus,bid,z,labels,stamp):
    prior=propose(q,menus,z)
    offers=schedules(prior)
    possible,price=offers[MODE]
    _,margin=offers["pooled_margin"]
    cuts=bid["config"]["cuts"][MODE]
    current=np.column_stack([decision(possible[:,j],price[:,j],cut)
                             for j,cut in enumerate(cuts)])
    require(digest(current.tolist())==stamp and possible.sum(1).max()<=1,"frozen gate")
    global_act,global_scores=experts((q["x"],q["y"],q["p"]),z)
    _,global_gap=encode(global_act,global_scores)
    out=[]
    for j,m in enumerate(q["menu"]):
        ids=np.flatnonzero(possible[:,j])
        a,s=experts(support(q,m)[:3],z)
        require(all(np.array_equal(a[:,k],prior[j][0][name]) for k,name in enumerate(("adaptive","bp"))),
                "old action")
        _,gap=encode(a,s)
        a=a[ids]
        panel=m[a]
        local=vote(a)
        candidates=np.column_stack((panel,global_act[ids]))
        # A global vote can strengthen a local option. An out-of-service
        # winning action cannot be sent as though this service owned it.
        all_votes=vote(candidates)
        chosen=remap(all_votes,m)
        merged=np.where(chosen>=0,chosen,local)
        global_count=np.sum(global_act[ids]==m[merged,None],axis=1)
        local_count=np.sum(a==merged[:,None],axis=1)
        union=np.column_stack((a,remap(global_act[ids].ravel(),m).reshape(a.shape)))
        gid=global_act[ids]
        shared=m[merged,None]
        agree_global=gid==shared
        agree_service=np.isin(gid,m)
        agreement=a==merged[:,None]
        top=s[ids].max(2)
        common=np.column_stack((price[ids,j],margin[ids,j],prior[j][2][ids],prior[j][4][ids],
                                top,gap[ids],global_gap[ids],agreement,agree_global,agree_service,
                                local_count,global_count,local_count+global_count,
                                (global_gap[ids]*agree_global).sum(1),(gap[ids]*agreement).sum(1),
                                global_scores[ids].max(2)))
        X=np.column_stack((common,np.square(common),price[ids,j,None]*common))
        require(np.isfinite(X).all(),"finite")
        out.append(dict(ids=ids,old=current[ids,j],bid=price[ids,j],margin=margin[ids,j],
                        adaptive=a[:,0],bp=a[:,1],vote=local,merged=merged,all_answers=union,
                        local=local_count,global_count=global_count,features=X))
    truth=[remap(labels[v["ids"]],m) for v,m in zip(out,q["menu"],strict=True)]
    return out,truth


def outcome(action,truth):
    return np.column_stack((action==truth,(truth>=0)&(action!=truth),truth==-2,truth==-1)).astype(np.int64)


def ridge(table,labels,held):
    # Predict utility from other services. No label from the held service enters this fit.
    use=[j for j in range(10) if j!=held]
    x=np.vstack([table[j]["features"] for j in use])
    y=np.vstack([outcome(table[j]["merged"],labels[j]) for j in use])
    mu=x.mean(0)
    std=np.maximum(.001,x.std(0))
    z=(x-mu)/std
    penalty=64*np.eye(z.shape[1])
    mean=y.mean(0)
    w=np.linalg.solve(z.T@z+penalty,z.T@(y-mean))
    return dict(mu=mu.tolist(),std=std.tolist(),mean=mean.tolist(),w=w.tolist())


def value(row,params):
    estimates=(row["features"]-params["mu"])/params["std"]@params["w"]+params["mean"]
    require(np.isfinite(estimates).all(),"expected outcomes")
    return estimates@np.array([1.,-2.,-4.,-6.])
