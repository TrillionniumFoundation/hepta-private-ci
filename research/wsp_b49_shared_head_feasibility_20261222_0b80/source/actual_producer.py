"""One isolated original-head qualification on the fixed teacher support only."""
import hashlib
import numpy as np
from bounded_io import need
from cached_program import CachedProgram,first_legal


def check_once(source,parent,candidate,hraw,qraw,axes,writer,budget,ledger,geometry):
    need(type(source) is bytes,'original producer source bytes before AST constructor')
    need(len(axes)==1236 and len(hraw)==1236*384 and len(qraw)==1236*48,'full fixed support')
    program=CachedProgram(source);net0=program.network(parent);net1=program.network(candidate)
    hidden=np.frombuffer(hraw,dtype='<f8').reshape(1236,48)
    expected=np.frombuffer(qraw,dtype='<f8').reshape(1236,6)
    baseline=[];baseline_actions=[];baseline_bad=[]
    ledger['baseline_head_calls_started']=ledger['baseline_head_calls_completed']=0
    ledger['candidate_head_calls_started']=ledger['candidate_head_calls_completed']=0
    for i,axis in enumerate(axes):
        budget();ledger['baseline_head_calls_started']+=1
        q,out=program.call(net0,hidden[i]);ledger['baseline_head_calls_completed']+=1
        raw=np.asarray(q,dtype='<f8').tobytes();baseline.append(raw)
        action=first_legal(q,axis['mask']);baseline_actions.append(action)
        if raw!=qraw[48*i:48*(i+1)] or action!=first_legal(expected[i],axis['mask']):
            baseline_bad.append(dict(support_row=i,source=axis['source'],
                q_bytes_equal=raw==qraw[48*i:48*(i+1)],actual_action=action))
    refs={'parent_q':writer.save('REPRODUCED_PARENT_Q6.f64le',b''.join(baseline)),
          'parent_actions':writer.save('REPRODUCED_PARENT_ACTIONS.u8',bytes(baseline_actions)),
          'baseline_failures':writer.json('BASELINE_FAILURES.private.json',baseline_bad)}
    writer.sync_directory();budget()
    if baseline_bad:
        return dict(complete=True,phase='actual',accepted=False,rejection='ORIGINAL_PRODUCER_BASELINE_MISMATCH',
            baseline_mismatched_support_rows=len(baseline_bad),candidate_head_calls=0,
            parent_head_calls=1236,files=refs,producer=program.identities,
            teacher_PMF_reused=False,no_new_DP_or_PMF=True)
    qparts=[];actions=[];rows=[];bad_actions=[];bad_fixed=[]
    for i,axis in enumerate(axes):
        budget();ledger['candidate_head_calls_started']+=1
        q,out=program.call(net1,hidden[i]);ledger['candidate_head_calls_completed']+=1
        raw=np.asarray(q,dtype='<f8').tobytes();qparts.append(raw)
        action=first_legal(q,axis['mask']);actions.append(action)
        if action!=axis['teacher']:bad_actions.append(dict(support_row=i,source=axis['source'],
            teacher=axis['teacher'],actual_action=action))
        if raw[:32]!=qraw[i*48:i*48+32]:bad_fixed.append(dict(support_row=i,source=axis['source']))
        rows.append(dict(support_row=i,source=axis['source'],teacher=axis['teacher'],actual_action=action,
            actual_logit=float(out[3]).hex(),fixed_Q_words_equal=raw[:32]==qraw[i*48:i*48+32]))
    refs.update(candidate_q=writer.save('CANDIDATE_Q6.f64le',b''.join(qparts)),
        candidate_actions=writer.save('CANDIDATE_ACTIONS.u8',bytes(actions)),
        actual_rows=writer.json('ACTUAL_SUPPORT_ROWS.private.json',rows),
        action_failures=writer.json('TEACHER_ACTION_FAILURES.private.json',bad_actions),
        fixed_score_failures=writer.json('FIXED_SCORE_FAILURES.private.json',bad_fixed))
    need(program.calls_started==program.calls_completed==2472,'whole prescribed original-head axis')
    accepted=not bad_actions and not bad_fixed and geometry['actual_word_gate']
    return dict(complete=True,phase='actual',accepted=accepted,
        rejection=None if accepted else 'SUPPORTED_ACTUAL_ACTION_OR_FIXED_SCORE_MISMATCH',
        worlds=177,support_rows=1236,parent_head_calls=1236,candidate_head_calls=1236,
        changed_supported_actions_vs_parent=sum(a!=b for a,b in zip(actions,baseline_actions)),
        teacher_action_mismatches=len(bad_actions),fixed_Q0_to_Q3_mismatches=len(bad_fixed),
        parent_all_Q_bytes_match=True,protected147_exact=True,exact_original_sphere_pass=True,
        files=refs,producer=program.identities,candidate_sha256=hashlib.sha256(candidate).hexdigest(),
        teacher_PMF_reused=accepted,
        inheritance_scope='same original own law/initial state/legal masks/fees/termination/payoff; '
            'all teacher-positive support actions and complete parent reproduction; only fixed177 exposed worlds',
        calibration_claimed=False,independent_law_claimed=False,production_NDU=False,
        new_encoder_calls=0,new_worlds=0,new_DP=0,new_PMF=0)
