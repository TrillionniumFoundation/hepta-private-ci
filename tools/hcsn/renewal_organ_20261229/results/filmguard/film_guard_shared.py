"""Parent-panel coverage, exact reindex after one branch edit, and
singleton child-image counterexamples. Tests use only anonymous indices.
"""
from film_guard_exact import *

def expand_selected(panel,words,mode):
    if mode=='root':return {i:set(range(len(words))) for i in panel}
    ans=defaultdict(set)
    for v in panel:
        i,j=divmod(v,len(words));ans[i].add(j)
    return dict(ans)

def singleton(items,words,allowed):
    missed=0;total=0;per=Counter()
    for x,r,y in items:
        if x==y:continue
        total+=1
        direct=words.index(r) in allowed.get(x,())
        reverse=r.lower() in words and words.index(r.lower()) in allowed.get(y,())
        if not direct and not reverse:
            missed+=1;per[r]+=1
    return dict(singleton_children=total,undetected=missed,relations=dict(per))

def touched(arcs,items,words,allowed,e):
    """Upper set of selected starts accessing a changed edge at any hop."""
    x,r,y=items[e];roots=set()
    for end,code in ((x,r),(y,r.lower())):
        for j,w in enumerate(words):
            for t,q in enumerate(w):
                if q!=code:continue
                sources={end}
                for p in reversed(w[:t]):
                    sources={v for u in sources for v,_ in arcs[u].get(p.swapcase(),())}
                roots.update(s for s in sources if j in allowed.get(s,()))
    return roots

def sparse_refresh(g,words,items,mode,allowed,panel,probes,count):
    """Find one actual parent edit invalidating the static panel. Removing
    any one observed non-loop edge still leaves every other non-loop visible."""
    arcs=graph_index(g,items)
    compiled=plan(words)
    attempts=0
    for key in sorted(panel,key=lambda i:(len(probes[i]),i)):
        choices=probes[key]
        if len(choices)<2:continue
        for e in choices:
            if count[e]!=1:continue
            x,r,y=items[e]
            if x==y or words.index(r) in allowed.get(x,()):continue
            if r.lower() in words and words.index(r.lower()) in allowed.get(y,()):continue
            for f in choices:
                if f==e or items[f][0]==items[f][2]:continue
                attempts+=1
                if attempts>1000:return dict(found=False,attempts=attempts-1)
                roots=touched(arcs,items,words,allowed,f)
                if len(roots)>80:continue
                xa,ra,ya=items[f]
                before1=arcs[xa][ra];before2=arcs[ya][ra.lower()]
                arcs[xa][ra]=[pair for pair in before1 if pair[1]!=f]
                arcs[ya][ra.lower()]=[pair for pair in before2 if pair[1]!=f]
                diff=Counter();purchased=0
                for s in roots:
                    ids=allowed[s]
                    values=list(evaluate(arcs,s,compiled))
                    if mode=='root':
                        diff.subtract(probes[s])
                        diff.update(frozenset().union(*values))
                        purchased+=1
                    else:
                        for j in ids:
                            diff.subtract(probes[s*len(words)+j])
                            diff.update(values[j]);purchased+=1
                arcs[xa][ra]=before1;arcs[ya][ra.lower()]=before2
                if count[e]+diff[e]!=0:continue
                check(count[f]+diff[f]==0,'deleted fact still visible')
                lost=sum(k!=f and items[k][0]!=items[k][2] and count[k]+v==0
                         for k,v in diff.items())
                check(lost>=1,'missing failure')
                return dict(found=True,attempts=attempts,known_deleted=1,lost_visible_nonloops=lost,
                      original_cost=len(panel),recomputed_units=purchased,reused_units=len(panel)-purchased,
                      affected_starts=len(roots))
    return dict(found=False,attempts=attempts)

def audit_panel(g,words,items,mode,probes,panel):
    allowed=expand_selected(panel,words,mode)
    covered=Counter(e for i in panel for e in probes[i])
    certified={j for values in probes.values() for j in values}
    check(set(covered)==certified and len(covered)==133580,'incomplete probe panel')
    private=[sum(covered[e]==1 for e in probes[i]) for i in panel]
    single=singleton(items,words,allowed)
    return dict(selected=len(panel),starts=len(allowed),visible=len(covered),
                only_one_witness=sum(private),min_loss_if_one_dropped=min(private),
                max_loss_if_one_dropped=max(private),singleton=single,
                child=sparse_refresh(g,words,items,mode,allowed,panel,probes,covered))
