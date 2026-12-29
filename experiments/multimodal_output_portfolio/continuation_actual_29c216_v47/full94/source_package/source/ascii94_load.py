"""Concrete inherited loading/native chain for the new full94 graph core."""
from pathlib import Path
import ascii94_contract as R


def run(parent_root, source_sha, terminal_source_sha, binding, store, client_slot, emit_file, *, bank):
    import gc_contract as C
    import gh_io as io
    import eg_contract as parent
    import qvi_batch as q
    import ndu_weighted_driver as driver
    import modal_native_adapter as native
    from native_c0_client import NativeClient
    import mm4_fees
    from eg_forward_values import admit_pair
    from eg_public_checkpoint import load_public, load_checkpoint
    from ascii94_capture import Capture
    from ascii94_experiment import run as execute
    same = Path(parent_root) / 'dependencies/same_point'
    paired = same / 'dependencies/hard_gc' / parent.PAIRED_REL
    base_root = paired / 'dependencies/base'
    capture = Capture(store); retain = capture.snapshot
    capture.set_phase('original_observed_inputs')
    public = load_public(paired, binding['observed'], capture)
    capture.set_phase('original_unified_checkpoint')
    base, kernel, owner, control, metadata = load_checkpoint(paired, binding['checkpoint'], capture)
    capture.set_phase('two_f_saved_admission')
    forward, weight = admit_pair(binding['forwards'], public['packets'],
        projection_source=binding['projection_source_manifest_sha256'], retain=retain, check=capture.gate)
    fee_raw = io.read_file(base_root / 'bindings/ORIGINAL_T_FEE_CONTRACT.txt', R.META_CAP)
    C.keep(retain, 'gc.original_fee_source', {'raw': fee_raw, 'sha256': io.sha(fee_raw)})
    price = C.call(retain, 'gc.original_fixed_price', mm4_fees.policy, io.sha(fee_raw))
    original = io.read_json(base_root / 'bindings/NATIVE_ORIGIN.json', R.META_CAP)
    nb = binding['native_binding']
    if (set(nb) != set(original['binding']) or nb['profile'] != original['binding']['profile']
            or nb['base_native_commit'] != original['binding']['base_native_commit']):
        raise ValueError('Original finite-law wire protocol; explicit actual new binary identity')
    raw = io.read_file(nb['binary_path'], 16 << 20, binding['native_binary'])
    if io.sha(raw) != nb['binary_sha256']: raise ValueError('Actual admitted numeric worker bytes')
    C.keep(retain, 'ascii94.native_actual_binding', {'actual_binding': nb, 'actual_file': io.pin(raw),
        'historical_origin': original, 'independent_compatibility': binding['native_compatibility'],
        'same_historical_binary_words': io.sha(raw) == original['binding']['binary_sha256'],
        'compatibility_or_build_calls_here': 0})
    del raw
    capture.set_phase('fresh_native_session')
    client = NativeClient(nb, retain=capture.native, before_compute=capture.gate)
    client_slot.append(client)
    adapter = native.ModalNativeAdapter(q, driver, client)
    result = execute(base, owner, control, kernel, public, price, adapter, client, forward, weight,
        paired=paired, source_sha=source_sha, terminal_source_sha=terminal_source_sha,
        capture=capture, store=store, bank=bank,
        target_exports=binding['target_exports'])
    capture.set_phase('native_close'); client.close()
    C.keep(retain, 'ascii94.complete_capture_counts_before_check', capture.record())
    counts = capture.qualify(bank)
    if client.failed or not client.closed or client.sequence != 26 or len(client.contexts) != 16:
        raise ValueError('One HELLO/16 actual LINEARIZE/8 VJP/QUIT session')
    C.keep(retain, 'ascii94.actual_count_admission', counts)
    result.update(actual_counts=counts, native_terminal_complete=True,
        native_commands=client.sequence, native_contexts=len(client.contexts),
        checkpoint_sha256=metadata['sha256'], public_cohort=public['cohort_identity'],
        old_targets_after_first_actual_full94_seal=True, replay_jobs_launched=0)
    C.keep(retain, 'ascii94.actual_loaded_complete_result', result)
    return result
