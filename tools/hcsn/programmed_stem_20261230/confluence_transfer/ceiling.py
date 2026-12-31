"""Post-score diagnostic only. Enumerate every supported operator choice for the frozen text plans."""
from pathlib import Path
import sys,itertools,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from score import d,locked,rows,label,state,h,need,show,F,pack
from infer import models,DecimalRead
D=Path(__file__).resolve().parent

def search(work,raw,folder):
    commitment=(D/'PREDICTION.sha256').read_text().split()[0]
    ticket,texts,events,seal=locked(folder,commitment)
    b=raw.read_bytes();need(h(b)==ticket['source']['sha256'])
    refs=[label(w['answer'])[0] for w in rows(b)]
    m=models(work/'confluence')['child']
    cell=DecimalRead(m)
    cache={};rg=d.pf.old.Roles()
    plans=[d.pf.f.shared(t,rg) for t in texts]
    frozen=[d.pf.execute(cell,cache,p,m.decisions,'main') for p in plans]
    need(frozen==events['streams']['child_main']['events'])
    holes=Counter();terms=[];nodes=set();independent=0
    for p,y in zip(plans,refs,strict=True):
        if not p.events:
            holes[p.name]+=1
            continue
        slots=d.token(p)
        nodes.update(slots)
        local={}
        for choices in itertools.product(range(5),repeat=len(slots)):
            result=d.pf.execute(cell,cache,p,dict(zip(slots,choices)),'main')[0]
            local[choices]=state(result,y)
        terms.append((slots,local))
        independent+=int(1 in local.values())
    # Connected components give independent sets of addresses. Utility, coverage and accuracy
    # are additive across components. Each maximum can use its own assignment.
    sizes=[];nsearch=right=utility=answered=0
    while nodes:
        group={min(nodes)}
        while True:
            larger=group.union(*(set(s) for s,_ in terms if set(s)&group))
            if larger==group:break
            group=larger
        nodes-=group
        rows_here=[(s,m) for s,m in terms if set(s)&group]
        sizes.append([len(group),len(rows_here)])
        bv=bc=ba=0
        for v in itertools.product(range(5),repeat=len(group)):
            ids=dict(zip(sorted(group),v))
            vec=[a[tuple(ids[i] for i in s)] for s,a in rows_here]
            bv=max(bv,sum(vec));bc=max(bc,vec.count(1));ba=max(ba,len(vec)-vec.count(0));nsearch+=1
        right+=bc;utility+=bv;answered+=ba
    need(right<=independent<=answered<=len(terms))
    target=(3*len(texts)+19)//20
    return dict(scope='post-score exact row-only maxima, no fitted parameters retained',seal=commitment,
           no_plan=dict(holes),size=len(texts),plans=len(terms),components=sizes,enumerated=nsearch,
           per_item_right=independent,shared_max_right=right,shared_max_utility=utility,
           shared_max_answers=answered,target=target,minimum_extra_answers=target-answered,
           min_right_positive_at_target=target*4//5+1)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    show(search(*map(Path,sys.argv[1:])))
