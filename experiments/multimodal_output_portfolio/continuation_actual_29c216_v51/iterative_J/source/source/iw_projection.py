"""Eight real fixed-tower Linear/pool graphs sharing one current W.

Only a live instance returned here can consume the actual new N2 J seed.
There is no deserialized autograd graph, old cotangent, or fabricated F ACK.
"""
from hashlib import sha256
import struct
import iw_contract as R
from iw_origin import canonical


def pin(raw): return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}


class Live:
    def __init__(self, parameter, units, hidden, tickets, raw, context, calls):
        self.parameter, self.units, self.hidden = parameter, tuple(units), tuple(hidden)
        self.tickets, self.raw, self.context, self.calls = tuple(tickets), raw, context, calls
        self.consumed = False

    def discard(self):
        self.consumed = True
        self.parameter = None; self.units = (); self.hidden = ()


def _call(calls, role, request, invoke, *, retain, check, torch, np, words):
    import gc_contract as C
    if len(calls) >= 17 or role not in ('linear', 'pool', 'shared_J_vjp'):
        raise ValueError('At most eight Linear, eight pools, one shared J VJP')
    check(); number = len(calls) + 1
    entry = {'id': number, 'role': role, 'attempted': False, 'returned': False}
    calls.append(entry)
    entry['request'] = C.keep(retain, 'iw.projection.' + role + '.request', {
        'id': number, 'value': words.tensor_words(request, torch, np)})
    try:
        check(); entry['attempted'] = True; value = invoke(); entry['returned'] = True
    except BaseException as exc:
        C.failure(retain, 'iw.projection.' + role + '.failure', exc, {'call': entry})
        raise
    packed = words.tensor_words(value, torch, np)
    entry['return'] = C.keep(retain, 'iw.projection.' + role + '.return', {'id': number, 'value': packed})
    cap = {'linear': 4 << 20, 'pool': 65536, 'shared_J_vjp': R.START_W['bytes']}[role]
    if words.tensor_byte_count(packed) > cap:
        raise ValueError('Complete actual returned tensor retained, then fixed shape cap failed')
    return value, entry


def forward(caches, raw_W, *, iteration, endpoint, source_sha, run_identity,
            retain, check, torch, np, words):
    import gc_contract as C
    from ep_replay import restore
    if (type(raw_W) is not bytes or len(raw_W) != R.START_W['bytes'] or len(caches) != 2
            or iteration not in (0, 1) or endpoint not in ('current', 'trial')):
        raise ValueError('Fixed two-row W shape and bounded iteration/endpoint')
    array = np.frombuffer(raw_W, dtype='<f4').reshape(R.SHAPE)
    if not np.isfinite(array).all(): raise ValueError('Finite current W words')
    parameter = torch.nn.Parameter(torch.from_numpy(array.copy()), requires_grad=True)
    calls, tickets, units, hidden_kept = [], [], [], []
    context = {'profile': R.PROFILE, 'source_manifest_sha256': source_sha,
        'run_identity': run_identity, 'iteration': iteration, 'endpoint': endpoint,
        'W': pin(raw_W), 'shape': R.SHAPE, 'parameter': R.PARAMETER}
    try:
        for row, cache in enumerate(caches):
            pairs, sources = [], []
            for mode, saved in enumerate(cache['tape']['modes']):
                if saved['mode'] != mode or mode >= 4: raise ValueError('Fixed original four-mode order')
                check(); h = restore(saved['preprojection'], torch, np)
                mask = restore(saved['pool']['mask'], torch, np)
                if (h.ndim != 3 or h.shape[0] != 1 or h.shape[2] != R.SHAPE[1]
                        or not 1 <= h.shape[1] <= 1024 or tuple(mask.shape) != (1, h.shape[1], 1)
                        or h.requires_grad or mask.requires_grad or h.dtype != torch.float32
                        or not bool(torch.isfinite(h).all()) or not bool(torch.isfinite(mask).all())):
                    raise ValueError('Complete finite frozen-tower H and mask')
                def linear():
                    with torch.enable_grad(): return torch.nn.functional.linear(h, parameter, bias=None)
                hidden, lr = _call(calls, 'linear', {'context': context, 'row': row, 'mode': mode,
                    'H': h, 'mask': mask, 'origin_F_journal': cache['origin']['whole_journal']}, linear,
                    retain=retain, check=check, torch=torch, np=np, words=words)
                def pool():
                    with torch.enable_grad():
                        count = mask.sum(1)
                        pooled = (hidden.float() * mask).sum(1) / count
                        norm = torch.linalg.vector_norm(pooled, ord=2, dim=-1, keepdim=True)
                        unit = torch.nn.functional.normalize(pooled, p=2, dim=-1, eps=1e-12)
                        return {'mask': mask, 'count': count, 'pooled': pooled, 'norm': norm, 'unit': unit}
                out, pr = _call(calls, 'pool', {'context': context, 'row': row, 'mode': mode,
                    'linear_return': lr['return']}, pool, retain=retain, check=check,
                    torch=torch, np=np, words=words)
                if (tuple(hidden.shape) != (1, h.shape[1], 768) or hidden.dtype != torch.float32
                        or not hidden.requires_grad or not out['unit'].requires_grad
                        or not bool(torch.isfinite(hidden).all())
                        or not bool((out['count'] > 0).all()) or not bool((out['norm'] > 1e-12).all())
                        or any(not bool(torch.isfinite(out[k]).all()) for k in out)
                        or parameter.grad is not None):
                    raise ValueError('Actual unchanged Linear/pooling domain and fresh graph')
                pair = b''.join(out[k].detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
                                for k in ('pooled', 'unit'))
                if len(pair) != 6144: raise ValueError('Complete raw/unit F32 return')
                pairs.append(pair); units.append(out['unit']); hidden_kept.append(hidden)
                sources.append({'mode': mode, 'H': {k: saved['preprojection'][k] for k in ('shape', 'nbytes', 'sha256')},
                    'mask': {k: saved['pool']['mask'][k] for k in ('shape', 'nbytes', 'sha256')},
                    'linear_return': lr['return'], 'pool_return': pr['return']})
            if len(pairs) != 4: raise ValueError('Four actual modalities per row')
            promoted = b''.join(struct.pack('<768d', *struct.unpack('<768f', x[3072:])) for x in pairs)
            ticket = {'schema': 'ndu.iterative-shared-W.cached-value.v1', **context,
                'row': row, 'packet_identity': R.PACKETS[row], 'mode_sources': tuple(sources),
                'origin_F_source': R.FORWARD_SOURCE, 'origin_F_ticket': cache['tape']['value_ticket'],
                'origin_F_journal': cache['origin']['whole_journal'],
                'raw_unit_pairs_f32le_hex': tuple(x.hex() for x in pairs), 'embedding_f64le_hex': promoted.hex(),
                'new_linear_calls': 4, 'new_pool_calls': 4, 'new_foundation_calls': 0,
                'original_F_ticket_reissued': False, 'new_F_or_R_normal_claimed': False}
            ticket['ticket_sha256'] = sha256(canonical(ticket)).hexdigest()
            ack = C.keep(retain, 'iw.projection.new_actual_value', ticket)
            tickets.append({'value': ticket, 'receipt': ack})
        if (len(calls) != 16 or len(units) != 8 or parameter.grad is not None
                or parameter.detach().contiguous().view(torch.uint8).numpy().tobytes() != raw_W):
            raise ValueError('Eight new shared-W projections, no parameter update')
        return Live(parameter, units, hidden_kept, tickets, raw_W, context, calls)
    except BaseException:
        units.clear(); hidden_kept.clear()
        raise


def embeddings(live, packets, *, np):
    if type(live) is not Live or live.consumed: raise ValueError('Fresh actual projection lifetime')
    result = []
    for row, (entry, packet) in enumerate(zip(live.tickets, packets)):
        t = entry['value']
        if (t['row'] != row or packet.identity != t['packet_identity'] or t['W'] != pin(live.raw)
                or sha256(canonical({k: v for k, v in t.items() if k != 'ticket_sha256'})).hexdigest() != t['ticket_sha256']):
            raise ValueError('Actual new owner, input and complete ticket')
        raw = bytes.fromhex(t['embedding_f64le_hex'])
        a = np.frombuffer(raw, dtype='<f8').reshape(1, 4, 768).copy(); a.setflags(write=False)
        if not np.isfinite(a).all(): raise ValueError('Finite exact F32-to-F64 promotion')
        result.append(a)
    if len(result) != 2: raise ValueError('Both current N2 inputs')
    return tuple(result)


def same_projection(live, previous):
    for row in (0, 1):
        t, old = live.tickets[row]['value'], previous[row]
        if (tuple(t['raw_unit_pairs_f32le_hex']) != tuple(old['raw_unit_pairs_f32le_hex'])
                or t['embedding_f64le_hex'] != old['embedding_f64le_hex']):
            raise ValueError('Fresh current projection must equal the last accepted actual output words')


def backward(live, rows, reverse, captured_J, *, retain, check, torch, np, words):
    import gc_contract as C
    if (type(live) is not Live or live.consumed or len(live.calls) != 16
            or set(captured_J) != {0, 1} or len(reverse['columns']) != 5
            or reverse['columns'][0]['value']['column'] != 'J'):
        raise ValueError('One fresh shared graph and actual same-point J reverse')
    live.consumed = True  # Every error after here permanently consumes this live graph.
    seeds = []
    try:
        for row in (0, 1):
            saved = captured_J[row]; value = saved['value']; actual = rows[row]
            if (value['embedding_input_identity'] != actual['root'].input_tape.identity
                    or value['row_identity'] != actual['identity']
                    or value['foundation_encoder_parameter_gradients'] is not None
                    or saved['receipt']['phase_id'] != 'center_reverse'
                    or saved['receipt'] != reverse['columns'][0]['value']['row_returns'][row]):
                raise ValueError('Actual new common-return ACK belongs to this row/input/tape')
            bar = value['embedding']
            C.same(bar, reverse['columns'][0]['value']['embedding'][row], 'Same actual complete J cotangent')
            if bar.shape != (1, 4, 768) or not np.isfinite(bar).all(): raise ValueError('Complete finite J seed')
            C.keep(retain, 'iw.projection.J_seed.original', {'row': row, 'new_ticket': live.tickets[row],
                'common_return': value, 'common_return_receipt': saved['receipt'],
                'J_aggregate_receipt': reverse['columns'][0]['receipt'],
                'context_average_already_upstream': True, 'extra_average_applied': False})
            for mode in range(4):
                seed = torch.from_numpy(np.array(bar[:, mode, :], dtype='<f8', copy=True)).to(torch.float32)
                if not bool(torch.isfinite(seed).all()): raise ValueError('Explicit finite F64-to-F32 seed conversion')
                seeds.append(seed)
        def invoke():
            with torch.enable_grad():
                return torch.autograd.grad(live.units, (live.parameter,), grad_outputs=tuple(seeds),
                    allow_unused=False, retain_graph=False, create_graph=False, materialize_grads=False)
        returned, call = _call(live.calls, 'shared_J_vjp', {'context': live.context,
            'actual_seeds': tuple(seeds), 'unit_outputs': live.units,
            'all_eight_outputs_share_one_current_W': True, 'additional_division_by_two': False}, invoke,
            retain=retain, check=check, torch=torch, np=np, words=words)
        gradient = returned[0]
        if (len(returned) != 1 or tuple(gradient.shape) != R.SHAPE or gradient.dtype != torch.float32
                or not bool(torch.isfinite(gradient).all()) or live.parameter.grad is not None
                or live.parameter.detach().contiguous().view(torch.uint8).numpy().tobytes() != live.raw):
            raise ValueError('One full finite shared-W VJP at exactly the current owner')
        f32 = gradient.detach().contiguous().view(torch.uint8).numpy().tobytes()
        f64 = np.frombuffer(f32, dtype='<f4').astype('<f8').tobytes()
        value = {'context': live.context, 'W': pin(live.raw), 'column': 'J',
            'gradient_F32': f32, 'gradient_F64_exact_promotion': f64,
            'actual_vjp_receipt': call['return'], 'shared_8_output_VJP_calls': 1,
            'F64_seed_to_F32_rounding_explicit': True,
            'conditional_hard_table_held_fixed': True, 'hard_codec_derivative_claimed': False,
            'state_dependent_psi_transmitted_once_by_original_native_full_state': True,
            'shared_parameter_accumulation': 'one Torch VJP over eight actual outputs; no extra averaging'}
        ack = C.keep(retain, 'iw.projection.complete_J_weight_bar', value)
        return {'value': value, 'receipt': ack}
    finally:
        live.discard()
