"""Evaluate only after the prediction receipt is committed."""
from collections import Counter,defaultdict
from . import spans as X
from .state import MODES,need
from context_transfer import score as A
from context_transfer import model as M
from context_transfer.later import group


def update(c,y,p,base,gold,pred,time,minute,phase):
    has=bool(gold)
    c['correct']+=int(y==p and y>=0)
    c['wrong']+=int(y>=0 and p>=0 and y!=p)
    c['missed']+=int(y>=0 and p<0)
    c['false']+=int(y<0 and p>=0)
    c['gain']+=int(y>=0 and y==p and y!=base)
    c['loss']+=int(y>=0 and y!=p and y==base)
    c['new_false']+=int(y<0 and p>=0 and base<0)
    c['fixed_false']+=int(y<0 and p<0 and base>=0)
    c['phase_'+phase]+=1
    c['exact_explicit']+=int(has and p==y and gold==pred)
    c['exact_empty']+=int(y>=0 and not has and y==p and not pred)
    c['time_exact']+=int(time is not None and p==y and minute==time)


def run(refs,preds):
    if not refs:
        return dict(n=0)
    counts=Counter()
    by=defaultdict(Counter)
    kinds=defaultdict(lambda:defaultdict(Counter))
    groups=defaultdict(Counter)
    phases=defaultdict(Counter)
    changes=Counter()
    for row,result in zip(refs,preds,strict=True):
        text,f,prior,baseline=row
        name=f['service']+'.'+f['state']['active_intent']
        y=M.SPEC['actions'].get(name,-1)
        gold=A.tagged(text,f) if y>=0 else set()
        time=A.canonical(f) if y>=0 else None
        trace,out,old,enhanced=result
        b=out['single'][0]
        need(b==prior[-1])
        counts['supported' if y>=0 else 'outside']+=1
        counts['explicit']+=int(bool(gold))
        counts['time']+=int(time is not None)
        g=groups[group(name)]
        g['n']+=1
        selected=out['full'][0]
        phases[out['full'][1]]['correct' if selected==y else 'incorrect']+=1
        if y>=0:
            g['single_correct']+=int(b==y)
            g['full_correct']+=int(selected==y)
        else:
            g['single_false']+=int(b>=0)
            g['full_false']+=int(selected>=0)
        if y>=0:
            reliable=old.get(y)
            if reliable is None:
                reliable=M.params(y,text)
        for arm in (*MODES,'full_old_spans','oracle_old','oracle_edited'):
            if arm.startswith('oracle'):
                if y<0:
                    continue
                p,phase,mask=y,'oracle',out['full'][2]
                val=X.extract(p,text,mask,reliable) if arm=='oracle_edited' else reliable
            else:
                p,phase,mask=out['full' if arm=='full_old_spans' else arm]
                if p<0:
                    val=((),'abstain',None)
                elif phase=='fill' and arm!='full_old_spans':
                    val=enhanced[p,mask]
                else:
                    val=old[p]
            got=set(val[0])
            update(by[arm],y,p,b,gold,got,time,val[2],phase)
            if arm=='full' and y>=0:
                previous=set(baseline[b][0]) if b>=0 else set()
                first=b==y and gold==previous
                last=p==y and gold==got
                if gold:
                    changes['joint_gain']+=int(last and not first)
                    changes['joint_loss']+=int(first and not last)
                if phase=='fill' and p==y:
                    before=set(old[y][0])
                    changes['span_gain']+=int(before!=gold and got==gold)
                    changes['span_loss']+=int(before==gold and got!=gold)
            if y>=0 and arm in ('single','full_old_spans','full','oracle_old','oracle_edited'):
                for k in {z[0] for z in gold|got}:
                    z=kinds[arm][k]
                    eligible={x for x in gold if x[0]==k}
                    guess={x for x in got if x[0]==k}
                    z['gold']+=len(eligible)
                    z['predicted']+=len(guess)
                    z['exact']+=len(eligible&guess) if p==y else 0
    return dict(n=len(refs),counts=counts,by=by,slots=kinds,groups=groups,
                phases=phases,changes=changes)
