"""Read two complete fresh F originals; inject neither historical embedding nor target."""
from hashlib import sha256
from pathlib import Path
import eg_contract as R
from eg_sources import descriptor, parse


def admit_pair(specs, packets, *, projection_source, retain, check):
    import gc_contract as C
    from ep_boundary import admit_for_ndu, canonical, validate_ticket
    from ep_readback import complete_readback, words
    if type(specs) is not list or len(specs) != 2 or type(packets) is not tuple or len(packets) != 2:
        raise ValueError('Both ordered N2 packets and two fresh F stores are required')
    if tuple(p.identity for p in packets) != R.PACKETS:
        raise ValueError('Exactly the original two exposed development observations')
    out = []; common_weight = common_shape = None; seen_sessions = set(); seen_journals = set()
    for i, (spec, packet) in enumerate(zip(specs, packets)):
        check()
        if type(spec) is not dict or set(spec) != {'forward_store', 'forward_report', 'forward_journal'}:
            raise ValueError('Complete fresh F store, original report, and journal pin')
        path = Path(spec['forward_store'])
        if not path.is_absolute() or path.resolve() != path or not path.is_dir():
            raise ValueError('Canonical actually completed F store')
        raw = descriptor(spec['forward_report'], 1 << 20)
        report = parse(raw)
        C.keep(retain, 'encoder_gc.F%d.original_report' % i, {'source': spec, 'raw': raw, 'value': report})
        reader, tape = complete_readback(path, report, check=check, stage='forward', export_tape=True)
        C.keep(retain, 'encoder_gc.F%d.complete_readback' % i, reader)
        ticket = parse(canonical(tape['value_ticket']))
        validate_ticket(ticket)
        if (reader['whole_journal'] != spec['forward_journal']
                or ticket['source_manifest_sha256'] != projection_source
                or ticket['packet_identity'] != packet.identity
                or ticket['live_session_id'] in seen_sessions
                or reader['whole_journal']['sha256'] in seen_journals):
            raise ValueError('Two distinct actual F journals at the selected actual provider')
        shape = tuple(tape['parameter']['shape']); weight = words(tape['parameter'], shape)
        if i == 0: common_weight, common_shape = weight, shape
        elif weight != common_weight or shape != common_shape:
            raise ValueError('Both original fresh F calls must use exactly the same shared W words')
        embedding = admit_for_ndu(ticket, packet)
        seen_sessions.add(ticket['live_session_id']); seen_journals.add(reader['whole_journal']['sha256'])
        value = {'row': i, 'packet_identity': packet.identity, 'value_ticket': ticket,
            'forward_store': str(path), 'forward_report': spec['forward_report'],
            'forward_journal': spec['forward_journal'], 'complete_readback': reader,
            'projection_shape': shape, 'embedding': embedding,
            'old_embedding_or_target_substituted': False}
        receipt = C.keep(retain, 'encoder_gc.F%d.admitted_values' % i, value)
        out.append(dict(value, receipt=receipt))
        # Full H/hidden/mask words have been read and checked, not kept alive
        # across both N2 graph constructions. Their original F journals remain.
        del tape, weight
    shared = {'shape': common_shape, 'bytes': len(common_weight),
        'sha256': sha256(common_weight).hexdigest(), 'both_actual_W_bytes_compared': True,
        'parameter': 'language_model.embedding_projection.weight', 'optimizer_steps': 0}
    C.keep(retain, 'encoder_gc.same_shared_projection_point', shared)
    return tuple(out), shared
