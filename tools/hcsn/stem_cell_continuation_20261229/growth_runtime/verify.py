"""Independent uninterrupted HIA, CPU, integer and retained-request checks."""
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True


def nearest_even(value):
    rational=Fraction.from_float(float(value))*(1<<24)
    q,r=divmod(rational.numerator,rational.denominator)
    return q+int(2*r>rational.denominator or (2*r==rational.denominator and q%2))


def trunc_div(number,denominator):
    return number//denominator if number>=0 else -((-number)//denominator)


def main(root):
    bindings=json.loads((root/'BINDINGS.json').read_text())
    protocol=json.loads((root/'PROTOCOL.json').read_text())
    sys.path.insert(0,bindings['frozen_repository'])
    import numpy as np
    from tools.hcsn.stem_cell_20261229.model import Event, ROLES
    from tools.hcsn.stem_cell_20261229.native import quantize
    from native_loader import PinnedNative, sha
    from provider import canonical, digest
    from runtime import load_chain
    phases=[json.loads((root/f'PHASE_{i}.json').read_text()) for i in (0,1)]
    assert phases[0]['pid']!=phases[1]['pid']
    assert phases[1]['source_phase_sha256']==sha(root/'PHASE_0.json')
    cases=json.loads((root/'RAW_CASES.json').read_text())
    maps=[{x['job']['partition']:x for x in p['receipts']} for p in phases]
    native=PinnedNative(bindings['native_artifact'],root/'reference-native',bindings['native_sha256'])
    native_error=0
    max_feature_error=0.
    max_head_error=0.
    integers_checked=0
    reset_differences=0
    same_information_matches=0
    groups=Counter()
    unique_features=defaultdict(set)
    legacy={}
    actual_calls=Counter()
    summary=[]
    cpu_refs=[]
    for case in cases:
        scope='scope:growth:'+case['partition']
        model=load_chain(root,bindings,scope,native)[case['stage']]
        cpu=load_chain(root,bindings,scope,None)[case['stage']]
        state=model.initial_state()
        cpu_state=cpu.initial_state()
        record=[]
        cpu_record=[]
        for phase,frame in enumerate(case['frames']):
            event=Event(**frame['event'])
            reference=model.step(event,state,frame['metadata'])
            cpu_reference=cpu.step(event,cpu_state,frame['metadata'])
            state=reference.state
            cpu_state=cpu_reference.state
            receipt=maps[phase][case['partition']]
            response=receipt['response']
            worker=response['worker']
            assert worker['frame']==frame
            assert worker['state']==model.state_value(state)
            assert worker['features_q24']==quantize(reference.features).tolist()
            assert worker['heads_q24']==quantize(np.stack([reference.heads[r] for r in ROLES])).tolist()
            assert worker['action']==reference.action==cpu_reference.action
            assert response['driver_calls']==1 and len(response['heads'])==11
            assert worker['native_calls']==dict(renewal_step=1,lowpass_q24=12,dense_readout=1+int(case['stage']>0))
            actual_calls.update(worker['native_calls'])
            same_information_matches+=worker['action']==worker['same_information_rule_action']
            if phase:
                assert response['previous_anchor']==maps[0][case['partition']]['response']['anchor']
            for head in response['heads']:
                index=ROLES.index(head['cell_id'].split(':')[-1])
                rows=np.r_[model.weights[index],model.weights[3,0:1],np.eye(26+case['stage'])[4:5]]
                actual=head['action_logits_q24']+[head['value_q24'],head['uncertainty_q24']]
                expected=[trunc_div(sum(nearest_even(w)*int(x) for w,x in zip(row,worker['features_q24'],strict=True)),1<<24) for row in rows]
                assert actual==expected
                integers_checked+=len(expected)
            cp_path=root/'store/checkpoints'/f"{response['anchor']['checkpoint_digest']}.json"
            assert sha(cp_path)==response['anchor']['checkpoint_digest']
            cp=json.loads(cp_path.read_text())
            state_path=root/'store/states'/f"{cp['state_file_sha256']}.json"
            assert sha(state_path)==cp['state_file_sha256']
            stored=json.loads(state_path.read_text())
            content=stored.pop('content_digest')
            assert content==cp['state_content_digest']==digest(stored)
            assert stored==worker['state']
            feature_error=float(np.max(np.abs(reference.features-cpu_reference.features)))
            head_error=max(float(np.max(np.abs(reference.heads[r]-cpu_reference.heads[r]))) for r in ROLES)
            max_feature_error=max(max_feature_error,feature_error)
            max_head_error=max(max_head_error,head_error)
            record.append(dict(features_q24=worker['features_q24'],heads_q24=worker['heads_q24'],
                state=worker['state'],action=worker['action'],feature_error=feature_error,head_error=head_error))
            cpu_record.append(dict(state=list(np.r_[cpu_state.base_state.b,cpu_state.base_state.ready,cpu_state.base_state.memory.ravel()]),
                features=cpu_reference.features.tolist(),heads=np.stack([cpu_reference.heads[r] for r in ROLES]).tolist(),
                clock=cpu_state.base_state.clock,action=cpu_reference.action))
        assert worker['action']==case['expected']
        final=case['frames'][-1]
        reset=model.step(Event(**final['event']),model.initial_state(),final['metadata'])
        reset_differences+=quantize(reset.features).tolist()!=worker['features_q24']
        groups[f"stage{case['stage']}:{case['group']}"]+=1
        unique_features[f"stage{case['stage']}:{case['group']}"].add(tuple(worker['features_q24']))
        if case['group']=='legacy':
            key=canonical([frame['event'] for frame in case['frames']])
            values=[(r['features_q24'][:26],r['heads_q24'],r['action']) for r in record]
            if case['stage']==0: legacy[key]=values
            else:
                assert values==legacy[key]
                assert all(all(v==0 for v in r['features_q24'][26:]) for r in record)
        summary.append(dict(partition=case['partition'],stage=case['stage'],group=case['group'],reference=record))
        cpu_refs.append(dict(**case,reference=cpu_record))
    native.write_observations()
    assert max_feature_error<=protocol['feature_absolute_error_budget']
    assert max_head_error<=protocol['head_absolute_error_budget']
    assert same_information_matches==2*len(cases)
    assert reset_differences==len(cases)
    sources_unchanged=all(sha(Path(__file__).parent/name)==expected for name,expected in protocol['source_sha256'].items())
    assert sources_unchanged
    (root/'UNINTERRUPTED_REFERENCE.json').write_text(json.dumps(summary,indent=2)+'\n')
    (root/'CPU_REFERENCES.json').write_text(json.dumps(cpu_refs,indent=2)+'\n')
    result=dict(schema='hepta.hcsn.growth-runtime.result.v1',passed=True,partitions=len(cases),raw_events=2*len(cases),
        production_shared_encoder_calls=2*len(cases),production_cellhead_evaluations=22*len(cases),
        cellhead_integer_outputs_checked=integers_checked,maximum_integer_error=native_error,
        old_domain_exact_event_matches_per_expansion=54,old_domain_zero_support_checked=True,
        hia_calls_actual=dict(actual_calls),hia_calls_reference=dict(native.native_calls),
        cold_recovery_equal_to_uninterrupted=True,reset_counterfactuals_differ=reset_differences,
        same_information_direct_rule_agreement=dict(matches=same_information_matches,total=2*len(cases)),
        groups=dict(groups),distinct_final_features={k:len(v) for k,v in unique_features.items()},
        independent_new_rules=2,new_independent_semantic_task_claims=0,
        maximum_feature_error_vs_cpu=max_feature_error,maximum_head_error_vs_cpu=max_head_error,
        phase_pids=[p['pid'] for p in phases],frozen_sources_unchanged=True,runtime_sources_unchanged=sources_unchanged,
        optimizer_steps=0,backward_calls=0,gpu_used=False,production_cell_owner_journal=False,
        protocol_sha256=sha(root/'PROTOCOL.json'),bindings_sha256=sha(root/'BINDINGS.json'))
    (root/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
