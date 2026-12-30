"""Only the three locked graph/program/source files are inputs.
No scoring, utterances, labels, predictions, training, or external service."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_probe_edit import *
from film_probe_code import *

def codebook(g,words,roots):
    return list(zip(*(multi(g,x,plan(words)) for x in roots),strict=True))

def decode(book,reply,radius=0):
    check(len(reply)==len(book[0]),'answer length')
    keep=[]
    for i,signal in enumerate(book):
        if sum(x!=y for x,y in zip(reply,signal) if x is not None)<=radius:keep.append(i)
    return keep[0] if len(keep)==1 else None

def distance_check(g,words,roots,d):
    book=codebook(g,words,roots)
    best,u,v=min((sum(x!=y for x,y in zip(a,b)),i,j) for i,a in enumerate(book)
                 for j,b in enumerate(book) if i<j)
    check(best==d,'distance')
    trials=0
    for i,x in enumerate(book):
        check(decode(book,x)==i,'ambiguous')
        for j in range(len(x)):
            if d==2:
                missing=x[:j]+(None,)+x[j+1:]
                check(decode(book,missing)==i,'erasure')
                trials+=1
            if d==3:
                for alternative in ({vec[j] for vec in book}|{object()})-{x[j]}:
                    reply=x[:j]+(alternative,)+x[j+1:]
                    check(decode(book,reply,1)==i,'single error')
                    trials+=1
    result=dict(distance=d,starts=len(roots),trials=trials)
    if d==3:
        reply=list(book[u])
        difference=[j for j,(x,y) in enumerate(zip(book[u],book[v])) if x!=y]
        for j in difference[:2]:reply[j]=book[v][j]
        check(decode(book,reply,1)==v,'two-error counterexample')
        result['two_errors_can_misroute']=True
    return result

def code_deletion(g,words,roots):
    gg=Version.image(g);book=codebook(g,words,roots)
    _,_,impact,_=deletion_map(g,roots,words)
    hist=Counter();failures=Counter();cap=0
    for edge,signal in impact.items():
        changed=Counter(n%len(words) for n in bits(signal))
        hist.update(changed.values())
        for j,n in changed.items():
            if n<=1:continue
            after=gg.edit([edge])
            reply=tuple(read(after,x,words[j]) for x in roots)
            y=decode(book,reply,1)
            cap+=1
            failures['refused' if y is None else ('correct' if y==j else 'wrong')]+=1
    return dict(affected_edges=len(impact),affected_program_edges=sum(hist.values()),
                changed_coordinates=dict(hist),outside_radius=cap,results_outside=dict(failures))

def extra(g,words):
    version=Version.image(g)
    self_edges=[e for e in facts(g) if e[0]==e[2]]
    impossible=sum(not affected(version,version.edit([e]),words) for e in self_edges)
    lead={w[0] for w in words}
    check(all(r in words for r in REL.values()),'all forward channels required')
    check([w for w in words if set(w)&set('RVrv')]==['R','V'],'private channels')
    movie=[i for i,x in enumerate(g) if any(r.isupper() for r in x)]
    rv=sum(bool(x.keys()&{'R','V'}) for x in g)
    s=next(i for i in movie if 'R' not in g[i])
    value=next(y for x,r,y in facts(g) if r=='R' and y!=s)
    trial=version.edit(add=[(s,'R',value)])
    result=affected(version,trial,words)
    check(result==[(s,words.index('R'))],'private edge')
    return dict(subjects_with_forward=len(movie),subjects_with_rating_or_vote=rv,
                same_point_edges=len(self_edges),invisible_single_deletions=impossible,
                private_insertion_effects=len(result),
                no_initial_program_edge=sum(not (set(x)&lead) for x in g))

def deletion_decoding(g,words,roots,return_book=False):
    graph=g if isinstance(g,Version) else Version.image(g)
    book=codebook(g,words,roots)
    signals={k:{i} for i,k in enumerate(book)}
    check(len(signals)==len(book),'unidentified')
    _,_,impact,_=deletion_map(g,roots,words)
    examples=len(book)
    for edge,pattern in impact.items():
        alt=graph.edit([edge])
        classes={p%len(words) for p in bits(pattern)}
        for j in classes:
            reply=tuple(read(alt,x,words[j]) for x in roots)
            signals.setdefault(reply,set()).add(j)
            examples+=1
    ambiguous=[owners for owners in signals.values() if len(owners)>1]
    if return_book:return {k:(next(iter(owners)) if len(owners)==1 else None) for k,owners in signals.items()}
    return dict(enumerated_changes_plus_original=examples,
                distinct_replies=len(signals),ambiguous_replies=len(ambiguous),
                conflicting_program_pairs=len(set(p for z in ambiguous for p in combinations(sorted(z),2))))
def activity(g,x,words,compiled):
    """Outputs nonempty now and nonempty under every single deletion."""
    active=safe=0
    steps,indices=compiled
    prefixes=[{x:frozenset()}]
    for parent,r in steps:
        nxt={}
        for u,cut in prefixes[parent].items():
            for y in g[u].get(r,()):
                if y==x:continue
                support=cut|{canonical(u,r,y)}
                nxt[y]=nxt[y]&support if y in nxt else support
        prefixes.append(nxt)
    for j,idx in enumerate(indices):
        dest=prefixes[idx]
        if not dest:continue
        active|=1<<j
        if not frozenset.intersection(*dest.values()):safe|=1<<j
    return active,safe
def signatures(capabilities):
    maximal=[]
    for a,b,m in sorted(capabilities,key=lambda q: -sum(v.bit_count() for v in q)):
        if not any(a&x==a and b&y==b and m&w==m for x,y,w in maximal):maximal.append((a,b,m))
    return maximal

def survivors(rows,limit,n):
    from itertools import combinations_with_replacement
    for group in combinations_with_replacement(range(len(rows)),limit):
        active=safe=seen=0
        for i in group:
            power,resilient,visible=rows[i]
            safe|=resilient|(active&power)
            active|=power
            seen|=visible
        if seen==FULL and safe.bit_count()>=n-1:
            yield group

def lower_deletion(table,n):
    import math
    maximal=signatures(table)
    count=sum(1 for _ in survivors(maximal,4,n))
    check(count==0,'not a four-root disproof')
    return dict(types=len(table),maximal=len(maximal),tested_multisets=math.comb(len(maximal)+3,4),
                possible_four=count,lower=5)

def run(kb,routes,source):
    g,words,lines,tokens=load(kb,routes,source)
    compile_plan=plan(words)
    frame=defaultdict(dict);lists=defaultdict(list)
    common=joint=0;outputs=0;nonempty=0;largest=0;profiles=set()
    for i in range(len(g)):
        ans=multi(g,i,compile_plan)
        largest=max(largest,len(set(ans)))
        outputs+=sum(map(len,ans));nonempty+=sum(map(bool,ans))
        common|=within(sum(1<<j for j,w in enumerate(words) if w[0] in g[i]))
        joint|=within(sum(1<<j for j,v in enumerate(ans) if v))
        m=masks(g,words,i,ans)
        for mode in ('all','active','positive'):
            if m[mode]:frame[mode].setdefault(m[mode],i)
        lists[m['all']].append(i)
        active,safe=activity(g,i,words,compile_plan)
        check(active==sum(1<<p for p,y in enumerate(ans) if y),'deletion support')
        profiles.add((active,safe,m['all']))
    stats={};primary=None
    for mode,table in frame.items():
        z,starts,rows,obs=solve(table)
        union=0
        for i in starts:
            slow=[read(g,i,p) for p in words]
            check(slow==multi(g,i,compile_plan),'direct replay')
            valid=lambda j: mode=='all' or (words[j][0] in g[i] if mode=='active' else bool(slow[j]))
            union|=sum(1<<m for m,(u,v) in enumerate(PAIRS) if valid(u) and valid(v) and slow[u]!=slow[v])
        check(union==obs,'verified cover')
        stats[mode]=z
        z['overlap']={'all':WIDTH,'active':common.bit_count(),'positive':joint.bit_count()}[mode]
        if mode=='all':
            primary=starts;check(obs==FULL,'equivalent programs')
            z['max_pairs_two']=max((x|y).bit_count() for x,y in combinations(rows,2))
            z['adaptive']=adaptive(rows)
            z['max_outputs_one']=largest
            distance_check(g,words,primary,1)
        else:check(z['minimum']==z['packing'],'packing not exact')
    codes=[]
    graph_noise=dict(proof=lower_deletion(profiles,len(words)),
                     three=deletion_decoding(g,words,primary))
    for d,limit in [(2,5),(3,8)]:
        lower,bad=distinct_search(lists,d,limit-1)
        witness,need=distinct_search(lists,d,limit)
        check(bad is None and need is not None,'exact distance')
        chosen=[i for q,k in need.items() for i in lists[q][:k]]
        check(len(chosen)==len(set(chosen))==limit,'distinct start')
        summary=distance_check(g,words,chosen,d)
        if d==2:
            graph_noise['five']=deletion_decoding(g,words,chosen)
            check(not graph_noise['five']['ambiguous_replies'],'not robust to one deletion')
        if d==3:summary['single_kb_deletion']=code_deletion(g,words,chosen)
        codes.append(dict(lower=lower,witness=witness,validation=summary))
    return dict(pins=PINS,entities=len(g),facts=sum(1 for _ in facts(g)),source_rows=lines,
        route_positions=tokens,programs=len(words),pairs=WIDTH,
        total_signals=len(g)*len(words),nonempty=nonempty,total_memberships=outputs,
        equivalence=stats,codes=codes,deletion_decoder=graph_noise,edits=audit(g,primary,words),limits=extra(g,words))

if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
