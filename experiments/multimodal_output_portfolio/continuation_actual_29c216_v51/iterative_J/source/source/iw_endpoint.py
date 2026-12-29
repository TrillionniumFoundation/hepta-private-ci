"""One actual two-row graph, 72 payload seal, original rewards and utility.

Every endpoint owns a new native session and a separate complete retention
scope. Current graphs consume the unchanged five-column reverse exactly once;
trial graphs have no reverse. Only the J embedding seeds train the shared W.
"""
import struct
import iw_contract as R


def words(values): return tuple(struct.pack('<d', float(x)).hex() for x in values)


def run(inputs, baseline, projection, *, live, source_sha, capture, budget, np,
        expected_words=None, expected_outputs=None):
    import gc_contract as C
    import gc_forward, gc_objective, gc_reverse
    import qvi_batch as q
    import ndu_weighted_driver as driver
    import modal_native_adapter as native
    import gh_terminal
    from gh_targets import Targets
    from native_c0_client import NativeClient
    from iw_inputs import unchanged
    from iw_projection import embeddings
    import iw_codec as codec
    retain = capture.snapshot; store = capture.store
    base, owner, control, kernel = (inputs[k] for k in ('base', 'owner', 'control', 'kernel'))
    public = inputs['public']; packets = public['packets']
    current_embeddings = embeddings(projection, packets, np=np)
    target = Targets(inputs['paired'], public, owner.source_manifest_sha256,
        source_sha=source_sha, run_identity=store.run_identity, retain=retain)
    if (set(inputs['exports']) != set(target.exports) or any(
            {k: inputs['exports'][name][k] for k in ('bytes', 'sha256')} !=
            {k: target.exports[name][k] for k in ('bytes', 'sha256')} for name in target.exports)):
        raise ValueError('Relocated old exposed export identities, never new targets')
    C.keep(retain, 'iw.target_locations', {'original': target.exports, 'actual': inputs['exports'], 'body_reads_here': 0})
    target.exports = dict(inputs['exports'])
    rows = []; tape = None; client = None; primary = None
    try:
        for row, packet in enumerate(packets):
            capture.set_phase('current_row%d' % row if live else 'trial_row%d' % row, packet.identity)
            C.keep(retain, 'iw.actual_embedding', {'ticket': projection.tickets[row], 'embedding': current_embeddings[row]})
            made = gc_forward.generate_row(base, owner, control, current_embeddings[row], packet, kernel,
                inputs['price'], gains=C.GAINS, retain=retain, keep_live=live)
            C.same(made['root'].input_tape.embedding, current_embeddings[row], 'Actual current W input fusion')
            C.same(made['root'].initial_tape.embedding, current_embeddings[row], 'Actual current W initial-state path')
            if C.value_identity('iw.fixed-fees', made['fees']) != C.value_identity('iw.fixed-fees', baseline['fees'][row]):
                raise ValueError('Identical fixed tariff rows and fee positions')
            rows.append(made)
        rows = tuple(rows)
        C.keep(retain, 'gh.generated_endpoint', {'endpoint': 'before', 'owner_identity': owner.identity,
            'critic_identity': control.identity, 'row_identities': tuple(r['identity'] for r in rows),
            'new_profile': R.PROFILE, 'independent_endpoint_scope': projection.context,
            'library_first_release_before_label_is_not_a_prior_experiment_claim': True})
        sealed = codec.emit_and_seal(rows, endpoint='before', public=public,
            source_sha=source_sha, capture=capture, store=store)
        released = target.release(sealed)
        if released['value']['target_law_identity'] != baseline['point']['objective']['target_law_identity']:
            raise ValueError('Original exact exposed development target law')
        scored = codec.score(rows, sealed, released, capture=capture)
        definitions = gh_terminal.definitions('cached-W-hard-endpoint', inputs['provider_source'],
                                             released['value']['target_law_identity'])
        provider = gh_terminal.hard_provider(scored, definitions, inputs['provider_source'], retain)
        capture.set_phase('current_objective' if live else 'trial_objective')
        # NativeClient's own constructor closes its partial worker on any
        # post-spawn/HELLO retention failure. Completed instances register here.
        budget.check()
        if len(budget.clients) >= 4: raise ValueError('At most four fresh endpoint native sessions')
        client = NativeClient(inputs['native_binding'], retain=capture.native, before_compute=capture.gate)
        budget.clients.append(client)
        adapter = native.ModalNativeAdapter(q, driver, client)
        tape = gc_objective.evaluate(base, owner, control, rows, adapter, provider,
            definitions=definitions, provider_source=inputs['provider_source'], retain=retain, keep_live=live)
        values = tuple(float(x['value']) for x in tape.columns)
        output_bindings = tuple({k: entry[k] for k in ('row', 'key', 'output_identity', 'payload_pins')}
                                for entry in sealed['value']['entries'])
        if live:
            if expected_words is None or words(values) != tuple(expected_words):
                raise ValueError('Fresh current N2 must reproduce all five last-accepted scalar words before any reverse')
            if expected_outputs is not None:
                from iw_origin import canonical
                if canonical(output_bindings) != canonical(expected_outputs):
                    raise ValueError('Second current graph must reproduce the preceding accepted complete outputs')
        result = {'schema': 'ndu.iterative-shared-W.actual-endpoint.v1',
            'context': projection.context, 'values': values, 'value_words': words(values),
            'graph_identity': tape.identity, 'actual_columns': tape.columns,
            'row_identities': tuple(r['identity'] for r in rows), 'definitions': definitions,
            'generation_identity': sealed['identity'], 'generation_receipt': sealed['receipt'],
            'target_release_receipt': released['receipt'], 'target_law_identity': released['value']['target_law_identity'],
            'target_value_digest': target.value_digest, 'state_dependent_fixed_psi_recomputed': True,
            'complete_output_bindings': output_bindings,
            'previous_accepted_all_five_words_matched': live,
            'previous_new_trial_full_outputs_matched': bool(live and expected_outputs is not None),
            'frozen_external_eta': 4.0, 'fixed_fee_positions_not_hardware_metering': True,
            'hard_codec_gradient_claimed': False, 'fresh_native_session': True}
        objective_ack = C.keep(retain, 'iw.complete_actual_objective', result)
        reverse = None
        if live:
            reverse = gc_reverse.consume(tape, retain=retain, set_phase=capture.set_phase)
            tape = None  # consume already released the exact same active contexts.
            if (reverse['native_VJP'] != 8 or reverse['active_tapes_consumed_once'] != 16
                    or reverse['columns'][0]['value']['value'] != values[0]):
                raise ValueError('Unchanged complete same-point reverse')
        else:
            gc_objective.finish(tape); tape = None
        capture.set_phase('current_native_close' if live else 'trial_native_close')
        client.close()
        expected_commands = 18 if live else 10
        if client.failed or not client.closed or client.sequence != expected_commands or len(client.contexts) != 8:
            raise ValueError('One exact new native lifecycle, no old handles')
        unchanged(inputs)
        target_record = target.record()
        if target_record['returns'] != 1 or target_record['failed'] or target_record['full_export_body_reads'] != 3:
            raise ValueError('One new 72-payload seal followed by three original export reads')
        result['target_cache'] = target_record
        result['actual_counts'] = capture.require_counts(R.endpoint_counts(live))
        result['actual_objective_receipt'] = objective_ack
        result['native_commands'] = expected_commands
        result['native_complete'] = True
        ack = C.keep(retain, 'iw.complete_endpoint_return', result)
        return {'value': result, 'receipt': ack, 'rows': rows, 'reverse': reverse}
    except BaseException as exc:
        primary = exc
        C.failure(retain, 'iw.endpoint.failed_prefix', exc, {'context': projection.context,
            'complete_rows': tuple(r['identity'] for r in rows), 'target_cache': target.record()})
        raise
    finally:
        if tape is not None:
            try: gc_objective.finish(tape, primary=primary)
            except BaseException as exc:
                if primary is None: raise
                primary.add_note('Endpoint tape release: ' + repr(exc))
        for row in rows:
            for branch in row['branches'].values():
                try: branch['primitive'].release()
                except BaseException as exc:
                    if primary is None: raise
                    primary.add_note('Endpoint active release: ' + repr(exc))
        if client is not None and not client.closed:
            try: client.abort()
            except BaseException as exc:
                if primary is None: raise
                primary.add_note('Endpoint native abort: ' + repr(exc))
