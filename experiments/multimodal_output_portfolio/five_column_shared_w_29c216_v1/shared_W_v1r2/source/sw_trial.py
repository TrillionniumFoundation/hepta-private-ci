"""Fresh two-row GC generation, hard72 seal, old target release, whole J/4H.

No baseline native handle, live graph, hard payoff cache or output is reused.
Only the one new cached-projection ticket profile is additionally admitted.
"""
from pathlib import Path
import sw_contract as R
from sw_sources import canonical


def project_inputs(spec, point, *, source_sha, retain):
    import gc_contract as C
    from eg_sources import descriptor, parse, pin
    from sw_cached import validate_ticket
    raw = descriptor(spec['project_result'], R.META_CAP); result = parse(raw)
    C.keep(retain, 'sw.trial.project_RESULT.original', {'source': spec['project_result'], 'raw': raw})
    if (result.get('schema') != R.PROFILE or result.get('stage') != 'project'
            or result.get('passed') is not True or result.get('status') != 'CANDIDATE'
            or result.get('source_manifest_sha256') != source_sha
            or result['point_run_identity'] != point['run_identity']
            or result['new_linear_calls'] != 8 or result['new_pool_calls'] != 8
            or result['new_foundation_calls'] != 0 or result['new_autograd_calls'] != 0
            or len(spec['tickets']) != 2):
        raise ValueError('The actual independently admitted new projection stage')
    raw_W = descriptor(spec['trial_W'], R.MAX_WEIGHT_BYTES)
    if (spec['trial_W'] != result['trial_W_file']
            or pin(raw_W) != result['proposal']['trial_W_words']):
        raise ValueError('The full new W artifact, not only a caller-supplied digest')
    C.keep(retain, 'sw.trial.actual_W.original', {'source': spec['trial_W'], 'raw': raw_W})
    tickets = []
    for i, desc in enumerate(spec['tickets']):
        if desc != result['ticket_files'][i]: raise ValueError('Actual output descriptor and ordered row')
        raw = descriptor(desc, 1 << 20); value = parse(raw)
        C.keep(retain, 'sw.trial.new_ticket.original', {'source': desc, 'raw': raw})
        validate_ticket(value, point, proposal=result['proposal'], source_sha=source_sha)
        if (value['row'] != i or value['new_run_identity'] != result['run_identity']
                or value['proposal_receipt'] != result['proposal_receipt']):
            raise ValueError('Both new projection returns from the same candidate stage')
        tickets.append(value)
    return result, tuple(tickets)


def run(base, owner, control, kernel, public, price, adapter, client, baseline,
        project, tickets, *, paired, source_sha, provider_source, capture, store, exports):
    import gc_contract as C
    import gc_forward, gc_objective, gh_codec, gh_terminal
    import saved_checkpoint, modal_proposals as proposals, modal_native_adapter as native
    from gh_targets import Targets
    from sw_cached import admit_for_ndu
    from sw_accept import compare
    point = baseline['point']; retain = capture.snapshot
    if (tuple(p.identity for p in public['packets']) != R.PACKETS
            or native._CLIENTS.get(adapter) is not client or client.sequence != 1
            or client.contexts or client.closed or client.failed):
        raise ValueError('Two original observations and one truly fresh original HELLO session')
    frozen = saved_checkpoint.frozen_words(base, kernel)
    learned = C.value_identity('encoder-GC-fixed-owner', proposals.arrays(owner, control))
    fixed = baseline['fixed']
    saved_checkpoint.require_frozen(base, kernel, fixed['fixed_old23_kernel'])
    if (owner.identity != fixed['checkpoint_owner'] or control.identity != fixed['control_owner']
            or learned != fixed['fixed_learned_parameter_identity']
            or public['cohort_identity'] != point['public_cohort']):
        raise ValueError('Only shared W changes; all actual 23/kernel/11 owners and observations fixed')
    targets = Targets(paired, public, owner.source_manifest_sha256, source_sha=source_sha,
                      run_identity=store.run_identity, retain=retain)
    if (set(exports) != set(targets.exports) or any(
            {k: exports[n][k] for k in ('bytes', 'sha256')} !=
            {k: targets.exports[n][k] for k in ('bytes', 'sha256')} for n in exports)):
        raise ValueError('Only relocation of the three original exposed exports')
    C.keep(retain, 'sw.trial.old_export_locations', {'original': targets.exports,
        'relocated': exports, 'body_reads_here': 0})
    targets.exports = dict(exports)
    rows = []; tape = None; primary = None
    try:
        for i, packet in enumerate(public['packets']):
            capture.set_phase('trial_row' + str(i), packet.identity)
            embedding = admit_for_ndu(tickets[i], packet, point,
                                     proposal=project['proposal'], source_sha=source_sha)
            C.keep(retain, 'sw.trial.fresh_embedding', {'ticket': tickets[i], 'embedding': embedding})
            row = gc_forward.generate_row(base, owner, control, embedding, packet, kernel,
                                           price, gains=C.GAINS, retain=retain, keep_live=False)
            C.same(row['root'].input_tape.embedding, embedding, 'New W through actual fusion input')
            C.same(row['root'].initial_tape.embedding, embedding, 'New W through direct initial-state path')
            if C.value_identity('sw.fixed-fees', row['fees']) != C.value_identity('sw.fixed-fees', baseline['fees'][i]):
                raise ValueError('Exact whole fixed fee row, including original placement and price')
            rows.append(row)
        rows = tuple(rows)
        C.keep(retain, 'gh.generated_endpoint', {'endpoint': 'before', 'owner_identity': owner.identity,
            'critic_identity': control.identity, 'row_identities': tuple(r['identity'] for r in rows),
            'new_profile': R.PROFILE, 'single_trial_using_first_valid_gate_in_new_normal': True})
        sealed = gh_codec.emit_and_seal(rows, endpoint='before', public=public,
                                       source_sha=source_sha, capture=capture, store=store)
        released = targets.release(sealed)
        if released['value']['target_law_identity'] != point['objective']['target_law_identity']:
            raise ValueError('Same exposed target law, not relabelled or new targets')
        scores = gh_codec.score(rows, sealed, released, capture=capture)
        definitions = gh_terminal.definitions('cached-W-hard-endpoint', provider_source,
                                              released['value']['target_law_identity'])
        provider = gh_terminal.hard_provider(scores, definitions, provider_source, retain)
        capture.set_phase('trial_objective')
        tape = gc_objective.evaluate(base, owner, control, rows, adapter, provider,
            definitions=definitions, provider_source=provider_source, retain=retain, keep_live=False)
        values = tuple(float(v['value']) for v in tape.columns)
        objective = {'graph_identity': tape.identity, 'columns': R.COLUMNS, 'values': values,
            'all_scalar_columns': tape.columns, 'generation_identity': sealed['identity'],
            'generation_receipt': sealed['receipt'], 'target_release_receipt': released['receipt'],
            'target_law_identity': released['value']['target_law_identity'],
            'row_identities': tuple(r['identity'] for r in rows), 'definitions': definitions,
            'state_dependent_psi_recomputed': True, 'preferences_weights_and_eta_unchanged': True,
            'paid_fees_reused_exactly_once_in_original_positions': True,
            'baseline_child_values_or_native_handles_reused': False}
        objective_ack = C.keep(retain, 'sw.trial.complete_actual_objective', objective)
        decision = compare(tuple(point['objective']['values']), values, retain=retain)
        saved_checkpoint.require_frozen(base, kernel, frozen)
        if C.value_identity('encoder-GC-fixed-owner', proposals.arrays(owner, control)) != learned:
            raise ValueError('Frozen downstream checkpoint changed')
        target_record = targets.record()
        if target_record['returns'] != 1 or target_record['failed'] or target_record['full_export_body_reads'] != 3:
            raise ValueError('Exactly one new seal followed by the three old export bodies')
        result = {'schema': R.PROFILE, 'stage': 'trial', 'passed': True,
            'source_manifest_sha256': source_sha, 'run_identity': store.run_identity,
            'baseline': baseline['origin'], 'project_result': project['result_input'],
            'before_values': tuple(point['objective']['values']), 'after_values': values,
            'actual_objective_receipt': objective_ack, 'generation_identity': sealed['identity'],
            'target_release_receipt': released['receipt'], 'decision': decision,
            'selected_W_words': project['proposal']['trial_W_words'] if decision['strict_J_progress']
                and all(decision['four_H_floors']) else project['proposal']['old_W_words'],
            'trial_W_words': project['proposal']['trial_W_words'], 'target_cache': target_record,
            'new_N2_forwards': 1, 'new_foundation_calls': 0, 'new_autograd_calls': 0,
            'hard_codec_or_whole_IEEE_gradient_claimed': False,
            'installed_model_or_checkpoint_mutated': False, 'external_adoption': False,
            'outer_normal_and_full_archive_admission_here': False}
        C.keep(retain, 'sw.trial.complete_return', result)
        return result
    except BaseException as exc:
        primary = exc
        C.failure(retain, 'sw.trial.failed_prefix', exc, {
            'complete_rows': tuple(r['identity'] for r in rows), 'target_cache': targets.record()})
        raise
    finally:
        if tape is not None: gc_objective.finish(tape, primary=primary)
        for row in rows:
            for branch in row['branches'].values():
                try: branch['primitive'].release()
                except BaseException as exc:
                    if primary is None: raise
                    primary.add_note('Actual new trial primitive release: ' + repr(exc))
