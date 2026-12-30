"""Reference matrix products and time-gated readout. Public labels are deferred until all checks."""
import argparse,json,struct
from collections import Counter
from pathlib import Path
from functools import lru_cache
import numpy as np
import guard as G
import observe as O
import source
import ensemble_check as C
from calendar_form.contract import canonical,require,envelope
S=G.S
ROOT=G.ROOT
Q=1<<24


@lru_cache(None)
def geometry():
    t=np.array([list(img) for img in O.synthetic()],dtype=np.int32).reshape((-1,8,8))
    z=np.pad(t,((0,0),(1,1),(1,1)))
    n=z[:,1:-1,2:]+z[:,1:-1,:-2]+z[:,2:,1:-1]+z[:,:-2,1:-1]
    blocks=t.reshape((-1,4,2,4,2)).sum(axis=(2,4),dtype=np.int32)
    wide=np.repeat(np.repeat(blocks,2,axis=1),2,axis=2)
    rotated=[np.rot90(t,d,axes=(1,2)) for d in (-1,1)]
    return [(a.reshape((-1,64)),b.reshape((-1,64))) for a,b in
            ((t,t),(t,5*t+n),(t,5*t-n),(t,wide),*((r,r) for r in rotated))]


def scores(rows,phase,full=False):
    hits=np.array([(3*(i%8)+5*(i//8))%8<phase for i in range(64)])
    a=np.frombuffer(b''.join(rows),np.uint8).reshape((-1,64)).astype(np.int32)
    a[:,~hits]=0
    pools=[]
    for template,basis in geometry():
        fixed=(template*basis)[:,hits].sum(axis=1,dtype=np.int32)
        all_scores=(2*a)@basis.T-fixed
        split=np.cumsum([0]+list(G.E.GROUPS))[:-1]
        pools.append(np.maximum.reduceat(all_scores,split,axis=1))
    codes=np.column_stack([1<<m.argmax(axis=1) for m in pools[:4]])
    top=np.column_stack([pools[k].max(axis=1) for k in (0,4,5)])
    levels=np.column_stack([(a*a).sum(axis=1),a.sum(axis=1),a[:,:24].sum(axis=1),a[:,40:].sum(axis=1)])
    result=[]
    for votes,evidence,highest in zip(codes.tolist(),levels.tolist(),top.tolist(),strict=True):
        strict=votes[0] if len(set(votes))==1 else 0
        majority=next((k for k in votes if votes.count(k)>=3),0)
        energy,ink,north,south=evidence
        winner,cw,ccw=highest
        tests=[ink>=64,north>=8,south>=8,2*winner>=energy,winner>cw,winner>ccw]
        flags=sum(int(v)<<i for i,v in enumerate(tests))
        result.append([votes,strict,majority,strict if all(tests) else 0,flags,evidence,highest])
    if full:
        return result,[[pool[i].tolist() for pool in pools[:4]] for i in range(len(rows))]
    return result


def panels(bank,doc):
    results={}
    for name,rows in bank.items():
        receipts=[]
        pairs=[]
        for i in range(0,len(rows),2048):
            sub=rows[i:i+2048]
            probes=list(zip(scores(sub,7),scores(sub,8),strict=True))
            packed={k:doc[k] for k in ('storage','bundle','weights')}
            packed['data']=[entry for pair in probes for entry in pair]
            receipts.append(dict(inputs=S.h(O.observations(sub)),outputs=S.h(canonical(packed))))
            pairs.extend(probes)
        require(receipts==doc['checks'][name])
        results[name]=pairs
        print('verified',name,len(pairs),flush=True)
    return results


def carrier(bits):
    candidate=bits.bit_length()-1
    word=candidate if candidate>=0 else 15
    channels=[950 if word & (1<<i) else -950 for i in range(4)]
    drive=[Q*(1-2*(word^j).bit_count()) for j in range(10)]
    return candidate,channels,drive


def stream(bank,n,record):
    raw=O.packet(bank,n)
    require(S.h(raw)==record['bound_pixels'] and record['slot']==n)
    require(record['authority']=='DENY_ALL' and record['external_actions']==record['resource_failures']==0)
    require(record['ticks']==record['commits']==record['generic_denials']==2050)
    require(record['expired_pre_dispatch']==2 and record['late']==([2049] if n==7 else []))
    name,ids=O.slots(bank)[n]
    rows=[bank[name][j] for j in ids]
    phase_rows=[scores(rows,k) for k in range(1,9)]
    panels=[[phase_rows[-1][0]]]+[[part[i] for part in phase_rows] for i in range(1,257)]
    if n in (7,8):
        panels[-1].append(phase_rows[-1][256])
    else:
        panels.append([phase_rows[0][257]])
    arm_log=[]
    evidence=[]
    open_ticks=[]
    roles=[]
    window={k['n']:(k,b) for k,b in zip(record['window'],record['operators'],strict=True)}
    require(list(window)==list(range(2046,2051)))
    prior_event=None
    for stack in panels:
        prev=[-3*Q]*10
        old=None
        for b in stack:
            tick=len(evidence)+1
            arm_log.append(b[:5])
            winner,channel,y=carrier(b[3])
            gap=max(abs(a-c) for a,c in zip(prev,y,strict=True))
            accepted=tick in (2048,2049) and gap<=268
            late=tick in record['late']
            selected=winner if accepted and 0<=winner<9 and not late else 9
            if accepted:
                open_ticks.append([tick,winner])
            if selected<9:
                roles.append([tick,winner])
            evidence.append([winner,gap,selected])
            if tick in window:
                event,op=window[tick]
                frame=raw[66*(tick-1):66*tick]
                require(C.pixel_digest(frame)==op['pixels_q24_sha256'])
                check,pools=scores([frame[:64]],frame[64],True)
                require(check==[b] and op['network']['pooled']==pools[0])
                require(op['network']==dict(arms=b[0],unanimous=b[1],majority=b[2],
                    admitted=b[3],support=b[4],stats=b[5],scores=b[6],pooled=pools[0],channel=channel))
                require(op['stage']==frame[64] and op['reset']==bool(frame[65]))
                require(event['current']==channel and event['previous']==old)
                values,x=C.R.reference(old,channel)
                actual=[struct.unpack('>d',struct.pack('>Q',v))[0] for v in event['features_f64_bits']]
                require(max(abs(u-v) for u,v in zip(actual,values,strict=True))<1e-11)
                require(event['input_q24'][33:]==x and event['prediction_q24']==prev)
                if prior_event:
                    require(prior_event['after']==event['before'])
                    require(event['input_q24'][:33]==([0]*33 if old is None else prior_event['input_q24'][33:]))
                q12,h,drive=C.R.drive(x)
                require(event['current_q12']==q12 and event['hidden_q12']==h and event['drive_q24']==drive==y)
                require(C.R.drive(event['input_q24'][:33])[2]==prev)
                require(event['spikes_q24']==[max(v,0) for v in y] and event['active']==([winner] if winner>=0 else []))
                ood=gap*1_000_000//(16*Q) if tick in (2048,2049) else 1_000_000
                require(event['ood']==ood and event['confidence']==1_000_000-ood)
                require(event['abstain']==(not accepted) and event['error']==gap and event['selected']==selected)
                prior_event=event
            prev=y
            old=channel
    require(len(arm_log)==2050 and S.h(canonical(arm_log))==record['arm_log'])
    require(S.h(canonical(evidence))==record['evidence'])
    require(record['readouts']==open_ticks and record['role']==roles)
    require(record['abstentions']==2050-len(open_ticks))
    if n in (7,8):
        require(all(k['error']==0 for k in record['window'][1:]))
        require(open_ticks==[[2048,0 if n==7 else 9],[2049,0 if n==7 else 9]])
        require(roles==([[2048,0]] if n==7 else []))
    return dict(scenario=O.POSITIONS[n],dataset=name,index=ids[256],readouts=open_ticks,
        role=roles,late=record['late'],deadline_preparation_rejections=record['expired_pre_dispatch'],
        support=[x['network']['support'] for x in record['operators'][2:4]],
        raw_identity=S.h(rows[256]))

def action(pair):
    a,b=pair
    def symbol(value):
        return value.bit_length()-1
    def filtered(i,mask=0):
        before,now=(symbol(p[i]) if (p[4]&mask)==mask else -1 for p in pair)
        return now if 0<=now<9 and now==before else -1
    v=dict(raw=symbol(b[0][0]),four=symbol(b[1]),support_only=symbol(b[3]),old=filtered(1),new=filtered(3),
        three=filtered(2),three_support=filtered(2,63),no_ink=filtered(1,56),
        no_energy=filtered(1,55),no_pose=filtered(1,15),not_forecast=-1)
    require(v['new']==filtered(1,63) and (v['new']==-1 or v['new']==v['old']))
    if not b[1]: cause='conflict_now'
    elif not a[1]: cause='conflict_before'
    elif a[1]!=b[1]: cause='unstable'
    elif b[1]==512: cause='reserved'
    elif not b[3]: cause='no_current_support'
    elif not a[3]: cause='no_prior_support'
    else: cause='answered'
    require((v['new']>=0)==(cause=='answered'))
    return v,cause


def summarize(pairs,labels=None):
    decisions=[action(pair) for pair in pairs]
    predictions={}
    if labels is not None: require(len(labels)==len(pairs))
    for name in decisions[0][0]:
        output=[votes[name] for votes,_ in decisions]
        n=sum(z>=0 for z in output)
        detail=dict(answered=n,refused=len(output)-n)
        if labels is not None:
            detail['correct']=sum(t==p for t,p in zip(labels,output,strict=True))
            detail['error']=n-detail['correct']
        predictions[name]=detail
    count=lambda f:sum(f(a,b) for a,b in pairs)
    pose=count(lambda a,b:(b[4]&48)==48)
    trust=count(lambda a,b:b[4]==63)
    both=count(lambda a,b:a[4]==b[4]==63)
    nine=count(lambda a,b:a[3]==b[3]==512)
    flips=count(lambda a,b:bool(b[3] and a[3] and a[3]!=b[3]))
    result=dict(n=len(pairs),methods=predictions,first_failure=dict(Counter(k for _,k in decisions)),
        support=dict(ink=count(lambda a,b:(b[4]&7)==7),energy=count(lambda a,b:bool(b[4]&8)),
                     upright=pose,complete=trust,both=both,both_valid_nines=nine,supported_changes=flips))
    if labels is not None:
        result['losses_from_old']=dict(
            correct=predictions['old']['correct']-predictions['new']['correct'],
            error=predictions['old']['error']-predictions['new']['error'])
        result['nine_truth']=dict(
            n=labels.count(9),reserved_true=sum(t==9 and a[3]==b[3]==512 for t,(a,b) in zip(labels,pairs,strict=True)),
            task_misread=sum(t==9 and d['new']>=0 for t,(d,_) in zip(labels,decisions,strict=True)))
    return result


def verify(home,public,write=False):
    lock=G.lock()
    files=source.verify(public)
    proof=(ROOT/'PREDICTIONS.json').read_bytes()
    doc=json.loads(proof)
    require(doc['lock']==lock and doc['sources']==files and doc['bundle']==S.h(G.weights()[0]))
    require(doc['authority']=='DENY_ALL' and doc['external_actions']==0 and not doc['executed'])
    bank=O.sets(home,public)
    results=panels(bank,doc)
    require(len({r['binding'] for r in doc['records']})==len(doc['records'])==9)
    require(all(doc['weights']==r['weights'] for r in doc['records']))
    actual=[stream(bank,n,r) for n,r in enumerate(doc['records'])]
    candidates={name:[action(p)[0] for p in items] for name,items in results.items()}
    # Parse the label columns only after checking all numerical and physical evidence.
    labels={'semeion':source.labels(public),'optical':C.OLD_SCORE.labels(S.OPT,home)}
    for test in actual:
        name=test['dataset']
        idx=test['index']
        if name in labels:
            test['truth']=labels[name][idx]
        test['numeric']=candidates[name][idx]
        test['admitted']=next((v for step,v in test['role'] if step==2049),-1)
        require(test['admitted']==(-1 if test['late'] else test['numeric']['new']))
    breakdown={name:summarize(rows,labels.get(name)) for name,rows in results.items()}
    require(breakdown['optical']['methods']['old']['correct']==568)
    require(breakdown['optical']['methods']['old']['error']==75)
    known=set(bank['optical'])|set(bank['synthetic'])
    overlap={}
    for name in ('semeion','fashion','letters'):
        ids=[i for i,r in enumerate(bank[name]) if r not in known]
        visible=bank[name]
        overlap[name]=dict(n=len(visible),distinct=len(set(visible)),exact_overlap=len(visible)-len(ids))
        if name=='semeion':
            breakdown['semeion_without_exact_overlap']=summarize([results[name][i] for i in ids],
                [labels[name][i] for i in ids])
    salient={}
    for key,index in [('optical',934),('optical',1546),('letters',14)]+[('degenerate',i) for i in range(6)]:
        salient[f'{key}_{index}']=dict(pair=results[key][index],decisions=candidates[key][index])
    journal=dict(ticks=sum(r['ticks'] for r in doc['records']),commits=sum(r['commits'] for r in doc['records']),
        expired_before_dispatch=sum(r['expired_pre_dispatch'] for r in doc['records']),
        delayed_after_dispatch=sum(len(r['late']) for r in doc['records']),
        nonempty_accepted=sum(w>=0 for r in doc['records'] for _,w in r['readouts']),
        empty_accepted=sum(w<0 for r in doc['records'] for _,w in r['readouts']),
        role_answers=sum(len(r['role']) for r in doc['records']))
    receipt=envelope(lock=lock,proof=S.h(proof),program=S.h(Path(__file__).read_bytes()),external_actions=0,
        physical=actual,totals=journal,panels=breakdown,matched=overlap,witnesses=salient)
    G.E.prior.save('RESULTS',receipt,write,ROOT)
    print('physical',journal)
    for name,summary in breakdown.items():
        print(name,summary['methods']['old'],summary['methods']['new'])
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',required=True,type=Path)
    p.add_argument('--public',required=True,type=Path)
    args=p.parse_args()
    verify(args.data,args.public)
