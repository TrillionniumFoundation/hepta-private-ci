"""Aggregate diagnostics, using gold only after the output file has been closed."""
from specialize import *
from collections import Counter,defaultdict
sys.path.insert(0,str(ROOT.parent/'dialogue_answer'))
from score import norm
def grade(src,base,after):
    data,h=load(src)
    parent=open_parent(base)
    p=json.loads(after.read_bytes())
    guard(p['source']==h and p['profile']==lock() and p['parent']==EXPECTED and digest(encode(p['rows']))==p['decisions'])
    stats=Counter()
    groups=defaultdict(lambda:defaultdict(Counter))
    weak=Counter()
    for idx,(e,b,dec) in enumerate(zip(data,parent['batches'],p['rows'],strict=True)):
        c=e['conversation']
        m=Matrix(*visible(c))
        terms=set(t for vals in m.tokens for t in norm(' '.join(vals)))
        stamps=set(t for k,s in c.items() if k.endswith('_date_time') for t in norm(s))
        for q,oldrow,(trigger,replies) in zip(e['qa'],b['rows'],dec,strict=True):
            _,i,a,z,y=oldrow[ARMS.index('field')]
            g=int(q['category'])
            neg=g==5
            gold=norm(q.get('answer','')) if not neg else ()
            missing=set(gold)-terms
            oldtext=norm(' '.join(m.tokens[i][a:z]))
            oldok=bool(y and gold and oldtext==gold)
            ow=y-int(oldok)
            stats.update(total=1,negative=neg,positive=not neg,trigger=trigger,trigger_negative=trigger and neg,
                         trigger_time=trigger and g==2,old_correct=oldok,old_wrong=ow,old_negative=y and neg)
            if trigger:guard(set(replies)==set(HEADS) and replies['field']==replies['direct'])
            for head in HEADS:
                unit=replies.get(head)
                yes=int(unit is not None and unit[-1]==1)
                go=norm(unit[0]) if yes else ()
                hit=bool(yes and gold and go==gold)
                if head=='field' and hit:
                    weak.update(noncopy=int(bool(missing)),not_in_stamps=int(bool(missing-stamps)),no_parent=int(not y))
                for condition,keep in [('alone',False),('override',not yes),('replace',not trigger)]:
                    ok=int(oldok if keep else hit)
                    accepted=y if keep else yes
                    bad=accepted-ok
                    metrics=Counter(n=1,accepted=accepted,correct=ok,wrong=bad,utility=ok-4*bad,negative_accepted=accepted*int(neg),
                       gained=int(ok and not oldok),lost=int(oldok and not ok),new_wrong=int(bad and not ow),saved_wrong=int(ow and not bad),
                       new_negative=int(neg and accepted and not y),wrong_rewritten=int(ow and bad and not keep and oldtext!=go),
                       gained_without_copy=int(ok and not oldok and bool(missing)))
                    groups[condition][head].update(metrics)
                    if head=='field':
                        groups[condition+'.type'][str(g)].update(metrics)
                        groups[condition+'.chat'][str(idx)].update(metrics)
    guard((stats['total'],stats['old_correct'],stats['old_wrong'],stats['old_negative'])==(1986,23,1188,249))
    for k in ('alone','replace','override'):
        guard(groups[k]['field']==groups[k]['direct'])
        for t in groups[k].values():
            guard(t['gained']-t['lost']==t['correct']-stats['old_correct'])
            guard(t['new_wrong']-t['saved_wrong']==t['wrong']-stats['old_wrong'])
    ref=stats['old_correct']-4*stats['old_wrong']
    t=groups['replace']['field']
    m=groups['alone']['field']
    gate=t['lost']==0 and t['utility']>ref and t['new_negative']==0
    alone=m['utility']>0 and all(m['utility']>=groups['alone'][n]['utility'] for n in ('direct','bm25','author','unit','exp','static','consensus'))
    return {**{k:v for k,v in p.items() if k!='rows'},'stats':stats,'groups':dict(groups),'synthesis':weak,
            'old_utility':ref,'replace_pass':gate,'alone_pass':alone}
if __name__=='__main__':print(json.dumps(grade(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
