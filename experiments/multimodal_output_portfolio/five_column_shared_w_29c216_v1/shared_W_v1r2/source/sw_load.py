"""Stage B's actual input restoration and new worker session, no Torch import."""
from pathlib import Path
import sw_contract as R
from sw_sources import canonical


def run(root, binding, baseline, *, source_sha, capture, clients):
    import gc_contract as C
    import eg_contract as E
    import gh_io as io
    import qvi_batch as q
    import ndu_weighted_driver as driver
    import modal_native_adapter as native
    import mm4_fees
    from native_c0_client import NativeClient
    from eg_public_checkpoint import load_public, load_checkpoint
    from eg_sources import descriptor, parse
    from sw_environment import ndu_environment
    from sw_trial import project_inputs, run as trial
    spec = binding['stage_input']; retain = capture.snapshot
    old_binding = baseline['binding']
    if ({k: spec['current_environment'][k] for k in ('bytes', 'sha256')} !=
            {k: old_binding['current_environment'][k] for k in ('bytes', 'sha256')}):
        raise ValueError('The same exact NDU numeric environment declaration as the baseline')
    ndu_environment(spec['current_environment'], retain=retain)
    project, tickets = project_inputs(spec, baseline['point'], source_sha=source_sha, retain=retain)
    project['result_input'] = spec['project_result']
    old = Path(root) / 'dependencies/same_point'
    paired = old / 'dependencies/hard_gc' / E.PAIRED_REL
    capture.set_phase('trial_public_inputs')
    public = load_public(paired, spec['observed'], capture)
    capture.set_phase('trial_checkpoint')
    base, kernel, owner, control, metadata = load_checkpoint(paired, spec['checkpoint'], capture)
    if metadata['sha256'] != baseline['point']['checkpoint_sha256']:
        raise ValueError('The unchanged complete checkpoint behind the actual baseline')
    fee_raw = io.read_file(paired / 'dependencies/base/bindings/ORIGINAL_T_FEE_CONTRACT.txt', R.META_CAP)
    C.keep(retain, 'gc.original_fee_source', {'raw': fee_raw, 'sha256': io.sha(fee_raw)})
    price = C.call(retain, 'gc.original_fixed_price', mm4_fees.policy, io.sha(fee_raw))
    nb = spec['native_binding']
    if (canonical(nb) != canonical(baseline['native']['actual_binding'])
            or {k: spec['native_binary'][k] for k in ('bytes', 'sha256')} !=
               baseline['native']['actual_file']):
        raise ValueError('Same actually qualified numeric implementation, not a rebuilt substitute')
    worker_raw = descriptor(spec['native_compatibility'], R.META_CAP); worker = parse(worker_raw)
    C.keep(retain, 'sw.trial.native_compatibility.original', {'raw': worker_raw})
    if (worker.get('schema') != 'ndu.encoder-GC.worker-admission.v1'
            or worker.get('passed') is not True or worker.get('full_originals_independently_admitted') is not True
            or canonical(worker['actual_binding']) != canonical(nb)
            or worker['binary'] != spec['native_binary']
            or not 1 <= len(worker['originals']) <= 16
            or sum(x['bytes'] for x in worker['originals']) > 16 << 20):
        raise ValueError('Actual independently admitted worker qualification originals')
    for item in worker['originals']:
        C.keep(retain, 'sw.trial.worker_original', {'source': item, 'raw': descriptor(item, R.META_CAP)})
    binary = descriptor(spec['native_binary'], 16 << 20)
    if spec['native_binary']['path'] != nb['binary_path'] or io.sha(binary) != nb['binary_sha256']:
        raise ValueError('Actual exact worker file used by the fresh session')
    C.keep(retain, 'sw.trial.actual_native_binary', {'source': spec['native_binary'], 'raw': binary})
    del binary
    capture.set_phase('new_trial_native')
    client = NativeClient(nb, retain=capture.native, before_compute=capture.gate); clients.append(client)
    adapter = native.ModalNativeAdapter(q, driver, client)
    mf = io.read_json(old / 'dependencies/hard_gc/SOURCE_MANIFEST.json', R.META_CAP)
    provider_source = mf['files']['source/gh_terminal.py']['sha256']
    result = trial(base, owner, control, kernel, public, price, adapter, client, baseline,
        project, tickets, paired=paired, source_sha=source_sha, provider_source=provider_source,
        capture=capture, store=capture.store, exports=spec['target_exports'])
    capture.set_phase('new_trial_native_close'); client.close()
    C.keep(retain, 'sw.trial.complete_counts_before_check', capture.record())
    counts = capture.require_counts(R.trial_counts())
    if client.failed or not client.closed or client.sequence != 10 or len(client.contexts) != 8:
        raise ValueError('Only HELLO, eight fresh LIN, QUIT; no VJP or old native handle')
    result.update(actual_counts=counts, native_commands=10, native_contexts=8,
                  native_terminal_complete=True, optimizer_calls_here=0)
    C.keep(retain, 'sw.trial.loaded_complete_return', result)
    return result
