"""Independent read-only audit of sealed v4 artifacts; never imports the Actor."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import copy,gzip,hashlib,json,math,struct,time,zipfile
from fractions import Fraction as F
from pathlib import Path
import numpy as np

B=Path(__file__).resolve().parents[1]
N=B/'neuron_audit'
R=N/'bias3_v4_local_run/evaluate/work-bias3-v4-evaluate/experiment'
OUT=Path(__file__).with_name('V4_RESULT_AUDIT.json')

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def read(path):
    raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)
def flat(value):
    if isinstance(value,list):
        for x in value:yield from flat(x)
    else:yield float(value)
def words(value):return b''.join(struct.pack('<d',v) for v in flat(value))
def protected(model):
    m=copy.deepcopy(model)
    for i in range(3):m['network']['b2'][i]='editable'
    return json.dumps(m,sort_keys=True,separators=(',',':'),allow_nan=False)
def scalar(value):return F(value['exact'])
def exact_metrics(rows):
    mixture={};n=len(rows);means=F(0);calls=F(0)
    for row in rows:
        total=sum((F(p) for x,p in row['payoff']),F(0))
        assert total==1 and all(F(p)>=0 for x,p in row['payoff'])
        mean=sum((F(x)*F(p) for x,p in row['payoff']),F(0));assert mean==F(row['mean'])
        assert 1<=F(row['calls'])<=7
        means+=mean/n;calls+=F(row['calls'])/n
        for x,p in row['payoff']:mixture[F(x)]=mixture.get(F(x),F(0))+F(p)/n
    remaining=F(1,20);tail=F(0)
    for payoff,mass in sorted(mixture.items()):
        amount=min(remaining,mass);tail-=amount*payoff;remaining-=amount
        if remaining==0:break
    assert remaining==0
    cvar=20*tail;j=means-cvar/4-calls/100
    support=means-F(1,4)-5*sum((max(-x-1,F(0))*p for x,p in mixture.items()),F(0))-calls/100
    return {'mean':means,'calls':calls,'pooled_CVaR95':cvar,'J':j,'F_eta':support,'eta_gap':j-support}

def main():
    begin=time.process_time();inputs={}
    def take(name):
        raw=(R/name).read_bytes();inputs[name]=pin(raw);return read(R/name)
    protocol=take('PROTOCOL.json');result=take('RESULT.json');seal=take('CANDIDATES_SEALED.json')
    mat=take('FULL_MATERIALIZATION.json');rng_record=take('TEST_RANDOMNESS_AFTER_SEAL.json')
    records=take('TEST_PMF_RECORDS.private.json.gz');qual=take('TEST_QUALIFICATIONS.private.json.gz')
    selection_qual=take('SELECTION_QUALIFICATIONS.private.json.gz');stats=take('STATISTICS.json')
    assert inputs['PROTOCOL.json']['sha256']=='778dc8081a20c12d83cf0696da5e224e07b1a96f09a89a443bf3528452506cb7'
    publication=read(B/'evidence/research_publication_v4_preregistration.json')
    assert publication['readback_byte_equal'] and not publication['scientific_execution_before_publication']
    assert publication['protocol_sha256']==inputs['PROTOCOL.json']['sha256']
    assert mat['seal_sha256']==result['seal_sha256']==rng_record['seal_sha256']==inputs['CANDIDATES_SEALED.json']['sha256']
    assert result['materialization_sha256']==rng_record['materialization_sha256']==inputs['FULL_MATERIALIZATION.json']['sha256']
    for name,ident in protocol['sources'].items():assert pin((N/'bias3_v4'/name).read_bytes())==ident
    assert result['source_pins']==seal['source_pins']==mat['source_pins']==protocol['sources']
    assert not result['production_adoption'] and not result['new_market_data']
    assert result['parameter_fit_calls']==result['gradient_calls']==0
    assert len(records)==len(qual)==protocol['test_worlds']==64 and len(selection_qual)==16
    labels=protocol['report_all'];assert len(labels)==8 and labels[0]=='e6'
    selected=seal['selected_label'];assert result['selected_label']==selected=='bias_g2'
    expected='e6';sm=seal['selection_metrics']
    for label in seal['candidate_files']:
        pq=all(row['qualifications'][label]['prefix_qualified'] for row in selection_qual)
        mq=all(row['qualifications'][label]['score_monotone_qualified'] for row in selection_qual)
        gates={'prefix':pq,'score_monotone':mq,'mean':scalar(sm[label]['mean'])>=scalar(sm['e6']['mean']),
               'risk':scalar(sm[label]['pooled_CVaR95'])<=scalar(sm['e6']['pooled_CVaR95']),
               'calls':scalar(sm[label]['calls'])<=scalar(sm['e6']['calls'])}
        assert gates==seal['decisions'][label]
        if all(gates.values()) and scalar(sm[label]['J'])>scalar(sm[expected]['J']):expected=label
    assert expected==selected
    before_raw=(R/'FULL_BASE.private.json.gz').read_bytes();before=read(R/'FULL_BASE.private.json.gz')
    assert pin(before_raw)==protocol['checkpoint']==mat['base']
    before_words={k:words(v) for k,v in before['network'].items()}
    assert sum(map(len,before_words.values()))//8==4324
    checkpoint_checks={}
    for label in labels:
        entry=mat['full_checkpoints'][label];raw=(R/entry['file']).read_bytes();after=read(R/entry['file'])
        assert pin(raw)=={k:entry[k] for k in ('bytes','sha256')}
        assert protected(before)==protected(after)
        for k in before_words:
            if k!='b2':assert words(after['network'][k])==before_words[k]
        assert words(after['network']['b2'][3:])==words(before['network']['b2'][3:])
        actual=[F(float(after['network']['b2'][i]))-F(float(before['network']['b2'][i])) for i in range(3)]
        norm=sum((x*x for x in actual),F(0));assert norm<=F(protocol['radius'])**2
        assert norm==F(entry['edit']['actual_norm_squared'])
        if label in ('e6','zero_bias3'):assert raw==before_raw and norm==0
        else:
            k=int((selected if label=='semantic_selected' else label)[-1]);gamma=F(protocol['gammas'][k])
            expected_bias=[float(v)-float(gamma) for v in before['network']['b2'][:3]]
            assert words(expected_bias)==words(after['network']['b2'][:3])
            assert [str(x) for x in actual]==entry['edit']['actual_bias_differences']
            learner_entry=seal['candidate_files'][selected if label=='semantic_selected' else label]
            learner=read(R/learner_entry['file']);assert words(learner['network']['b2'][:3])==words(after['network']['b2'][:3])
        checkpoint_checks[label]={'complete_checkpoint':pin(raw),'exact_actual_norm_squared':str(norm),'protected_words':4321}
    physical=sum(w['physical_states'] for w in result['world_audits']);assert physical==30622
    for i,row in enumerate(qual):
        assert row['world']==records[i]['world']==i
        for label in labels:
            q=row['qualifications'][label]
            assert q['checked_physical_states']==result['world_audits'][i]['physical_states']
            assert q['prefix_failures']==q['score_monotonicity_failures']==0 and q['qualified']
            for law in ('learned','independent'):
                p=records[i]['laws'][law]
                assert F(p[label]['calls'])<=F(p['e6']['calls'])
                assert row['calls_bound'][law][label]=={'observed':True,'prefix_certificate':True}
            if label=='zero_bias3':assert records[i]['actions'][label]==records[i]['actions']['e6']
    exact={};boot={};point={};metric_count=0
    count=protocol['statistics']['bootstrap_replicates'];assert count==4000
    weights=np.random.default_rng(protocol['statistics']['bootstrap_seed']).multinomial(64,np.full(64,1/64),size=count)/64
    assert hashlib.sha256(weights.astype('<f8').tobytes()).hexdigest()==stats['resample_weights_sha256']
    all_weights=np.vstack((np.full((1,64),1/64),weights))
    for law in ('learned','independent'):
        exact[law]={};boot[law]={};point[law]={}
        for label in labels:
            rows=[r['laws'][law][label] for r in records];m=exact_metrics(rows);exact[law][label]=m
            for key,value in m.items():assert value==scalar(result['metrics'][law][label][key]);metric_count+=1
            # Independent CVaR formula: choose loss VaR, then threshold + excess/0.05.
            losses=sorted({-F(x) for row in rows for x,p in row['payoff'] if F(p)>0});pos={x:i for i,x in enumerate(losses)}
            masses=np.zeros((64,len(losses)))
            for i,row in enumerate(rows):
                for x,p in row['payoff']:
                    if F(p):masses[i,pos[-F(x)]]+=float(F(p))
            mixed=all_weights@masses;values=np.asarray([float(x) for x in losses])
            idx=np.argmax(np.cumsum(mixed,axis=1)>=.95,axis=1);eta=values[idx]
            cvar=eta+(mixed*np.maximum(values[None,:]-eta[:,None],0)).sum(axis=1)/.05
            means=all_weights@np.asarray([float(F(row['mean'])) for row in rows])
            calls=all_weights@np.asarray([float(F(row['calls'])) for row in rows])
            arrays={'mean':means,'calls':calls,'pooled_CVaR95':cvar,'J':means-cvar/4-calls/100}
            point[law][label]={k:float(v[0]) for k,v in arrays.items()};boot[law][label]={k:v[1:] for k,v in arrays.items()}
            for key in arrays:assert abs(float(m[key])-point[law][label][key])<1e-11
        gates={'prefix':True,'score_monotone':True,'mean':exact[law]['semantic_selected']['mean']>=exact[law]['e6']['mean'],
               'risk':exact[law]['semantic_selected']['pooled_CVaR95']<=exact[law]['e6']['pooled_CVaR95'],
               'calls':exact[law]['semantic_selected']['calls']<=exact[law]['e6']['calls']}
        assert gates==result['finite_test_gates'][law]['semantic_selected']
        assert gates=={'prefix':True,'score_monotone':True,'mean':False,'risk':True,'calls':True}
    max_difference=0.;contrasts=0
    for law in boot:
        for first,second in protocol['statistics']['contrasts']:
            row=stats['laws'][law]['contrasts'][first+' minus '+second]
            for key in ('mean','calls','pooled_CVaR95','J'):
                value=point[law][first][key]-point[law][second][key]
                ci=np.quantile(boot[law][first][key]-boot[law][second][key],[.025,.975])
                diff=max(abs(value-row[key]['point']),float(np.max(abs(ci-np.asarray(row[key]['pointwise_percentile95'])))))
                assert diff<1e-11;max_difference=max(max_difference,diff);contrasts+=1
    restored=(R/mat['staging']['semantic_selected']['file']).read_bytes()
    rollback=take('RESEARCH_ROLLBACK_RECEIPT.json');assert rollback==result['rollback']
    assert restored==before_raw and rollback['semantic_selected']['after']==pin(before_raw)
    assert rollback['semantic_selected']['status']=='rejected_and_restored_before_bytes'
    assert rollback['semantic_selected']['finite_test_failed_gates']=={'learned':['mean'],'independent':['mean']}
    stages={};previous=None
    for phase in ('programs','select','materialize','evaluate'):
        directory=N/'bias3_v4_local_run'/phase;receipt=read(directory/'LOCAL_STAGE_COMPLETE.json')
        assert receipt['completed'] and not receipt['cloud_scientific_execution']
        assert receipt['CPU_seconds']<45 and receipt['wall_seconds']<60
        assert receipt['limits']['RLIMIT_CPU']==[45,46] and receipt['limits']['RLIMIT_AS']==[1<<30,1<<30]
        assert receipt['limits']['RLIMIT_FSIZE']==[4<<20,4<<20] and len(receipt['affinity'])==1
        packet=N/('cloud_bias3_v4_'+phase);manifest=read(packet/'private-inputs.json');request=read(packet/'REQUEST.json')
        assert request['protocol']==inputs['PROTOCOL.json'];total=0
        for item in manifest['files']:
            raw=(packet/item['name']).read_bytes();assert pin(raw)=={k:item[k] for k in ('bytes','sha256')}
            assert len(raw)<=4<<20;total+=len(raw)
        assert total==manifest['total_bytes']<=8<<20
        output=read(directory/'results'/('bias3_'+phase+'_receipt.json'))
        for tag in ('core','checkpoints'):
            raw=(directory/'results'/('bias3_'+phase+'_'+tag+'.zip')).read_bytes();assert pin(raw)==output[tag.replace('checkpoints','checkpoint')+'_bundle']
        if previous:
            for tag in ('core','checkpoints'):
                assert pin((packet/('input_'+tag+'.zip')).read_bytes())==previous[tag.replace('checkpoints','checkpoint')+'_bundle']
        previous=output;stages[phase]=receipt
    audit={'schema':'hepta-bias3-v4-independent-root-result-audit','passed':True,'inputs':inputs,'preregistration_commit':publication['commit'],
           'selected_label':selected,'complete_checkpoint_checks':checkpoint_checks,'exact_metric_checks':metric_count,
           'laws':2,'test_worlds':64,'logical_arms':8,'physical_states':physical,'qualified_record_consistency_checks':64*8,
           'exact_world_call_inequalities':64*8*2,'bootstrap_metric_contrasts_recomputed':contrasts,
           'maximum_bootstrap_formula_difference':max_difference,'restored_full_checkpoint':pin(restored),
           'stages':stages,'total_stage_CPU_seconds':sum(x['CPU_seconds'] for x in stages.values()),
           'read_only':True,'new_worlds':0,'new_Actor_calls':0,'new_parameter_fit_calls':0,
           'prefix_scope':'checks saved qualification records and independently recomputes PMF call bounds; no new Actor rerun',
           'CPU_seconds':time.process_time()-begin}
    with OUT.open('x') as stream:json.dump(audit,stream,indent=2);stream.write('\n')
    print(json.dumps({k:audit[k] for k in ('passed','exact_metric_checks','bootstrap_metric_contrasts_recomputed','maximum_bootstrap_formula_difference','total_stage_CPU_seconds','CPU_seconds')}))

if __name__=='__main__':main()
