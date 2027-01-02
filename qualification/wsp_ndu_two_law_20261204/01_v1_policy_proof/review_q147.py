"""Read-only independent check of compiled affine-head feasibility; no solver."""
from fractions import Fraction as F
import copy
import gzip
import hashlib
import json
from pathlib import Path
import struct
import time

from independent_audit import exact_float_words

HERE = Path(__file__).resolve().parent
EDIT = Path('/workspace/scratch/764c601b28c4/analysis/ndu-retention-edit')
OLD_PLAN = Path('/workspace/scratch/119312d02645/wsp_q147_compiler_20261204/PLAN.json')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def numeric_changes(a, b, path=()):
    assert type(a) is type(b), path
    if isinstance(a, dict):
        assert set(a) == set(b), path
        return [p for k in a for p in numeric_changes(a[k], b[k], path+(k,))]
    if isinstance(a, list):
        assert len(a) == len(b), path
        return [p for i,(x,y) in enumerate(zip(a,b)) for p in numeric_changes(x,y,path+(i,))]
    if isinstance(a, float):
        return [path] if struct.pack('<d',a) != struct.pack('<d',b) else []
    return [] if a == b else [path]


def main():
    start = time.perf_counter()
    plan_raw=(EDIT/'PLAN.json').read_bytes();plan=json.loads(plan_raw)
    report=json.loads((EDIT/'output/RESULT.json').read_bytes())
    assert report['plan_sha256']==digest(plan_raw)
    assert plan['script_sha256']==digest((EDIT/'compile_repair.py').read_bytes())==report['script_sha256']
    inputs={}
    for name,pin in plan['inputs'].items():
        raw=Path(pin['path']).read_bytes()
        assert len(raw)==pin['bytes'] and digest(raw)==pin['sha256']
        inputs[name]=raw
    model=json.loads(inputs['joint_model'])
    candidate_raw=(EDIT/'output/CANDIDATE_APPROVED.json').read_bytes()
    assert digest(candidate_raw)==report['candidate_sha256']
    candidate=json.loads(candidate_raw)
    changed=numeric_changes(model,candidate)
    assert len(changed)==11
    for p in changed:
        assert p[:3]==('network','w2',2) and len(p)==4, p
    oldpin=json.loads(OLD_PLAN.read_bytes())['inputs']['original_model']
    original_raw=Path(oldpin['path']).read_bytes()
    assert len(original_raw)==oldpin['bytes'] and digest(original_raw)==oldpin['sha256']
    original=json.loads(original_raw)
    hidden_changes=[p for p in numeric_changes(original,model)
                    if not (len(p)>=2 and p[:2] in (('network','w2'),('network','b2')))]
    assert hidden_changes==[]
    before=[F(v) for a in range(3) for v in model['network']['w2'][a]+[model['network']['b2'][a]]]
    after=[F(v) for a in range(3) for v in candidate['network']['w2'][a]+[candidate['network']['b2'][a]]]
    delta=[b-a for a,b in zip(before,after)]
    assert [str(x) for x in delta]==report['exact_delta']
    assert sum(map(abs,delta))==F(report['delta_l1'])<=128
    assert max(map(abs,delta))==F(report['delta_linf'])<=16
    response=json.loads(gzip.decompress(inputs['joint_response']))
    targets=json.loads((EDIT/'output/TARGETS.json').read_bytes())
    changes=[]; gaps=[]; states_checked=0; largest_original_score_error=F(0)
    for wi,wid in enumerate(('0000','0032')):
        audit=json.loads(inputs['audit_'+wid])
        assert audit['checkpoint_sha256']==digest(original_raw)
        assert audit['public_sha256']==[response['worlds'][wi]['public_sha256']]
        for i,(state,old) in enumerate(zip(response['worlds'][wi]['rows'],audit['rows'])):
            assert state['state_sha256']==old['state_sha256']
            assert state['state_key_hex']==old['state_key_hex']
            assert state['legal']==old['legal']
            features=exact_float_words(old['hidden_f64_le_hex'])
            assert len(features)==49 and features[-1]==1
            native_scores=exact_float_words(state['candidate_scores_f64_le_hex'])
            new_scores=list(native_scores)
            for a in (1,2,3):
                new_scores[a]=sum(features[j]*after[(a-1)*49+j] for j in range(49))
                dot_before=sum(features[j]*before[(a-1)*49+j] for j in range(49))
                largest_original_score_error=max(largest_original_score_error,abs(dot_before-native_scores[a]))
            legal=[a for a,yes in enumerate(state['legal']) if yes]
            actual=max(legal,key=lambda a:(new_scores[a],-a))
            target=state['candidate_action']
            if wi==1 and i in (46,67):
                assert target==4;target=3
            assert actual==target==targets[wi]['rows'][i][2]
            if actual!=state['candidate_action']:
                changes.append([wi,i,state['candidate_action'],actual])
            continuations=[a for a in (1,2,3) if a in legal]
            best_terminal=max((a for a in (0,4,5) if a in legal),key=lambda a:(new_scores[a],-a))
            competitors=([best_terminal]+[a for a in continuations if a!=target]) if target in continuations else continuations
            for a in competitors:
                gap=new_scores[target]-new_scores[a]
                assert gap>=F(plan['margin'])
                gaps.append(gap)
            states_checked+=1
    assert len(gaps)==report['action_constraints']==651 and states_checked==792
    assert changes==[[1,46,4,3],[1,67,4,3]]
    result={'schema':'hepta.q147-independent-frozen-feature-review.v1','status':'PASS',
        'plan_sha256':digest(plan_raw),'candidate_sha256':digest(candidate_raw),
        'original_checkpoint_sha256':digest(original_raw),'changed_parameter_paths':[list(p) for p in changed],
        'non_head_changes_original_to_joint':hidden_changes,
        'joint_to_candidate_only_repair_row_changes':True,'states_checked':states_checked,
        'direct_action_gap_checks':len(gaps),'minimum_gap':str(min(gaps)),
        'minimum_gap_display':float(min(gaps)),'required_gap':plan['margin'],
        'action_changes':changes,'maximum_old_dot_vs_native_score_error':str(largest_original_score_error),
        'maximum_old_dot_vs_native_score_error_display':float(largest_original_score_error),
        'solver_calls':0,'native_calls':0,'full_model_forward_calls':0,
        'frozen_hidden_affine_readout_dot_products':6*states_checked,
        'frozen_feature_feasibility_proved':True,'exact_L1_global_optimality_proved':False,
        'native_float_action_identity_proved_here':False,'unseen_state_generalization_proved':False,
        'notes':['LP success is a floating solver result; exact stored-weight feasibility is independently certified.',
                 '19 tiny internal 2-margin violations do not violate the predeclared final margin.',
                 'A native reader rerun is needed to bind actual floating arithmetic and refreshed hidden states.'],
        'seconds':time.perf_counter()-start}
    assert result['seconds']<60
    (HERE/'Q147_REVIEW.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
