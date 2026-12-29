"""Reuse one fully admitted actual F; new root400 computation is in ld_step."""
from pathlib import Path
import ld_contract as C
from ld_io import need, take, read, pin, parse


def admit_one(binding, store, writer, guard):
    import desktop_contract as dc
    from desktop_admission import completed_unit
    from ep_readback import complete_readback
    from ep_boundary import validate_ticket, admit_for_ndu
    import natural400_media as media
    from modal_recording import Recorder, cost, codec_hooks
    from h2_calls import keep
    unit = binding['unit_id']
    provider_sha = binding['forward_source_manifest_sha256']
    need(provider_sha in C.FORWARD_SOURCES, 'Explicit original or fresh-forward provider identity')
    need(unit in C.UNITS, 'One actual original F input identity')
    expected_packet = C.PACKETS[C.UNITS.index(unit)]
    admission = completed_unit(binding['forward'], provider_sha, 'forward', unit, guard)
    need(admission['passed'] is True and admission['kind'] == 'forward'
         and admission['unit_id'] == unit and admission['source_manifest_sha256'] == provider_sha,
         'Actual complete successful F normal/receipt/source/archive admission')
    output = dc.work_root('forward', unit) / 'forward_once_v1'
    members = admission['full_archive_members']
    report_raw = read(output / 'FORWARD_REPORT.json', 1 << 20, members['FORWARD_REPORT.json'], guard)
    ticket_raw = read(output / 'VALUE_TICKET.json', 1 << 20, members['VALUE_TICKET.json'], guard)
    report, ticket = parse(report_raw), parse(ticket_raw)
    validate_ticket(ticket)
    full, _ = complete_readback(output / 'returns', report, check=guard, stage='forward', export_tape=False)
    need(full['passed'] is True and full['value_ticket_sha256'] == ticket['ticket_sha256']
         and ticket['packet_identity'] == expected_packet and ticket['source_manifest_sha256'] == provider_sha,
         'Exact ticket, complete original 42captures/44frames and source are joined')
    writer.raw('input/F_FORWARD_REPORT.original.json', report_raw)
    writer.raw('input/F_VALUE_TICKET.original.json', ticket_raw)
    for role, item in binding['forward']['normal'].items():
        writer.raw('input/F_NORMAL_' + role + '.original.json', take(item, 20 << 20, guard))
    for role in ('unit_binding', 'receipt', 'archive'):
        suffix = '.original.zip' if role == 'archive' else '.original.json'
        writer.raw('input/F_' + role.upper() + suffix, take(binding['forward'][role], 96 << 20, guard))
    store.set_phase('input', expected_packet)
    rec = Recorder(cost(decode=4), store.retain, max_calls=5)
    raw_inputs = tuple(read(output / ('observed_%d.original.bin' % m), 32768,
                      members['observed_%d.original.bin' % m], guard) for m in range(4))
    with codec_hooks(rec):
        packet = rec.call('lazy.input_packet_admit', cost(), media.admit_packet, raw_inputs)
    need(packet.identity == expected_packet and len(rec.rows) == C.EXACT_PACKET_CALLS
         and not rec.failed and rec.reserved == rec.returned_work == rec.limits,
         'Actual four decoders plus packet admission; no target callback')
    embedding = admit_for_ndu(ticket, packet)
    origin = {'successful_forward_admission': admission, 'complete_typed_readback': full,
              'value_ticket': ticket, 'packet_ledger': rec.record(),
              'foundation_forward_performed_in_this_unit': False,
              'forward_provider_source': provider_sha,
              'forward_provider_kind': C.FORWARD_SOURCES[provider_sha],
              'whole_raw_inputs_are_the_ones_in_the_actual_F_journal': True,
              'old_source_and_live_new_state_are_not_the_same_artifact': True}
    ack = keep(store.snapshot, 'lazy.actual_encoder_input_origin', origin)
    writer.json('F_ORIGIN_READBACK.json', origin)
    return packet, embedding, dict(origin, retained_ack=ack)


def restore_owners(binding, store, writer, guard):
    from eg_public_checkpoint import load_checkpoint
    import mm4_fees
    from h2_calls import keep
    paired = (Path(binding['same_point_root']) / 'dependencies/hard_gc/dependencies/gc/'
              'dependencies/active/dependencies/joint/dependencies/paired')
    guard()
    raw = take(binding['checkpoint'], 8 << 20, guard)
    writer.raw('input/CHECKPOINT_WORDS.original.npz', raw)
    base, kernel, actuator, control, metadata = load_checkpoint(paired, binding['checkpoint'], store)
    fee_path = paired / 'dependencies/base/bindings/ORIGINAL_T_FEE_CONTRACT.txt'
    fee_bytes = read(fee_path, 65536, guard=guard)
    writer.raw('input/ORIGINAL_T_FEE_CONTRACT.txt', fee_bytes)
    policy = mm4_fees.policy(pin(fee_bytes)['sha256'])
    keep(store.snapshot, 'lazy.original_checkpoint_owners', {'original_checkpoint_metadata': metadata,
         'base_identity': base.identity, 'actuator_identity': actuator.identity,
         'critic_identity': control.identity, 'kernel_source_id': kernel.source_id,
         'original_fee_policy': policy, 'new_optimizer_or_owner_update': False})
    return base, kernel, actuator, control, policy
