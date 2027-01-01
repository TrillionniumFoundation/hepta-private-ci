"""One fixed Belief49 construction, exact gate, original actual head, own return."""
import time
import numpy as np
from export_inputs import need
from body_words import delta
from dyadic_exact import fraction
from dual_projection import Limits, propose
from qualify_belief import qualify
from actual_check import forward_all
from own_evaluation import evaluate_selected_own


def run(source, program, protocol, out, budget, arithmetic, ledger):
    need(program.identities == source.baseline.program_identity,
         'entire original/cached AST identity equals previously qualified baseline')
    out.json('ACTUAL_PROGRAM_IDENTITY.json', program.identities)
    result = dict(event=protocol['event'], baseline_qualification_reused=True,
        new_parent_baseline_head_calls=0, production_adoption=False, independent_payload_reads=0,
        new_hidden_or_Actor_calls=0, new_neural_training_steps=0, new_worlds=0,
        all_worlds_previously_exposed=True, old_reference_refitted=False)
    ledger['stage'] = 'derive_parent_feasible_intervals'
    start_cpu = time.process_time()
    oracle = source.build_oracle(budget)
    out.json('INTERVAL_DERIVATION.json', dict(counts=source.derivation_counts,
        spans=source.slices, geometry_pins=source.geometry_pins,
        CPU_seconds=time.process_time()-start_cpu, actual_machine_sigmoid_safety_proven=False))
    target = np.asarray([float(fraction(x)) for x in delta(source.parent, source.reference, arithmetic)],
                        dtype=np.float64)
    ledger['stage'] = 'floating_interval_projection'
    start_cpu = time.process_time()
    proposal = propose(target, oracle, Limits(max_dimension=49, max_constraints=153968))
    out.json('FLOAT_PROPOSAL.json', proposal)
    out.json('SPARSE_ORACLE_WORK.json', dict(work=oracle.work,
        projection_CPU_seconds=time.process_time()-start_cpu))
    ledger['stage'] = 'exact_word_qualification'
    exact, candidates = qualify(source, proposal, arithmetic)
    out.json('EXACT_WORD_CHECK.json', exact)
    for key, candidate in candidates.items():
        out.save('bodies/'+key+'.f64le', candidate['body'])
    attempted, chosen, chosen_actions = [], None, None
    for key in exact['order_for_actual_head']:
        candidate = candidates[key]
        if candidate['parent_bytes']:
            check = dict(passed=True, counts=dict(states=76984, changed_actions=0,
                negative_advantage_actions=0, positive_advantage_actions=0,
                protected_Q_word_mismatches=0, head_calls_started=0, head_calls_completed=0))
            actions, reused = None, True
        else:
            axis = min(candidate['axis_indices'])
            ledger['stage'] = 'candidate_actual_head_'+str(axis)
            check, actions = forward_all(source, program, candidate['body'],
                'candidate_'+str(axis), out, budget=budget)
            out.json('ACTUAL_CHECK_'+str(axis)+'.json', check)
            reused = False
        attempted.append(dict(body=candidate['identity'], actual_check_passed=check['passed'],
            parent_baseline_reused=reused, counts=check['counts'],
            actual_model_invocations_in_this_event=check['counts']['head_calls_completed']))
        if check['passed']:
            chosen, chosen_actions = key, actions
            break
    need(chosen is not None, 'actual unchanged parent fallback')
    ledger['stage'] = 'selected_own_policy_evaluation'
    if attempted[-1]['counts']['changed_actions'] == 0:
        own = dict(complete=True, worlds=177, positive_worlds=0, zero_worlds=177, negative_worlds=0,
            new_forward_occupancy_policy_evaluations=0, exact_gain='0', unchanged_complete_action_axis=True,
            saved_canonical_parent_values_reused=True, independent_evaluation=False,
            CVaR_evaluation=False, production_NDU=False)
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
