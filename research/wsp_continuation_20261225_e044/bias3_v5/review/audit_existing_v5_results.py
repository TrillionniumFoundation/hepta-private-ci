"""Independent v5 sealed-artifact audit; no Actor import, new worlds or fitting."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import hashlib,json,math,time
from pathlib import Path
from fractions import Fraction as F
import numpy as np
from audit_result_helpers import pin,read,words,protected,scalar,exact_metrics

B=Path(__file__).resolve().parents[1];N=B/'neuron_audit'
R=N/'bias3_v5_local_run/evaluate/work-bias3-v5-evaluate/experiment'
OUT=Path(__file__).with_name('V5_RESULT_AUDIT.json')
ALIASES=('strict_selected','j_selected')

def component_gates(metric,baseline,prefix,score):
    return {'prefix':prefix,'score_monotone':score,'mean':metric['mean']>=baseline['mean'],
            'risk':metric['pooled_CVaR95']<=baseline['pooled_CVaR95'],'calls':metric['calls']<=baseline['calls']}

def main():
    started=time.process_time();inputs={}
    def take(name):
        raw=(R/name).read_bytes();inputs[name]=pin(raw);return read(R/name)
    p=take('PROTOCOL.json');result=take('RESULT.json');seal=take('CANDIDATES_SEALED.json')
    mat=take('FULL_MATERIALIZATION.json');randomness=take('TEST_RANDOMNESS_AFTER_SEAL.json')
    records=take('TEST_PMF_RECORDS.private.json.gz');qual=take('TEST_QUALIFICATIONS.private.json.gz')
    selection_qual=take('SELECTION_QUALIFICATIONS.private.json.gz');stats=take('STATISTICS.json')
    publication=read(B/'evidence/research_publication_v5_preregistration.json')
    assert publication['readback_byte_equal'] and not publication['scientific_execution_before_publication']
    assert publication['protocol_sha256']==inputs['PROTOCOL.json']['sha256']
    assert mat['seal_sha256']==result['seal_sha256']==randomness['seal_sha256']==inputs['CANDIDATES_SEALED.json']['sha256']
    assert result['materialization_sha256']==randomness['materialization_sha256']==inputs['FULL_MATERIALIZATION.json']['sha256']
    for name,ident in p['sources'].items(): assert pin((N/'bias3_v5'/name).read_bytes())==ident
    assert result['source_pins']==seal['source_pins']==mat['source_pins']==p['sources']
    assert not result['production_adoption'] and not result['new_market_data']
    assert result['parameter_fit_calls']==result['gradient_calls']==0
    assert len(records)==len(qual)==p['test_worlds']==64 and len(selection_qual)==16
    labels=p['report_all'];assert labels==['e6','zero_bias3',*['bias_g'+str(i) for i in range(5)],*ALIASES]
    selected=seal['selected_labels'];assert result['selected_labels']==mat['selected_labels']==selected
    sm={label:{k:scalar(v) for k,v in m.items()} for label,m in seal['selection_metrics'].items()}
    expected=dict.fromkeys(ALIASES,'e6')
    for label in ['bias_g'+str(i) for i in range(5)]:
        prefix=all(row['qualifications'][label]['prefix_qualified'] for row in selection_qual)
        score=all(row['qualifications'][label]['score_monotone_qualified'] for row in selection_qual)
        strict=component_gates(sm[label],sm['e6'],prefix,score)
        objective={'prefix':prefix,'score_monotone':score,'J_strictly_above_E6':sm[label]['J']>sm['e6']['J']}
        assert strict==seal['decisions']['strict'][label] and objective==seal['decisions']['J'][label]
        for alias,gates in zip(ALIASES,(strict,objective)):
            if all(gates.values()) and sm[label]['J']>sm[expected[alias]]['J']: expected[alias]=label
    assert expected==selected and sm[selected['j_selected']]['J']>=sm[selected['strict_selected']]['J']
    before_raw=(R/'FULL_BASE.private.json.gz').read_bytes();before=read(R/'FULL_BASE.private.json.gz')
    assert pin(before_raw)==p['checkpoint']==mat['base']
    before_words={k:words(v) for k,v in before['network'].items()};assert sum(map(len,before_words.values()))//8==4324
    checkpoints={}
    for label in labels:
        entry=mat['full_checkpoints'][label];raw=(R/entry['file']).read_bytes();after=read(R/entry['file'])
        assert pin(raw)=={k:entry[k] for k in ('bytes','sha256')} and protected(before)==protected(after)
        for k in before_words:
            if k!='b2': assert words(after['network'][k])==before_words[k]
        assert words(after['network']['b2'][3:])==words(before['network']['b2'][3:])
        delta=[F(float(after['network']['b2'][i]))-F(float(before['network']['b2'][i])) for i in range(3)]
        norm=sum((v*v for v in delta),F(0));assert norm<=F(p['radius'])**2 and norm==F(entry['edit']['actual_norm_squared'])
        effective='e6' if label=='zero_bias3' else selected.get(label,label)
        if effective=='e6': assert raw==before_raw and norm==0
        else:
            gamma=F(p['gammas'][int(effective[-1])]);saved=[float(v)-float(gamma) for v in before['network']['b2'][:3]]
            assert words(saved)==words(after['network']['b2'][:3])
            assert list(map(str,delta))==entry['edit']['actual_bias_differences']
            learner=read(R/seal['candidate_files'][effective]['file'])
            assert words(learner['network']['b2'][:3])==words(after['network']['b2'][:3])
        checkpoints[label]={'complete_checkpoint':pin(raw),'exact_actual_norm_squared':str(norm),'protected_words':4321}
    prefix={k:True for k in labels};score={k:True for k in labels};call_bounds=0
    for i,row in enumerate(qual):
        assert row['world']==records[i]['world']==i
        for label in labels:
            q=row['qualifications'][label]
            assert q['checked_physical_states']==result['world_audits'][i]['physical_states']
            assert q['prefix_qualified']==(q['prefix_failures']==0)
            assert q['score_monotone_qualified']==(q['score_monotonicity_failures']==0)
            assert q['qualified']==(q['prefix_qualified'] and q['score_monotone_qualified'])
            prefix[label]&=q['prefix_qualified'];score[label]&=q['score_monotone_qualified']
            for law in ('learned','independent'):
                group=records[i]['laws'][law];observed=F(group[label]['calls'])<=F(group['e6']['calls'])
                if q['prefix_qualified']: assert observed;call_bounds+=1
                assert row['calls_bound'][law][label]=={'observed':observed,'prefix_certificate':True if q['prefix_qualified'] else None}
            if label=='zero_bias3': assert records[i]['actions'][label]==records[i]['actions']['e6']
    assert result['test_semantic_qualification']=={k:{'prefix':prefix[k],'score_monotone':score[k]} for k in labels}
    exact={};boot={};points={};metric_count=0;maximum_difference=0.;contrasts=0
    count=p['statistics']['bootstrap_replicates'];assert count==4000
    weights=np.random.default_rng(p['statistics']['bootstrap_seed']).multinomial(64,np.full(64,1/64),size=count)/64
    assert hashlib.sha256(weights.astype('<f8').tobytes()).hexdigest()==stats['resample_weights_sha256']
    all_weights=np.vstack((np.full((1,64),1/64),weights));expected_gates={}
    for law in ('learned','independent'):
        exact[law]={};boot[law]={};points[law]={}
        for label in labels:
            rows=[r['laws'][law][label] for r in records];m=exact_metrics(rows);exact[law][label]=m
            for k,v in m.items(): assert v==scalar(result['metrics'][law][label][k]);metric_count+=1
            # Alternative CVaR identity: loss VaR plus expected excess / .05.
            losses=sorted({-F(x) for row in rows for x,mass in row['payoff'] if F(mass)>0});positions={x:i for i,x in enumerate(losses)}
            masses=np.zeros((64,len(losses)))
            for i,row in enumerate(rows):
                for x,mass in row['payoff']:
                    if F(mass): masses[i,positions[-F(x)]]+=float(F(mass))
            mixed=all_weights@masses;values=np.asarray([float(x) for x in losses]);idx=np.argmax(np.cumsum(mixed,axis=1)>=.95,axis=1)
            eta=values[idx];cvar=eta+(mixed*np.maximum(values[None,:]-eta[:,None],0)).sum(axis=1)/.05
            means=all_weights@np.asarray([float(F(row['mean'])) for row in rows]);calls=all_weights@np.asarray([float(F(row['calls'])) for row in rows])
            arrays={'mean':means,'calls':calls,'pooled_CVaR95':cvar,'J':means-cvar/4-calls/100}
            points[law][label]={k:float(v[0]) for k,v in arrays.items()};boot[law][label]={k:v[1:] for k,v in arrays.items()}
            for k in arrays: assert abs(float(m[k])-points[law][label][k])<1e-11
        components={label:component_gates(m,exact[law]['e6'],prefix[label],score[label]) for label,m in exact[law].items()}
        assert components==result['component_gates_all_arms'][law]
        expected_gates[law]={'strict_selected':components['strict_selected'],'j_selected':{
            'prefix':prefix['j_selected'],'score_monotone':score['j_selected'],'J':exact[law]['j_selected']['J']>=exact[law]['e6']['J']}}
        assert expected_gates[law]==result['finite_test_gates'][law]
        for first,second in p['statistics']['contrasts']:
            row=stats['laws'][law]['contrasts'][first+' minus '+second]
            for k in arrays:
                point=points[law][first][k]-points[law][second][k];ci=np.quantile(boot[law][first][k]-boot[law][second][k],[.025,.975])
                error=max(abs(point-row[k]['point']),float(np.max(abs(ci-np.asarray(row[k]['pointwise_percentile95'])))))
                assert error<1e-11;maximum_difference=max(maximum_difference,error);contrasts+=1
    rollback=take('RESEARCH_ROLLBACK_RECEIPT.json');assert rollback==result['rollback'];staging={}
    for alias in ALIASES:
        stage=mat['staging'][alias];original=(R/mat['full_checkpoints'][alias]['file']).read_bytes();after=(R/stage['file']).read_bytes()
        failed={law:[k for k,v in expected_gates[law][alias].items() if not v] for law in expected_gates}
        status='no_edit' if original==before_raw else ('rejected_and_restored_before_bytes' if any(failed.values()) else 'retained_research_candidate_no_production_adoption')
        assert rollback[alias]['status']==status and rollback[alias]['finite_test_failed_gates']==failed
        expected_after=before_raw if status!='retained_research_candidate_no_production_adoption' else original
        assert after==expected_after and rollback[alias]['after']==pin(after) and rollback[alias]['staged_candidate']==pin(original)
        staging[alias]={'status':status,'after':pin(after),'failed_gates':failed}
    stages={};previous=None
    for phase in ('programs','select','materialize','evaluate'):
        directory=N/'bias3_v5_local_run'/phase;receipt=read(directory/'LOCAL_STAGE_COMPLETE.json')
        assert receipt['completed'] and not receipt['cloud_scientific_execution']
        assert receipt['CPU_seconds']<45 and receipt['wall_seconds']<60 and len(receipt['affinity'])==1
        assert receipt['limits']['RLIMIT_CPU']==[45,46] and receipt['limits']['RLIMIT_AS']==[1<<30,1<<30] and receipt['limits']['RLIMIT_FSIZE']==[4<<20,4<<20]
        packet=N/('cloud_bias3_v5_'+phase);manifest=read(packet/'private-inputs.json');request=read(packet/'REQUEST.json')
        assert request['protocol']==inputs['PROTOCOL.json'];total=0
        for item in manifest['files']:
            raw=(packet/item['name']).read_bytes();assert pin(raw)=={k:item[k] for k in ('bytes','sha256')};assert len(raw)<=4<<20;total+=len(raw)
        assert total==manifest['total_bytes']<=8<<20
        output=read(directory/'results'/('bias3_'+phase+'_receipt.json'))
        for tag in ('core','checkpoints'):
            raw=(directory/'results'/('bias3_'+phase+'_'+tag+'.zip')).read_bytes();assert pin(raw)==output[tag.replace('checkpoints','checkpoint')+'_bundle']
            if previous: assert pin((packet/('input_'+tag+'.zip')).read_bytes())==previous[tag.replace('checkpoints','checkpoint')+'_bundle']
        previous=output;stages[phase]=receipt
    audit={'schema':'hepta-bias3-v5-independent-root-result-audit','passed':True,'inputs':inputs,'preregistration_commit':publication['commit'],
        'selected_labels':selected,'checkpoint_checks':checkpoints,'exact_metric_checks':metric_count,'bootstrap_metric_contrasts_recomputed':contrasts,
        'maximum_bootstrap_formula_difference':maximum_difference,'test_worlds':64,'logical_arms':9,'exact_world_call_inequalities':call_bounds,
        'physical_states':sum(w['physical_states'] for w in result['world_audits']),'staging_checks':staging,'stages':stages,
        'total_stage_CPU_seconds':sum(s['CPU_seconds'] for s in stages.values()),'read_only':True,'new_worlds':0,'new_Actor_calls':0,'new_parameter_fit_calls':0,
        'prefix_scope':'saved qualification record consistency and independently recomputed PMF call bounds; no new Actor rerun','CPU_seconds':time.process_time()-started}
    with OUT.open('x') as f: json.dump(audit,f,indent=2);f.write('\n')
    print(json.dumps({k:audit[k] for k in ('passed','selected_labels','exact_metric_checks','bootstrap_metric_contrasts_recomputed','maximum_bootstrap_formula_difference','CPU_seconds')}))

if __name__=='__main__': main()
