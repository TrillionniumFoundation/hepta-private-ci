"""Reconstruct quantitative claims from the retained byte streams with integer and rational arithmetic."""
from fractions import Fraction as F
import gzip
from hashlib import sha256
from pathlib import Path, PurePosixPath
import re
import sys

from circuit_archive import archive, emit, inventory, need, parse, pin, stream

DYNAMIC=(191575,'3028e806639ec8212f8a0206470f890a33381c0da5622e15794a2e1389c58991',73)
GAIN=(4608067,'cf92c7c8c6a3564bae3163c8c48ccf432315996564acb4d1f1bea75eb8b91d20',164)
ONLINE=(10450474,'00528d97fd5722fe95d3a58a3e29c043709d66bcbc6e4779f19299a01f5af9e5',1007)


def rational(x):
    if isinstance(x,list):
        return [rational(v) for v in x]
    if isinstance(x,dict):
        if set(x)=={'numerator','denominator'}:
            f=F(x['numerator'],x['denominator'])
            need((f.numerator,f.denominator)==(x['numerator'],x['denominator']),'noncanonical fraction')
            return f
        return {k:rational(v) for k,v in x.items()}
    return x


def dynamic(root,d):
    idx=parse((d/'INDEX.json').read_bytes())
    files=archive(pin((d/idx['archive']['path']).read_bytes(),idx['archive']),*DYNAMIC)
    meta='MANIFEST.json'
    inventory(files,parse(files[meta]),'name',[meta])
    for item in idx['bindings']:
        path=(root/item['path']).resolve()
        need(path.is_relative_to(root),'binding path')
        pin(path.read_bytes(),item)
    log=stream(files['exact-circuit-execution-v2/run/ORIGINAL.jsonl'])
    need(len(log)==56,'transition evidence')
    def event(row,kind):
        need(log[row]['kind']==kind,'control order')
        return rational(log[row]['actual'])
    d1=event(0,'D01_exact_budget')
    gap=F(17,128)
    eps=F(197,2**26)
    b=d1['delta_max']
    need(d1['fixed_tube']*gap==eps and d1['radius_at_budget']==F(1,16)
         and eps*gap+4*b*(gap+1)==gap*gap/16,'drift budget')
    s={-2:[0,0],-1:[0,0],0:[0,0]}
    prior=F(7,12)
    radius=F(13,128)
    for t in range(32):
        row=t+t//4+1
        a=event(row,'D02_transition')
        i=t%2
        need((a['t'],a['coordinate'],a['parameter_version'],a['input_state_times'])==
             (t,i,t-1,[t-2,t-1]),'age')
        x=a['after']
        context=F(32+max(0,t-1),128)
        need(a['before']==s[t] and x[1-i]==s[t][1-i] and min(x)>=0 and max(x)<=1,'state')
        need(2*x[i]==s[t-1-i][1-i]+(1-context if i else context),'stale update')
        s[t+1]=x
        if i==1 and t%4==3:
            k=t+1
            r=event(row+1,'D02_block')
            target=F(160+k,384)
            actual=max(abs(v-[target,1-target][j]) for u in [k-2,k-1,k]
                       for j,v in enumerate(s[u]))
            jump=radius+max(0,prior-radius)/2
            envelope=radius+(F(7,12)-radius)/2**(k//4)
            need((r['endpoint'],r['envelope'],r['previous_envelope'],r['one_block_bound'],
                  r['initial_bound'],r['radius'])==(k,actual,prior,jump,envelope,radius)
                 and actual<=min(jump,envelope),'block bound')
            prior=actual
    for t in range(8):
        a=event(41+t,'D03_switch')
        state=[0,0]
        state[t%2]=min(F(2**t,5),1)
        need(a==dict(transition=t,map=t%2,state=state),'switch trace')
    z=[[0,0],[0,0]]
    need(event(49,'D03_matrix_identity')==dict(A0_squared=z,A1_squared=z,A1_A0=[[0,0],[0,4]]),
         'switch product')
    for t in range(5):
        a=event(50+t,'D04_birth_gain')
        need(a['alpha']==F(t,4) and a['target']==F(3,4) and a['weighted_row_gains']==
             [F(6+t,16),F(12+t,32),F(5,8)],'birth sequence')
    stop=event(55,'D04_denied_intervals')
    need(stop['positive_incoming_lower']==F(3,4)>F(5,8)==stop['outgoing_upper']
         and stop['zero_incoming_zero_slack_admissible'] is False,'admission')
    return dict(records=len(log),transitions=32,blocks=8,terminal=str(prior),
                alternating=8,birth=5,parameter_drift=str(b),bindings=len(idx['bindings']))


def concatenate(d,parts):
    result=[]
    for item in parts:
        part=d/Path(item.get('name') or item['path']).name
        result.append(pin(part.read_bytes(),item))
    return b''.join(result)


def gain(d):
    idx=parse((d/'INDEX.json').read_bytes())
    files=archive(pin(concatenate(d,idx['parts']),idx['archive']),*GAIN)
    meta='ARCHIVE_MANIFEST.json'
    inventory(files,parse(files[meta])['payloads'],'member',[meta])
    keys=('profile','check')
    totals={k:{x:0 for x in ('accepted','refused','entered','returned')} for k in keys}
    raw=files['gate/command/stderr.log'].splitlines()
    calls={}
    summaries={}
    for line in raw:
        if not line.startswith(b'HEPTA_WEIGHTED_GAIN_'):
            continue
        kind,data=line.split(b' ',1)
        a=parse(data)
        control=a['control']
        if kind==b'HEPTA_WEIGHTED_GAIN_CONTROL_V1':
            need(control not in summaries,'duplicate summary')
            summaries[control]=a
        else:
            need(kind==b'HEPTA_WEIGHTED_GAIN_CALL_V1','unknown call')
            calls.setdefault(control,[]).append(a)
    need(set(calls)==set(summaries)=={f'G{i:02d}' for i in range(1,13)},'controls')
    for c,rows in calls.items():
        local={k:dict.fromkeys(totals[k],0) for k in keys}
        need([r['sequence'] for r in rows]==list(range(len(rows))) and len(rows)%2==0,'pairing')
        for a,b in zip(rows[::2],rows[1::2]):
            k=a['method']
            need(k==b['method'] and (a['phase'],b['phase'],a['outcome'])==
                 ('enter','return','pending') and b['outcome'] in ('accepted','refused'),'completion')
            for x in ('entered','returned',b['outcome']):
                local[k][x]+=1
                totals[k][x]+=1
        need(summaries[c]==dict(control=c,call_records=len(rows),**local),'control equality')
    need(totals==idx['actual_calls'] and sum(map(len,calls.values()))==78,'native counts')
    return dict(controls=len(calls),records=78,calls=totals)


def chronology(files, name):
    rows=stream(files[name])
    need(len(rows)==90 and rows[0]['stage']=='started' and rows[-1]['stage']=='complete','P01')
    stages=('artifact_persisted prediction_request prediction_return label_observed observe_request '
            'observe_return proposal_request proposal_return artifact_persisted harness_replace step_complete').split()
    total=zero=0
    q=4096
    history=[]
    prev=None
    def objective(word):
        return (word*q)**2+sum((word*q-v)**2 for v in history)
    for i in range(8):
        n=i+1
        events=rows[11*i+1:11*i+12]
        need([r['stage'] for r in events]==stages,'prediction, observation and switch order')
        before,request,response,label,obs,ack,ask,offer,candidate,install,finish=[e['actual'] for e in events]
        def payload(row,role):
            need(row['step']==n and row['role']==role,'step')
            v=files[str(PurePosixPath(name).parent/Path(row['path']).name)]
            need(v[:7]==b'HMCELL3' and len(v)==row['bytes']==32 and
                 sha256(v).hexdigest()==row['artifact_digest'],'artifact')
            return v
        active=payload(before,'before')
        next_bytes=payload(candidate,'candidate')
        need(active[:-2]==next_bytes[:-2] and (prev==active or i==0),'artifact continuity')
        prev=next_bytes
        w=int.from_bytes(active[-2:],'little',signed=True)
        v=int.from_bytes(next_bytes[-2:],'little',signed=True)
        pred=w*q
        target=label['target_logits_q24'][0]
        history.append(target)
        need((target,w,v)==((5120,0,1) if i%2==0 else (-1024,1,0)),'counterexample')
        need(request['step']==response['step']==label['step']==n==request['generation']
             and request['active_digest']==before['artifact_digest'] and request['input_q12']==[0]
             and label['synthetic'] is True and 'logits_q24: ['+str(pred)+']' in response['actual'],
             'prelabel prediction')
        encoded=re.search(r'artifact: (\[[0-9, ]+\])',offer['actual'])
        need(ack['actual'].startswith('Ok(') and encoded and bytes(parse(encoded.group(1)))==next_bytes
             and install['generation']==n+1 and install['active_digest']==candidate['artifact_digest']
             and install['production_owner_adoption'] is False,'applied proposal')
        total+=(pred-target)**2
        zero+=target**2
        for k,x in dict(active_objective=objective(w),candidate_objective=objective(v),
                        integer_objective_improvement=objective(w)-objective(v),prediction_q24=pred,
                        target_q24=target,head_word=v,deployed_loss_so_far=total,
                        zero_comparator_loss_so_far=zero,step=n).items():
            need(int(finish[k])==x,k)
        need(objective(w)>objective(v),'integer objective')
    last=rows[-1]['actual']
    need(int(last['deployed_loss'])==total and int(last['zero_comparator_loss'])==zero and
         int(last['deployed_regret'])==total-zero==6*q*q,'loss')
    return dict(records=len(rows),loss=total,zero_head=zero,excess=total-zero,artifacts=16,
                chronological_predictions=8,objective_improvements=8)


def online(d):
    idx=parse((d/'INDEX.json').read_bytes())
    files=archive(pin(concatenate(d,idx['archive_parts_in_order']),idx['archive']),*ONLINE)
    name='MEMBER_MANIFEST.json'
    a=pin(gzip.decompress(pin((d/(name+'.gz')).read_bytes(),idx['manifest_gzip'])),idx['manifest'])
    need(a==files[name],'manifest bytes')
    inventory(files,parse(a)['members'],'member',[name])
    for base,k in [('FINAL_SOURCE_BINDING','final_source_binding'),('ARCHIVE_READBACK','readback')]:
        pin(gzip.decompress(pin((d/(base+'.json.gz')).read_bytes(),idx[k+'_gzip'])),idx[k])
    return chronology(files,'memory-prequential-evidence/gate-v1/originals/P01/ORIGINAL.jsonl')


def run(path):
    root=Path(path).resolve()
    folder=root/'research/cell_federation'
    circuit=folder/'dynamic_circuit'
    return dict(dynamic=dynamic(root,circuit/'evidence/20261228'),
                weighted=gain(circuit/'native_gain/evidence/actual-v1'),
                prequential=online(folder/'persistent_memory/online_head/prequential/evidence/20261228'),
                archive_members=[DYNAMIC[2],GAIN[2],ONLINE[2]],executed_archive_code=False)


if __name__=='__main__':
    emit(run(sys.argv[1]))
