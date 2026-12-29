"""New fixed-tower forward values at a new W; never original F tickets.

All eight per-token Linear calls and eight pools are newly executed. Original
tower outputs are full typed values, not deserialized autograd graphs.
"""
from hashlib import sha256
import math
from pathlib import Path
import struct
import sw_contract as R
from sw_sources import canonical, pin


def originals(point, *, retain, check):
    import gc_contract as C
    from eg_sources import descriptor, parse
    from ep_boundary import validate_ticket
    from ep_readback import complete_readback, words
    rows = sorted((x for x in point['row_column_tickets'] if x['column'] == 'J'),
                  key=lambda x: x['row'])
    if len(rows) != 2: raise ValueError('Both actual F origins from the same N2 point')
    tapes = []; common = None
    for i, row in enumerate(rows):
        check(); raw = descriptor(row['forward_report'], 1 << 20); report = parse(raw)
        origin, tape = complete_readback(Path(row['forward_store']), report,
                                         check=check, stage='forward', export_tape=True)
        ticket = tape['value_ticket']; validate_ticket(ticket)
        if (canonical(ticket) != canonical(row['forward_value_ticket'])
                or ticket['source_manifest_sha256'] != R.PROVIDER_SOURCE
                or ticket['packet_identity'] != R.PACKETS[i]
                or origin['whole_journal'] != row['forward_journal']):
            raise ValueError('The original actual F, not an arbitrary cache or old embedding')
        shape = tuple(tape['parameter']['shape']); weight = words(tape['parameter'], shape)
        if (shape != tuple(point['shared_projection']['shape'])
                or pin(weight) != {k: point['shared_projection'][k] for k in ('bytes', 'sha256')}
                or (common is not None and weight != common)):
            raise ValueError('Both fixed-tower caches share the actual baseline W')
        common = weight
        C.keep(retain, 'sw.cache.original_F_admission', {'row': i, 'report_raw': raw,
            'origin_readback': origin, 'original_ticket': ticket, 'parameter': tape['parameter']})
        # Never join all large modes into one oversized typed logical graph.
        for mode, saved in enumerate(tape['modes']):
            C.keep(retain, 'sw.cache.original_mode', {'row': i, 'mode': mode, 'value': saved})
        tapes.append({'tape': tape, 'origin': origin, 'forward': row})
    return tuple(tapes), common


def _call(calls, role, request, invoke, *, retain, check, torch, np, words):
    import gc_contract as C
    if len(calls) >= 16: raise ValueError('Exactly eight new Linear and eight new pools at most')
    check(); number = len(calls) + 1
    entry = {'id': number, 'role': role, 'attempted': False, 'returned': False}
    calls.append(entry)
    entry['request'] = C.keep(retain, 'sw.cached.' + role + '.request', {
        'id': number, 'value': words.tensor_words(request, torch, np)})
    try:
        check(); entry['attempted'] = True; value = invoke(); entry['returned'] = True
    except BaseException as exc:
        C.failure(retain, 'sw.cached.' + role + '.failure', exc, {'call': entry})
        raise
    packed = words.tensor_words(value, torch, np)
    entry['return'] = C.keep(retain, 'sw.cached.' + role + '.return', {'id': number, 'value': packed})
    entry['tensor_bytes'] = words.tensor_byte_count(packed)
    cap = 4 << 20 if role == 'linear' else 65536
    if entry['tensor_bytes'] > cap: raise ValueError('Complete returned tensor retained; fixed cap exceeded')
    return value, entry


def project_pair(point, caches, proposal, *, source_sha, run_identity,
                 retain, check, torch, np, tensor_words_module):
    import gc_contract as C
    from ep_replay import restore
    v = proposal['value']; shape = tuple(v['shape']); raw = v['trial_W_f32le']
    if (v['status'] != 'CANDIDATE' or len(caches) != 2 or pin(raw) != v['trial_W_words']
            or v['point_run_identity'] != point['run_identity']):
        raise ValueError('One different finite proposed W, both original caches')
    parameter = torch.nn.Parameter(torch.from_numpy(
        np.frombuffer(raw, dtype='<f4').reshape(shape).copy()), requires_grad=True)
    calls = []; tickets = []
    for i, cache in enumerate(caches):
        tape = cache['tape']; pairs = []; mode_sources = []
        for mode, saved in enumerate(tape['modes']):
            check()
            if saved['mode'] != mode: raise ValueError('Original four-mode order')
            h = restore(saved['preprojection'], torch, np)
            mask = restore(saved['pool']['mask'], torch, np)
            if (h.ndim != 3 or h.shape[0] != 1 or h.shape[2] != shape[1]
                    or not 1 <= h.shape[1] <= R.MAX_TOKENS
                    or tuple(mask.shape) != (1, h.shape[1], 1)
                    or h.requires_grad or mask.requires_grad):
                raise ValueError('Complete fixed-tower H and mask, independent of changed W')
            def linear():
                with torch.enable_grad():
                    return torch.nn.functional.linear(h, parameter, bias=None)
            hidden, linear_row = _call(calls, 'linear', {
                'row': i, 'mode': mode, 'preprojection': h, 'mask': mask,
                'original_F_journal': cache['origin']['whole_journal'],
                'old_W_words': v['old_W_words'], 'trial_W_words': v['trial_W_words']}, linear,
                retain=retain, check=check, torch=torch, np=np, words=tensor_words_module)
            def pool():
                with torch.enable_grad():
                    count = mask.sum(1)
                    pooled = (hidden.float() * mask).sum(1) / count
                    norm = torch.linalg.vector_norm(pooled, ord=2, dim=-1, keepdim=True)
                    unit = torch.nn.functional.normalize(pooled, p=2, dim=-1, eps=1e-12)
                    return {'mask': mask, 'count': count, 'pooled': pooled, 'norm': norm, 'unit': unit}
            pooled, pool_row = _call(calls, 'pool', {'row': i, 'mode': mode,
                'linear_return': linear_row['return']}, pool, retain=retain,
                check=check, torch=torch, np=np, words=tensor_words_module)
            if (tuple(hidden.shape) != (1, h.shape[1], 768)
                    or hidden.dtype != torch.float32 or not hidden.requires_grad
                    or not bool(torch.isfinite(hidden).all())
                    or not bool((pooled['count'] > 0).all())
                    or not bool((pooled['norm'] > 1e-12).all())
                    or any(not bool(torch.isfinite(pooled[k]).all()) for k in pooled)
                    or parameter.grad is not None):
                raise ValueError('Complete actual projection/pool returned; domain failure stops trial')
            pair = b''.join(pooled[k].detach().contiguous().reshape(-1).view(
                torch.uint8).numpy().tobytes(order='C') for k in ('pooled', 'unit'))
            if len(pair) != 6144: raise ValueError('Both full raw/unit 768-word arrays')
            pairs.append(pair)
            mode_sources.append({'mode': mode, 'H': {k: saved['preprojection'][k]
                for k in ('shape', 'nbytes', 'sha256')}, 'mask': {k: saved['pool']['mask'][k]
                for k in ('shape', 'nbytes', 'sha256')},
                'linear_return': linear_row['return'], 'pool_return': pool_row['return']})
        promoted = b''.join(struct.pack('<768d', *struct.unpack('<768f', p[3072:])) for p in pairs)
        ticket = {'schema': 'ndu.cached-shared-W.value-ticket.v1', 'profile': R.PROFILE,
            'source_manifest_sha256': source_sha, 'new_run_identity': run_identity,
            'packet_identity': R.PACKETS[i], 'row': i,
            'origin_value_ticket': tape['value_ticket'], 'origin_F_journal': cache['origin']['whole_journal'],
            'same_point_run_identity': point['run_identity'], 'parameter': R.PARAMETER,
            'shape': shape, 'old_W_words': v['old_W_words'], 'trial_W_words': v['trial_W_words'],
            'proposal_receipt': proposal['receipt'], 'mode_sources': tuple(mode_sources),
            'raw_unit_pairs_f32le_hex': tuple(p.hex() for p in pairs),
            'embedding_f64le_hex': promoted.hex(), 'new_foundation_calls': 0,
            'new_linear_calls': 4, 'new_pool_calls': 4, 'new_autograd_calls': 0,
            'old_F_ticket_reissued': False, 'new_full_encoder_run_claimed': False}
        ticket['ticket_sha256'] = sha256(canonical(ticket)).hexdigest()
        validate_ticket(ticket, point, proposal=v, source_sha=source_sha)
        receipt = C.keep(retain, 'sw.cached.new_value_ticket', ticket)
        tickets.append({'value': ticket, 'receipt': receipt})
    after = parameter.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes(order='C')
    if after != raw or parameter.grad is not None or len(calls) != 16:
        raise ValueError('The same trial W throughout, no optimizer or gradient calls')
    C.keep(retain, 'sw.cached.complete_calls', {'calls': tuple(calls), 'after_W_f32le': after,
        'foundation_forwards': 0, 'linear_calls': 8, 'pool_calls': 8, 'autograd_calls': 0})
    return tuple(tickets), tuple(calls)


def validate_ticket(ticket, point, *, proposal, source_sha):
    from ep_boundary import validate_ticket as original
    fields = {'schema', 'profile', 'source_manifest_sha256', 'new_run_identity',
        'packet_identity', 'row', 'origin_value_ticket', 'origin_F_journal',
        'same_point_run_identity', 'parameter', 'shape', 'old_W_words', 'trial_W_words',
        'proposal_receipt', 'mode_sources', 'raw_unit_pairs_f32le_hex',
        'embedding_f64le_hex', 'new_foundation_calls', 'new_linear_calls', 'new_pool_calls',
        'new_autograd_calls', 'old_F_ticket_reissued', 'new_full_encoder_run_claimed', 'ticket_sha256'}
    if (type(ticket) is not dict or set(ticket) != fields
            or ticket.get('schema') != 'ndu.cached-shared-W.value-ticket.v1'
            or ticket.get('profile') != R.PROFILE or ticket['source_manifest_sha256'] != source_sha
            or ticket['ticket_sha256'] != sha256(canonical({k: v for k, v in ticket.items()
                                                       if k != 'ticket_sha256'})).hexdigest()
            or ticket['same_point_run_identity'] != point['run_identity']
            or type(ticket['row']) is not int or ticket['row'] not in (0, 1)
            or ticket['packet_identity'] != R.PACKETS[ticket['row']]
            or ticket['parameter'] != R.PARAMETER
            or tuple(ticket['shape']) != tuple(point['shared_projection']['shape'])
            or ticket['old_W_words'] != proposal['old_W_words']
            or ticket['trial_W_words'] != proposal['trial_W_words']
            or tuple(ticket[k] for k in ('new_foundation_calls', 'new_linear_calls',
                                        'new_pool_calls', 'new_autograd_calls')) != (0, 4, 4, 0)
            or ticket['old_F_ticket_reissued'] is not False
            or ticket['new_full_encoder_run_claimed'] is not False):
        raise ValueError('Explicit new cached-projection source and actual shared-W value identity')
    def receipt(value, phase=None):
        if (type(value) is not dict or set(value) != {'durable', 'sequence', 'sha256',
                'run_identity', 'representation', 'phase_id'} or value['durable'] is not True
                or type(value['sequence']) is not int or value['sequence'] < 1
                or value['run_identity'] != ticket['new_run_identity']
                or value['representation'] != 'ndu.active-mask.lossless-stencil-and-dense-tuple.v1'
                or (phase is not None and value['phase_id'] != phase)
                or type(value['sha256']) is not str or len(value['sha256']) != 64
                or any(c not in '0123456789abcdef' for c in value['sha256'])):
            raise ValueError('Actual durable new-stage original-return receipt')
    receipt(ticket['proposal_receipt'], 'shared_w_proposal')
    if len(ticket['mode_sources']) != 4: raise ValueError('Four explicit complete cache sources')
    previous = ticket['proposal_receipt']['sequence']
    for m, source in enumerate(ticket['mode_sources']):
        if (type(source) is not dict or set(source) != {'mode', 'H', 'mask', 'linear_return', 'pool_return'}
                or type(source['mode']) is not int or source['mode'] != m):
            raise ValueError('Ordered actual new projection and pooling sources')
        for name in ('H', 'mask'):
            p = source[name]
            if (type(p) is not dict or set(p) != {'shape', 'nbytes', 'sha256'}
                    or type(p['nbytes']) is not int or not 0 < p['nbytes'] <= 8 << 20
                    or type(p['sha256']) is not str or len(p['sha256']) != 64
                    or any(c not in '0123456789abcdef' for c in p['sha256'])):
                raise ValueError('Complete original H/mask word identities')
        for name in ('linear_return', 'pool_return'):
            receipt(source[name], 'new_cached_projection')
            if source[name]['sequence'] <= previous:
                raise ValueError('Actual ordered return references, not duplicate invented operations')
            previous = source[name]['sequence']
    prior = ticket['origin_value_ticket']; original(prior)
    expected = next(x for x in point['row_column_tickets']
                    if x['column'] == 'J' and x['row'] == ticket['row'])
    if (canonical(prior) != canonical(expected['forward_value_ticket'])
            or ticket['origin_F_journal'] != expected['forward_journal']):
        raise ValueError('This actual same-point F origin, not an arbitrary saved H')
    pairs = tuple(bytes.fromhex(s) for s in ticket['raw_unit_pairs_f32le_hex'])
    if len(pairs) != 4 or any(len(p) != 6144 for p in pairs):
        raise ValueError('Four full raw/unit F32 pairs')
    for p in pairs:
        if any(not math.isfinite(v) for v in struct.unpack('<1536f', p)):
            raise ValueError('No nonfinite value crosses into NDU')
    expected_words = b''.join(struct.pack('<768d', *struct.unpack('<768f', p[3072:])) for p in pairs)
    if bytes.fromhex(ticket['embedding_f64le_hex']) != expected_words:
        raise ValueError('Exact F32 unit-value promotion; no historical embedding substitution')
    return expected_words


def admit_for_ndu(ticket, packet, point, *, proposal, source_sha):
    import numpy as np
    from natural400_common import owned
    from ep_boundary import _actual_module
    media = _actual_module('natural400_media')
    if type(packet) is not media.ObservedPacket: raise TypeError('Exact original observed packet')
    media.validate_packet(packet)
    raw = validate_ticket(ticket, point, proposal=proposal, source_sha=source_sha)
    if (packet.identity != ticket['packet_identity']
            or tuple(sha256(m.raw).hexdigest() for m in packet.memories) !=
               tuple(ticket['origin_value_ticket']['input_sha256'])):
        raise ValueError('The exact same observed packet behind the cached fixed-tower values')
    return owned(np.frombuffer(raw, dtype='<f8').reshape(1, 4, 768).copy())
