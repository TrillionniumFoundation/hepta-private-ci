"""Fresh embedding -> one actual GC N2 graph -> five original same-point adjoints.

The actual codecs/rewards supply values. Their changing-output derivative is
not asserted: this profile differentiates with those terminal words fixed.
"""
from pathlib import Path
import eg_contract as R


def make_capture(store):
    import gc_contract as C
    from gh_capture import Capture

    class ObservedCapture(Capture):
        """Observe original returns after their original six-field durable ACK."""
        def __init__(self):
            super().__init__(store)
            self.common = {}

        def snapshot(self, label, value):
            ack = super().snapshot(label, value)
            labels = {'gc.' + c + '.root.' + str(i) + '.complete_return'
                      for c in R.COLUMNS for i in range(2)}
            if label in labels:
                if label in self.common: raise ValueError('No repeated same-point root reverse')
                self.common[label] = {'value': value, 'ack': dict(ack),
                    'value_identity': C.value_identity('encoder-GC-original-common', value)}
            return ack
    return ObservedCapture()


def bind_columns(rows, forward_values, reverse, capture, *, source_sha, base, owner):
    import gc_contract as C
    from ep_boundary import reference_from_ack, bind_common_cotangent, decode_seed
    expected = {'gc.' + c + '.root.' + str(i) + '.complete_return'
                for c in R.COLUMNS for i in range(2)}
    if set(capture.common) != expected or tuple(x['value']['column'] for x in reverse['columns']) != R.COLUMNS:
        raise ValueError('All ten original common returns from one five-column consume')
    out = []
    for c, name in enumerate(R.COLUMNS):
        total = reverse['columns'][c]
        for i, row in enumerate(rows):
            label = 'gc.' + name + '.root.' + str(i) + '.complete_return'
            old = capture.common[label]; value = old['value']; ack = old['ack']
            if (ack != total['value']['row_returns'][i] or ack['phase_id'] != 'center_reverse'
                    or ack['run_identity'] != capture.store.run_identity
                    or value['column'] != name or value['row_identity'] != row['identity']
                    or C.value_identity('encoder-GC-original-common', value) != old['value_identity']):
                raise ValueError('Original reverse ACK, row and unchanged full return must join')
            C.same(value['embedding'], total['value']['embedding'][i], 'Full global-objective row cotangent')
            ref = reference_from_ack(source_sha, label, ack)
            capture.set_phase('bind_' + name.lower() + '_row' + str(i), row['packet'].identity)
            ticket = forward_values[i]['value_ticket']
            seed = bind_common_cotangent(ticket, row['packet'], row['root'], value, ref,
                                         base=base, owner=owner, retain=capture.snapshot)
            raw = decode_seed(ticket, seed)
            if raw != value['embedding'].tobytes(order='C'):
                raise ValueError('No copied historical seed or row posterior rescaling')
            item = {'row': i, 'column': name, 'row_identity': row['identity'],
                'global_column_value': total['value']['value'], 'global_column_receipt': total['receipt'],
                'original_common_reverse_reference': ref, 'cotangent_ticket': seed,
                'forward_value_ticket': ticket,
                'forward_store': forward_values[i]['forward_store'],
                'forward_report': forward_values[i]['forward_report'],
                'forward_journal': forward_values[i]['forward_journal'],
                'terminal_semantics': R.SEMANTICS, 'new_IEEE_or_hard_codec_derivative_claim': False}
            receipt = C.keep(capture.snapshot, 'encoder_gc.bound_row_column', item)
            out.append(dict(item, receipt=receipt))
    return tuple(out)


def run_point(base, owner, control, kernel, public, price, adapter, client,
              forward_values, shared_weight, *, paired, source_sha, provider_source,
              capture, store, target_exports):
    import gc_contract as C
    import gc_forward, gc_objective, gc_reverse
    import gh_codec, gh_terminal
    from gh_targets import Targets
    import saved_checkpoint
    import modal_native_adapter as native
    import modal_proposals as proposals
    if (len(forward_values) != 2 or tuple(x['packet_identity'] for x in forward_values) != R.PACKETS
            or tuple(p.identity for p in public['packets']) != R.PACKETS):
        raise ValueError('Both original rows must receive their own fresh F embedding')
    if (native._CLIENTS.get(adapter) is not client or client.sequence != 1 or client.contexts
            or client.failed or client.closed):
        raise ValueError('One genuinely fresh original HELLO session; no handle reset or replay')
    retain = capture.snapshot; rows = []; tape = None; primary = None
    frozen = saved_checkpoint.frozen_words(base, kernel)
    learned = C.value_identity('encoder-GC-fixed-owner', proposals.arrays(owner, control))
    targets = Targets(paired, public, owner.source_manifest_sha256,
        source_sha=source_sha, run_identity=store.run_identity, retain=retain)
    original_exports = targets.exports
    if type(target_exports) is not dict or set(target_exports) != set(original_exports):
        raise ValueError('Exactly the three previously exposed target/terminal/reader exports')
    for name, old in original_exports.items():
        new = target_exports[name]
        if (type(new) is not dict or set(new) != {'path', 'bytes', 'sha256'}
                or any(new[k] != old[k] for k in ('bytes', 'sha256'))):
            raise ValueError('Only paths may change for old exposed exports')
    C.keep(retain, 'encoder_gc.exposed_export_relocation', {'original': original_exports,
        'actual_locations': target_exports, 'export_body_reads_here': 0})
    targets.exports = dict(target_exports)
    C.keep(retain, 'encoder_gc.fixed_profile', {'profile': R.PROFILE, 'source_manifest_sha256': source_sha,
        'two_forward_values': tuple(x['receipt'] for x in forward_values), 'shared_weight': shared_weight,
        'checkpoint_owner': owner.identity, 'control_owner': control.identity,
        'fixed_old23_kernel': frozen, 'fixed_learned_parameter_identity': learned,
        'terminal_semantics': R.SEMANTICS, 'new_N2_forwards': 1, 'optimizer_steps': 0,
        'original_GH_two_endpoint_experiment_claimed': False, 'new_unseen_or_holdout_claim': False,
        'fixed_price_map_not_hardware_metering': True, 'gain': C.GAINS, 'duration': C.DURATION})
    try:
        for i in range(2):
            capture.set_phase('fresh_f_row' + str(i), public['packets'][i].identity)
            row = gc_forward.generate_row(base, owner, control, forward_values[i]['embedding'],
                public['packets'][i], kernel, price, gains=C.GAINS, retain=retain, keep_live=True)
            C.same(row['root'].input_tape.embedding, forward_values[i]['embedding'], 'This new F in input tape')
            C.same(row['root'].initial_tape.embedding, forward_values[i]['embedding'], 'This new F in direct initial path')
            rows.append(row)
        rows = tuple(rows)
        C.keep(retain, 'gh.generated_endpoint', {'endpoint': 'before', 'owner_identity': owner.identity,
            'critic_identity': control.identity, 'row_identities': tuple(x['identity'] for x in rows),
            'new_profile': R.PROFILE, 'single_prefix_not_old_two_endpoint_completion': True})
        # Reuse the exact old helper's first valid 72-payload gate. It is not
        # reported as completion of the old two-endpoint GH experiment.
        sealed = gh_codec.emit_and_seal(rows, endpoint='before', public=public,
            source_sha=source_sha, capture=capture, store=store)
        released = targets.release(sealed)
        scores = gh_codec.score(rows, sealed, released, capture=capture)
        definitions = gh_terminal.definitions('fresh-F-hard-conditional', provider_source,
                                              released['value']['target_law_identity'])
        provider = gh_terminal.hard_provider(scores, definitions, provider_source, retain)
        capture.set_phase('fresh_f_objective')
        tape = gc_objective.evaluate(base, owner, control, rows, adapter, provider,
            definitions=definitions, provider_source=provider_source, retain=retain, keep_live=True)
        values = tuple(float(c['value']) for c in tape.columns)
        objective = {'graph_identity': tape.identity, 'columns': R.COLUMNS, 'values': values,
            'definitions': definitions, 'generation_identity': sealed['identity'],
            'generation_receipt': sealed['receipt'], 'target_release_receipt': released['receipt'],
            'target_law_identity': released['value']['target_law_identity'],
            'row_identities': tuple(x['identity'] for x in rows),
            'J': 'original GC raw-log action/context CE, native C0 and original fee positions',
            'H': 'original GC normalized event/action/context CE of actual per-modality gross hard values',
            'terminal_values_recomputed_at_this_new_F': True,
            'terminal_words_held_fixed_for_adjoint': True, 'whole_IEEE_gradient_claim': False}
        objective_ack = C.keep(retain, 'encoder_gc.actual_same_point_objective', objective)
        capture.set_phase('center_reverse')
        reverse = gc_reverse.consume(tape, retain=retain, set_phase=capture.set_phase)
        tape = None
        tickets = bind_columns(rows, forward_values, reverse, capture,
                              source_sha=source_sha, base=base, owner=owner)
        saved_checkpoint.require_frozen(base, kernel, frozen)
        if C.value_identity('encoder-GC-fixed-owner', proposals.arrays(owner, control)) != learned:
            raise ValueError('No old, generator, drive or actor parameter update')
        tr = targets.record()
        if tr['returns'] != 1 or tr['failed'] or tr['full_export_body_reads'] != 3:
            raise ValueError('One valid new seal, then exactly the old three exposed export bodies')
        capture.set_phase('same_point_complete')
        result = {'schema': R.PROFILE, 'passed': True, 'source_manifest_sha256': source_sha,
            'run_identity': store.run_identity, 'objective': objective, 'objective_receipt': objective_ack,
            'shared_projection': shared_weight, 'row_column_tickets': tickets,
            'existing_parameter_matrix_shape': tuple(reverse['parameter_matrix'].shape),
            'existing_parameter_order': reverse['parameter_order'],
            'existing_parameter_column_receipts': tuple(x['receipt'] for x in reverse['columns']),
            'target_cache': tr, 'actual_native_contexts': 8, 'actual_native_VJP_calls': 8,
            'new_encoder_or_replay_calls_here': 0, 'new_model_updates': 0,
            'mathematical_scope': R.SEMANTICS, 'outer_normal_and_archive_admission_here': False}
        C.keep(retain, 'encoder_gc.complete_same_point_return', result)
        return result
    except BaseException as exc:
        primary = exc
        C.failure(retain, 'encoder_gc.same_point_failed_prefix', exc,
            {'completed_rows': tuple(x['identity'] for x in rows), 'target_cache': targets.record(),
             'live_graph_retry_allowed': False})
        raise
    finally:
        if tape is not None: gc_objective.finish(tape, primary=primary)
        for row in rows:
            for branch in row['branches'].values():
                try: branch['primitive'].release()
                except BaseException as exc:
                    if primary is None: raise
                    primary.add_note('Final real active release: ' + repr(exc))
