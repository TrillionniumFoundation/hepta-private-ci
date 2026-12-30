"""Paired transcript intervention on model-selected historical mentions. No ground truth in the edit."""
from collections import Counter,defaultdict
from hashlib import sha256
import json,argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_transfer import run as R
from dialogue_transfer import split as S,transfer as T
from context_transfer.run import encoded
from context_transfer.model import need
from dialogue_state.normalize import norm,equiv

BASE='d87b0d4bc33bc329ad431cdff78c279ebb28522e07037cfe6ed5394eb1dc5fbc'
ALTERNATIVES=(('Friday','Monday'),('6:13 pm','8:27 am'),
              ('Cedar Reading','Maple Planning'),('14 Oak Street','26 Birch Road'))


def check(pin):
    R.verify(BASE)
    files=('probe.py','INTERVENTION_ZH.md')
    d=R.save('PROBE_LOCK',pin is None,base=BASE,sha256={
        f:sha256((ROOT/f).read_bytes()).hexdigest() for f in files})
    need(pin is None or pin==d)
    return d


def swap(history,j,a,b,replacement):
    r,x=history[j]
    need(0<=a<b<=len(x))
    return (*history[:j],(r,x[:a]+replacement+x[b:]),*history[j+1:])


def signature(history,x,answer,domain):
    active,fields=T.read(history,x,answer,domain)
    return active,{k:(j,norm(v)) for k,(j,v) in fields.items()}


def paired(hist,x,domain,pred):
    if pred is None:
        return []
    primary='precise' if domain=='calendar' else 'alias'
    identified=pred[primary]
    if not identified[0]:
        return []
    used=(0,1,2,3) if domain=='calendar' else (1,2,3)
    events=[]
    for i in used:
        p=identified[1][i]
        if p is None or p[0]>=len(hist):
            continue
        j,a,b=p[:3]
        variations=[]
        for replacement in ALTERNATIVES[i]:
            h=swap(hist,j,a,b,replacement)
            out=T.predict(h,x,domain)
            need(out is not None)
            variations.append({m:signature(h,x,v,domain) for m,v in out.items()})
        logs={}
        for mode in pred:
            base_active,base=signature(hist,x,pred[mode],domain)
            (on1,v1),(on2,v2)=[g[mode] for g in variations]
            pairs=(v1.get(i,(None,None)),v2.get(i,(None,None)))
            same=base.get(i,(None,None))[1]
            own=[u for t,u in pairs]
            other=(set(base)|set(v1)|set(v2))-{i}
            def rendered(v,k):
                return v.get(k,(None,None))[1]
            c=dict(n=1,active_flip=int(on1!=on2),flips_base=int(on1!=base_active or on2!=base_active),
                   changed=int(own[0]!=own[1]),dropped=int(any(v is None for v in own)),
                   same_source_twice=int(all(t==j for t,v in pairs)),
                   follows=int(all(t==j and v==norm(w) for (t,v),w in zip(pairs,ALTERNATIVES[i],strict=True))),
                   original_both=int(same is not None and all(v==same for v in own)),
                   collateral=int(any(rendered(v1,k)!=rendered(v2,k) or rendered(base,k)!=rendered(v1,k)
                                      for k in other)))
            if mode=='literal':
                need(not c['changed'] and not c['flips_base'] and not c['collateral'])
            logs[mode]=c
        events.append((i,j,logs))
    return events


def score(rows,predictions,domain):
    primary='precise' if domain=='calendar' else 'alias'
    report=defaultdict(Counter)
    control=defaultdict(Counter)
    counts=Counter()
    for (hist,x,labels),(out,events) in zip(rows,predictions,strict=True):
        part,service,task,refs,scope=labels
        need(task in S.SPEC[domain])
        counts['n']+=1
        counts['with_history']+=int(bool(events))
        any_cross=follow_cross=0
        for i,j,logs in events:
            from_outside=bool(scope[j] and service not in scope[j])
            provenance='cross' if from_outside else 'same_or_no_tag'
            any_cross|=int(from_outside)
            follow_cross|=int(from_outside and logs[primary]['follows'])
            original=T.read(hist,x,out[primary],domain)[1][i][1]
            hit=equiv(i,original,refs[i])
            category='missing_reference' if not refs[i] else 'incorrect' if hit=='mismatch' else 'correct'
            for k in ('all',provenance,provenance+'_'+category,
                      provenance+'_'+('date','time','name','location')[i],
                      provenance+'_'+hist[j][0]):
                report[k].update(logs[primary])
            for mode,z in logs.items():
                control[mode].update(z)
        counts['with_cross']+=any_cross
        counts['paired_cross_follow']+=follow_cross
    return dict(counts=counts,report=report,control=control)


def run(folder,pin,collect):
    check(pin)
    bank,old,tokens=S.restore(folder)
    counts,grid,blocks=S.candidates(bank,old)
    domains=['calendar']
    if sum(v['target_complete'] for k,v in grid.items() if k.endswith('.strict.calendar'))==0:
        domains.append('restaurant')
    stamps={}
    groups={}
    for domain in domains:
        for block in ('strict','opening_only'):
            raw,omitted=S.cases(bank,blocks[block],S.SPEC[domain],False)
            for tag,rows in sorted(raw.items()):
                need(tag in ('entry','complete'))
                name=block+'.'+domain+'.'+tag
                prior=sha256()
                edited=sha256()
                predictions=[]
                for hist,x,_ in rows:
                    out=T.predict(hist,x,domain)
                    fixed=T.trial(hist,x,domain)
                    prior.update(encoded((out,fixed)))
                    events=paired(hist,x,domain,out)
                    # Persist only aggregate digests. Alternative slot values remain in memory.
                    edited.update(encoded(events))
                    predictions.append((out,events))
                stamps[name]=dict(n=len(rows),original=prior.hexdigest(),digest=edited.hexdigest())
                print('probed',name,len(rows),flush=True)
                groups[name]=rows,predictions,domain
    check(pin)
    proof=R.save('PROBE_DECISIONS',collect,lock=pin,panels=stamps,
         roster=counts['strict_id_hash'],transcripts=counts['strict_transcript_hash'])
    summaries={k:score(*v) for k,v in groups.items()}
    check(pin)
    R.save('PROBE_RESULTS',collect,lock=pin,decisions=proof,panels=summaries)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--lock',required=True)
    p.add_argument('--collect',action='store_true')
    a=p.parse_args()
    run(a.data,a.lock,a.collect)
