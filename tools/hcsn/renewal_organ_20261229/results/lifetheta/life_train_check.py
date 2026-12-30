"""TRAIN-only post-hoc diagnostics for a synthetic-only frozen proposal. No fitted readout."""
from pathlib import Path
from collections import Counter,defaultdict
from functools import lru_cache
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from life_capture import setup,capture,digest
from life_edit import Edited,signals
PINS={'life_law.py':'1a1100da89aaee3d9a754d1f99a02fd64403175583f21fbb2de49171659a480a',
      'life_capture.py':'1e39869698d657fab740f4b5f89e39c352132d49f95bc376b15151c15d98332b',
      'life_edit.py':'adfdbde37a9282ab7913a9562ba54abaf4e1b0131801f575c251b388780b51f6',
      'life_law.json':'bfe190f9a79cd15ef02d86ed4aafa10f9639792e05633797bbc0f66cc730905e',
      'life_edit.json':'1c0c4a9ac75700c2bc8f43adba7944d625529473c34a4a4e37f714f328c0025c'}
TRAIN='4abd2bc218ff1486b77652088b7ae5142ce15ef94c222a1ecb9cf861f9d7334c'
def norm(s):return ' '.join(s.casefold().split())
def demands(e,l,v,y):
    if y=='-':return ((e,False),)
    if y=='?':return ((e,True),)if l is None else ((e,True),(4096+l,False))
    if y==v and l is not None:return ((e,True),(4096+l,True))
    return None
def preserve_bound(rows):
    # A deterministic E,L sign-table oracle. Do not emit the label-dependent optimal assignments.
    locked={}
    extra=Counter()
    for e,l,v,y,old in rows:
        if y!=old:continue
        req=demands(e,l,v,y)
        assert req is not None
        for k,t in req:
            assert locked.get(k,t)==t
            locked[k]=t
    never=blocked=0
    old_count=0
    for e,l,v,y,old in rows:
        if old==y:
            old_count+=1
            continue
        req=demands(e,l,v,y)
        if req is None:
            never+=1
        elif any(locked.get(k,s)!=s for k,s in req):blocked+=1
        else:
            free=tuple((k,s) for k,s in req if k not in locked)
            assert free
            extra[free]+=1
    assert old_count+never+blocked+sum(extra.values())==len(rows)
    def split(terms):
        by=defaultdict(set)
        for i,r in enumerate(terms):
            for k,y in r:by[k].add(i)
        remaining=set(range(len(terms)))
        while remaining:
            part=set()
            stack=[remaining.pop()]
            while stack:
                i=stack.pop()
                part.add(i)
                for k,y in terms[i]:
                    take=by[k]&remaining
                    stack.extend(take)
                    remaining-=take
            yield sorted(part)
    terms=sorted(extra)
    counts={'calls':0}
    def solve(component):
        choices=sorted({k for i in component for k,t in terms[i]})
        pos={k:frozenset(i for i in component if (k,True)in terms[i])for k in choices}
        neg={k:frozenset(i for i in component if (k,False)in terms[i])for k in choices}
        @lru_cache(None)
        def best(q):
            counts['calls']+=1
            score,k=max((len(q&pos[j])*len(q&neg[j]),j)for j in choices)
            if not score:return sum(extra[terms[i]]for i in q)
            return max(best(q-neg[k]),best(q-pos[k]))
        return best(frozenset(component))
    components=list(split(terms))
    jointly=sum(solve(c)for c in components)
    return dict(old=old_count,missing_candidate=never,unrestricted_per_row=len(rows)-never,
           protected_conflict=blocked,individually_fixable=sum(extra.values()),jointly_fixable=jointly,
           safe_sign_oracle=old_count+jointly,components=len(components),calls=counts['calls'],
           locked_E=sum(k<4096 for k in locked),locked_L=sum(k>=4096 for k in locked))

def assess(ctx,records,edits,retro):
    results=[]
    checks=0
    for di,row in enumerate(records):
        obs=capture(ctx,row,retro)
        cues=signals(ctx,row,obs)
        for i,(group,tags) in enumerate(zip(obs,cues,strict=True)):
            track=[]
            for (e,l,v,old,item),z in zip(group,tags,strict=True):
                out=[edit.update(e,l,v,z)for edit in edits]
                assert out[0]==out[1]
                assert z or old==out[0]
                track.append((e,l,norm(v),norm(old),norm(out[0]),z or 'normal'))
            results.append((di,i,track))
        if not retro:
            for end in range(1,len(row['sentence_texts'])+1):
                cut=dict(row,sentence_texts=row['sentence_texts'][:end])
                prefix=capture(ctx,cut,False)
                flags=signals(ctx,cut,prefix)
                for g0,g1,c0,c1 in zip(obs,prefix,cues,flags,strict=True):
                    assert g1==g0[:end+1] and c1==c0[:end+1]
                    checks+=1
    return results,checks
def grade(results,labels):
    totals=Counter();percue=defaultdict(Counter)
    delta=Counter()
    matrix=[]
    for d,i,seq in results:
        old_all=new_all=True
        for t,((e,l,v,old,new,z),answer)in enumerate(zip(seq,labels[d][i],strict=True)):
            y=norm(answer)
            old_all&=old==y
            new_all&=new==y
            if not t:
                assert old==new
                totals['initial']+=old==y
                continue
            matrix.append((e,l,v,y,old))
            data=dict(n=1,old=old==y,new=new==y,change=new!=old,gain=new==y and old!=y,loss=new!=y and old==y)
            totals.update(data);percue[z].update(data)
            delta[d]+=(new==y)-(old==y)
        totals.update(dict(old_trajectory=old_all,new_trajectory=new_all))
    assert totals['n']==9904 and totals['new']-totals['old']==totals['gain']-totals['loss']
    return dict(totals=totals,cues=percue,positive=sum(v>0 for v in delta.values()),flat=sum(v==0 for v in delta.values()),
                negative=sum(v<0 for v in delta.values()),worst=min(delta.values()),original_heads=preserve_bound(matrix))
def run(root,data):
    if not __debug__:raise RuntimeError('no -O')
    for file,pin in PINS.items():assert digest((HERE/file).read_bytes())==pin
    proof=json.loads((HERE/'life_law.json').read_bytes())
    ctx=setup(root)
    for k in ('chosen','one_hot'):
        for h in ('E','L'):proof[k][h]=tuple(proof[k][h])
    edits=[Edited(ctx,proof[k])for k in ('chosen','one_hot')]
    expected=json.loads((HERE/'life_edit.json').read_bytes())
    assert json.loads(json.dumps([x.notes for x in edits]))==expected['gates']
    b=data.read_bytes();assert digest(b)==TRAIN
    rows=list(map(json.loads,b.splitlines()))
    labels=[z.pop('states')for z in rows]
    forward,n=assess(ctx,rows,edits,False)
    retro,_=assess(ctx,rows,edits,True)
    assert n==9904 and len(forward)==len(retro)==1439
    return dict(input=TRAIN,files=PINS,script=digest(Path(__file__).read_bytes()),prefixes=n,
                forward=grade(forward,labels),retro=grade(retro,labels))
if __name__=='__main__':print(json.dumps(run(*map(lambda p:Path(p).resolve(),sys.argv[1:])),sort_keys=True,separators=(',',':')))
