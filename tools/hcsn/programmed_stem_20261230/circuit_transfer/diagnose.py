"""Read-only post-hoc failure analysis. No selection or changes to predictors."""
from evaluate import *
import math
from fractions import Fraction

def coverage(n,m):
    d=comb(n,m)
    limits=[upper(n,m,k) for k in range(m+1)]
    worst=0
    misses=0
    for total in range(n+1):
        tail=0
        bad=0
        for k in range(m+1):
            count=comb(total,k)*comb(n-total,m-k)
            tail+=count
            if count:
                assert (40*tail<=d)==(total-k>limits[k])
                if total-k>limits[k]:bad+=count
        assert tail==d and 40*bad<=d
        worst=max(worst,bad)
        misses+=int(bad>0)
    return dict(populations=n+1,draw_counts=m+1,with_nonzero_error=misses,
                worst_miss_probability=float(Fraction(worst,d)))
def entities(tags):
    spans=defaultdict(dict)
    for u,row in enumerate(tags):
        for i,t in enumerate(row):
            if t.startswith('B-'):
                j=i+1
                while j<len(row) and row[j]=='I-'+t[2:]:j+=1
                spans[u][(i,j)]=t[2:]
    return spans
def category(u,i,j,spans):
    row=spans[u]
    if (i,j) in row:return row[i,j]
    if any(a<j and i<b and t=='LOC' for (a,b),t in row.items()):return 'partial_loc'
    if any(a<j and i<b for (a,b) in row):return 'partial_nonloc'
    return 'no_overlap'
def optimum(grouped):
    # Conditional oracle on this fixed added pool; abstention has zero return.
    pairs=list(grouped.values())
    mixed=sum(bool(a and b) for a,b in pairs)
    return dict(groups=len(pairs),mixed=mixed,unavoidable_binary_errors=sum(min(a,b) for a,b in pairs),
           max_utility=sum(max(0,a-5*b) for a,b in pairs),
           good_in_pure_groups=sum(a for a,b in pairs if not b))
def diagnostics(path,bank,lang,report):
    x=words(path,lang,'test')
    tags=json.loads((path/(lang+'-test-tags.json')).read_bytes())
    spans=entities(tags)
    true={(u,i,j) for u,events in spans.items() for (i,j),t in events.items() if t=='LOC'}
    assert true==gold(tags)[0]
    preds=predictions(lang,x,bank[lang]['weights'])
    guard=set(preds['guard'])
    frozen=set(preds['frozen'])
    extra=guard-frozen
    groups=defaultdict(lambda:defaultdict(lambda:[0,0]))
    events=Counter()
    lookup={(u,i,j):(r,s,shape(lang,s)) for u,t in enumerate(x) for i,j,r,s in frames(lang,t)}
    for u,i,j,r in extra:
        cat=category(u,i,j,spans)
        events[cat]+=1
        role,s,g=lookup[u,i,j]
        assert r==role
        for label,what in [('role',r),('role_shape',(r,g)),('lexeme',s),('lexeme_role',(s,r))]:
            groups[label][what][int(cat!='LOC')]+=1
    assert events['LOC']==report['all']['guard']['new_tp']
    m=len(extra)//2
    raw=set(preds['raw'])
    assert guard<=raw
    max_tp=sum((u,i,j) in true for u,i,j,r in raw)
    assert max_tp==report['all']['raw']['tp']
    assert max_tp<=len(true)
    support={}
    for mode in ('isolated','once','guard','share'):
        valid={(u,i,j) for u,i,j,r in preds[mode]}-true
        n=len(preds[mode])
        assert len(valid)==report['all'][mode]['fp']
        support[mode]=n-len(valid)
    return dict(errors=dict(events),exact_bound=coverage(len(extra),m),
                lexical_ceiling={name:optimum(group) for name,group in groups.items()},
                sensor_miss=len(true)-max_tp,conditional_true=support)
def run(folder):
    from compact import load
    locked()
    preds=load()
    reports=json.loads((HERE/'RESULTS.json').read_bytes())
    out={}
    for lang in PINS:
        out[lang]=diagnostics(folder,preds,lang,reports[lang+'-test'])
    return out
if __name__=='__main__':dump(HERE/'DIAGNOSE.json',run(Path(sys.argv[1])))
