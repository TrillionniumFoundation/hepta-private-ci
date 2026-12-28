"""Exactly one smooth proposal, two genuine generated/hard-scored endpoints."""
import math
import numpy as np
import gc_contract as C
import gc_forward, gc_objective, gc_reverse
import modal_proposals as proposals
import saved_checkpoint
from natural400_common import owned
import gh_contract as R
import gh_codec, gh_terminal
from gh_targets import Targets

def word(value):
    import struct
    if type(value) is not float or not math.isfinite(value): raise ValueError('Finite returned F64')
    return struct.pack('<d', value).hex()

def proposal(base, owner, control, reverse, source_sha, retain):
    if (reverse['parameter_order'] != proposals.NAMES or len(reverse['columns']) != 5
            or reverse['columns'][0]['value']['column'] != 'J'):
        raise ValueError('Actual same-owner complete five-column reverse')
    gradient = reverse['columns'][0]['value']['parameters']
    parameters = proposals.arrays(owner, control)
    if set(gradient) != set(parameters): raise ValueError('All eleven shared-coordinate gradients')
    largest = 0.0
    for name, value in parameters.items():
        g = gradient[name]
        if type(g) is not np.ndarray or g.dtype.str != '<f8' or g.shape != value.shape or not np.isfinite(g).all():
            raise ValueError('Complete finite actual proposal gradient')
        largest = max(largest, float(np.max(np.abs(g), initial=0.0)))
    scale = 1.0 / max(1.0, largest)
    directions = {name: owned(scale * gradient[name]) for name in proposals.NAMES}
    source = {'owner_identity': owner.identity, 'control_identity': control.identity,
        'parameter_order': proposals.NAMES, 'gradient': gradient, 'directions': directions,
        'max_abs_gradient': largest, 'positive_common_scale': scale, 'step': R.STEP,
        'gradient_source': 'actual same-GC SSE proposal J column, not hard gradient',
        'reverse_column_receipt': reverse['columns'][0]['receipt'],
        'one_candidate_only': True, 'no_line_search_or_retry': True}
    C.keep(retain, 'gh.proposal_direction', source)
    request = {'base_identity': base.identity, 'owner': owner, 'control': control,
               'directions': directions, 'step': R.STEP, 'source_manifest_sha256': source_sha}
    C.keep(retain, 'gh.proposal.request', request)
    try:
        returned = proposals.propose(base, owner, control, directions, step=R.STEP,
            proposal_source='continuous_surrogate_VJP', proposal_source_sha256=source_sha,
            retain=lambda v: C.keep(retain, 'gh.original_proposal', v))
    except BaseException as exc:
        C.failure(retain, 'gh.proposal.failure', exc, {'request': request})
        raise
    C.keep(retain, 'gh.proposal.return', returned)
    return returned

def compare(before, after, retain):
    a, b = before['values'], after['values']
    if len(a) != 5 or len(b) != 5 or before['definitions'] != after['definitions']:
        raise ValueError('Same actual hard objective definition')
    if any(type(x) is not float or not math.isfinite(x) for x in (*a, *b)):
        raise ValueError('Finite actual returned words')
    accepted = b[0] > a[0] and all(b[i] >= a[i] for i in range(1, 5))
    out = {'before_words': tuple(word(x) for x in a), 'after_words': tuple(word(x) for x in b),
        'before': a, 'after': b, 'strict_J': b[0] > a[0],
        'four_H_non_decrease': tuple(b[i] >= a[i] for i in range(1, 5)),
        'decision': 'ACCEPT_LOCAL' if accepted else 'HOLD', 'accepted': accepted,
        'scope': 'Exact comparisons of actual finite F64 returned words on these two exposed rows',
        'uniform_real_or_IEEE_error_certificate': False, 'new_holdout_claim': False,
        'no_improvement_is_a_valid_completed_result': True, 'threshold_or_tolerance_changed': False}
    C.keep(retain, 'gh.actual_word_comparison', out)
    return out

def run_loaded(base, owner, control, kernel, public, price, adapter, *, paired, source_sha,
               provider_source, capture, store, capture_endpoint):
    retain = capture.snapshot; frozen = saved_checkpoint.frozen_words(base, kernel)
    targets = Targets(paired, public, owner.source_manifest_sha256, source_sha=source_sha,
                      run_identity=store.run_identity, retain=retain)
    original_owner, original_control = owner, control
    hard_definitions = surrogate_definitions = None
    results = {}; proposed = None; baseline_reverse = None; endpoint_files = {}
    C.keep(retain, 'gh.predeclaration', {'profile': R.PROFILE, 'source_manifest_sha256': source_sha,
        'original_owner': owner, 'original_control': control, 'frozen_old23_kernel': frozen,
        'matrix': R.matrix(), 'step': R.STEP, 'gain': C.GAINS, 'duration': C.DURATION,
        'public_cohort': public['cohort_identity'], 'observations': tuple(p.identity for p in public['packets']),
        'candidate_count': 1, 'new_private_target_source_reads': 0, 'new_holdout_claim': False,
        'hard_acceptance': 'strict actual J increase and all four actual gross H nondecrease',
        'proposal': 'original fixed supervised SSE J full-chain gradient, common positive scaling'})
    for endpoint in R.ENDPOINTS:
        rows = []; hard_tape = smooth_tape = None; primary = None
        keep_live = endpoint == 'before'
        try:
            for i in range(2):
                capture.set_phase(endpoint + '_row' + str(i), public['packets'][i].identity)
                rows.append(gc_forward.generate_row(base, owner, control, public['embeddings'][i],
                    public['packets'][i], kernel, price, gains=C.GAINS, retain=retain, keep_live=keep_live))
            rows = tuple(rows)
            C.keep(retain, 'gh.generated_endpoint', {'endpoint': endpoint, 'owner_identity': owner.identity,
                'critic_identity': control.identity, 'row_identities': tuple(r['identity'] for r in rows)})
            sealed = gh_codec.emit_and_seal(rows, endpoint=endpoint, public=public,
                source_sha=source_sha, capture=capture, store=store)
            released = targets.release(sealed)
            scores = gh_codec.score(rows, sealed, released, capture=capture)
            if hard_definitions is None:
                hard_definitions = gh_terminal.definitions('actual-hard', provider_source,
                                                          released['value']['target_law_identity'])
                surrogate_definitions = gh_terminal.definitions('frozen-SSE-proposal', provider_source,
                                                               targets.terminal.identity)
            capture.set_phase('hard_' + endpoint)
            provider = gh_terminal.hard_provider(scores, hard_definitions, provider_source, retain)
            hard_tape = gc_objective.evaluate(base, owner, control, rows, adapter, provider,
                definitions=hard_definitions, provider_source=provider_source, retain=retain, keep_live=keep_live)
            result = {'endpoint': endpoint, 'owner_identity': owner.identity, 'critic_identity': control.identity,
                'row_identities': tuple(r['identity'] for r in rows), 'scalar_graph_identity': hard_tape.identity,
                'definitions': hard_definitions, 'values': tuple(float(c['value']) for c in hard_tape.columns),
                'generation_identity': sealed['identity'], 'target_law_identity': released['value']['target_law_identity'],
                'new_codec_bundles': 18, 'new_payloads': 72, 'four_hard_quality_source': 'actual exact_reward per_modality'}
            result_receipt = C.keep(retain, 'gh.complete_hard_endpoint', result)
            results[endpoint] = result
            endpoint_files[endpoint] = capture_endpoint(endpoint, rows, sealed, released, scores,
                                                       hard_tape, result_receipt)
            if keep_live:
                capture.set_phase('surrogate_before')
                smooth_tape = gc_objective.evaluate(base, owner, control, rows, adapter,
                    gh_terminal.surrogate_provider(targets.terminal, surrogate_definitions, provider_source, retain),
                    definitions=surrogate_definitions, provider_source=provider_source,
                    retain=retain, keep_live=True)
                C.keep(retain, 'gh.surrogate_objective_before', {'graph_identity': smooth_tape.identity,
                    'values': tuple(float(c['value']) for c in smooth_tape.columns), 'definitions': surrogate_definitions,
                    'provider': targets.terminal.definition, 'hard_objective_used_for_acceptance': False})
                capture.set_phase('center_reverse')
                reverse = gc_reverse.consume(smooth_tape, retain=retain, set_phase=capture.set_phase)
                smooth_tape = None
                baseline_reverse = {'parameters': reverse['parameter_order'], 'matrix_shape': reverse['parameter_matrix'].shape,
                    'columns': tuple(x['receipt'] for x in reverse['columns']), 'hard_generator_gradient': False,
                    'actual_same_graph_SSE_proposal': True}
                capture.set_phase('one_proposal')
                proposed = proposal(base, owner, control, reverse, source_sha, retain)
                owner, control = proposed['actuator'], proposed['critic']
                del reverse
            gc_objective.finish(hard_tape); hard_tape = None
            saved_checkpoint.require_frozen(base, kernel, frozen)
        except BaseException as exc:
            primary = exc
            C.failure(retain, 'gh.endpoint_failed_prefix', exc, {'endpoint': endpoint,
                'completed_endpoints': tuple(results), 'completed_rows': tuple(r['identity'] for r in rows),
                'target_cache': targets.record(), 'automatic_retry': False})
            raise
        finally:
            for tape in (smooth_tape, hard_tape):
                if tape is not None: gc_objective.finish(tape, primary=primary)
            for row in rows:
                for branch in row['branches'].values():
                    try: branch['primitive'].release()
                    except BaseException as secondary:
                        if primary is None: raise
                        primary.add_note('Final actual child release: ' + repr(secondary))
    capture.set_phase('hard_comparison')
    decision = compare(results['before'], results['after'], retain)
    target_record = targets.record()
    if target_record['returns'] != 2 or target_record['failed']:
        raise ValueError('Both new complete generations must have their own retained release')
    result = {'schema': R.PROFILE, 'passed': True, 'decision': decision,
        'endpoints': results, 'endpoint_capsules': endpoint_files, 'proposal_reverse': baseline_reverse,
        'proposal_changes': tuple(proposed['changes']), 'target_cache': target_record,
        'selected_owner_identity': owner.identity if decision['accepted'] else original_owner.identity,
        'selected_control_identity': control.identity if decision['accepted'] else original_control.identity,
        'before_owner_identity': original_owner.identity, 'trial_owner_identity': owner.identity,
        'automatic_external_adoption': False, 'source_manifest_sha256': source_sha,
        'fixed_price_and_preference_words': True, 'optimizer_candidates': 1,
        'development_rows': 2, 'new_targets': 0, 'new_encoder_calls': 0, 'FD_calls': 0,
        'hard_generator_gradient': False, 'mathematical_uniform_improvement_claim': False}
    C.keep(retain, 'gh.final_saved_parameter_choice', {'decision': decision['decision'],
        'owner': owner if decision['accepted'] else original_owner,
        'control': control if decision['accepted'] else original_control,
        'trial_owner': owner, 'trial_control': control, 'external_adoption': False})
    C.keep(retain, 'gh.complete_experiment', result)
    return result
