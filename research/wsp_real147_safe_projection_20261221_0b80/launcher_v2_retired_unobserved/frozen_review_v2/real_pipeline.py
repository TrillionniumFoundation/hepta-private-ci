"""Fixed construction and safety gate; no policy-quality-based retuning."""
import time
import numpy as np
from export_inputs import need
from actual_check import forward_all
from dual_projection import propose
from dyadic_exact import exact_delta, fraction, text
from qualify_words import qualify_all
from own_evaluation import evaluate_selected_own


def run(source, program, protocol, out, budget, arithmetic, ledger):
    schema = source.json('ACTION_AFFINE_SCHEMA.json')
    need(program.identities['original_predict_AST_sha256'] == schema['original_predict_AST_sha256'],
         'same original actual producer AST')
    out.json('ACTUAL_PROGRAM_IDENTITY.json', program.identities)
    ledger['stage'] = 'baseline_actual_head'
    baseline, baseline_actions = forward_all(source, program, source.parent, 'baseline', out,
                                             baseline=True, budget=budget)
    out.json('BASELINE_ACTUAL_CHECK.json', baseline)
    result = dict(event=protocol['event'], baseline_passed=baseline['passed'],
                  production_adoption=False, independent_payload_reads=0, new_hidden_or_Actor_calls=0,
                  new_neural_training_steps=0, new_worlds=0, all_worlds_previously_exposed=True)
    if not baseline['passed']:
        result.update(complete=True, outcome='BASELINE_REPLAY_FAILED', projection_started=False,
                      new_candidate_head_calls=0, new_forward_occupancy_policy_evaluations=0)
        return result, 2
    ledger['stage'] = 'sparse_oracle'
    oracle = source.build_oracle()
    exact_target = exact_delta(source.parent, source.reference, arithmetic)
    need([text(x) for x in exact_target] == source.parameters['reference_delta_exact'], 'actual target words')
    target = np.asarray([float(fraction(x)) for x in exact_target], dtype=np.float64)
    ledger['stage'] = 'floating_projection'
    projection_cpu = time.process_time()
    proposal = propose(target, oracle)
    out.json('FLOAT_PROPOSAL.json', proposal)
    out.json('SPARSE_ORACLE_WORK.json', dict(work=oracle.work, spans=source.slices,
             projection_CPU_seconds=time.process_time()-projection_cpu))
    ledger['stage'] = 'exact_word_qualification'
    exact, candidates = qualify_all(source, proposal, arithmetic)
    out.json('EXACT_WORD_CHECK.json', exact)
    for key, candidate in candidates.items():
        out.save('bodies/'+key+'.f64le', candidate['body'])
    attempted, chosen, chosen_actions = [], None, None
    for key in exact['order_for_actual_head']:
        candidate = candidates[key]
        if candidate['parent_bytes']:
            check, actions = baseline, baseline_actions
            reused = True
        else:
            ledger['stage'] = 'candidate_actual_head_'+str(min(candidate['axis_indices']))
            check, actions = forward_all(source, program, candidate['body'],
                'candidate_'+str(min(candidate['axis_indices'])), out, budget=budget)
            out.json('ACTUAL_CHECK_'+str(min(candidate['axis_indices']))+'.json', check)
            reused = False
        attempted.append(dict(body=candidate['identity'], actual_check_passed=check['passed'],
                              parent_baseline_reused=reused, counts=check['counts']))
        if check['passed']:
            chosen, chosen_actions = key, actions
            break
    need(chosen is not None, 'actual unchanged parent fallback')
    ledger['stage'] = 'selected_own_policy_evaluation'
    if attempted[-1]['counts']['changed_actions'] == 0:
        own = dict(complete=True, worlds=177, positive_worlds=0, zero_worlds=177, negative_worlds=0,
                   new_forward_occupancy_policy_evaluations=0, exact_gain='0',
                   unchanged_complete_action_axis=True, saved_canonical_parent_values_reused=True,
                   independent_evaluation=False, CVaR_evaluation=False, production_NDU=False)
    else:
        own = evaluate_selected_own(source, chosen_actions, out, budget)
    out.json('SELECTED_OWN_EVALUATION.json', own)
    result.update(complete=True, outcome='SAFE_RESEARCH_CANDIDATE' if not candidates[chosen]['parent_bytes']
                  else 'UNCHANGED_PARENT_FALLBACK', selected_body=candidates[chosen]['identity'],
                  selected_axis_indices=candidates[chosen]['axis_indices'], actual_attempts=attempted,
                  exact_candidates=len(candidates), exact_rows=exact['total_rows'],
                  proposal_status=proposal['status'], oracle_work=oracle.work,
                  own_positive_worlds=own['positive_worlds'], own_zero_worlds=own['zero_worlds'],
                  own_negative_worlds=own['negative_worlds'],
                  new_forward_occupancy_policy_evaluations=own['new_forward_occupancy_policy_evaluations'])
    return result, 0
