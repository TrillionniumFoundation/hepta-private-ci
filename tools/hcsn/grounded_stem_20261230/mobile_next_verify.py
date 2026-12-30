"""Recompute the tabular protocol from the disclosed fixtures and decision transcripts."""
import copy
import json
from pathlib import Path
import re
import sys
from mobile_next_trial import (MODES,SEED,seal,fixture,bytes_of,update,total,check,canonical,digest)
from mobile_next_model import PARENT,ANDROID,POINT,RECEIPT,PINS


def valid_hash(s):
    return type(s) is str and re.fullmatch('[0-9a-f]{64}',s) is not None


def verify(data):
    check(data['schema']=='hepta.android34.jvm.v1' and data['dev'] is False and not data['errors'] and
          data['seed']==SEED and data['lock']==seal() and not data['production'] and data['external_devices']==0,
          'incomplete run or protocol mismatch')
    model=data['model']
    check((model['parent'],model['template'],model['android'],model['receipt'],model['source_sha256'],
           model['layers'])==(PARENT,POINT,ANDROID,RECEIPT,PINS,24),'model identifiers')
    check(data['roles']==[dict(open=42,close=42,enter=12,tap=12),dict(open=30,close=30,tap=12)],'operation counts')
    plans=data['plans']
    check([(u['case'],u['mode']) for u in plans]==[(case,m) for case in range(6) for m in MODES],'denominator')
    traces=[]
    errors=[]
    positions=set()

    def action(trace,slot,why):
        traces.append(trace)
        check(trace['why']==why and trace['events']==8 and valid_hash(trace['features']) and
              valid_hash(trace['projection']),'trace')
        if why=='zero_head':
            check(trace['hia']==0 and 'scores' not in trace and trace['projection']==digest(bytes(32)),
                  'zero head projection')
            return
        scores=trace['scores']
        check(len(scores)==8 and all(type(v) is int for v in scores),'score vector')
        i=max(range(8),key=scores.__getitem__)
        gap=sorted(scores)[-1]-sorted(scores)[-2]
        check(scores[i]>=190 and gap>=1 and trace['old']==i and i==slot,'old winner')
        errors.append(trace['error'])
        check(0<=errors[-1]<1e-6,'decoder error')
        if why=='ambiguous_or_low':
            check(1<=gap<16 and trace['hia']==2 and 'index' not in trace,'tie guard')
        else:
            check(gap>=16 and trace['hia']==3,'winner guard')
            if why=='act':
                check(trace['index']==slot and trace['gate']==[1,1,1,1],'authorized winner')
            else:
                check('index' not in trace and trace['gate']==([1,1,0,1] if slot==7 else [0,1,1,1]),'rejection')

    for log in plans:
        case,mode=log['case'],log['mode']
        rows,i,j,value=fixture(SEED,case,mode)
        check(log['completed'] and log['start']['file']==digest(bytes_of(rows)) and
              log['start']['sum']==total(rows) and valid_hash(log['start']['screen']),'initial check')
        if mode in ('partial','duplicate','zero_head'):
            why={'zero_head':'zero_head','partial':'field_gate','duplicate':'ambiguous_or_low'}[mode]
            action(log['edit'],min(i,j) if mode=='duplicate' else i,why)
            check(log['stopped'] and log['verified']==log['start'] and
                  not any(k in log for k in ('save','receipt','withdrawn','chain','undo')),'refusal evidence')
            continue
        slot=i if mode=='normal' else j
        if mode=='normal':
            positions.add(i)
        for key,index,reason in (('edit',slot,'act'),('save',6,'act'),('undo',7,'act'),('again',7,'field_gate')):
            action(log[key],index,reason)
        intended=update(rows,i,value)
        changed=update(rows,slot,value)
        check(not log['stopped'] and log['intended']==digest(bytes_of(intended)) and
              log['saved']['file']==digest(bytes_of(changed)) and log['saved']['sum']==total(intended)==total(changed)
              and log['restored']==log['start'] and log['match']==(mode=='normal') and
              valid_hash(log['saved']['screen']) and log['saved']['screen']!=log['start']['screen'],'actual content')
        key=[case//2+1,1,case%2+1]
        check(log['receipt']['state']==key+[1,1 if mode=='normal' else 2] and log['withdrawn']['state']==key+[2,3]
              and all(valid_hash(log[k]['projection']) for k in ('receipt','withdrawn')),'status readout')
        linked=digest(canonical([log['saved'],log['receipt']]))
        check(log['chain']==digest(canonical([linked,log['restored'],log['withdrawn']])),'receipt chain')
    check(len(traces)==66 and len(errors)==60,'decision count')
    return dict(plans=len(plans),physical_candidates=sum(t['events'] for t in traces),decoded=len(errors)*8,
                hia_actions=sum(t['hia'] for t in traces),max_error=max(errors),
                normal_positions=len(positions),acknowledgments=24,extra_refusals_vs_old=24)


def negatives(data):
    rejected=0
    for k in range(6):
        corrupted=copy.deepcopy(data)
        p=corrupted['plans']
        if k==0: p.pop()
        if k==1: p[0]['restored']['file']=p[0]['saved']['file']
        if k==2: p[1]['receipt']['state'][-1]=1
        if k==3: p[0]['again']['gate'][2]=1
        if k==4: p[4]['edit']['why']='act'
        if k==5: p[2]['edit']['projection']=digest(b'wrong')
        try:
            verify(corrupted)
        except ValueError:
            rejected+=1
    check(rejected==6,'accepted transcript corruption')
    return rejected


if __name__=='__main__':
    result=json.loads(Path(sys.argv[1]).read_bytes())
    print(json.dumps(dict(**verify(result),negative_checks=negatives(result)),sort_keys=True))
