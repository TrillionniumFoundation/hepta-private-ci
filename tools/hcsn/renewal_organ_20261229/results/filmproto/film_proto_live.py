"""Sequential whole-template insertions with a public graph feasibility mask
and sparse penalties keyed by an incumbent's observable response."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_proto_branch import *


class Profile:
    def __init__(self,memo,exceptions):
        self.memo=memo;self.exceptions=exceptions
    def __getitem__(self,pair):
        return self.memo[pair] or pair in self.exceptions


def ordered_pack(c,ctx,dom,y,g,base,index,tmp,memo):
    """Preserve every initial nearest decision in the three initial panels."""
    exceptions=set()
    for allowed in panels(tmp[index]):
        exceptions.update(build_exceptions(base,y,index,index,memo,permit=allowed))
    table=Profile(memo,exceptions)
    B,T,X=apply_filter(c,ctx,dom,y,table)
    A,R,U=base
    fallback=B==INF
    # Nonempty routes or exceptions win before impossible pairs. Retain a
    # finite fallback for any input with only empty candidate endpoints.
    F=np.where(fallback&(A<INF),A+128*Q,B)
    X=np.where(fallback,U,X)
    T=np.where(fallback,R,T)
    for mask in panels(tmp[index]):
        old=decide_arms(base,y,index,index,permit=mask)
        candidate=decide_arms((F,T,X),y,index,index,permit=mask)
        check(all(np.array_equal(a,b) for a,b in zip(old,candidate)),'initial deployment')
    return (F,T,X),len(exceptions)


def episode(data,base,active,ordered,key_type):
    sub,tmp,y,dom,g=data
    A,rank,X=active
    blocks=[np.flatnonzero(np.isin(tmp,z)) for z in np.array_split(ordered,5)]
    index=blocks[0];history=start(index)
    a,r,x=base
    def key(i,j):
        if key_type=='prototype':return int(j)
        if key_type=='mask':return int(j),frozenset(dom[X[i,j]])
        if key_type=='response':return str(y[j]),int(X[i,j])
        if key_type=='context':return int(j),int(X[i,j])
        raise ValueError('key')
    versions=[];stats=Counter()
    for suffix in blocks[1:]:
        q=np.ix_(suffix,index)
        reference=index[decide(a[q],r[q])]
        proposal=index[decide(A[q],rank[q])]
        chosen,price=run(history,A,rank,suffix,key)
        correct=(x[suffix,reference]==sub[suffix])&(y[reference]==y[suffix])
        updated=(X[suffix,chosen]==sub[suffix])&(y[chosen]==y[suffix])
        unprotected=(X[suffix,proposal]==sub[suffix])&(y[proposal]==y[suffix])
        check(np.all(~correct|unprotected),'nonempty improvement promise')
        stats.update(queries=len(suffix),original=int(correct.sum()),
            graph_only=int(unprotected.sum()),protected_correct=int(updated.sum()),
            gained=int((updated&~correct).sum()),lost=int((correct&~updated).sum()),
            activations=int((chosen!=proposal).sum()))
        # Enrollment starts here. Earlier decisions did not consult new columns.
        versions.append((index.copy(),run(history,A,rank,index,key)))
        new,checks=new_version(history,A,rank,index,suffix,tmp,key,np.zeros(len(suffix),dtype='i8'))
        history.append(new);stats.update(checks)
        index=np.r_[index,suffix]
    for before,remember in versions[::-1]:
        history.pop()
        check(all(np.array_equal(p,w) for p,w in zip(run(history,A,rank,before,key),remember)),
                 'independent rollback')
        stats['rollbacks']+=1
    return stats


def audit(book,utter,rules,dictionary,evidence):
    data=load(book,utter,rules,dictionary)
    sub,tmp,y,dom,g=data
    c,ctx=bind(evidence,'mixed')
    base=reduce(c,ctx,dom,y)
    memo=graph_table(g,c['ids'],y)
    order=list(dict.fromkeys(tmp.tolist()))
    reports={}
    for name,ordered in [('first',order),('reverse',order[::-1])]:
        initial=np.flatnonzero(np.isin(tmp,np.array_split(ordered,5)[0]))
        active,exceptions=ordered_pack(c,ctx,dom,y,g,base,initial,tmp,memo)
        rows={}
        for tag in ('prototype','mask','response','context'):
            rows[tag]=episode(data,base,active,ordered,tag)
        reports[name]=dict(arms=rows,initial_exceptions=exceptions,initial=len(initial))
    return dict(orders=reports,scope='chronological diagnostic on the training projection only')


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),indent=2,sort_keys=True))
