"""Explicit blocked-group tests, reference witness and counterexamples."""
from pathlib import Path
from collections import Counter
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_proto_joint import *


def groups(sub,tmp):
    labels=np.arange(len(tmp))
    for field in (sub,tmp):
        for k in sorted(set(field)):
            ids=np.unique(labels[field==k]);labels[np.isin(labels,ids)]=ids[0]
    for field in (sub,tmp):check(all(len(set(labels[field==k]))==1 for k in set(field)),'component')
    return labels


def counterexamples():
    # Feasible in a two-node graph unless the label demands an empty result.
    g=[{'B':{1}},{}]
    right=respond(g,0,'A');wrong=respond(g,0,'B')
    check(not right and bool(wrong),'empty counterexample')
    # Shifts chosen separately from unedited bounds need not combine:
    # b2<=b1, b3<=b2, not merely b2<=u1, b3<=u2.
    A=np.array([[0,0,10],[10,0,0]])
    rank=np.array([[0,1,2],[2,0,1]])
    u=np.array([0,3,3])
    bad=np.array([0,0,3])
    b=protect([(A,rank)],u)
    check(not np.array_equal(decide(A,rank),decide(A,rank,bad)) and
          np.array_equal(b,[0,0,0]),'cascade')
    # The finite projection need not preserve a previously unobserved correct decision.
    old=np.array([[0,9]])
    order=np.array([[0,1]])
    desired=protect([(old,order)],np.array([0,4]))
    new=np.array([[0,2]])
    check(decide(new,order)[0]==0 and decide(new,order,desired)[0]==1,'novel error')
    # If the old winner and new competitor use one shared gate key,
    # x=(old=5,new=4), y=(old=5,new=4) require different decisions but
    # no deterministic shift on that key can distinguish them.
    equal=np.array([[5,4],[5,4]])
    cases=0
    for b in range(-6,7):
        out=decide(equal,np.array([[1,0],[1,0]]),np.array([0,b]))
        check(out[0]==out[1],'identical observations')
        cases+=1
    return dict(no_nonempty_promise_loss=1,one_pass_infeasible=1,
            unprotected_input_loss=1,shared_gate_impossible_trials=cases)


def check_fit(pack,c,context,data,memo,second,group):
    sub,tmp,y,dom,g=data
    total=Counter()
    for k in sorted(set(group)):
        fitrows=np.flatnonzero(group!=k);held=np.flatnonzero(group==k)
        check(not(set(tmp[held])&set(tmp[fitrows])) and not(set(sub[held])&set(sub[fitrows])),
              'cross contamination')
        # Rebuild fitting matrices entirely without held-out columns or rows.
        fitcand={s:v[fitrows] for s,v in c.items()}
        masked=context[fitrows][:,:,fitrows]
        local=reduce(fitcand,masked,dom,y[fitrows])
        mm=graph_table(g,fitcand['ids'],y[fitrows])
        a,b,keep=fit(local,y[fitrows],sub[fitrows],tmp[fitrows],np.arange(len(fitrows)),mm,True)
        a0,b0,e0=fit(pack,y,sub,tmp,fitrows,memo)
        check(np.array_equal(a,a0) and np.array_equal(b,b0) and e0==keep,'restriction')
        query={s:v[held] for s,v in c.items()}
        p,x=predict(query,context[held][:,:,fitrows],dom,y[fitrows],g,b,keep)
        u=decide_arms(pack,y,held,fitrows,b)
        v=decide_arms(second,y,held,fitrows,b)
        old,entity,_=crossover(u,v,memo,y,keep)
        check(np.array_equal(old,fitrows[p]) and np.array_equal(x,entity),'isolated forward')
        total['fit_entries_rebuilt']+=len(b)
        total['queries']+=len(held)
    return dict(total)


def audit(book,utter,rules,dictionary,evidence):
    data=load(book,utter,rules,dictionary)
    sub,tmp,y,dom,g=data
    c,ctx=bind(evidence,'mixed')
    pack,second,memo=bind_pack(data,evidence,'mixed')
    linkage=groups(sub,tmp)
    both5=grouped(linkage)
    return dict(components=len(set(linkage)),counterexamples=counterexamples(),
      independent_fit=check_fit(pack,c,ctx,data,memo,second,both5),
      connected5=run_one(data,pack,second,memo,both5),
      connected=run_one(data,pack,second,memo,linkage))


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),indent=2,sort_keys=True))
