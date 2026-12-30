"""One fixed-W dual-sealed ordinary/dynamic endpoint and finite-class comparison."""
import gc_contract as G
import gc_capture
import iw_projection
import ow_endpoint
import ds_contract as C
import ds_generate
import ds_codec
import ds_value
import ds_witness


def run(inputs, baseline, projection, *, source_sha, capture, store, writer, adapter, client, targets):
    rows = []
    primary = None
    dynamic_capture = gc_capture.Capture(store)
    embeddings = iw_projection.embeddings(projection, inputs['public']['packets'], np=inputs['np'])
    try:
        for row, packet in enumerate(inputs['public']['packets']):
            dynamic_capture.set_phase(C.row_phase('current', row, 'input'), packet.identity)
            G.keep(dynamic_capture.snapshot, 'ds.actual_embedding', {'endpoint': 'current', 'row': row,
                   'ticket': projection.tickets[row], 'embedding': embeddings[row]})
            item = ds_generate.generate(inputs['base'], inputs['owner'], inputs['kernel'], embeddings[row],
                packet, inputs['price'], row=row, W_bytes=projection.raw,
                retain=dynamic_capture.snapshot, gate=dynamic_capture.gate,
                set_phase=dynamic_capture.set_phase, writer=writer)
            rows.append(item)
        rows = tuple(rows)
        seal = ds_codec.emit_and_seal(rows, endpoint='current', head_owner=baseline['fixed_head'],
            source_sha=source_sha, capture=dynamic_capture, store=store, writer=writer)
        fence = ds_codec.DynamicTargetFence(targets, seal, store, dynamic_capture.snapshot, 'current')
        ordinary = ow_endpoint.run(inputs, baseline, projection, endpoint='current', source_sha=source_sha,
            capture=capture, store=store, writer=writer, adapter=adapter, client=client, targets=fence)
        for dynamic, old in zip(rows, ordinary['rows']):
            for name in C.STATE_NAMES:
                G.same(getattr(dynamic.root.state, name), getattr(old['root'].state, name),
                       'Independent dynamic/ordinary common physical words')
            for name in ('raws', 'outputs'):
                for mode in range(4):
                    G.same(dynamic.origin_parent[name][mode], old['parent'][name][mode],
                           'Independent same-W persistent common output words')
            G.same(dynamic.root.encoded, old['root'].encoded, 'Same actual input and initial numerical path')
        hard = ds_codec.score(rows, seal, fence, capture=dynamic_capture, writer=writer)
        values = ds_value.evaluate(rows, hard, embeddings, dynamic_capture.snapshot, dynamic_capture.gate)
        witness = ds_witness.inspect(rows, values, dynamic_capture.snapshot, dynamic_capture.gate)
        record = {'schema': C.PROFILE + '.complete-dual-endpoint', 'endpoint': 'current',
            'W': projection.context['W'], 'ordinary_receipt': ordinary['receipt'],
            'dynamic_value_receipt': values['receipt'], 'dynamic_seal_receipt': seal['receipt'],
            'finite_qualification_receipt': witness['receipt'],
            'original_target_release_receipt': fence.returned['receipt'],
            'ordinary_J_distinct_from_explicit_static_outer_request_risk': True,
            'dynamic_counts': tuple(row.generation_index['counts'] for row in rows),
            'dynamic_returned_categories': dict(dynamic_capture.returned),
            'dynamic_durable_categories': dict(dynamic_capture.durable),
            'fixed_W_and_head': True, 'joint_reverse_calls': 0, 'weight_proposals': 0,
            'own_policy_tables_separate_from_optimal_envelopes': True,
            'comparison_classes_share_one_complete_graph_and_one_target_release': True}
        receipt = G.keep(dynamic_capture.snapshot, 'ds.complete_dual_endpoint', record)
        return {'ordinary': ordinary, 'values': values, 'witness': witness, 'rows': rows,
                'seal': seal, 'capture': dynamic_capture, 'value': record, 'receipt': receipt}
    except BaseException as error:
        primary = error
        G.failure(dynamic_capture.snapshot, 'ds.endpoint_failed_prefix', error, {
            'complete_dynamic_rows': tuple(r.index_receipt for r in rows if hasattr(r, 'index_receipt')),
            'no_retry': True, 'ordinary_target_release_not_replayed': True})
        raise
    finally:
        cleanup = []
        for row in rows:
            try:
                row.close()
            except BaseException as error:
                cleanup.append(repr(error))
        if cleanup:
            if primary is not None:
                primary.add_note('Dynamic row closure: ' + repr(cleanup))
            else:
                raise ValueError('Dynamic row closure: ' + repr(cleanup))
