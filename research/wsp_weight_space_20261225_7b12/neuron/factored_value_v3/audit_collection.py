"""Independent byte, graph and interval audit; no value re-evaluation."""
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
from pathlib import Path
import struct
import time
import zipfile

HERE=Path(__file__).resolve().parent
WORK=Path('/tmp/wsp-factored33-collected-7b12-v3/artifacts')
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def encode(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def main():
    started=time.process_time();collect=json.loads((HERE/'COLLECT_RESULT.private.json').read_text())['result']
    assert collect['state']=='COLLECTED' and collect['receipts']['release']['phase']=='released'
    assert collect['receipts']['observation']['submit_attempts']==1
    verified=[]
    for name,p in collect['artifact_manifest'].items():
        name=name+'.log' if name in ('stdout','stderr') else name
        raw=(WORK/name).read_bytes();assert pin(raw)==dict(bytes=p['size'],sha256=p['sha256'])
        verified.append(dict(file=name,**pin(raw)))
    assert len(verified)==9
    r=json.loads((WORK/'RESULT.json').read_text());p=json.loads((HERE/'PROTOCOL.json').read_text())
    assert (WORK/'RESULT.json').read_bytes()==(WORK/'SUMMARY.json').read_bytes()
    assert r['completed'] is True and r['phase']=='completed'
    assert 'unfinished_phase_bounds' not in r and 'error' not in r
    assert r['counts']['v2_complete_parameter_binary_equalities']==1
    assert r['counts']['v2_completed_full_horizon_value_equalities']==10
    assert r['protocol']==pin((HERE/'PROTOCOL.json').read_bytes())
    assert collect['receipts']['observation']['code_sha256']==pin((HERE/'SOURCE.py').read_bytes())['sha256']
    raw=Path('/tmp/wsp-factored-value-input-7b12-v3/FACTORED_INPUT.private.zip').read_bytes()
    assert pin(raw)==p['input_archive']
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        meta=z.read('MANIFEST.json');assert pin(meta)==p['input_manifest']
        pins=json.loads(meta)['files'];assert set(z.namelist())==set(pins)|{'MANIFEST.json'}
        assert all(pin(z.read(n))==v for n,v in pins.items())
        world=json.loads(gzip.decompress(z.read('world.json.gz')))
        keys=json.loads(z.read('AUGMENTED_KEYS.private.json'))
    program=json.loads((WORK/'PROGRAM.private.json').read_text());raw=(WORK/'PARAMETERS.q48le').read_bytes()
    assert pin(raw)=={k:program['parameters'][k] for k in ('bytes','sha256')}
    magic,count,scale=struct.unpack_from('<8sII',raw);Q=1<<48
    assert magic==b'HPTFCQ48' and count==15841 and scale==48 and len(raw)==16+16*count
    pairs=list(struct.iter_unpack('<qq',raw[16:]));assert all(-24*Q<=a<=b<=Q and b-a in (0,1) for a,b in pairs)
    groups=program['groups'];cursor=0
    for g in groups:
        assert g['offset']==cursor
        size=1
        for d in g['shape']:size*=d
        assert size==g['scalars'];cursor+=size
    assert cursor==count and len(groups)==105
    def values(i,kind,shape):
        g=groups[i];assert g['kind']==kind and g['shape']==shape
        return pairs[g['offset']:g['offset']+g['scalars']]
    used={program['cost'],*program['transitions']};a,b=values(program['cost'],'cost',[1])[0]
    assert F(a,Q)<=F(1,100)<=F(b,Q)
    rows=0
    for i in program['transitions']:
        m=values(i,'transition',[33,33])
        for j in range(33):
            v=m[33*j:33*(j+1)];assert all(0<=a<=b<=Q for a,b in v)
            assert sum(a for a,b in v)<=Q<=sum(b for a,b in v);rows+=1
    nodes=program['nodes'];assert len(nodes)==len(keys)==396
    assert [(n['state'],F(n['fee'])) for n in nodes]==[(i,F(f)) for i,f in keys]
    edges=0;conservation=0
    for i,n in enumerate(nodes):
        original=world['states'][n['state']]
        assert n['tick']==original['tick'] and n['observable_state_sha256']==pin(encode(original))['sha256']
        assert n['legal_mask']==sum(1<<a for a,x in enumerate(world['masks'][n['state']]) if x)
        assert n['legal_mask']==49+sum(1<<int(a) for a in n['branches']) and 0<=F(n['fee'])<=2
        values(n['terminal'],'terminal',[3,33]);used.add(n['terminal'])
        assert n['terminal_action_order']==[0,4,5]
        if n['tick']==6:assert not n['branches']
        for action,branches in n['branches'].items():
            assert action in ('1','2','3') and 1<=len(branches)<=3
            low=[0]*33;high=[0]*33
            for branch in branches:
                j=branch['child'];assert i<j<len(nodes) and nodes[j]['tick']==n['tick']+1
                assert F(nodes[j]['fee'])>=F(n['fee']);used.add(branch['emission'])
                for k,(a,b) in enumerate(values(branch['emission'],'emission',[33])):
                    assert 0<=a<=b<=Q;low[k]+=a;high[k]+=b
                edges+=1
            assert all(a<=Q<=b for a,b in zip(low,high));conservation+=33
    assert used==set(range(len(groups))) and edges==437 and rows==198
    reached=set();pending=list(program['root_nodes'])
    while pending:
        i=pending.pop()
        if i in reached:continue
        reached.add(i);pending.extend(b['child'] for bs in nodes[i]['branches'].values() for b in bs)
    assert reached==set(range(396))
    refs=json.loads((WORK/'REFERENCE_VALUES.private.json').read_text())
    assert refs['completed'] is True and len(refs['cases'])==len(r['cases'])==12
    assert [(c['root'],c['belief']) for c in refs['cases']]==[(root,belief) for root in range(3) for belief in (0,32,33,34)]
    assert r['counts']['full_horizon_exact_action_value_equalities']==56
    assert r['counts']['saved_alpha_two_step_action_value_equalities']==56
    for c in refs['cases']:
        legal={str(a) for a in range(6) if nodes[c['root_node']]['legal_mask']&(1<<a)}
        assert set(c['values'])==set(c['two_step_values'])==legal
        assert c['reference_exactly_equal'] and c['saved_two_step_exactly_equal']
    old_work=Path('/tmp/wsp-factored33-collected-7b12-v2/artifacts')
    assert (WORK/'PARAMETERS.q48le').read_bytes()==(old_work/'PARAMETERS.q48le').read_bytes()
    old_program=json.loads((old_work/'PROGRAM.private.json').read_text())
    assert {k:v for k,v in old_program.items() if k!='protocol'}=={k:v for k,v in program.items() if k!='protocol'}
    previous=json.loads((old_work/'REFERENCE_VALUES.private.json').read_text())
    for old,current in zip(previous['cases'],refs['cases'][:2]):assert old==current
    certified=0;gaps=[];dominance=Counter()
    for c in refs['cases']:
        chosen=c['selected_action'];chosen_low=c['values'][str(chosen)]['Q48'][0]
        good=True;local=[]
        for action,value in c['values'].items():
            if int(action)==chosen:continue
            gap=chosen_low-value['Q48'][1];local.append(gap)
            good &= gap>0 if int(action)<chosen else gap>=0
        certified+=bool(good);gaps.append(min(local))
        for action,value in c['values'].items():
            old=c['two_step_values'][action]
            if value['sha256']==old['sha256']:dominance['same_canonical_exact_fraction_hash']+=1
            elif value['Q48'][0]>=old['Q48'][1]:dominance['strict_interval_dominance']+=1
            else:dominance['numerically_unresolved']+=1
    assert sum(dominance.values())==56
    result=dict(schema='hepta-factored-v3-complete-collection-audit-v1',audit_complete=True,
        scientific_task_complete=True,complete_cases=12,required_cases=12,completed_action_equalities_reported=56,
        required_action_equalities=56,original_12_case_domain_complete=True,
        all_official_files_and_input_closure_SHA_verified=True,files=verified,
        parameter_interval_pairs_checked=count,control_nodes=396,source_state_and_mask_matches=396,
        all_control_nodes_reachable=True,control_edges=edges,all_groups_used=True,parameter_groups=len(groups),
        transition_interval_rows_checked=rows,branch_conservation_coordinates_checked=conservation,
        group_kinds=dict(Counter(g['kind'] for g in groups)),
        exact_parameter_enclosure_checks_attributed_to_original_run=r['parameter_statistics']['exact_enclosure_checks'],
        original_CPU_seconds=r['CPU_seconds_before_final_results'],original_wall_seconds=r['wall_seconds_before_final_results'],
        audit_CPU_seconds=time.process_time()-started,new_Actor_calls=0,new_value_DPs=0,new_matvecs=0,
        original_science_submissions=1,owned_runtime='released')
    result.update(v2_complete_parameter_bytes_identical=True,v2_control_program_identical_except_protocol=True,
        v2_completed_case_records_identical=2,reference_Q48_certified_root_actions=certified,
        reference_Q48_action_abstentions=12-certified,minimum_reference_action_gap_Q48_units=min(gaps),
        full_horizon_vs_two_step_independent_dominance=dict(dominance),
        native_full_circuit_calls=0,production_quality_or_full177_claim=False)
    raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'INDEPENDENT_COLLECTION_AUDIT.json').open('xb') as f:f.write(raw)
    print(json.dumps(dict(audit_complete=True,scientific_task_complete=True,sha256=pin(raw)['sha256'],CPU_seconds=result['audit_CPU_seconds'])))


if __name__=='__main__':main()
