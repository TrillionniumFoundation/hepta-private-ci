"""Actual full94 node enumeration, complete lanes, then one endpoint seal.

Concrete library entry for a newly admitted outer. It neither loads targets
nor grants admission to an old 72/144/192-payload profile.
"""
import gc_contract as C
import gc_forward
from tl_readback_pages import publish
import ascii94_media as media
import ascii94_ledgers as ledgers


def emit_and_seal(rows, *, endpoint, public, supports, source_sha, capture, bank):
    if (endpoint not in ('before', 'after') or type(rows) is not tuple or len(rows) != 2
            or tuple(r['packet'].identity for r in rows) != tuple(p.identity for p in public['packets'])
            or (endpoint == 'before') != (supports is None)
            or capture.store is not bank.main):
        raise ValueError('Actual matched N2 and one baseline support selection')
    if supports is not None and (type(supports) is not tuple or len(supports) != 2
                                 or any(tuple(r) != C.KEYS for r in supports)):
        raise ValueError('All eighteen fixed input-only support records')
    emitted = []; fixed_rows = []; entries = []; originals = []; ledger_refs = []
    for row_number, row in enumerate(rows):
        gc_forward.validate_row(row)
        local = {}; fixed = {}
        for node_number, key in enumerate(C.KEYS):
            view = gc_forward.terminal_view(row['nodes'][key])
            lane = bank.begin(endpoint, row_number, node_number, 'generate', row['packet'].identity)
            rec = ledgers.generation(lane.retain)
            support = (media.freeze_support(row['packet'], view, retain=lane.snapshot)
                       if supports is None else supports[row_number][key])
            family = media.emit_family(row['packet'], view, support, recorder=rec, retain=lane.snapshot)
            original = ledgers.complete(rec, 'generate')
            la = C.keep(lane.snapshot, 'ascii94.complete_node_generation_ledger', original)
            complete = bank.complete(lane)
            value = family['value']
            if value['logical_bundles'] != 94 or value['logical_payload_references'] != 376:
                raise ValueError('Complete full-family return')
            entries.append({'row': row_number, 'key': key, 'node_index': node_number,
                'packet_identity': row['packet'].identity, 'row_identity': row['identity'],
                'node_identity': view['identity'], 'owner_identity': row['owner'].identity,
                'support_identity': support['identity'], 'family_identity': value['identity'],
                'complete_family_receipt': family['receipt'], 'closed_lane': complete})
            originals.append(original); ledger_refs.append(la)
            local[key] = family; fixed[key] = support
            del rec, lane
        emitted.append(local); fixed_rows.append(fixed)
        gc_forward.validate_row(row)
    completed_lanes = bank.endpoint(endpoint, 'generate')
    summary = ledgers.aggregate(tuple(originals), 'generate')
    capture.set_phase(endpoint + '_closed')
    C.keep(capture.snapshot, 'ascii94.complete_generation_ledgers', {
        'summary': summary, 'original_ledger_receipts': tuple(ledger_refs),
        'all_complete_closed_lanes': completed_lanes})
    original_readback = bank.main.readback_all()
    main_readback = publish(original_readback, endpoint=endpoint, capture=capture, store=bank.main)
    value = {'schema': media.GENERATION_SCHEMA, 'endpoint': endpoint,
        'source_manifest_sha256': source_sha, 'run_identity': bank.identity,
        'cohort_identity': public['cohort_identity'],
        'observation_identities': tuple(p.identity for p in public['packets']),
        'owner_identity': rows[0]['owner'].identity, 'critic_identity': rows[0]['control'].identity,
        'row_identities': tuple(r['identity'] for r in rows), 'families': tuple(entries),
        'family_count': 18, 'bundles': 1692, 'payload_references': 6768,
        'actual_serializer_calls': 1746, 'actual_text_payloads': 1692,
        'actual_numeric_payloads': 54, 'main_readback_receipt': main_readback,
        'full_typed_readback_passed': True, 'target_access_during_generation': 0,
        'previously_read_export_bodies': 0 if endpoint == 'before' else 3,
        'old_generation_gate_claimed': False, 'deployment_sampler_implemented': False}
    identity = C.value_identity('ascii94.complete-endpoint-generation', value)
    receipt = C.keep(capture.snapshot, 'ascii94.complete_generation_seal', {'identity': identity, 'value': value})
    return {'identity': identity, 'value': value, 'receipt': receipt,
            'emitted': tuple(emitted), 'supports': tuple(fixed_rows)}


def score(rows, sealed, release, *, capture, bank):
    endpoint = sealed['value']['endpoint']; result = []; originals = []; refs = []
    target = release['value']
    if (release['generation_identity'] != sealed['identity'] or len(target['targets']) != 2
            or tuple(target['observation_identities']) != sealed['value']['observation_identities']):
        raise ValueError('Same actual whole endpoint and original ordered target law')
    generation = dict(sealed['value'], identity=sealed['identity'], receipt=sealed['receipt'])
    for row_number, row in enumerate(rows):
        local = {}; gc_forward.validate_row(row)
        for node_number, key in enumerate(C.KEYS):
            lane = bank.begin(endpoint, row_number, node_number, 'score', row['packet'].identity)
            rec = ledgers.scoring(lane.retain)
            local[key] = media.score_family(row['packet'], gc_forward.terminal_view(row['nodes'][key]),
                sealed['emitted'][row_number][key], target['targets'][row_number],
                generation, release, recorder=rec, retain=lane.snapshot)
            original = ledgers.complete(rec, 'score')
            refs.append(C.keep(lane.snapshot, 'ascii94.complete_node_scoring_ledger', original))
            complete = bank.complete(lane)
            local[key]['closed_scoring_lane'] = complete
            originals.append(original)
            del rec, lane
        result.append(local); gc_forward.validate_row(row)
    capture.set_phase(endpoint + '_hard_complete')
    C.keep(capture.snapshot, 'ascii94.complete_scoring_ledgers', {
        'summary': ledgers.aggregate(tuple(originals), 'score'),
        'original_ledger_receipts': tuple(refs), 'closed_lanes': bank.endpoint(endpoint, 'score'),
        'new_exact_text_table_calls': 18, 'new_exact_joint_table_calls': 18,
        'original_complete_reward_calls': 18, 'old_94_reward_calls_fabricated': False})
    return tuple(result)
