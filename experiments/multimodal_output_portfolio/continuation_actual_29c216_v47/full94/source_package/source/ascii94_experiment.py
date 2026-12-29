"""Full94 real N2 core for a separately admitted preloaded caller."""
import gc_contract as C
import gc_forward
import gc_objective
import gc_reverse
import modal_native_adapter as native
import saved_checkpoint
import modal_proposals as proposals
import ascii94_terminal as law
import ascii94_proposal as bias_proposal
import ascii94_contract as R
import ascii94_codec as codec
import ascii94_invariants as invariant
from ascii94_targets import Targets


def definitions(target_law_identity, supports, source_sha, terminal_source_sha):
    source = {'profile': R.PROFILE, 'target_law_identity': target_law_identity,
        'fixed_supports': tuple(tuple((k, v['identity']) for k, v in row.items()) for row in supports),
        'new_whole_source': source_sha, 'new_terminal_source': terminal_source_sha, 'eta': 4, 'law_inverse_temperature': 1,
        'selector_incremental_normative_tariff': 0,
        'original_whole_T_emit_and_all_GC_fees_unchanged': True}
    return tuple(C.value_identity('text-law.definition.' + name, source) for name in C.COLUMNS)


def provider(supports, scores, defined, source_sha, retain):
    def terminal(row, key, node):
        if row not in (0, 1) or key not in C.KEYS:
            raise ValueError('This original ordered N2 node')
        return law.terminal(node, supports[row][key], scores[row][key], defined, source_sha, retain=retain)
    return terminal


def run(base, owner, control, kernel, public, price, adapter, client, forward_values, shared_weight,
        *, paired, source_sha, terminal_source_sha, capture, store, bank, target_exports):
    C.sha(source_sha, 'New complete source identity')
    C.sha(terminal_source_sha, 'Exact new terminal source')
    if bank.main is not store or capture.store is not store or bank.identity != store.run_identity:
        raise ValueError('One admitted main graph and its exact independent lane bank')
    if (native._CLIENTS.get(adapter) is not client or client.sequence != 1 or client.contexts
            or client.failed or client.closed):
        raise ValueError('Exactly one fresh native HELLO session; no reused handles')
    retain = capture.snapshot
    if tuple(x['packet_identity'] for x in forward_values) != tuple(p.identity for p in public['packets']):
        raise ValueError('Both actual F values at the original ordered input pair')
    frozen = saved_checkpoint.frozen_words(base, kernel)
    original_parameters, parameter_receipt = invariant.original_parameters(owner, control, retain=retain)
    targets = Targets(paired, public, owner.source_manifest_sha256,
        source_sha=source_sha, run_identity=store.run_identity, retain=retain)
    original_exports = targets.exports
    if type(target_exports) is not dict or set(target_exports) != set(original_exports):
        raise ValueError('Exactly three already exposed original exports')
    for name, old in original_exports.items():
        item = target_exports[name]
        if type(item) is not dict or set(item) != {'path', 'bytes', 'sha256'} or any(item[k] != old[k] for k in ('bytes', 'sha256')):
            raise ValueError('Old exposed export bodies are immutable; only paths may relocate')
    C.keep(retain, 'ascii94.exposed_export_relocation', {'original': original_exports,
        'actual_locations': target_exports, 'body_reads_here': 0})
    targets.exports = dict(target_exports)
    C.keep(retain, 'ascii94.fixed_profile', {'profile': R.PROFILE, 'source_manifest_sha256': source_sha,
        'new_source': source_sha, 'terminal_source': terminal_source_sha, 'same_point_source': R.SAME_POINT_SOURCE,
        'fixed_base23_kernel': frozen, 'original_parameter_receipt': parameter_receipt,
        'two_actual_F_receipts': tuple(x['receipt'] for x in forward_values), 'shared_W': shared_weight,
        'trainable_family': 'only T_bias[0,0:94]', 'step': 1/16, 'box': (-4, 4),
        'frozen_gains': C.GAINS, 'frozen_flow_duration': C.DURATION,
        'fixed_price_map_not_hardware_metering': True,
        'incremental_full94_selector_normative_price': 0,
        'actual_candidate_and_emit_costs_not_scaled_by_law_probability': True,
        'offline_enumeration': True, 'deployment_sampler_implemented': False,
        'new_holdout_or_global_first_run_claim': False})
    objectives = []; snapshots = None; supports = None; declared = None
    candidate = None; proposal = None; invariant_receipts = []
    for endpoint in R.ENDPOINTS:
        current_owner, current_control = (owner, control) if endpoint == 'before' else (candidate['actuator'], candidate['critic'])
        rows = []; tape = None; primary = None
        try:
            for i in range(2):
                capture.set_phase(endpoint + '_generate_row' + str(i), public['packets'][i].identity)
                row = gc_forward.generate_row(base, current_owner, current_control, forward_values[i]['embedding'],
                    public['packets'][i], kernel, price, gains=C.GAINS,
                    retain=retain, keep_live=(endpoint == 'before'))
                C.same(row['root'].input_tape.embedding, forward_values[i]['embedding'], 'Fixed actual F input')
                C.same(row['root'].initial_tape.embedding, forward_values[i]['embedding'], 'Fixed actual F direct initial input')
                rows.append(row)
            rows = tuple(rows)
            C.keep(retain, 'ascii94.generated_endpoint', {'endpoint': endpoint,
                'row_identities': tuple(r['identity'] for r in rows),
                'owner_identity': current_owner.identity, 'critic_identity': current_control.identity})
            sealed = codec.emit_and_seal(rows, endpoint=endpoint, public=public, supports=supports,
                source_sha=source_sha, capture=capture, bank=bank)
            if endpoint == 'before': supports = sealed['supports']
            released = targets.release(sealed)
            scores = codec.score(rows, sealed, released, capture=capture, bank=bank)
            now = tuple(invariant.row_snapshot(row, supports[i], sealed['emitted'][i], scores[i],
                        endpoint=endpoint, row_index=i, retain=retain) for i, row in enumerate(rows))
            if endpoint == 'before': snapshots = now
            else:
                for old, new in zip(snapshots, now):
                    invariant_receipts.append(invariant.compare_rows(old, new, retain=retain))
            current_definitions = definitions(released['value']['target_law_identity'], supports, source_sha, terminal_source_sha)
            if declared is None: declared = current_definitions
            elif current_definitions != declared: raise ValueError('No change of objective or support after seeing trial')
            capture.set_phase(endpoint + '_objective')
            tape = gc_objective.evaluate(base, current_owner, current_control, rows, adapter,
                provider(supports, scores, declared, terminal_source_sha, retain),
                definitions=declared, provider_source=terminal_source_sha,
                retain=retain, keep_live=(endpoint == 'before'))
            value = {'endpoint': endpoint, 'graph_identity': tape.identity, 'definitions': declared,
                'columns': C.COLUMNS, 'values': tuple(float(x['value']) for x in tape.columns),
                'row_identities': tuple(x['identity'] for x in rows),
                'owner_identity': current_owner.identity, 'critic_identity': current_control.identity,
                'generation_identity': sealed['identity'], 'generation_receipt': sealed['receipt'],
                'target_release_receipt': released['receipt'],
                'J': 'new output-law terminal CE, original raw-log GC/C0 recursion and fee positions',
                'H': 'new law and existing normalized event/action/context gross modal CE',
                'offline_enumeration_not_deployment': True, 'whole_IEEE_gradient_claim': False}
            ack = C.keep(retain, 'ascii94.actual_objective', value)
            objectives.append(dict(value, receipt=ack))
            if endpoint == 'before':
                capture.set_phase('center_reverse')
                reverse = gc_reverse.consume(tape, retain=retain, set_phase=capture.set_phase)
                tape = None
                capture.set_phase('one_bias_proposal')
                proposal = bias_proposal.propose(base, owner, control, reverse,
                    source_sha=R.LAW_PROPOSAL_SOURCE, retain=retain)
                candidate = proposal['candidate']
                C.keep(retain, 'ascii94.same_point_reverse_to_proposal', {
                    'objective_receipt': ack, 'original_J_column': reverse['columns'][0]['receipt'],
                    'parameter_order': reverse['parameter_order'],
                    'matrix_shape': tuple(reverse['parameter_matrix'].shape),
                    'proposal_dot': proposal['exact_word_proxy_dot'],
                    'new_endpoint_required_even_if_proxy_fails': True})
                del reverse
            else:
                gc_objective.finish(tape); tape = None
            saved_checkpoint.require_frozen(base, kernel, frozen)
            invariant_receipts.append(invariant.parameters_unchanged_except_slot0(
                original_parameters, current_owner, current_control, retain=retain))
        except BaseException as exc:
            primary = exc
            C.failure(retain, 'ascii94.endpoint_failed_prefix', exc, {'endpoint': endpoint,
                'completed_row_identities': tuple(r['identity'] for r in rows),
                'completed_objectives': tuple(objectives), 'target_cache': targets.record(),
                'complete_lane_prefix': bank.record(),
                'no_forward_or_native_retry': True})
            raise
        finally:
            if tape is not None: gc_objective.finish(tape, primary=primary)
            for row in rows:
                for br in row['branches'].values():
                    try: br['primitive'].release()
                    except BaseException as exc:
                        if primary is None: raise
                        primary.add_note('Final actual child release: ' + repr(exc))
    capture.set_phase('comparison')
    if bank.active is not None or len(bank.finished) != 72:
        raise ValueError('All 36 generation and 36 score lanes before any endpoint decision')
    target_record = targets.record()
    if target_record['failed'] or target_record['returns'] != 2 or target_record['full_export_body_reads'] != 3:
        raise ValueError('Two new seals and one exact three-body old-export read')
    compared, compare_receipt = invariant.acceptance(objectives[0], objectives[1], proposal, retain=retain)
    selected_owner, selected_control = (candidate['actuator'], candidate['critic']) if compared['accepted_local'] else (owner, control)
    selected_receipt = C.keep(retain, 'ascii94.complete_selected_owner_words', {
        'parameters': proposals.arrays(selected_owner, selected_control), 'owner_identity': selected_owner.identity,
        'critic_identity': selected_control.identity, 'comparison_receipt': compare_receipt,
        'local_selection_only_external_adoption': False})
    result = {'schema': R.PROFILE, 'passed': True, 'source_manifest_sha256': source_sha,
        'run_identity': store.run_identity, 'objectives': tuple(objectives),
        'comparison': compared, 'comparison_receipt': compare_receipt,
        'invariant_receipts': tuple(invariant_receipts), 'target_cache': target_record,
        'selected_owner_identity': selected_owner.identity, 'selected_critic_identity': selected_control.identity,
        'selected_word_receipt': selected_receipt, 'shared_projection': shared_weight,
        'complete_lane_record': bank.record(),
        'attempted_bias_proposals': 1, 'new_N2_forwards': 2,
        'logical_codec_bundles': 3384, 'logical_payload_references': 13536,
        'actual_payload_serializations': 3492, 'original_complete_hard_calls': 36,
        'foundation_encoder_updates': 0, 'new_F_or_R_calls': 0,
        'full_hard_generator_derivative_or_global_optimum_claim': False,
        'outer_normal_and_archive_admission_here': False}
    C.keep(retain, 'ascii94.complete_experiment_return', result)
    return result
