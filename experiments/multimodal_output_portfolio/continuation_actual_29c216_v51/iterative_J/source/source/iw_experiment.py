"""At most two fresh conditional proposals; stop on the first rejection."""
from pathlib import Path
import json
import iw_contract as R
from iw_projection import pin


def compact(endpoint):
    value = endpoint['value']
    return {k: v for k, v in value.items() if k != 'actual_columns'} | {'complete_return_receipt': endpoint['receipt']}


def close_scope(scope, writer, name):
    # Each endpoint closes fully before its decision can select a new owner.
    closed = scope.close()
    if closed['full_readback']['passed'] is not True or scope.failed:
        raise ValueError('Full endpoint typed/word close before acceptance')
    raw = __import__('gh_io').json_bytes(closed)
    desc = writer.raw('scopes/' + name + '/RETENTION_CLOSE.json', raw)
    return {'close_file': desc, 'index': {'path': str(scope.root / 'INDEX.json'),
        **{k: closed['index'][k] for k in ('bytes', 'sha256')}},
        'full_readback_passed': True, 'captures': len(scope.entries),
        'disk_bytes': closed['disk_bytes'], 'raw_unique_bytes': closed['raw_unique_bytes']}


def run(root, binding, source_sha, *, budget, storage, writer, scopes):
    import gc_contract as C
    import sw_baseline, sw_cached, sw_environment
    from eg_sources import descriptor, parse
    from iw_store import Store, Capture
    import iw_origin, iw_projection, iw_inputs, iw_endpoint, iw_proposal
    origin_root = Path(writer.root) / 'origin/evidence'
    origin_store = Store(origin_root, run_identity=iw_origin.identity(binding),
                         budget=budget, storage=storage, scope='origin')
    scopes.append(origin_store); origin_capture = Capture(origin_store)
    origin = iw_origin.admit(root, binding, source_sha, Path(binding['output_root']), retain=origin_capture.snapshot)
    baseline = sw_baseline.load(binding['baseline'], retain=origin_capture.snapshot, check=origin_capture.gate)
    for ticket in origin['accepted_tickets']:
        sw_cached.validate_ticket(ticket, baseline['point'],
            proposal=origin['originals']['PROJECT_RESULT.original.json']['proposal'], source_sha=R.PARENT_SOURCE)
    # Original numeric environment identity is admitted before importing Torch.
    # New combined execution is then explicit; no old NDU/F/R unit is claimed.
    sw_environment.ndu_environment(binding['numeric_inputs']['current_environment'], retain=origin_capture.snapshot)
    caches, initial_F_W = sw_cached.originals(baseline['point'], retain=origin_capture.snapshot, check=origin_capture.gate)
    C.keep(origin_capture.snapshot, 'iw.original_F_W_not_the_new_owner', {
        'original_F_W': pin(initial_F_W), 'actual_start_owner': pin(origin['accepted_W']),
        'same_fixed_towers': True, 'old_F_graph_or_old_embedding_bar_reused': False})
    torch, np, environment = sw_environment.cached_environment(binding['provider_root'],
        binding['replay_provider_root'], binding['preparation'], retain=origin_capture.snapshot, check=origin_capture.gate)
    import fresh_tensor_words as tensor_words
    inputs = iw_inputs.load(root, binding, baseline, capture=origin_capture)
    current_W = origin['accepted_W']; current_values = origin['starting_values']
    current_words = origin['starting_value_words']; previous_outputs = None
    previous_projection = origin['accepted_tickets']
    selected_desc = writer.raw('owners/000.START_ACCEPTED_W.f32le', current_W)
    attempts = []; accepted = 0; stop = 'MAX_TWO_PROPOSALS_REACHED'
    cumulative = {'linear': 0, 'pool': 0, 'shared_J_vjp': 0, 'N2': 0, 'proposals': 0}
    for iteration in range(R.MAX_PROPOSALS):
        budget.check(); name = '%02d_current' % iteration
        store = Store(Path(writer.root) / ('scopes/' + name + '/evidence'),
            run_identity=__import__('hashlib').sha256(iw_origin.canonical({
                'root_input': iw_origin.identity(binding), 'scope': name, 'owner': pin(current_W)})).hexdigest(),
            budget=budget, storage=storage, scope=name)
        scopes.append(store); capture = Capture(store); projection = None
        try:
            projection = iw_projection.forward(caches, current_W, iteration=iteration, endpoint='current',
                source_sha=source_sha, run_identity=store.run_identity, retain=capture.snapshot,
                check=budget.check, torch=torch, np=np, words=tensor_words)
            cumulative['linear'] += 8; cumulative['pool'] += 8
            iw_projection.same_projection(projection, previous_projection)
            current = iw_endpoint.run(inputs, baseline, projection, live=True, source_sha=source_sha,
                capture=capture, budget=budget, np=np, expected_words=current_words, expected_outputs=previous_outputs)
            cumulative['N2'] += 1
            bar = iw_projection.backward(projection, current['rows'], current['reverse'], capture.J_rows,
                retain=capture.snapshot, check=budget.check, torch=torch, np=np, words=tensor_words)
            cumulative['shared_J_vjp'] += 1
            bar32 = writer.raw('scopes/' + name + '/J_SHARED_W.f32le', bar['value']['gradient_F32'])
            bar64 = writer.raw('scopes/' + name + '/J_SHARED_W.f64le', bar['value']['gradient_F64_exact_promotion'])
            proposal = iw_proposal.propose(current_W, bar, retain=capture.snapshot, check=budget.check, np=np)
            cumulative['proposals'] += 1
            p = {k: v for k, v in proposal['value'].items() if k != 'trial_W_f32le'}
            record = {'iteration': iteration, 'current_owner': selected_desc,
                'current_endpoint': compact(current), 'J_gradient_F32': bar32, 'J_gradient_F64': bar64,
                'J_gradient_receipt': bar['receipt'], 'proposal': p, 'proposal_receipt': proposal['receipt']}
            writer.json('scopes/' + name + '/RESULT.json', record)
            current_closed = close_scope(store, writer, name)
            record['current_close'] = current_closed
            del current, bar
        finally:
            if projection is not None: projection.discard()
        if proposal['value']['status'] != 'CANDIDATE':
            stop = proposal['value']['status']; record['outcome'] = stop
            record['selected_owner'] = selected_desc; record['trial_was_executed'] = False
            attempts.append(record); writer.json('decisions/%02d.json' % iteration, record)
            break
        trial_W = proposal['raw_W']
        trial_desc = writer.raw('owners/%02d.PROPOSED_W.f32le' % (iteration + 1), trial_W)
        name = '%02d_trial' % iteration
        trial_store = Store(Path(writer.root) / ('scopes/' + name + '/evidence'),
            run_identity=__import__('hashlib').sha256(iw_origin.canonical({
                'root_input': iw_origin.identity(binding), 'scope': name, 'owner': pin(trial_W)})).hexdigest(),
            budget=budget, storage=storage, scope=name)
        scopes.append(trial_store); trial_capture = Capture(trial_store); trial_projection = None
        try:
            trial_projection = iw_projection.forward(caches, trial_W, iteration=iteration, endpoint='trial',
                source_sha=source_sha, run_identity=trial_store.run_identity, retain=trial_capture.snapshot,
                check=budget.check, torch=torch, np=np, words=tensor_words)
            cumulative['linear'] += 8; cumulative['pool'] += 8
            trial = iw_endpoint.run(inputs, baseline, trial_projection, live=False, source_sha=source_sha,
                capture=trial_capture, budget=budget, np=np)
            cumulative['N2'] += 1
            decision = iw_proposal.decide(current_values, trial['value']['values'], retain=trial_capture.snapshot)
            trial_summary = compact(trial)
            trial_tickets = tuple(x['value'] for x in trial_projection.tickets)
            writer.json('scopes/' + name + '/RESULT.json', {'endpoint': trial_summary, 'decision': decision,
                'trial_owner': trial_desc, 'projection_tickets': trial_tickets})
            trial_closed = close_scope(trial_store, writer, name)
        finally:
            if trial_projection is not None: trial_projection.discard()
        record.update(trial_was_executed=True, trial_owner=trial_desc, trial_endpoint=trial_summary,
                      trial_close=trial_closed, decision=decision,
                      outcome=decision['value']['decision'])
        # Full actual trial, counts, native QUIT and complete typed readback
        # all precede the create-only owner-selection record.
        if decision['value']['accepted']:
            current_W = trial_W; current_values = tuple(trial_summary['values'])
            current_words = tuple(trial_summary['value_words'])
            previous_outputs = trial_summary['complete_output_bindings']
            previous_projection = trial_tickets; selected_desc = trial_desc; accepted += 1
        else: stop = decision['value']['decision']
        record['selected_owner'] = selected_desc
        attempts.append(record)
        writer.json('decisions/%02d.json' % iteration, record)
        writer.json('owners/%02d.SELECTION.json' % (iteration + 1), {
            'iteration': iteration, 'accepted': decision['value']['accepted'], 'selected_owner': selected_desc,
            'decision': decision, 'current_close': current_closed, 'trial_close': trial_closed,
            'actual_selected_value_words': current_words, 'external_adoption': False})
        del trial, proposal, trial_W
        if not decision['value']['accepted']: break
    iw_inputs.unchanged(inputs)
    sw_environment.cached_environment(binding['provider_root'], binding['replay_provider_root'],
        binding['preparation'], retain=origin_capture.snapshot, check=origin_capture.gate, before=environment)
    expected_current = len(attempts)
    expected_trial = sum(x['trial_was_executed'] for x in attempts)
    if (not 1 <= expected_current <= 2 or expected_trial > expected_current
            or cumulative != {'linear': 8 * (expected_current + expected_trial),
                              'pool': 8 * (expected_current + expected_trial),
                              'shared_J_vjp': expected_current, 'N2': expected_current + expected_trial,
                              'proposals': expected_current}
            or len(budget.clients) != expected_current + expected_trial
            or any(c.failed or not c.closed for c in budget.clients)):
        raise ValueError('Bounded conditional stopping matrix closes exactly')
    origin_close = close_scope(origin_store, writer, 'origin')
    result = {'schema': R.PROFILE, 'passed': True, 'source_manifest_sha256': source_sha,
        'input_identity': iw_origin.identity(binding), 'initial_owner': R.START_W,
        'initial_values': origin['starting_values'], 'final_values': current_values,
        'final_value_words': current_words, 'final_selected_owner': selected_desc,
        'attempts': attempts, 'proposal_count': expected_current, 'accepted_updates': accepted,
        'stop_reason': stop, 'actual_counts': cumulative, 'origin_close': origin_close,
        'native_commands': sum(c.sequence for c in budget.clients),
        'native_contexts': sum(len(c.contexts) for c in budget.clients),
        'new_foundation_calls': 0, 'four_H_floors_required': False,
        'fixed_external_eta': 4.0, 'state_dependent_fixed_psi_preserved': True,
        'external_objective_contract': inputs['external_objective_contract'],
        'risk_preference_calibration_success_claimed': False,
        'global_J_is_whole_two_context_recursive_objective_not_global_parameter_optimality': True,
        'conditional_hard_table_gradient_only': True, 'true_hard_generator_gradient_claimed': False,
        'whole_real_utility_improvement_certified': False, 'external_adoption': False,
        'old_frozen_checkpoints_or_packages_mutated': False,
        'normal_and_independent_saved_archive_admission_pending': True}
    writer.json('RESULT.json', result)
    return result
