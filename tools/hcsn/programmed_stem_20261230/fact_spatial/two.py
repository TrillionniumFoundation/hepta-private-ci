"""Re-route the previous fact reader by a two-hop endpoint join. No field closure."""
from pathlib import Path
import sys,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import U,T,S,need,corpus,examples,summarize
from spatial import PATH,clean,Domain,DIR,caught,one
from bridge import L
from review import verify

A=U.A


def emit(count):
    if count.sum()!=1:
        raise Domain('missing' if count.sum()==0 else 'multiple')
    a,b=np.argwhere(count>0)[0]
    return DIR[a]+','+DIR[b]


def two_hops(mats,s,t):
    # mats[k,u,v]=1 iff the k-oriented edge allows u -> v.
    # Multiplicity per ordered letter pair; preserve order and reject ties.
    return emit(mats[:,s,:]@mats[:,:,t].T)


def original_memory(story,q,lex):
    m=PATH.fullmatch(clean(q))
    if not m:raise Domain('not_applicable')
    if m[1] not in A.PLACES or m[2] not in A.PLACES:
        raise Domain('place')
    r=A.Relations(lex.spec)
    try:
        s,t=lex.resolve(m[1]),lex.resolve(m[2])
        if s==t:raise Domain('endpoint')
        for msg in story:
            e=A.parse(msg,lex)
            if e[0]!='add' or e[1] not in A.DIR:
                raise Domain('predicate')
            r.update(e)
    except U.Reject as e:raise Domain('syntax') from e
    names={word[0]:word for word in A.DIR}
    axes=[]
    for letter in DIR:
        d=names[letter]
        back=A.DIR[r.spec['inverse'][A.DIR.index(d)]]
        axes.append(r.rel(d).T|r.rel(back))
    return two_hops(np.asarray(axes,dtype=np.int64),s,t)


def fixed(n,edges,s,t):
    if s==t:raise Domain('endpoint')
    mats=np.zeros((4,n,n),np.int64)
    for i,k,j in edges:
        mats[k,i,j]=1
        mats[(k+2)%4,j,i]=1
    return two_hops(mats,s,t)


def replay(raw,split):
    check=verify() if split=='test' else None
    roles,_=L.vocab()
    lex=A.Lexicon()
    queue=[]
    for task,buf in corpus(raw,split):
        guesses={k:[] for k in ('old_matrix','two_hops','full')}
        for h,q in examples(T.view(buf)):
            allrows,data=one(h,q,roles)
            guesses['full'].append(allrows['full'])
            guesses['old_matrix'].append(caught(original_memory,h,q,lex))
            guesses['two_hops'].append(caught(fixed,*data[:4]) if data and data[4] is None
                else (None,'not_applicable'))
        queue.append((task,buf,guesses))
    outcomes={}
    for task,buf,g in queue:
        y=T.gold(buf)
        outcomes[task]=dict(n=len(y),arms={k:summarize(v,y) for k,v in g.items()},
            different=sum(a!=b for a,b in zip(g['old_matrix'],g['two_hops'],strict=True)))
    return dict(lock=check,split=split,tasks=outcomes)


if __name__=='__main__':
    need(sys.argv[2] in ('train','test'),'split')
    data=replay(S.obtain(sys.argv[1]),sys.argv[2])
    with Path(sys.argv[3]).open('x') as f:
        f.write(json.dumps(data,sort_keys=True,indent=1)+'\n')
    print(data)
