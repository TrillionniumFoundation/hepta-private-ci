"""Manual, guarded and permutation-stable interventions."""
from r3q_measure import measures,eligible,change,Switch
from r3q_schema import column_info,organize,schema,back
from r2q_symmetry import permute,map_query
from r2q_rank import parse,locate_slots
from r2q_vote import improved
from rq_slots import prepared,compile_query
from rq_policy import guards
from sheet_split import check,canonical
from functools import lru_cache
from collections import Counter
from rq_judge import exact
def same(x,y):
    return bool(x is None and y is None or x and y and exact(x)==exact(y))
def proposal(view,text,head,child,switch):
    p=locate_slots(parse(view,text),head.bank,'clock')
    raw,gap,tags=improved(p,view,head,child)
    old=prepared(view,text)
    q,risk=compile_query(old,'main','clock',head)
    strict=guards(old,q,risk,view[0]).get('text_tight')
    answer=q if strict else raw
    if not eligible(answer,view[2],strict):return (answer,)*len(ARMS)
    attrs=measures(view,p,answer)
    margin,slot=switch.pick(attrs)
    # A numeric projection with a range points to a measure. Explicit quantity is stronger.
    high='amount'in attrs or ('project_order'in attrs and margin>=18)
    override=change(answer)
    advanced=switch.facets.weights(tags,attrs)
    return (answer,override if high else answer,override if high or margin>=30 else answer,
            override if slot>0 else answer)+tuple(override if advanced[k]>0 else answer for k in ARMS[4:])
def pinned(info,lookup):
    cols,bad=info
    check(not bad and len(lookup)==len(cols),'ambiguous schema')
    check(lookup.keys()==set(row[0]for row in cols),'schema drift')
    return tuple(sorted(range(len(cols)),key=lambda j:lookup[cols[j][0]])),bad
def registry(info):
    cols,bad=info
    if bad:return None
    return {r[0]:i for i,r in enumerate(cols)}
def rank_map(t,info,text,mode,reg):
    if mode=='pinned':
        if reg is None:return None
        return pinned(info,reg)
    return organize(t,info,text)
def perm_test(t):
    n=len(t['header'])
    rev=tuple(reversed(range(n)))
    zig=tuple(range(1,n,2))+tuple(range(0,n,2))
    yield rev,permute(t,rev,True)
    alt=permute(t,zig)
    alt['rows']=alt['rows'][1:]+alt['rows'][:1]
    yield zig,alt
def stable(t):
    info=column_info(t);reg=registry(info);tests=[]
    for idx,tmp in perm_test(t):
        other=column_info(tmp)
        check(other[0]==[info[0][j]for j in idx],'unlabelled schema')
        check(set(idx[j]for j in other[1])==info[1],'stabilizer')
        tests.append((idx,tmp,other))
    return info,reg,tests
MODES=('pinned','blind')
ARMS=('base','manual','wide','protected','transfer','veto','retained','support2')
class Decoder:
    def __init__(self,t,head,child,switch):
        self.head=head;self.child=child;self.switch=switch
        self.tables=t
        self.info=lru_cache(64)(lambda k:stable(t[k]))
        self.view=lru_cache(256)(lambda k,order:schema(t[k],order))
        self.transformed=lru_cache(64)(lambda k,n,order:schema(self.info(k)[2][n][1],order))
        self.c=Counter()
    def predict(self,k,text):
        t=self.tables[k]
        info,reg,tests=self.info(k)
        self.c.update(input=1,ambiguous=int(bool(info[1])))
        out={};cache={}
        for mode in MODES:
            route=rank_map(t,info,text,mode,reg)
            if route is None:
                out[mode]=dict.fromkeys(ARMS)
                continue
            order,bad=route
            view=self.view(k,order)
            if order not in cache:cache[order]=proposal(view,text,self.head,self.child,self.switch)
            raw=cache[order]
            out[mode]={tag:back(q,order,bad)for tag,q in zip(ARMS,raw,strict=True)}
            for n,(idx,tmp,other)in enumerate(tests):
                order2,bad2=rank_map(tmp,other,text,mode,reg)
                replay=self.transformed(k,n,order2)
                check(replay==view,'transport lexical view')
                # Identical decoder inputs. Reuse the same pure computation.
                result={tag:map_query(back(q,order2,bad2),idx)for tag,q in zip(ARMS,raw,strict=True)}
                check(canonical(result)==canonical(out[mode]),'transport pulled query')
                self.c[mode+'_rewrites']+=1
        return out
