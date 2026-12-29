"""Nine linked records, three physical frames and an observation-before-restoration check."""
from pathlib import Path
import sys,subprocess,struct,inspect,json
from hashlib import sha256
from horizon import HERE,PLAN,THIRD,sha,score,canonical,SOURCE
from host import ACTOR,labels
import ett_check as previous
from ett_check import credit,audit,ASM,LIB
from dual import subs

def obj(name):return json.loads((HERE/name).read_bytes())

scope=dict(vars(audit),RDIR=HERE)
code=subs(inspect.getsource(audit.measure),("HERE.parent/'m'/","RDIR/"))
exec(compile(code,'rollback_measure','exec'),scope)

def chain(rows):
    def seal(raw):return raw+sha256(raw).digest()
    assert len(rows)==3
    pointer=bytes(32)
    witness=seal(b'HEPTLW01'+sha256(b'native-ledger-binding').digest())
    events=[row[k] for row in rows for k in ('decision','outcome')]+[row['credit'] for row in rows]
    assert len(set(events))==9
    for i,text in enumerate(events,1):
        if i>6:assert rows[i-7]['parent']==pointer.hex()
        seq=struct.pack('>Q',i)
        pointer=sha256(b'hepta.learning-ledger.chain.v1'+pointer+seq+bytes.fromhex(text)).digest()
        if i>6:assert rows[i-7]['head']==pointer.hex()
        witness+=seal(seq+b'\xff'*8+bytes(8)+pointer)
    assert len(witness)==864
    return pointer.hex(),sha(witness)

site=dict(vars(credit),chain=chain)
code=subs(inspect.getsource(credit.check_rows),("len(v['rows'])==2","len(v['rows'])==3"))
exec(compile(code,'rollback_rows','exec'),site)

def check_labels():
    previous.check_labels()
    assert sha((HERE/'PLAN_ZH.md').read_bytes())==labels['third_plan']==THIRD
    assert labels['rows'][:2]==previous.labels['rows']
    assert labels['source']==SOURCE and labels['plan']==PLAN
    c=labels['rows'][2]
    assert c['origin']==39 and len(c['bits'])==4 and set(c['bits'])<={0,1}
    pre=b'fixture.ett.ot.up.v1\0'+bytes.fromhex(SOURCE)+bytes.fromhex(THIRD)
    assert c['commitment']==sha(pre+(39).to_bytes(8,'big')+bytes(c['bits']))

def verify(k,r):
    job=obj('JOBS.json')[k]
    result=scope['measure'](r,job,k,3,ACTOR)
    spec=job['details']
    ref=obj(k+'.json')
    old=obj('../q/'+k+'.json')
    prior=obj('../q/CHECK.json')['models'][k]
    native=obj('../o/NATIVE.json')
    assert ref['rows'][:2]==old['rows'] and ref['bank']==old['bank']
    assert spec['plan']==PLAN and spec['third_plan']==THIRD
    assert spec['series']==sha((HERE/'SERIES.json').read_bytes())
    assert spec['assembly']==native['source']==ASM
    n=r['trial']['numerical']
    assert len(n['acknowledged'])==3 and n['hia_sha']==spec['hia']==native['artifact']==LIB
    frames=[json.loads(row['record']) for row in ref['rows']]
    a,b,c=frames
    assert a['after']==b['before'] and b['after']==c['before']
    assert c['prediction_q24']==[2*x-(1<<24) for x in b['scores_q24'][8:12]]+b['scores_q24'][4:8]
    prompts=[json.loads(row['prompt'][5:]) for row in ref['rows']]
    outcomes=[sum(row['bits']) for row in labels['rows']]
    selected=outcomes[0]
    child=ref['bank'][selected]
    assert n['selected']==selected and n['changed']==child['changed_f32']
    assert child['patch_sha256']==n['applied']==spec['patch']==native['sizes'][k]['patches'][selected]
    for key,item in [('weights','weights_sha256'),('heads','seven_heads_sha256')]:
        assert a[key]==c[key]==prompts[0][key] and a[key]!=b[key]==child[item]
        assert prompts[1][key]==sha(canonical([o[item] for o in ref['bank']]))
        assert prompts[2][key]==sha(canonical([p[key] for p in prompts[:2]]))
    scorelist=[]
    for i,frame in enumerate(frames):
        assert prompts[i]['input_q24']==labels['rows'][i]['input_q24'] and prompts[i]['generation']==i+1
        p=frame['scores_q24'][8]
        u=score(p,outcomes[i])
        assert [j for j in range(5) if score(p,j)==u]==[outcomes[i]]
        assert n['acknowledged'][i]==dict(event=r['trial']['cold']['rows'][i]['outcome'],s=outcomes[i],value_q32=u)
        scorelist.append(u)
    site['check_rows'](r,[f['weights'] for f in frames],scorelist,
            lambda i:b'fixture.ett-brier.v1\0'+bytes.fromhex(labels['rows'][i]['commitment']))
    base=score(b['alternate_q24'],outcomes[1])
    other=score(c['alternate_q24'],outcomes[2])
    assert scorelist[:2]==prior['observed_score_q32'] and base==prior['parent_score_second_q32']
    assert n['restored'] is True and scorelist[1]<base
    assert n['trigger']==dict(event=n['acknowledged'][1]['event'],parent_utility_q32=base,
                              sealed_weights=c['weights'],sealed_heads=c['heads'])
    return dict(result,checked_ledger_records=9,credit_appends=3,historical_receipts=6,restored=True,
        restored_at=3,triggered_by=2,third_seal_us=n['events'][2]['seal_us'],observed_counts=outcomes,
        observed_q32=scorelist,second_parent_q32=base,third_retained_edit_q32=other,
        third_restored_q24=c['scores_q24'][8],third_retained_q24=c['alternate_q24'],
        second_vs_parent=(scorelist[1]-base)/(1<<32),third_vs_retained=(scorelist[2]-other)/(1<<32),
        three_step_mean_vs_fixed_parent=(scorelist[1]-base)/(3<<32))

def check_all(cases):
    if not __debug__:raise ValueError('enable assertions')
    check_labels()
    assert set(cases)==set(audit.SIZES)
    assert len({v['test_sha256'] for v in cases.values()})==1
    assert len({v['build']['binary_sha256'] for v in cases.values()})==1
    assert len({r['trial']['cold']['frontier'] for r in cases.values()})==len(cases)
    result={s:verify(s,r) for s,r in cases.items()}
    extra=credit.extra()+[
        ('trial.numerical.restored',False),('trial.numerical.selected',-1),
        ('physical.plan','0'*64),('physical.third_plan','0'*64),
        ('trial.numerical.trigger.parent_utility_q32',0),
        ('trial.numerical.events.2.response','0'*64),('trial.numerical.events.2.used',0),
        ('trial.numerical.acknowledged.2.s',-1),('trial.numerical.acknowledged.1.value_q32',0)]+[
        ('trial.numerical.trigger.'+k,'0'*64) for k in ('event','sealed_heads','sealed_weights')]+[
        ('trial.cold.rows.2.'+k,'1'*64) for k in ('weights','support','credit_support','outcome','credit')]
    attempts=sum(audit.mutations(r,lambda x:verify(k,x),extra) for k,r in cases.items())
    interventions=obj('BRANCHES.json')
    assert interventions['worker']==cases['0.1B']['physical']['peer']
    assert len(interventions['confirmation_rejections'])==4 and interventions['scalar_ties_retained']==4
    assert [r['restore'] for r in interventions['switched']]==[False,True]
    for item in interventions['switched']:
        assert item['restore']==(item['event_score_q32']<item['baseline_q32'])
    assert interventions['switched'][1]['third_response']==cases['0.1B']['trial']['cold']['rows'][2]['response']
    return dict(models=result,independent_third_horizons=1,test_credentials=True,actual_business_feedback=False,
                permanent_parent_better=sum(m['three_step_mean_vs_fixed_parent']<0 for m in result.values()),
                third_restoration_better=sum(m['third_vs_retained']>0 for m in result.values()),
                active_writer_credits=False,mutations_rejected=attempts,automatic_promotion=False)

if __name__=='__main__':
    if len(sys.argv)>1:
        assert len(sys.argv)==11
        jobs={}
        for size in audit.SIZES:
            args=[sys.executable,'-B',str(HERE/'rollback.py'),*sys.argv[1:],size]
            jobs[size]=json.loads(subprocess.check_output(args))
        print(json.dumps(jobs,sort_keys=True,indent=2))
    else:print(json.dumps(check_all(obj('RUNS.json')),sort_keys=True,indent=2))
