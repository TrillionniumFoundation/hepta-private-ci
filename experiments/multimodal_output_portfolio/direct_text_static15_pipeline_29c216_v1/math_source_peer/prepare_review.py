"""Read-only identity closure of this semantic review; no candidate imports."""
from pathlib import Path
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent
PIPELINE = Path('/workspace/scratch/29c21622cfa1/runtime_hia_direct_text_pipeline_v1')
SOURCE = PIPELINE / 'source'
EXPECTED_MF = '9f9734f3287a0662106cb2609be120c394e6358fcd448679ee22463a65bc11cc'
READS = {
    'fixed_checkpoint.py': 'full: replacement and unchanged nontext words',
    'fixed_static15.py': 'full: fixed frame, generation and hard metric/fee; no execution approval',
    'fixed_smooth.py': 'full: original forward seam',
    'fixed_inputs.py': 'admit_metadata/load_reference/compare_reference; normal/stream validation delegated to repo peer',
    'fixed_targets.py': 'full source: exposed target/terminal definition and reuse port; no target body read',
    'fixed_targets.patch': 'full explicit old-to-new target-port delta',
    'run_fixed.py': 'imports and scientific sequence through report at line244; final execution handlers not re-reviewed',
    'PROTOCOL_ZH.md': 'full scope; execution budgets are declarations, not new validation',
    'vendor_direct/direct_live.py': 'full: original static15 value and fee/CE; reverse not called here',
    'vendor_direct/supervised_terminal.py': 'full: fixed target definition, smooth SSE/softmin',
    'vendor_parent/core/modal_actuators.py': 'full: carry, modality independence, numeric/text expressions',
    'vendor_parent/core/modal_execution.py': 'Frame/validate/_frame/prepare_root/direct/common_static/static_subsets/emit; unused paid/reverse not approved',
    'vendor_parent/vendor/text_block.py': 'full: affine arithmetic, firstmax and verifier',
    'vendor_parent/vendor/natural400_media.py': 'full: composition and exact hard reward',
    'vendor_parent/vendor/memory_codec.py': 'serialize_integers/compose/assert_visible/reward_corruption_check',
    'vendor_parent/vendor/neural_media_codecs.py': 'constants/framing/emit/decode/edit_distance/quality/joint_quality',
    'vendor_parent/vendor/natural400_objective_adaptive_actor_native.py': 'ETA/_ce/_context and source scope only',
    'vendor_parent/research/mm4_fees.py': 'full: policy, per-row original fee semantics',
    'vendor_parent/SOURCE_MANIFEST.json': 'metadata and selected inherited callees',
    'vendor_direct/SOURCE_MANIFEST.json': 'metadata and selected inherited callees',
    'vendor_parent/INHERITANCE_PINS.json': 'metadata layout only',
    'fixed_evidence.py': 'opened incidentally; no independent retention approval given',
}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + '\n').encode()
    with (ROOT / name).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if (ROOT / name).read_bytes() != raw:
        raise IOError('complete metadata readback')
    return {'path': name, **pin(raw)}


def main():
    if (ROOT / 'HANDOFF.json').exists():
        raise ValueError('new review only')
    raw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
    if pin(raw)['sha256'] != EXPECTED_MF:
        raise ValueError('author manifest differs')
    manifest = json.loads(raw)['files']
    reads, checks = [], []
    for name, scope in READS.items():
        got = pin((SOURCE / name).read_bytes())
        matched = got == manifest[name]
        checks.append({'member': name, 'matches_frozen_manifest': matched})
        if not matched:
            raise ValueError('source identity differs: ' + name)
        reads.append({'path': str(SOURCE / name), **got, 'semantic_read_scope': scope})
    inherited = []
    for prefix in ('vendor_parent', 'vendor_direct'):
        old = json.loads((SOURCE / prefix / 'SOURCE_MANIFEST.json').read_bytes())['files']
        for name in READS:
            if name.startswith(prefix + '/'):
                relative = name[len(prefix) + 1:]
                if relative in old:
                    got = pin((SOURCE / name).read_bytes())
                    if got != old[relative]:
                        raise ValueError('selected inherited original changed: ' + name)
                    inherited.append({'member': name, 'matches_own_inherited_manifest': True, **got})
    save('READ_LIST.json', {'schema': 'ndu.direct-text.math-review.read-list.v1',
        'source_manifest': {'path': str(SOURCE / 'SOURCE_MANIFEST.json'), **pin(raw)},
        'members': reads, 'candidate_imports_or_function_execution': 0,
        'saved_target_body_or_media_or_array_value_reads': 0})
    save('SOURCE_IDENTITY_CHECKS.json', {'checks': checks, 'selected_inherited_callees': inherited,
        'scope': 'source identity metadata, not independent numerical experiments', 'all_passed': True})
    review = save('INDEPENDENT_REVIEW.json', {
        'schema': 'ndu.direct-text.math-review.v1',
        'verdict': 'NO_DETERMINATE_MATH_OR_METRIC_BLOCKER_IN_READ_SCOPE',
        'author_source_manifest_sha256': EXPECTED_MF,
        'theory': {'path': 'REVIEW_ZH.md', **pin((ROOT / 'REVIEW_ZH.md').read_bytes())},
        'accepted_conditions': ['same base23/kernel/input/beta/source and exactly two text replacements',
            'same root composed inputs; no previous text to numeric feedback',
            '752 actual F64 word equality and six numeric payload identities',
            'unchanged terminal/target definition and no new alignment',
            'per-row static_total[15] subtracted before each original context CE'],
        'scope_limits': ['no actual pipeline result', 'no predicted text/joint/CE gain',
            'no recursive NDU or hard-codec gradient', 'no seven-video evidence',
            'no duplicate execution/retention/normal/archive approval'],
        'numerical_model_codec_HIA_target_Git_calls': 0, 'frozen_sources_modified': False,
        'q13_transport_is_separate_new_package': 'ndu_text_q13_workload_transport_v1'})
    members = [{'path': file.name, **pin(file.read_bytes())} for file in sorted(ROOT.iterdir()) if file.is_file()]
    mf = save('SOURCE_MANIFEST.json', {'schema': 'ndu.direct-text.math-review.manifest.v1', 'members': members})
    hand = save('HANDOFF.json', {'schema': 'ndu.direct-text.math-review.handoff.v1', 'root': str(ROOT),
        'review': review, 'manifest': mf, 'status': 'FROZEN_SOURCE_ONLY_REVIEW',
        'verdict': 'no determinate blocker in read mathematical/metric scope',
        'actual_pipeline_execution_approval': False, 'actual_candidate_model_target_calls': 0,
        'source_modified': False, 'read_members': len(reads),
        'source_identity_check_count': len(checks), 'selected_inheritance_checks': len(inherited)})
    for file in ROOT.iterdir():
        if file.is_file(): file.chmod(0o444)
    print(json.dumps({'handoff': hand, 'manifest': mf, 'review': review,
        'source_checks': len(checks), 'inherited_checks': len(inherited), 'candidate_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
