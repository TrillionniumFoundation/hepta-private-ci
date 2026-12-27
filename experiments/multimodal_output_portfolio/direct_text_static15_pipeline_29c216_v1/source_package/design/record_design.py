"""Metadata-only design sealing: no NumPy or candidate imports/calls."""
from pathlib import Path
import ast
import hashlib
import json
import os

ROOT = Path('/workspace/scratch/29c21622cfa1')
HERE = Path(__file__).resolve().parent
DIRECT = Path('/workspace/scratch/93254713cb3c/hepta-private-ci/experiments/multimodal_output_portfolio/supervised_direct_once_20261227_9325')
PARENT = ROOT / 'ndu_independent_direct_once_v1/source/dependencies/parent'
REFERENCE = ROOT / 'root_direct_shared_text_construct_v2/first_reference_v2'


def identity(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()
    path = HERE / name
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(HERE, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise OSError('Design metadata full readback failed')
    return identity(path)


def main():
    source_bindings = []
    for directory, expected in (
        (PARENT, '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'),
        (DIRECT / 'frozen_source', 'ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155'),
    ):
        pin = identity(directory / 'SOURCE_MANIFEST.json')
        if pin['sha256'] != expected:
            raise ValueError('Original source manifest changed')
        manifest = json.loads((directory / 'SOURCE_MANIFEST.json').read_bytes())
        files = {}
        for name, want in manifest['files'].items():
            p = Path(name)
            if p.is_absolute() or '..' in p.parts:
                raise ValueError('Relative source member required')
            actual = identity(directory / p)
            if {k: actual[k] for k in ('bytes', 'sha256')} != want:
                raise ValueError('Original source member mismatch: ' + name)
            files[name] = actual
        source_bindings.append({'root': str(directory), 'manifest': pin, 'files': files,
                                'body_review_claim': 'Only explicitly listed bodies; others byte identity only'})

    after = json.loads((DIRECT / 'original/CHECKPOINTS.json').read_bytes())['after']
    checkpoint = identity(DIRECT / 'original/NEW11_AFTER.npz')
    if {k: checkpoint[k] for k in ('bytes', 'sha256')} != {k: after[k] for k in ('bytes', 'sha256')}:
        raise ValueError('Original after checkpoint changed')
    parameters = json.loads((REFERENCE / 'PARAMETERS.json').read_bytes())
    candidate = {}
    for name in ('T_weight', 'T_bias'):
        pin = identity(REFERENCE / parameters[name]['path'])
        if {k: pin[k] for k in ('bytes', 'sha256')} != {k: parameters[name][k] for k in ('bytes', 'sha256')}:
            raise ValueError('Candidate saved F64 words changed')
        candidate[name] = dict(pin, shape=parameters['shapes'][name], dtype='<f8')
    reference_result = json.loads((REFERENCE / 'RESULT.json').read_bytes())
    if reference_result['execution_passed'] is not True or reference_result['candidate_correct_all_eight'] is not True:
        raise ValueError('Root supplied reference result identity scope')

    previous = json.loads((DIRECT / 'original/ALL_HARD_PAYLOAD_COMPARISONS.json').read_bytes())
    static15_pins = [r for r in previous['pairs'] if r['key'] == ['static', 15]]
    if len(static15_pins) != 8:
        raise ValueError('Eight saved Direct-after mask15 payload identities')
    exposed = json.loads((DIRECT / 'frozen_source/DEPENDENCIES.json').read_bytes())
    # Exposed target/export bodies are NOT opened by this metadata script.
    raw_source = ROOT / 'root_direct_text_boundary_actual_v1/original/science'
    reference_sources = {n: identity(raw_source / n) for n in ('RAW_after_0.json', 'RAW_after_1.json')}
    for name, pin in reference_sources.items():
        if {k: pin[k] for k in ('bytes', 'sha256')} != reference_result['inputs'][name]:
            raise ValueError('Saved boundary input identity')

    input_binding = {
        'schema': 'ndu.direct-text-fixed-static15.input-design.v1',
        'actual_execution_authorized': False,
        'candidate_source_design_only': True,
        'original_direct_source': identity(DIRECT / 'frozen_source/SOURCE_MANIFEST.json'),
        'original_parent_source': identity(PARENT / 'SOURCE_MANIFEST.json'),
        'original_environment_contract': identity(PARENT / 'bindings/ENVIRONMENT_LOCK.json'),
        'original_fee_contract': identity(PARENT / 'bindings/ORIGINAL_T_FEE_CONTRACT.txt'),
        'original_public_binding_sha256': '170f1026b7e7536d9c94f4845b9f505fbb830b0cc36dae12658a37cf2b9aae2d',
        'original_after_checkpoints_manifest': identity(DIRECT / 'original/CHECKPOINTS.json'),
        'original_after_npz': checkpoint,
        'original_after_metadata': after,
        'candidate_parameter_manifest': identity(REFERENCE / 'PARAMETERS.json'),
        'candidate_F64_files': candidate,
        'root_reference_result': identity(REFERENCE / 'RESULT.json'),
        'reference_result_scope': reference_result['scope'],
        'reference_full_returns': [dict(item['retained_full_return'], row=item['row'], slot=item['slot'])
                                   for item in reference_result['rows']],
        'reference_source_after_raw': reference_sources,
        'original_full_hard_comparisons': identity(DIRECT / 'original/ALL_HARD_PAYLOAD_COMPARISONS.json'),
        'original_after_static15_payload_pins': static15_pins,
        'original_hard_after': identity(DIRECT / 'original/HARD_AFTER.json'),
        'original_status': identity(DIRECT / 'original/STATUS.json'),
        'original_direct_independent_readback': identity(DIRECT / 'independent_readback/RESULT.json'),
        'original_direct_archive': {'bytes': 197206803,
            'sha256': '2134a4aa4ad26fbdd5e9190495127b04a4e94be462615922f78ce9874a9327b4',
            'path': '/home/qian-qi/work/ndu-supervised-direct-93254713-20261227-v1/actual_v1.original.zip'},
        'exposed_export_dependencies_metadata_only': exposed,
        'original_fixed_terminal_identity': '9cbd73f2116f7c3d9b580d519373cb1d6f5547fcc48ea4268e53767491d40ebd',
        'frozen_base_identity': 'f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66',
        'frozen_kernel_identity': '6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666',
        'new_target_source_reads': 0,
        'new_model_codec_native_calls': 0,
        'stored_parameter_words_only_hashed_not_decoded_or_evaluated': True,
    }
    # Require the two already-specified identities to equal the saved original.
    cp_all = json.loads((DIRECT / 'original/CHECKPOINTS.json').read_bytes())
    for key in ('frozen_base_identity', 'frozen_kernel_identity'):
        if input_binding[key] != cp_all[key]:
            raise ValueError('Original saved base/kernel identity changed')
    write('INPUT_PINS.json', input_binding)
    write('SOURCE_BINDINGS.json', {'schema': 'ndu.direct-text-fixed-static15.source-design.v1',
                                  'originals_unchanged': True, 'sources': source_bindings})

    bodies = [
        PARENT / 'core/modal_execution.py', PARENT / 'core/modal_actuators.py',
        PARENT / 'core/modal_proposals.py', PARENT / 'core/visible_modal_critic.py',
        PARENT / 'core/modal_recording.py', PARENT / 'research/mm4_direct.py',
        PARENT / 'research/mm4_fees.py', PARENT / 'vendor/text_block.py',
        DIRECT / 'frozen_source/direct_live.py', DIRECT / 'frozen_source/direct_target_cache.py',
        DIRECT / 'frozen_source/saved_checkpoint.py', DIRECT / 'frozen_source/run_direct_once.py',
        DIRECT / 'frozen_source/vector_retention.py', DIRECT / 'frozen_source/once_support.py',
        DIRECT / 'frozen_source/science_common.py', DIRECT / 'frozen_source/direct_support.py',
    ]
    read_list = []
    for p in bodies:
        raw = p.read_bytes()
        ast.parse(raw, filename=str(p))
        read_list.append(dict(identity(p), read_scope='Previously and/or this task full-body static read; no import'))
    # Identity/AST of complete source is distinct from a body review range.
    read_list[0]['read_scope'] = 'Root/static/emit and related validation re-read; paid branch middle is outside this task; not claimed full-module re-review'
    read_list[1]['read_scope'] = 'Owner domain/constructors/output/stencil/forward/validate_return read; reverse body outside task; not claimed full-module review'
    read_list[3]['read_scope'] = 'Lines1-155: owner binding/forward/local pullback/soft policy interface; remaining policy tail outside this task'
    write('READ_LIST.json', {'schema': 'ndu.direct-text-fixed-static15.read-list.v1',
                             'files': read_list, 'candidate_functions_executed': 0,
                             'target_export_bodies_read': 0, 'remote_calls': 0})
    calls = json.loads((HERE / 'CALL_PLAN.json').read_bytes())
    if sum(calls['core_named_calls'].values()) != calls['core_named_total']:
        raise ValueError('Static call plan does not add up')
    write('DESIGN_CHECKS.json', {'passed': True, 'original_source_members_byte_checked':
                                sum(len(x['files']) for x in source_bindings),
                                'body_AST_only': len(bodies), 'core_named_plan_sum': 81,
                                'candidate_F64_arrays_hash_checked': 2,
                                'original_after_NPZ_hash_checked': 1,
                                'original_static15_payload_pins': 8,
                                'source_or_original_mutations': 0, 'candidate_imports': 0,
                                'model_codec_native_FD_operations': 0,
                                'target_export_body_reads': 0, 'remote_calls': 0,
                                'complete_executable_profile_frozen': False})
    files = {p.name: identity(p) for p in sorted(HERE.iterdir()) if p.is_file()}
    write('DELIVERY_INDEX.json', {'schema': 'ndu.direct-text-fixed-static15.design-delivery.v1', 'files': files})
    write('HANDOFF.json', {
        'schema': 'ndu.direct-text-fixed-static15.design-handoff.v1',
        'status': 'MINIMAL_CONCRETE_DESIGN_READY_NO_EXECUTION',
        'plan': identity(HERE / 'PLAN_ZH.md'), 'inputs': identity(HERE / 'INPUT_PINS.json'),
        'sources': identity(HERE / 'SOURCE_BINDINGS.json'), 'checks': identity(HERE / 'DESIGN_CHECKS.json'),
        'call_plan': identity(HERE / 'CALL_PLAN.json'), 'index': identity(HERE / 'DELIVERY_INDEX.json'),
        'distinct_interfaces': ['8-payload fixed-static15 seal instead of old128 gate',
                                'unchanged critic words with new actuator-bound identity',
                                'fixed-mask frame only, no16-mask generation or scoring'],
        'next': 'Implement the minimal isolated wrappers, freeze whole-job counters/dependencies, peer, root-only launch',
        'old_source_or_results_changed': False, 'scientific_operations': 0,
    })
    print(json.dumps({'handoff': identity(HERE / 'HANDOFF.json'), 'checks': identity(HERE / 'DESIGN_CHECKS.json')}))


if __name__ == '__main__':
    main()
