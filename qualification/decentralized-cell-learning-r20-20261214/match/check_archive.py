"""Rebuild every development decision and timing total without model weights."""
import hashlib,base64,math,struct
from report import *

def rule(candidates,base):
    def key(q,guard):
        new=q['dev']['new']
        old=-q['dev']['old']['slots']
        return ((old,new['correct']) if guard else (new['correct'],old))+(-new['slots'],-q['change'],-q['id'])
    a,b=[max(candidates,key=lambda q:key(q,flag)) for flag in (False,True)]
    deploy=b['id'] if (b['dev']['old']['slots']==0 and b['dev']['new']['correct']>base['new']['correct']) else -1
    return dict(open=a['id'],guard=b['id'],deploy=deploy)

def accounting(obs):
    groups=obs['groups']
    old=[v for k,v in groups.items() if k.endswith('old')]
    assert obs['allold']=={key:sum(v[key] for v in old) for key in old[0]}
    assert obs['allold']['n']==13203 and sum(v['n'] for v in groups.values())==20910
    assert len(obs['changed_examples'])==min(obs['allold']['changed'],10)
    for g in groups.values():
        assert 0<=g['n']-g['correct']<=g['slots']<=48*(g['n']-g['correct'])
    for g in old:
        assert 0<=g['rows_changed']<=g['changed']<=48*g['rows_changed']

def family(name,judgement,prep):
    fit=load(name)
    judge=load(judgement)
    n=0
    for obs in judge['models'].values():accounting(obs)
    for origin,parts in fit['results'].items():
        base=parts['baseline']
        initial=prep['models'][origin]
        assert judge['keys'][origin]['baseline']==initial
        for scope,item in parts.items():
            if scope=='baseline':continue
            for algorithm,selected in judge['keys'][origin][scope].items():
                if name=='scalar':
                    options=item[algorithm]['candidates']
                    choices=item[algorithm]['selected']
                    assert len(options)==2
                else:
                    options=item['candidates'][algorithm]
                    choices=item['selected'][algorithm]
                    assert len(options)==4
                    payload=item['heads'][algorithm]
                    assert set(payload)=={str(k) for k in choices.values() if k>=0}
                    for word in payload.values():
                        words=struct.unpack('<903f',base64.b64decode(word,validate=True))
                        assert all(math.isfinite(x) for x in words)
                n+=len(options)
                assert [q['id'] for q in options]==list(range(len(options)))
                assert choices==rule(options,base)
                for policy,j in choices.items():
                    h=selected[policy]
                    row=judge['models'][h]
                    assert h==(initial if j<0 else options[j]['model'])
                    metrics=base if j<0 else options[j]['dev']
                    assert row['groups']['devnew']==metrics['new']
                    assert row['groups']['devold']['changed']==metrics['old']['slots']
                    assert row['groups']['devold']['rows_changed']==1000-metrics['old']['correct']
                for q in options:
                    if algorithm=='adam':
                        d=q['diagnosis']
                        assert d['updates']==149*q['params']['epochs']
                        assert len(d['online_loss'])==q['params']['epochs']
                    elif algorithm=='margin':
                        d=q['diagnosis']
                        assert d['iterations']==sum(v['steps'] for v in d['path'])
                    elif algorithm in ('direct','cg'):
                        assert q['diagnosis']['relative_gradient']<1.e-5
                    elif algorithm=='newton':assert abs(q['diagnosis']['gradient'])<1.e-10
    return n

def main():
    index=ROOT/'SHA256SUMS'
    if index.exists():
        for line in index.read_text().splitlines():
            h,k=line.split('  ',1)
            assert Path(k).name==k and hashlib.sha256((ROOT/k).read_bytes()).hexdigest()==h
    prep=load('preparation')
    assert sum(k['count'] for k in prep['groups'].values())==20910 and len(prep['blocks'])==10
    counts=[family(a,b,prep) for a,b in [('fit','judge'),('adam','adam_judge'),('scalar','scalar_judge')]]
    assert counts==[72,24,20]
    main=load('judge')
    for path in ('adam_judge','scalar_judge'):
        other=load(path)
        for h in set(main['models'])&set(other['models']):
            assert main['models'][h]==other['models'][h]
    plate=load('threshold')
    methods=plate['results']['embed']['mean']
    assert len(plate['orders'])==13 and len(plate['timing']['repeated'])==4
    for order in plate['orders']:assert sorted(order)==sorted(methods)
    for k,series in methods.items():
        assert series['selected']==rule(series['candidates'],plate['results']['embed']['baseline'])
        assert len(plate['timing']['repeated'][k])==13
        for role,j in series['selected'].items():
            h=plate['keys'][k][role]
            assert h==(prep['models']['embed'] if j<0 else series['candidates'][j]['model'])
            accounting(plate['models'][h])
    assert methods['interval']['candidates']==methods['fast']['candidates']
    assert methods['interval']['diagnosis']['cut_digest']==methods['fast']['diagnosis']['cut_digest']
    assert methods['fast']['diagnosis']['n']==171360
    assert summary()==load('report')
    pair=load('compare')
    assert len(pair['contrasts'])==12 and sum(z['labels'] for z in pair['contrasts'])==11
    assert all(z['counts'] for z in pair['contrasts']) and len(pair['disagreements'])==1
    issue=pair['disagreements'][0]
    scores=issue['float32_logits']
    assert [max(range(7),key=lambda k:row[k]) for row in scores]==issue['choices']==[6,3]
    assert issue['target_as_stored']==1 and scores[1][3]==scores[1][6]
    online=load('online')
    plan=online['results']
    assert len(plan['packets_sha256'])==len(plan['sizes'])==32
    assert plan['size']==sum(plan['sizes'])==8*(32+2570)
    assert plan['tested_positions']==20910*48*126
    assert len(plan['rows'])==len(online['timing']['checks'])==126
    assert plan['rows'][31]['model']==plan['rows'][94]['model']==plate['keys']['fast']['guard']
    first=[v['pred'] for v in plan['rows'][:63]]
    assert first==first[::-1]
    for v in plan['rows']:
        assert v['ok']==(v['old_changes']==0)
        b=struct.unpack('<I',struct.pack('<f',v['bias']))[0]
        k=b^0x80000000 if b<0x80000000 else 0xffffffff-b
        assert v['ok']==(plan['lock'][0]<=k<plan['lock'][1])
    repair=load('repair')
    low,high=plan['lock']
    assert repair['transition']==high and low==0
    assert repair['models'][str(high)]['changed']>0 and repair['models'][str(high-1)]['changed']==0
    for i,(before,step) in enumerate(zip(plan['rows'],repair['rows'],strict=True)):
        assert step['id']==i and step['after']==min(high-1,max(low,step['before']))
        after=repair['models'][str(step['after'])]
        assert not after['changed'] and step['test_delta']==after['testnew']-before['new_test']
        if before['ok']:assert before['pred']==after['pred']
    assert all(v['test_delta']==0 for v in repair['rows'])
    assert sum(not v['ok'] for v in plan['rows'])==19
    assert len(repair['models'])==13 and repair['models'][str(high)]['changed']==1
    print('verified 116 candidates, 13 paired rounds, 126 full-domain update checks and boundary repair')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main()
