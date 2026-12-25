"""One shared parent replay, then the two already-sealed terminal candidates."""
import hashlib
import numpy as np
from bounded_io import need
from cached_program import CachedProgram,first_legal

ARMS=('original_rhs','shared_numeric_guard_rhs')


def check_pair(source,parent,candidates,hraw,qraw,axes,writer,budget,ledger):
    need(type(source) is bytes and len(axes)==1236 and len(hraw)==1236*384
         and len(qraw)==1236*48 and set(candidates)<=set(ARMS),'complete actual support inputs')
    need(bool(candidates),'at least one independently geometry-eligible terminal point')
    program=CachedProgram(source);network=program.network(parent)
    hidden=np.frombuffer(hraw,dtype='<f8').reshape(1236,48)
    expected=np.frombuffer(qraw,dtype='<f8').reshape(1236,6)
    baseline=[];baseline_actions=[];bad=[]
    counts=ledger.setdefault('actual',dict(parent_started=0,parent_returned=0,
        candidate_started={arm:0 for arm in ARMS},candidate_returned={arm:0 for arm in ARMS}))
    for i,axis in enumerate(axes):
        budget();counts['parent_started']+=1
        q,_=program.call(network,hidden[i]);counts['parent_returned']+=1
        raw=np.asarray(q,dtype='<f8').tobytes();baseline.append(raw)
        action=first_legal(q,axis['mask']);baseline_actions.append(action)
        if raw!=qraw[48*i:48*(i+1)] or action!=first_legal(expected[i],axis['mask']):
            bad.append(dict(support_row=i,source=axis['source'],q_bytes_equal=raw==qraw[48*i:48*(i+1)],
                            actual_action=action))
    refs={'parent_q':writer.save('PARENT_Q6.f64le',b''.join(baseline)),
          'parent_actions':writer.save('PARENT_ACTIONS.u8',bytes(baseline_actions)),
          'parent_failures':writer.json('PARENT_FAILURES.private.json',bad)}
    writer.sync_directory();budget()
    if bad:
        return dict(complete=True,phase='actual',parent_reproduced=False,
            rejection='ORIGINAL_PRODUCER_PARENT_MISMATCH',parent_head_calls=1236,candidate_head_calls=0,
            arms={arm:dict(evaluated=False,teacher_PMF_reused=False,
                 reason='PARENT_BASELINE_REPRODUCTION_FAILED') for arm in ARMS},
            files=refs,producer=program.identities,new_encoder=0,new_BFS=0,new_DP=0,new_PMF=0)
    results={}
    for arm in ARMS:
        if arm not in candidates:
            results[arm]=dict(evaluated=False,teacher_PMF_reused=False,
                reason='NO_FINITE_PROTECTED_ORIGINAL_BALL_TERMINAL_POINT')
            continue
        raw,geometry=candidates[arm]
        need(geometry['actual_word_gate'] and geometry['candidate_sha256']==hashlib.sha256(raw).hexdigest(),
             'sealed candidate identity and exact actual-word gate')
        net=program.network(raw);qparts=[];actions=[];bad_actions=[];bad_fixed=[];rows=[]
        for i,axis in enumerate(axes):
            budget();counts['candidate_started'][arm]+=1
            q,out=program.call(net,hidden[i]);counts['candidate_returned'][arm]+=1
            qbytes=np.asarray(q,dtype='<f8').tobytes();qparts.append(qbytes)
            action=first_legal(q,axis['mask']);actions.append(action)
            if action!=axis['teacher']:
                bad_actions.append(dict(support_row=i,source=axis['source'],teacher=axis['teacher'],actual=action))
            if qbytes[:32]!=qraw[48*i:48*i+32]:bad_fixed.append(i)
            rows.append(dict(support_row=i,source=axis['source'],teacher=axis['teacher'],action=action,
                logit=float(out[3]).hex(),fixed_Q0_Q3_words_equal=qbytes[:32]==qraw[48*i:48*i+32]))
        prefix=arm+'.'
        arm_refs={'q':writer.save(prefix+'Q6.f64le',b''.join(qparts)),
            'actions':writer.save(prefix+'ACTIONS.u8',bytes(actions)),
            'rows':writer.json(prefix+'ROWS.private.json',rows),
            'action_failures':writer.json(prefix+'ACTION_FAILURES.private.json',bad_actions),
            'fixed_q_failures':writer.json(prefix+'FIXED_Q_FAILURES.json',bad_fixed)}
        for name,ref in arm_refs.items():refs[arm+'_'+name]=ref
        accepted=not bad_actions and not bad_fixed
        results[arm]=dict(evaluated=True,head_calls=1236,actual_teacher_realized=accepted,
            teacher_action_mismatches=len(bad_actions),fixed_Q0_Q3_mismatches=len(bad_fixed),
            changed_actions_vs_parent=sum(a!=b for a,b in zip(actions,baseline_actions)),
            candidate_sha256=hashlib.sha256(raw).hexdigest(),teacher_PMF_reused=accepted,
            no_posthoc_choice=True,production_NDU=False)
    expected_calls=1236*(1+len(candidates))
    need(program.calls_started==program.calls_completed==expected_calls<=3708,'whole prescribed actual axis')
    return dict(complete=True,phase='actual',parent_reproduced=True,parent_head_calls=1236,
        candidate_head_calls=1236*len(candidates),arms=results,files=refs,producer=program.identities,
        inheritance_scope='Only fixed177 exposed worlds under unchanged own law, initial state, masks, fees, '
            'termination and payoff; full teacher-positive support action equality is necessary here.',
        independent_law_claimed=False,new_generalization_claimed=False,production_NDU=False,
        new_encoder=0,new_worlds=0,new_BFS=0,new_DP=0,new_PMF=0)
