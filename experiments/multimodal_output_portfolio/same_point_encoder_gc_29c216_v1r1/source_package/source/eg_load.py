"""Real relocated observation/checkpoint inputs, fresh F injection, one N2 call."""
from pathlib import Path
import eg_contract as R


def run(root, source_sha, binding, store, client_slot, emit_file):
    import gc_contract as C
    import gh_io as io
    import qvi_batch as q
    import ndu_weighted_driver as driver
    import modal_native_adapter as native
    from native_c0_client import NativeClient
    import mm4_fees
    from eg_point import make_capture, run_point
    from eg_forward_values import admit_pair
    from eg_public_checkpoint import load_public, load_checkpoint
    from ep_boundary import canonical
    paired = Path(root) / 'dependencies/hard_gc' / R.PAIRED_REL
    base_root = paired / 'dependencies/base'
    capture = make_capture(store); retain = capture.snapshot
    capture.set_phase('new_observed_inputs')
    public = load_public(paired, binding['observed'], capture)
    capture.set_phase('new_unified_checkpoint')
    base, kernel, owner, control, metadata = load_checkpoint(paired, binding['checkpoint'], capture)
    capture.set_phase('two_f_admission')
    forward, weight = admit_pair(binding['forwards'], public['packets'],
        projection_source=binding['projection_source_manifest_sha256'], retain=retain, check=capture.gate)
    fee_raw = io.read_file(base_root / 'bindings/ORIGINAL_T_FEE_CONTRACT.txt', R.META_CAP)
    C.keep(retain, 'gc.original_fee_source', {'raw': fee_raw, 'sha256': io.sha(fee_raw)})
    price = C.call(retain, 'gc.original_fixed_price', mm4_fees.policy, io.sha(fee_raw))
    original = io.read_json(base_root / 'bindings/NATIVE_ORIGIN.json', R.META_CAP)
    nb = binding['native_binding']
    if (set(nb) != set(original['binding']) or nb['profile'] != original['binding']['profile']
            or nb['base_native_commit'] != original['binding']['base_native_commit']):
        raise ValueError('Same exact original native protocol/base; actual binary identity is explicit')
    binary = io.read_file(nb['binary_path'], 16 << 20, binding['native_binary'])
    if io.sha(binary) != nb['binary_sha256']: raise ValueError('Actual selected numeric worker bytes')
    # A new build is allowed only as a separately admitted worker; the loader
    # records both identities and never labels it the old 45713b4f executable.
    C.keep(retain, 'encoder_gc.native_actual_binding', {'actual_binding': nb,
        'actual_file': io.pin(binary), 'historical_origin': original,
        'same_historical_binary_words': io.sha(binary) == original['binding']['binary_sha256'],
        'independent_compatibility_original': binding['native_compatibility'],
        'build_or_compatibility_execution_in_this_process': False})
    del binary
    capture.set_phase('fresh_native_session')
    client = NativeClient(nb, retain=capture.native, before_compute=capture.gate)
    client_slot.append(client)
    adapter = native.ModalNativeAdapter(q, driver, client)
    mf = io.read_json(Path(root) / 'dependencies/hard_gc/SOURCE_MANIFEST.json', R.META_CAP)
    provider_source = mf['files']['source/gh_terminal.py']['sha256']
    result = run_point(base, owner, control, kernel, public, price, adapter, client,
        forward, weight, paired=paired, source_sha=source_sha, provider_source=provider_source,
        capture=capture, store=store, target_exports=binding['target_exports'])
    capture.set_phase('native_close'); client.close()
    C.keep(retain, 'encoder_gc.complete_capture_counts_before_check', capture.record())
    counts = capture.require_counts(R.counts())
    if client.failed or not client.closed or client.sequence != 18 or len(client.contexts) != 8:
        raise ValueError('One actual HELLO/eight LIN/eight VJP/QUIT session')
    C.keep(retain, 'encoder_gc.actual_count_admission', counts)
    files = []
    for item in result['row_column_tickets']:
        row, column = item['row'], item['column']
        name = 'tickets/' + column + '/row' + str(row) + '.COTANGENT.json'
        ticket_pin = emit_file(name, canonical(item['cotangent_ticket']))
        future = {'schema': 'ndu.encoder-unit.binding.v1',
            'source_manifest_sha256': binding['projection_source_manifest_sha256'],
            'execution_authorized': False, 'stage': 'replay', 'output_name': 'replay_once_v1',
            'cpu_execution_contract': R.PROJECTION_EXECUTION_CONTRACT,
            'input': {'forward_store': item['forward_store'], 'forward_report': item['forward_report'],
                'forward_journal': item['forward_journal'], 'cotangent_ticket': ticket_pin}}
        request_pin = emit_file('replay_templates/' + column + '/row' + str(row) + '.json', canonical(future))
        files.append({'column': column, 'row': row, 'cotangent': ticket_pin,
                      'replay_binding_template': request_pin})
    result.update(actual_counts=counts, native_terminal_complete=True,
        native_commands=client.sequence, native_contexts=len(client.contexts),
        checkpoint_sha256=metadata['sha256'], public_cohort=public['cohort_identity'],
        replay_files=tuple(files), replay_jobs_launched=0, model_parameter_updates=0)
    C.keep(retain, 'encoder_gc.actual_loaded_complete_result', result)
    return result
