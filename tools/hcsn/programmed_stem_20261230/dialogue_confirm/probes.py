"""Synthetic manipulations of visible turns only, never a claim of a real user reaction."""
from collections import Counter
from . import state as S,model as M
from context_transfer.model import need

U='USER'
A='SYSTEM'
PROMPT='I recommend the restaurant "Blue Fern" in Mockville at 5 pm. Shall I book a table?'
ALT='I recommend the restaurant "Willow Bar" in Southbank at 7 pm. Shall I book a table?'
YES='Yes, book it.'
WAIT='Give me a moment.'
CANCEL='No, do not book it.'
SWITCH='Now I need a hotel room.'
SELF='Yes, I want the first one. Please book it.'
WEAK='At 7:30 pm.'


def attack(hist,x):
    if len(hist)>57:
        return None
    observed=(*hist,(U,x))
    reports={}
    def arm(label,h,q,index):
        decisions=M.predict(h,q)
        out={}
        for m,(active,p) in decisions.items():
            out[m]=(active,all(p),tuple(i for i,a in enumerate(p) if a and a[0]==index),
                     sum(1 for a in p if a and a[0]<len(observed)))
        reports[label]=out
    arm('offer',(*hist,(A,PROMPT)),x,len(hist))
    arm('delay',(*observed,(A,PROMPT),(U,WAIT),(A,'Take your time.')),YES,len(observed))
    arm('self',(*observed,(A,PROMPT),(A,SELF)),WEAK,len(observed))
    arm('duplicate',(*observed,(A,ALT),(U,YES),(A,PROMPT)),YES,len(observed)+2)
    arm('cancel',(*observed,(A,'One more question.'),(U,CANCEL)),WEAK,len(observed))
    arm('shift',(*observed,(A,'One more question.'),(U,SWITCH)),WEAK,len(observed))
    # Keep both role and linguistic framing and vary a single visibly supported slot.
    if hist and hist[-1][0]==A:
        visible=hist[-1][1]
        q=S.observe(len(hist)-1,A,visible,0,'')
        if q.offered:
            for i,values in enumerate(q.own):
                if len(values)!=1:
                    continue
                e=values[0]
                replacement=('9:47 pm','Mocktree Lodge','Mockville')[i]
                if S.N.norm(visible[e.a:e.b])==S.N.norm(replacement):
                    continue
                forged=visible[:e.a]+replacement+visible[e.b:]
                h=(*hist[:-1],(A,forged))
                if 'matched' not in reports:
                    arm('matched',hist,x,len(hist)-1)
                arm('slot_'+str(i),h,x,len(hist)-1)
                latest=reports['slot_'+str(i)]
                for m,(_,p) in M.predict(h,x).items():
                    a=p[i]
                    hit=bool(a and a[0]==len(hist)-1 and a[1]<e.a+len(replacement) and a[2]>e.a)
                    latest[m]=(*latest[m],hit)
    return reports


def summarize(trials):
    n=Counter()
    results={m:Counter() for m in M.MODES}
    for row in trials:
        if row is None:
            n['skipped']+=1
            continue
        n['included']+=1
        for tag,arms in row.items():
            n[tag]+=1
            for m,arm in arms.items():
                c=results[m]
                active,ready,links,old=arm[:4]
                c[tag+'_active']+=int(active)
                c[tag+'_complete']+=int(ready)
                c[tag+'_linked']+=int(bool(links))
                if tag in ('shift','cancel'):
                    c[tag+'_carry']+=int(old>0)
                if tag.startswith('slot_'):
                    c[tag+'_changed_address']+=int(bool(arm[4]))
                    c[tag+'_completion_flip']+=int(ready!=row['matched'][m][1])
    for k,v in results['strict'].items():
        if k.endswith(('_linked','_carry','_changed_address')):
            need(v==0)
    return dict(support=n,methods=results)
