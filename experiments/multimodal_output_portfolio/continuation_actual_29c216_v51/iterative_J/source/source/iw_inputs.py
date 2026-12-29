"""Restore only the original two observations, downstream checkpoint and worker."""
from pathlib import Path
import iw_contract as R
from iw_origin import canonical


def load(root, binding, baseline, *, capture):
    import gc_contract as C
    import eg_contract as E
    import mm4_fees
    import saved_checkpoint
    import modal_proposals as proposals
    from eg_public_checkpoint import load_public, load_checkpoint
    from eg_sources import descriptor, parse, read, pin
    spec = binding['numeric_inputs']; retain = capture.snapshot
    paired = Path(root) / 'dependencies/accepted_parent/dependencies/same_point/dependencies/hard_gc' / E.PAIRED_REL
    capture.set_phase('original_public_inputs')
    public = load_public(paired, spec['observed'], capture)
    capture.set_phase('original_checkpoint')
    base, kernel, owner, control, metadata = load_checkpoint(paired, spec['checkpoint'], capture)
    fixed = baseline['fixed']; point = baseline['point']
    learned = C.value_identity('encoder-GC-fixed-owner', proposals.arrays(owner, control))
    saved_checkpoint.require_frozen(base, kernel, fixed['fixed_old23_kernel'])
    if (tuple(p.identity for p in public['packets']) != R.PACKETS
            or public['cohort_identity'] != point['public_cohort']
            or metadata['sha256'] != point['checkpoint_sha256']
            or owner.identity != fixed['checkpoint_owner'] or control.identity != fixed['control_owner']
            or learned != fixed['fixed_learned_parameter_identity']):
        raise ValueError('Exact original observations and fixed 23/kernel/11 owners')
    fee_raw = read(paired / 'dependencies/base/bindings/ORIGINAL_T_FEE_CONTRACT.txt')
    C.keep(retain, 'iw.original_fee_source', {'raw': fee_raw, **pin(fee_raw)})
    price = C.call(retain, 'iw.original_fixed_price', mm4_fees.policy, pin(fee_raw)['sha256'])
    nb = spec['native_binding']
    if (canonical(nb) != canonical(baseline['native']['actual_binding'])
            or {k: spec['native_binary'][k] for k in ('bytes', 'sha256')} != baseline['native']['actual_file']):
        raise ValueError('Same actually qualified worker and wire ABI')
    raw = descriptor(spec['native_compatibility'], R.META_CAP); worker = parse(raw)
    C.keep(retain, 'iw.native_compatibility.original', {'raw': raw})
    if (worker.get('schema') != 'ndu.encoder-GC.worker-admission.v1' or worker.get('passed') is not True
            or worker.get('full_originals_independently_admitted') is not True
            or canonical(worker['actual_binding']) != canonical(nb)
            or worker['binary'] != spec['native_binary']
            or not 1 <= len(worker['originals']) <= 16
            or sum(x['bytes'] for x in worker['originals']) > 16 << 20):
        raise ValueError('Full original independently admitted native qualification')
    for item in worker['originals']:
        C.keep(retain, 'iw.native_qualification.original', {'descriptor': item, 'raw': descriptor(item, R.META_CAP)})
    binary = descriptor(spec['native_binary'], 16 << 20)
    if spec['native_binary']['path'] != nb['binary_path'] or pin(binary)['sha256'] != nb['binary_sha256']:
        raise ValueError('Exact actual standalone native executable')
    C.keep(retain, 'iw.actual_native_binary', {'descriptor': spec['native_binary'], 'raw': binary})
    hard = Path(root) / 'dependencies/accepted_parent/dependencies/same_point/dependencies/hard_gc'
    mf = parse(read(hard / 'SOURCE_MANIFEST.json'))
    utility_sources = ('source/gh_terminal.py', 'source/gh_codec.py',
        'dependencies/gc/source/gc_contract.py', 'dependencies/gc/source/gc_objective.py',
        'dependencies/gc/source/gc_reverse.py', 'dependencies/gc/source/gc_cells.py',
        E.PAIRED_REL + '/dependencies/base/vendor/ndu_weighted_driver.py',
        E.PAIRED_REL + '/dependencies/base/core/modal_native_adapter.py',
        E.PAIRED_REL + '/dependencies/base/research/mm4_fees.py')
    external = {'source_words': {n: pin(read(hard / n, mf['files'][n], 1 << 20)) for n in utility_sources},
        'external_eta': 4.0, 'joint_quality': '(mean(q_T,q_I,q_A,q_V)+min(q_T,q_I,q_A,q_V))/2',
        'J': 'original raw action/context entropic CE; native C0; original fee positions',
        'H': 'original normalized gross modal event/action/context CE; reporting only',
        'price': '1/2000 exact Fraction; frozen model tariff, not hardware metering',
        'preference_parameters': 'original WEIGHT/BIAS/BASE/SCALE words, never updated',
        'preference_values': 'recomputed from actual current root state',
        'preference_pullback': 'native full_state once; diagnostic coefficient bars not added again',
        'risk_preference_or_external_utility_calibration_claimed': False}
    if C.ETA != 4.0 or C.PRICE.numerator != 1 or C.PRICE.denominator != 2000:
        raise ValueError('Exact original external eta and price')
    C.keep(retain, 'iw.frozen_external_objective_contract', external)
    return {'base': base, 'kernel': kernel, 'owner': owner, 'control': control,
        'public': public, 'price': price, 'paired': paired, 'native_binding': nb,
        'exports': spec['target_exports'], 'provider_source': mf['files']['source/gh_terminal.py']['sha256'],
        'frozen': saved_checkpoint.frozen_words(base, kernel), 'learned': learned,
        'external_objective_contract': external}


def unchanged(inputs):
    import gc_contract as C
    import saved_checkpoint
    import modal_proposals as proposals
    saved_checkpoint.require_frozen(inputs['base'], inputs['kernel'], inputs['frozen'])
    if C.value_identity('encoder-GC-fixed-owner', proposals.arrays(inputs['owner'], inputs['control'])) != inputs['learned']:
        raise ValueError('Only the separate shared projection W may change')
