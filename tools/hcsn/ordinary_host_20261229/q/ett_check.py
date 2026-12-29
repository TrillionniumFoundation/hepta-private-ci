"""Independent fixed-window, physical, before/after, chain and witness checks."""
from pathlib import Path
import sys,json,inspect,subprocess
from ett import ACTOR,HERE,sha,labels
from series import SCRIPT,PLAN,SOURCE,canonical
from score import ORIGINS,score
import credit_check as credit
import ordinary_check as audit
from dual import LIB,ASM

def obj(name):return json.loads((HERE/name).read_bytes())

# Keep the shared job, gate, physical-size, transfer and elapsed-time checks.
code=inspect.getsource(audit.measure)
old="HERE.parent/'m'/"
assert code.count(old)==1
scope=dict(vars(audit),QDIR=HERE)
exec(compile(code.replace(old,'QDIR/'),'ett_measure','exec'),scope)

def check_labels():
    assert sha((HERE/'score.py').read_bytes())==labels['score_source']==SCRIPT
    assert sha((HERE/'PLAN_ZH.md').read_bytes())==labels['plan']==PLAN
    assert labels['source']==SOURCE
    for i,row in enumerate(labels['rows']):
        assert row['origin']==ORIGINS[i] and len(row['bits'])==4 and set(row['bits'])<={0,1}
        origin=row['origin'].to_bytes(8,'big')
        proof=b'fixture.ett.ot.up.v1\0'+bytes.fromhex(SOURCE)+bytes.fromhex(PLAN)+origin+bytes(row['bits'])
        assert sha(proof)==row['commitment']

def verify(k,r):
    metadata=obj('JOBS.json')[k]
    result=scope['measure'](r,metadata,k,2,ACTOR)
    spec=metadata['details']
    body=obj(k+'.json')
    native=obj('../o/NATIVE.json')
    assert body['bank'] and len(body['bank'])==5
    assert spec['series']==sha((HERE/'SERIES.json').read_bytes()) and spec['plan']==PLAN
    assert spec['assembly']==ASM==native['source']
    n=r['trial']['numerical']
    assert n['hia_sha']==LIB==spec['hia']==native['artifact']
    successes=[sum(row['bits']) for row in labels['rows']]
    s=successes[0]
    assert n['selected']==s
    assert len(n['acknowledged'])==2
    assert native['sizes'][k]['patches']==[c['patch_sha256'] for c in body['bank']]
    child=body['bank'][s]
    assert child['patch_sha256']==spec['patch']==n['applied']
    assert child['changed_f32']==n['changed']
    a,b=[json.loads(row['record']) for row in body['rows']]
    assert a['after']==b['before'] and a['scores_q24'][8]==a['alternate_q24']
    assert a['weights']!=b['weights'] and a['heads']!=b['heads']
    for i,row in enumerate(body['rows']):
        req=json.loads(row['prompt'][5:])
        assert req['input_q24']==labels['rows'][i]['input_q24'] and req['generation']==i+1
        for field,key in (('weights','weights_sha256'),('heads','seven_heads_sha256')):
            opts=[c[key] for c in body['bank']]
            assert len(set(opts))==5 and req[field]==(a[field] if i==0 else sha(canonical(opts)))
            assert b[field]==child[key]
    predicted=[x['scores_q24'][8] for x in [a,b]]
    utility=[score(p,j) for p,j in zip(predicted,successes)]
    for i,ack in enumerate(n['acknowledged']):
        assert [j for j in range(5) if score(predicted[i],j)==utility[i]]==[successes[i]]
        assert ack==dict(event=r['trial']['cold']['rows'][i]['outcome'],s=successes[i],value_q32=utility[i])
    credit.check_rows(r,[a['weights'],b['weights']],utility,
                      lambda i:b'fixture.ett-brier.v1\0'+bytes.fromhex(labels['rows'][i]['commitment']))
    control=score(b['alternate_q24'],successes[1])
    delta=utility[1]-control
    return dict(result,checked_ledger_records=6,historical_receipts=4,credit_appends=2,
        selected=s,observed_counts=successes,predicted_q24=predicted,observed_score_q32=utility,
        parent_prediction_second_q24=b['alternate_q24'],parent_score_second_q32=control,
        delta_q32=delta,delta=delta/(1<<32),better=delta>0)

def check_all(cases):
    if not __debug__:raise ValueError('enable assertions')
    check_labels()
    assert set(cases)==set(audit.SIZES)
    assert len({r['test_sha256'] for r in cases.values()})==1
    assert len({r['build']['binary_sha256'] for r in cases.values()})==1
    assert len({r['trial']['cold']['frontier'] for r in cases.values()})==len(cases)
    result={k:verify(k,r) for k,r in cases.items()}
    extra=credit.extra()+[
        ('trial.numerical.selected',-1),('trial.numerical.applied','0'*64),
        ('physical.plan','0'*64),('physical.series','0'*64),('physical.patch','0'*64)]+[
        ('trial.numerical.acknowledged.'+str(i)+'.'+key,v) for i in (0,1)
        for key,v in [('event','0'*64),('value_q32',0),('s',-1)]]
    attempts=sum(audit.mutations(r,lambda x:verify(k,x),extra) for k,r in cases.items())
    sensitive=obj('SENSITIVITY.json')
    assert sensitive['worker']==cases['0.1B']['physical']['peer']
    probes=sensitive['synthetic_score_interventions']
    assert len(probes)==5 and len({p['response'] for p in probes})==5
    assert sensitive['negative_controls']==['score+1','zero-receipt','noncanonical']
    assert all(p['prediction_q24']<q['prediction_q24'] for p,q in zip(probes,probes[1:]))
    a=result['0.1B']
    for i,p in enumerate(probes):
        c=obj('0.1B.json')['bank'][i]
        assert p['hypothetical_s']==i and p['applied']==c['patch_sha256']
        assert p['terminal_q32']==score(a['predicted_q24'][0],i)
        if i==a['selected']:assert p['response']==cases['0.1B']['trial']['cold']['rows'][1]['response']
    return dict(models=result,mutations_rejected=attempts,test_credentials=True,live_data=False,
                common_second_horizons=1,independent_operator=False,automatic_promotion=False,
                improvements=sum(x['better'] for x in result.values()),regressions=sum(x['delta']<0 for x in result.values()))

if __name__=='__main__':
    if len(sys.argv)>1:
        assert len(sys.argv)==11
        jobs={}
        for size in audit.SIZES:
            args=[sys.executable,'-B',str(HERE/'ett.py'),*sys.argv[1:],size]
            jobs[size]=json.loads(subprocess.check_output(args))
        print(json.dumps(jobs,sort_keys=True,indent=2))
    else:print(json.dumps(check_all(obj('RUNS.json')),sort_keys=True,indent=2))
