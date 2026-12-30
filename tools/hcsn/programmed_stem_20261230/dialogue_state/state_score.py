"""Evaluate emitted slots against current-frame aliases, only after proposal commit."""
from collections import Counter,defaultdict
from .source import FIELDS,target,gold,need,occurs
from . import normalize as N


def compute(inputs,labels,outputs):
    sizes=Counter()
    arms=defaultdict(Counter)
    rates=defaultdict(Counter)
    fields=defaultdict(lambda:defaultdict(Counter))
    pairs=defaultdict(Counter)
    fails=Counter()
    sources=defaultdict(Counter)
    for (hist,x),(_,_,frame),bundle in zip(inputs,labels,outputs,strict=True):
        y=target(frame)
        labels4=gold(frame)
        full=all(labels4)
        g='full' if full else 'partial' if y else 'outside'
        sizes[g]+=1
        sizes['n']+=1
        turns=(*hist,('USER',x))
        metrics={}
        for m,(active,rows) in bundle.items():
            rec=arms[m]
            rec[g+'_routed']+=int(active)
            ready=bool(active and all(rows))
            need(active or not any(rows))
            rec[g+'_ready']+=int(ready)
            metrics[m]={'route':active,'ready':ready}
            if not full:
                continue
            exact=raw=surface=True
            miss=[]
            wrong=[]
            for i,(slot,row,refs) in enumerate(zip(FIELDS,rows,labels4,strict=True)):
                data=fields[m][slot]
                if row is None:
                    data['miss']+=1
                    miss.append(slot)
                    exact=raw=surface=False
                    continue
                j,a,b,kind,origin,s,p=row
                need(0<=j<len(turns) and 0<=a<b<=len(turns[j][1]))
                raw_value=turns[j][1][a:b]
                out='dontcare' if kind=='wildcard' else raw_value
                quality=N.equiv(i,out,refs)
                hit=quality not in ('absent','mismatch')
                data['emitted']+=1
                data[quality]+=1
                data['right']+=int(hit)
                data['wrong']+=int(not hit)
                data['wildcard']+=int(kind=='wildcard')
                exact=exact and hit
                raw=raw and quality=='raw'
                surface=surface and quality in ('raw','case')
                if not hit:
                    wrong.append(slot)
                if m=='edited':
                    rates[p]['emitted']+=1
                    rates[p]['right']+=int(hit)
                    rates[p]['quadratic']+=(p-100*int(hit))**2
                    for label in (kind,'from_'+origin):
                        sources[label]['emitted']+=1
                        sources[label]['right']+=int(hit)
                    if not hit:
                        fails[slot+'_wrong_'+kind]+=1
                        if any(occurs(raw_value,r) or occurs(r,raw_value) for r in refs):
                            fails[slot+'_substring']+=1
                        if j<len(hist):
                            fails[slot+'_historical']+=1
            rec['full_exact']+=int(exact)
            rec['full_raw']+=int(raw)
            rec['full_surface']+=int(surface)
            rec['full_wrong']+=int(ready and not exact)
            rec['full_missing']+=int(not ready)
            rec['full_partial_wrong']+=int(not ready and bool(wrong))
            rec['full_correct_slots']+=4-len(miss)-len(wrong)
            rec['full_wrong_slots']+=len(wrong)
            rec['full_missing_slots']+=len(miss)
            metrics[m].update(exact=exact,bad=ready and not exact)
            if m=='edited':
                why=('not_routed' if not active else 'incorrect_and_missing' if wrong and miss
                     else 'only_missing' if miss else 'complete_wrong' if wrong else 'exact')
                fails['status_'+why]+=1
                if active:
                    for i,k in enumerate(FIELDS):
                        if k in miss:
                            visible=any(occurs(z,r) for _,z in turns for r in labels4[i])
                            fails[k+('_miss_visible' if visible else '_miss_not_visible')]+=1
        for other,o in metrics.items():
            for k,v in metrics['edited'].items():
                counts=pairs[other]
                counts[g+'_'+k+'_added']+=int(v and not o[k])
                counts[g+'_'+k+'_removed']+=int(not v and o[k])
    for rec in arms.values():
        need(rec['full_correct_slots']+rec['full_wrong_slots']+rec['full_missing_slots']==4*sizes['full'])
        need(rec['full_exact']+rec['full_wrong']+rec['full_missing']==sizes['full'])
    need(arms['edited']==arms['direct'])
    calibration={'forecasts':rates,'predictions':sum(x['emitted'] for x in rates.values()),
                 'brier_x10000':sum(x['quadratic'] for x in rates.values()),
                 'absolute_x100':sum(abs(p*x['emitted']-100*x['right']) for p,x in rates.items())}
    return dict(sizes=sizes,arms=arms,pairs=pairs,fields=fields,calibration=calibration,
                sources=sources,failures=fails)
