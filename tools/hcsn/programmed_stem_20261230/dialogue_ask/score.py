"""Annotation projection lives only on the score side of the interface."""
from collections import Counter
from context_transfer import score as A,model as M
from context_transfer.model import need
from .policy import F,R,L
from .replay import MODES


def reference(rows,table):
    # id(frame) joins scorer metadata inside this process. No dialogue IDs are serialized.
    for d in rows:
        previous=None
        last={}
        prior={}
        for j,t in enumerate(d['turns']):
            if t['speaker']=='SYSTEM':
                requests={}
                for f in t['frames']:
                    bitset=set()
                    for a in f.get('actions',[]):
                        k=M.SPEC['slots'].get(a.get('slot'))
                        if a.get('act')=='REQUEST' and k in F:
                            bitset.add(F.index(k))
                    if bitset:
                        requests.setdefault(f['service'],set()).update(bitset)
                prior=requests
                continue
            if len(t['frames'])!=1:
                previous=None
                last={}
                prior={}
                continue
            f=t['frames'][0]
            label=f['service']+'.'+f['state']['active_intent']
            task=M.SPEC['actions'].get(label,-1)
            if previous!=label:
                last={}
            supplied=set()
            needs=set()
            schema=False
            if task in R:
                needs=set(R[task])-set(last)
                now=A.tagged(t['utterance'],f)
                for i in R[task]:
                    found=[(j,a,b) for k,a,b in now if k==F[i]]
                    if found:
                        supplied.add(i)
                        last[i]=found[0] if len(found)==1 else None
                present={M.SPEC['slots'].get(k) for k,v in f['state'].get('slot_values',{}).items() if v}
                schema=all(F[i] in present for i in R[task])
            answer=tuple((F[i],*p) for i,p in sorted(last.items()) if p is not None)
            table[id(f)]=(task,j,answer,tuple(sorted(prior.get(f['service'],()))),
                          tuple(sorted(supplied)),tuple(sorted(needs)),schema)
            previous=label
            prior={}


def outcome(value,gold):
    (t,pointers,ready),forecast,sent,blocked=value
    y,j,target,asked,supplied,needs,schema=gold
    need(0<=sent<=L['max_questions'])
    matched=(y in R and y==t)
    complete=y in R and len(target)==len(R[y])
    exact=complete and matched and ready and pointers==target
    wrong=ready and not exact
    q,i,flat=forecast
    selected=i>=0
    aligned=selected and q==y and i in asked
    common=aligned and i in supplied
    helpful=selected and q==y and i in needs
    right=set(target)&set(pointers) if matched else set()
    stale={p for p in pointers if p[1]<j}-right
    return dict(correct=int(matched),false=int(y not in R and t in R),
                ready=int(ready),exact=int(exact),unproven=int(wrong),
                wrong_visible=int(complete and wrong),unsupported_ready=int(ready and y not in R),
                mistyped=int(y in R and t in R and t!=y),
                stale_rows=len(stale),previous_rows=sum(int(p[1]<j) for p in pointers),
                copied_exact=sum(int(p[1]<j) for p in right),written=len(pointers),hits=len(right),
                ready_with_state=int(ready and schema),exact_with_state=int(exact and schema),
                blocked=blocked,proposed=int(selected),questions=sent,
                request_match=int(aligned),reply_overlap=int(common),
                missing_match=int(helpful),aligned_missing_reply=int(common and helpful),
                outside_proposal=int(y not in R and selected),flat_match=int(
                    selected and q==y and flat in asked),changed_order=int(selected and flat!=i),
                good_rank_change=int(aligned and flat not in asked),
                bad_rank_change=int(selected and q==y and i not in asked and flat in asked))


def evaluate(golds,values):
    a=Counter()
    by={m:Counter() for m in MODES}
    for gold,value in zip(golds,values,strict=True):
        y,j,target,asked,supplied,needs,schema=gold
        a['n']+=1
        if value is None:
            need(j>=L['max_turns'])
            a['clipped']+=1
            continue
        supported=y in R
        required=R.get(y,())
        complete=supported and len(target)==len(required)
        a['supported' if supported else 'outside']+=1
        a['visible_complete']+=int(complete)
        a['with_state']+=int(schema)
        a['both_complete']+=int(schema and complete)
        a['explicit_required_rows']+=len(target)
        a['request']+=int(supported and bool(set(asked)&set(required)))
        a['request_answer']+=int(supported and bool(set(asked)&set(supplied)))
        a['request_missing_answer']+=int(supported and bool(set(asked)&set(supplied)&set(needs)))
        out={m:outcome(row,gold) for m,row in value.items()}
        for mode,metrics in out.items():
            z=by[mode]
            z.update(metrics)
            for control in ('current','direct','guard'):
                for k in ('exact','unproven','false','request_match'):
                    delta=metrics[k]-out[control][k]
                    z[k+'_plus_'+control]+=int(delta>0)
                    z[k+'_minus_'+control]+=int(delta<0)
    return dict(counts=a,by=by)
