"""Independent exact byte/distribution audit; no new pricing DP or model call."""
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
from pathlib import Path
import struct
import time
import zipfile
import evidence_decode as decode

HERE=Path(__file__).resolve().parent
WORK=Path('/tmp/wsp-global-eta-collected-7b12-v1/artifacts')


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def exact_record(value,record):
    a=abs(value.numerator).to_bytes(max(1,(abs(value.numerator).bit_length()+7)//8),'big')
    b=value.denominator.to_bytes((value.denominator.bit_length()+7)//8,'big')
    raw=struct.pack('>BII',int(value<0),len(a),len(b))+a+b
    assert hashlib.sha256(raw).hexdigest()==record['sha256']
    scaled=value*(1<<48);low=scaled.numerator//scaled.denominator
    high=low+(scaled.numerator%scaled.denominator!=0)
    assert [low,high]==record['Q48'] and float(value)==record['display']


def exact_metrics(pmf):
    mean=sum((reward*p for (reward,calls),p in pmf.items()),F(0))
    calls=sum((calls*p for (reward,calls),p in pmf.items()),F(0))
    # Independent CVaR computation: finite loss-knot variational formula,
    # instead of the worker's sorted worst-tail fill.
    risks=[eta+20*sum((max(-reward-eta,F(0))*p for (reward,_),p in pmf.items()),F(0))
        for eta in sorted({-reward for reward,_ in pmf})]
    risk=min(risks)
    return dict(mean=mean,calls=calls,CVaR=risk,J=mean-risk/4-calls/100)


def support(pmf,eta):
    mean=sum((reward*p for (reward,_),p in pmf.items()),F(0))
    calls=sum((calls*p for (_,calls),p in pmf.items()),F(0))
    tail=sum((p*max(-reward-eta,F(0)) for (reward,_),p in pmf.items()),F(0))
    return mean-5*tail-calls/100-eta/4


def main():
    start=time.process_time()
    official=json.loads((HERE/'COLLECT_RESULT.private.json').read_bytes())['result']
    assert official['state']=='COLLECTED' and official['receipts']['release']['phase']=='released'
    assert official['receipts']['observation']['submit_attempts']==1
    files=[]
    for name,expected in official['artifact_manifest'].items():
        name=name+'.log' if name in ('stdout','stderr') else name
        raw=(WORK/name).read_bytes();assert pin(raw)==dict(bytes=expected['size'],sha256=expected['sha256'])
        files.append(dict(file=name,**pin(raw)))
    assert len(files)==22
    protocol_raw=(HERE/'PROTOCOL.json').read_bytes();protocol=json.loads(protocol_raw)
    assert official['receipts']['observation']['code_sha256']==pin((HERE/'SOURCE.py').read_bytes())['sha256']
    result=json.loads((WORK/'RESULT.json').read_bytes())
    assert (WORK/'RESULT.json').read_bytes()==(WORK/'SUMMARY.json').read_bytes()
    assert result['completed'] is True and result['phase']=='completed' and 'error' not in result
    assert 'unfinished_phase_bounds' not in result and result['protocol']==pin(protocol_raw)
    raw=Path('/tmp/wsp-global-eta-input-7b12-v1/GLOBAL_INPUT.private.zip').read_bytes()
    assert pin(raw)==protocol['input_archive']
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        manifest_raw=archive.read('MANIFEST.json');assert pin(manifest_raw)==protocol['input_manifest']
        manifest=json.loads(manifest_raw)['files']
        assert set(archive.namelist())==set(manifest)|{'MANIFEST.json'} and len(archive.namelist())==25
        assert all(pin(archive.read(name))==value for name,value in manifest.items())
        world=json.loads(gzip.decompress(archive.read('world.json.gz')))
        keys=json.loads(archive.read('AUGMENTED_KEYS.private.json'))
        baseline=json.loads(archive.read('E6_BASELINE_ACTIONS.private.json'))
        references=json.loads(archive.read('V3_COMPLETED_REFERENCES.private.json'))
    def bound_file(declared):
        raw=(WORK/declared['file']).read_bytes()
        assert pin(raw)=={key:declared[key] for key in ('bytes','sha256')}
        return raw
    closure=json.loads(bound_file(result['closure_artifact']))
    assert closure['all_parts_required'] is True and len(closure['parts'])==4
    scalars=[]
    for ordinal,part in enumerate(closure['parts']):
        first,rows=decode.slots(bound_file(part))
        assert first==ordinal*209 and part['first_row']==first and part['rows']==len(rows)
        assert part['width']==1 and len(rows)<=209
        scalars.extend(row[0] for row in rows)
    assert len(scalars)==closure['scalar_count']<=833 and all(0<=x<=1 for x in scalars)
    nodes=closure['nodes'];assert len(nodes)==396
    program_path=Path('/tmp/wsp-factored33-collected-7b12-v3/artifacts/PROGRAM.private.json')
    program_raw=program_path.read_bytes()
    assert pin(program_raw)==dict(bytes=115164,sha256='704b98950580cdff49f406718e6411b5b2265a9848897fdb3184de7f43ac52c8')
    program=json.loads(program_raw);used=[];edges=0
    for index,(node,original) in enumerate(zip(nodes,program['nodes'])):
        assert [node['state'],node['fee']]==keys[index]
        assert node['state']==original['state'] and F(node['fee'])==F(original['fee']) and node['tick']==original['tick']
        assert node['legal']==[a for a,legal in enumerate(world['masks'][node['state']]) if legal]
        assert type(node['reachable']) is bool
        used.append(node['positive_index'])
        if not node['reachable']:
            assert scalars[node['positive_index']]==0 and node['edges']=={}
            continue
        assert set(node['edges'])==set(original['branches'])
        for action,rows in node['edges'].items():
            assert [row['child'] for row in rows]==[row['child'] for row in original['branches'][action]]
            assert all(index<row['child']<396 for row in rows)
            assert sum((scalars[row['probability_index']] for row in rows),F(0))==1
            used.extend(row['probability_index'] for row in rows);edges+=len(rows)
    assert sorted(used)==list(range(len(scalars)))
    assert sum(node['reachable'] for node in nodes)==result['closure_reachable_nodes']
    assert len(result['eta_parts'])==2
    eta_rows=[]
    for ordinal,part in enumerate(result['eta_parts']):
        first,rows=decode.slots(bound_file(part))
        assert first==ordinal*138 and part['first_row']==first and len(rows)==part['rows']==138 and part['width']==2
        eta_rows.extend(rows)
    expected_etas=sorted({F(fee)+offset for _,fee in keys for offset in (-1,0,1)})
    assert len(expected_etas)==len(eta_rows)==276 and [eta for eta,_ in eta_rows]==expected_etas
    family=json.loads(bound_file(result['frozen_policy_family']))
    assert family['completed'] is True and family['all_eta_complete_before_selection'] is True
    assert len(family['eta_policies'])==len(result['eta_records'])==result['completed_eta_count']==276
    def actions(item):
        body=bytes.fromhex(item['hex']);assert pin(body)=={key:item[key] for key in ('bytes','sha256')}
        assert len(body)==396 and all(action in node['legal'] for action,node in zip(body,nodes))
        return body
    for item in family['inherited_policies'].values():actions(item)
    assert family['inherited_policies']['e6']==baseline['actions']
    assert actions(family['inherited_policies']['stop'])==bytes(396)
    for ordinal,((eta,score),item,summary) in enumerate(zip(eta_rows,family['eta_policies'],result['eta_records'])):
        assert item['ordinal']==summary['ordinal']==ordinal and F(item['eta'])==F(summary['eta'])==eta
        assert item['score']==summary['score'];exact_record(score,item['score']);actions(item['policy'])
    selected=max(range(276),key=lambda i:eta_rows[i][1])
    assert selected==family['selected_ordinal']==result['selected']['ordinal']
    assert F(family['selected_eta'])==F(result['selected']['eta'])==eta_rows[selected][0]
    assert family['selected_policy']==family['eta_policies'][selected]['policy']
    assert result['selected']['policy_sha256']==family['selected_policy']['sha256']
    exact_record(eta_rows[selected][1],result['selected']['score'])
    old=next(row for row in references['cases'] if row['root']==0 and row['belief']==34)
    assert result['fixed_eta_root_values']==old['values']
    # The old records have the same display, canonical fraction hash and Q48 endpoints.
    metrics={};atom_count=0;record_checks=0
    anchor=F(protocol['anchor_eta']);chosen_eta=eta_rows[selected][0]
    for law,rows in result['metrics'].items():
        assert law in ('learned_exact','archived_independent') and set(rows)=={'e6','anchor','global','stop'}
        metrics[law]={}
        for label,row in rows.items():
            pmf=decode.pmf(bound_file(row['PMF']));assert len(pmf)==row['PMF']['atoms']
            atom_count+=len(pmf);values=exact_metrics(pmf);metrics[law][label]=values
            for name,value in values.items():exact_record(value,row['metrics'][name]);record_checks+=1
            expected_policy=family['selected_policy'] if label=='global' else family['inherited_policies'][label]
            assert row['policy_sha256']==expected_policy['sha256']
            a,b=support(pmf,anchor),support(pmf,chosen_eta)
            for key,value in (('anchor_support',a),('selected_eta_support',b),
                ('anchor_eta_gap',values['J']-a),('selected_eta_gap',values['J']-b)):
                exact_record(value,row[key]);record_checks+=1
            assert values['J']>=a and values['J']>=b
            if law=='learned_exact' and label=='global':assert values['J']==b==eta_rows[selected][1]
            if label=='stop':assert values==dict(mean=F(0),calls=F(1),CVaR=F(0),J=F(-1,100))
        parent=metrics[law]['e6']
        for label in ('anchor','global','stop'):
            value=metrics[law][label];gate=result['adoption_gates'][law][label]
            expected=dict(mean_not_lower=value['mean']>=parent['mean'],CVaR_not_higher=value['CVaR']<=parent['CVaR'],
                calls_not_higher=value['calls']<=parent['calls'],J_strictly_higher=value['J']>parent['J'])
            assert all(gate[k] is v for k,v in expected.items()) and gate['all_four'] is all(expected.values())
            for key in parent:exact_record(value[key]-parent[key],gate['deltas'][key]);record_checks+=1
    assert len(metrics)==2 and result['counts']['pricing_eta_completions']==277
    assert result['counts']['completed_root_policy_PMFs']==8 and result['counts']['v3_full_horizon_root_action_equalities']==5
    assert result['counts']['global_eta_optimum_PMF_exact_equalities']==1
    assert result['policy_family_frozen_before_independent_evaluation'] is True
    audit=dict(schema='hepta-global-eta-independent-collection-audit-v1',audit_complete=True,
        scientific_task_complete=True,files=files,all_official_SHA_and_input_closure_verified=True,
        exact_closure_scalars=len(scalars),closure_nodes=396,conditioned_edges=edges,
        complete_eta_values=276,complete_eta_policies=276,policy_action_words_checked=279*396,
        exact_PMFs=8,exact_PMF_atoms=atom_count,independent_variational_CVaR_checks=8,
        exact_metric_record_checks=record_checks,all_four_gates_recomputed=True,
        exact_global_eta_selected_value_matches_PMF=True,old_full_horizon_action_records_equal=5,
        science_submissions=1,owned_runtime='released',new_Actor_calls=0,new_value_DPs=0,
        new_eta_pricing_DPs=0,new_worlds=0,new_matvecs=0,original_CPU_seconds=result['CPU_seconds_before_final_results'],
        audit_CPU_seconds=time.process_time()-start,
        global_DP_optimality_scope='frozen exact algorithm with synthetic exhaustive and five old full-horizon value regressions; no second all-eta DP run',
        constrained_budget_LP_solved=False,whole177_or_population_quality_claim=False)
    raw=(json.dumps(audit,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'INDEPENDENT_COLLECTION_AUDIT.json').open('xb') as stream:stream.write(raw)
    print(json.dumps(dict(audit_complete=True,sha256=pin(raw)['sha256'],CPU_seconds=audit['audit_CPU_seconds'])))


if __name__=='__main__':main()
