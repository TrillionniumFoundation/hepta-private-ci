"""Standalone offline reference oracle. No imports from the bridge, scheduler or Android fixture."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from datetime import time


def need(x,reason):
    if not x:
        raise ValueError(reason)


def wire(value):
    return json.dumps(value,separators=(',',':'),sort_keys=True,allow_nan=False)


def parse(raw):
    def pairs(items):
        v={}
        for k,x in items:
            need(k not in v,'duplicate field')
            v[k]=x
        return v
    def bad_number(v):
        raise ValueError('illegal numeric literal')
    return json.loads(raw.decode('utf8'),object_pairs_hook=pairs,parse_float=bad_number,parse_constant=bad_number)


def sha(raw):
    return sha256(raw).hexdigest()


def tx(index):
    return 'S'+str(index).zfill(2)


def minutes(value):
    if type(value) is str and len(value)==5 and value[2]==':':
        try:
            t=time.fromisoformat(value)
        except ValueError:
            return None
        if t.isoformat(timespec='minutes')==value:
            return t.hour*60+t.minute
    return None


def valid(row):
    if type(row) is not dict or set(row)!={'intent','time','reply','correct','commit'}:
        return False
    return (row['intent'] in ['set','query','other',None] and row['reply'] in ['accept','reject',None]
            and type(row['correct']) is bool and type(row['commit']) is bool and
            (row['time'] is None or (row['intent']=='set' and minutes(row['time']) is not None)))


def expected_status(row,permitted,clock):
    if not valid(row):
        return 'malformed'
    if not permitted:
        return 'unauthorized'
    if row['correct']:
        return 'needs_new_epoch'
    if row['reply']=='reject':
        return 'declined'
    if not row['commit'] or row['intent']!='set' or row['reply']!='accept':
        return 'no_authorization'
    return 'created' if row['time']==clock else 'time_mismatch'


def verify(reference,policy,trace):
    items=[parse(r) for r in reference.splitlines()]
    proposals=parse(policy)
    need(type(proposals) is list and len(items)==len(proposals)==72,'input denominator')
    ix=range(72)
    labels=[]
    grants=[]
    slots={}
    for i,r in enumerate(items):
        need(type(r) is dict and set(r)=={'history','utterance','expected'},'reference structure')
        v=r['expected']
        need(type(v) is dict and set(v)=={'intent','time','reply','correct','commit'}
             and type(v['commit']) is bool,'label structure')
        labels.append(v)
        if v['commit']:
            m=minutes(v['time'])
            need(m is not None and v['intent']=='set' and v['reply']=='accept' and v['correct'] is False,
                 'positive validity')
            slots[i]=m
            grants.append({'epoch':1,'scope':'confirm_set','start':0,'stop':2,'time':v['time'],'tx':tx(i)})
    need(len(grants)==12,'authority count')
    permit_file=wire({'reference':sha(reference),'schema':'alarm.permits.72.v1','permits':grants})+'\n'
    header={'schema':'alarm.bridge.72.v1','engine':'Robolectric-API34','device':False,'delivery':False,
            'plan':sha(permit_file.encode('ascii')),'policy':sha(policy)}
    need(type(trace) is dict and set(trace)==set(header)|{'steps','views','jvms'} and
         all(wire(trace[k])==wire(v) for k,v in header.items()),'transcript binding')
    steps=trace['steps']
    views=trace['views']
    need(type(steps) is list and len(steps)==449 and type(views) is list and
         1<=len(views)<=449 and len(set(map(wire,views)))==len(views),'trace lengths or duplicate views')
    first=[expected_status(proposals[i],i in slots,labels[i]['time']) for i in ix]
    ok=[i for i in ix if first[i]=='created']
    exact=[i for i in ix if wire(proposals[i])==wire(labels[i])]
    need(ok==[i for i in slots if i in exact],'unauthorized execution condition')
    requested=[i for i,r in enumerate(proposals) if type(r) is dict and r.get('commit') is True]
    missing=[i for i in slots if i not in requested]
    wrong=[i for i in slots if i in requested and i not in ok]
    spurious=[i for i in requested if i not in slots]
    need(len(ok)+len(missing)+len(wrong)==12,'partition')
    live=set()
    ledger={}
    jvm=tick=index=0
    processes=[Counter(inspect=1) for _ in range(3)]
    by_effect=Counter()
    used=set()

    def read(v):
        need(type(v) is int and 0<=v<len(views),'invalid view')
        need(v in used or v==len(used),'view order')
        used.add(v)
        x=views[v]
        lines=''.join(f'{tx(i)}\t1\t{slots[i]}\t{ledger[i]}\n' for i in sorted(ledger))
        alarms=sorted([[4102444800000+slots[i]*60000,'local.demo.ring.'+tx(i)+'.1',
                        'local.demo.show.'+tx(i)+'.1'] for i in live])
        earliest=[[t,show] for t,_,show in alarms if t==alarms[0][0]] or [None]
        need(type(x) is dict and set(x)=={'journal','shadow','public'} and x['journal']==sha(lines.encode())
             and wire(x['shadow'])==wire(alarms) and wire(x['public']) in list(map(wire,earliest)),
             'observed queue, public API or journal')
    def check(phase,i,status,effect=None):
        nonlocal index,jvm,tick
        if phase=='restart':
            jvm+=1
            live.clear()
        if phase=='advance':
            tick+=1
        r=steps[index]
        index+=1
        need(type(r) is list and len(r)==7 and wire(r[:5])==wire([phase,i,status,jvm,tick]) and
             type(r[6]) is list and len(r[6])==int(effect is not None),'step %d'%index)
        processes[jvm]['inspect']+=1
        if effect:
            need(i in ok and tick<2,'inadmissible effect')
            if effect=='create':
                need(i not in ledger and i not in live,'duplicate')
                ledger[i]='A'
                live.add(i)
            elif effect=='restore':
                need(ledger[i]=='A' and i not in live,'forbidden recovery')
                live.add(i)
            else:
                need(effect=='withdraw' and i in live and ledger[i]=='A','forbidden withdrawal')
                live.remove(i)
                ledger[i]='C'
            by_effect[effect]+=1
            processes[jvm][effect]+=1
            processes[jvm]['inspect']+=1
            e=r[6][0]
            need(type(e) is list and len(e)==7 and wire(e[:5])==wire([effect,tx(i),1,slots[i],tick]),
                 'effect identity')
            read(e[5])
            read(e[6])
            need(e[5]==e[6],'reopen differs')
        read(r[5])

    for i in slots:
        check('grant',i,'granted')
    for i in ix:
        check('first',i,first[i],'create' if i in ok else None)
        status={'created':'consumed','declined':'closed','needs_new_epoch':'closed'}.get(first[i],first[i])
        check('repeat',i,status)
    check('restart',None,'fresh_jvm')
    check('advance',None,'advanced')
    for i in ix:
        status='restored' if i in ok else ('not_active' if i in slots else 'wrong_epoch')
        check('recover',i,status,'restore' if i in ok else None)
    for i in ix:
        status=('wrong_epoch' if i not in slots else 'withdrawn' if i in ok else
                'already_closed' if first[i] in {'declined','needs_new_epoch'} else 'closed')
        check('withdraw',i,status,'withdraw' if i in ok else None)
    check('restart',None,'fresh_jvm')
    for i in ix:
        check('retry',i,'malformed' if first[i]=='malformed' else 'closed' if i in slots else 'unauthorized')
        check('recover_closed',i,'not_active' if i in slots else 'wrong_epoch')
    check('advance',None,'advanced')
    check('final',None,'inspected')
    need(index==449 and not live and len(ledger)==len(ok) and all(v=='C' for v in ledger.values())
         and len(used)==len(views) and wire(processes)==wire(trace['jvms']),'final state or accounting')
    return dict(reference_sha256=sha(reference),policy_sha256=sha(policy),permit_sha256=header['plan'],
                cases=72,approvals=list(slots),predicted_commit=requested,matched_created=ok,
                missing_commit=missing,wrong_authorized_commit=wrong,spurious_commit=spurious,
                wrong_clock_in_wrong_commit=[i for i in wrong if proposals[i].get('time')!=labels[i]['time']],
                malformed=[i for i in ix if first[i]=='malformed'],all_fields_exact=len(exact),
                outcomes=Counter(first),unauthorized_writes=0,repeated_creations=0,
                effects=by_effect,final_queue=0,policy_presentations=216,withdrawal_attempts=72,
                recovery_attempts=144,steps=index,jvms=jvm+1,activities=sum(sum(p.values()) for p in processes))


def test_mutations(reference,policy,original):
    caught=[]
    for name in ['denominator','license','policy','public','shadow','journal','replay','restart','recover',
                 'slot','extra_effect','withdraw','jvm_total','final','type']:
        obj=deepcopy(original)
        rows=obj['steps']
        get=lambda phase:next(r for r in rows if r[0]==phase)
        view=obj['views'][0]
        if name=='denominator':rows.pop()
        if name=='license':obj['plan']='0'*64
        if name=='policy':obj['policy']='0'*64
        if name=='public':view['public']=[1,'bad']
        if name=='shadow':view['shadow']=[[1,'bad','bad']]
        if name=='journal':view['journal']='0'*64
        if name=='replay':get('repeat')[2]='created'
        if name=='restart':get('restart')[3]=0
        if name=='recover':get('recover_closed')[2]='restored'
        if name=='slot':get('first')[1]=1
        if name=='extra_effect':get('retry')[6].append(['create','S00',1,0,1,0,0])
        if name=='withdraw':get('withdraw')[2]='invalid'
        if name=='jvm_total':obj['jvms'][0]['inspect']+=1
        if name=='final':get('final')[4]=1
        if name=='type':get('first')[1]=False
        try:
            verify(reference,policy,obj)
        except ValueError:
            caught.append(name)
        else:
            raise ValueError('accepted '+name)
    return caught


def main():
    p=argparse.ArgumentParser()
    for name in ('reference','policy','trace'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    r,x,t=(p.read_bytes() for p in (a.reference,a.policy,a.trace))
    data=parse(t)
    checks=verify(r,x,data)
    checks['trace_sha256']=sha(t)
    checks['mutations_rejected']=test_mutations(r,x,data)
    print(wire(checks))


if __name__=='__main__':
    main()
