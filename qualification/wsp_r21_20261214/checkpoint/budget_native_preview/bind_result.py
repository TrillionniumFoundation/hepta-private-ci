"""Bind the single native preview to the separately executed full-profile report.

This performs identity, byte-layout and integer-comparison checks only. It never
loads the native library, reruns inference, selects candidates or evaluates NDU.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import struct


ROOT = Path(__file__).resolve().parent
SOURCE = '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
CANDIDATE = 'b108884bf1d49f80108be2beb8125babba8a38221735f2cf22a723e7d2bf625b'
REPORT = 'dad27765159a3cf52d84ccb9f84bd5058302124bd1dd24bfa891d4db3ca93d55'
ATTEMPT = '2adaea02c46492281f385fb034dcbd7644d61fe7ea4766f389d5993bcdd775c6'
RESULT = 'bc4165e4ab47cd2df8f1d569c55510cbf493cca7bccd902554f0506f7f4883b0'
SCRIPT = '34edc37811feb98ff1cedb8b39352449182d9b48dd26647738b615d02254491c'
LOCK = '9a6f4cbbf374577e73db9dd58465d17bd93ba9b7f2d6deac5c705b2ad5cf29e1'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def authenticated(path, expected):
    body = Path(path).read_bytes()
    require(sha256(body).hexdigest() == expected, 'identity differs: ' + Path(path).name)
    return body


def main(args):
    source = authenticated(args.source, SOURCE)
    candidate = authenticated(args.candidate, CANDIDATE)
    report = json.loads(authenticated(args.report, REPORT))
    attempt = json.loads(authenticated(ROOT / 'actual_budget_attempt.json', ATTEMPT))
    result = json.loads(authenticated(ROOT / 'actual_budget_result.json', RESULT))
    authenticated(ROOT / 'preview_once.py', SCRIPT)
    require(report['complete'] and report['lock_sha256'] == LOCK, 'incomplete or changed experiment')
    selected = [row for row in report['experiment']['candidates'] if row['id'] == 'direct_m1']
    require(len(selected) == 1, 'predeclared candidate is not unique')
    chosen = selected[0]
    verified = report['pinned_verification']['candidates']['direct_m1']
    require(chosen['filename'] == 'direct_m1.safetensors' and chosen['margin'] == 1,
            'candidate is not the predeclared direct m=1')
    require(all(x['candidate_sha256'] == CANDIDATE for x in (attempt, result))
            and chosen['sha256'] == verified['sha256'] == CANDIDATE,
            'candidate identity differs across evidence')
    require(attempt['script_sha256'] == SCRIPT and result['attempt_sha256'] == ATTEMPT,
            'preview execution chain differs')
    require(all(x['norm_evidence_identity_only']['sha256'] == REPORT for x in (attempt, result)),
            'preview does not bind this full report')
    require(report['experiment']['source_sha256'] == SOURCE
            and report['pinned_verification']['pins']['source'] == SOURCE,
            'full report uses a different source')
    require(report['pinned_verification']['actual_pinned_norm_report'] is True
            and report['pinned_verification']['source_files_unchanged'] is True
            and verified['all_exact_norms_match_solver'] is True
            and verified['effective_output_bits_match_solver'] is True,
            'actual independent profile verification is incomplete')
    require(chosen['exact_squared_norms'] == verified['exact_squared_norms'],
            'independent norm integers disagree')
    exact = verified['exact_squared_norms']
    require(set(exact) == {'scorer.1', 'scorer.3', 'act_head.2'}, 'full layer set differs')
    integer_pairs = {}
    for layer, row in exact.items():
        n, d = int(row['numerator_scaled_2p298']), int(row['denominator_scaled_2p298'])
        require(n >= 0 and d > 0, 'invalid exact norm')
        integer_pairs[layer] = (n, d)
    layer_pass = {name: 200 ** 2 * n <= d for name, (n, d) in integer_pairs.items()}
    global_pass = 400 ** 2 * sum(n for n, d in integer_pairs.values()) <= sum(d for n, d in integer_pairs.values())
    require(all(layer_pass.values()) and global_pass and chosen['actual_full_profile_pass']
            and verified['norm_report']['within_profile'], 'complete budget does not pass')
    require(len(source) == len(candidate) == 9988 and source[:472] == candidate[:472],
            'checkpoint extent or literal header differs')
    before = struct.unpack('<2379I', source[472:])
    after = struct.unpack('<2379I', candidate[472:])
    changed = [i for i, pair in enumerate(zip(before, after, strict=True)) if pair[0] != pair[1]]
    require(changed == list(range(1610, 2378)), 'changed coordinates differ from fixed A3 mask')
    require(all(math.isfinite(v[0]) for v in struct.iter_unpack('<f', candidate[472:])),
            'candidate has nonfinite F32 values')
    require(result['passed'] and result['private_applications'] == result['private_restorations'] == 1
            and result['source_file_unchanged'] and result['private_source_after_sha256'] == SOURCE
            and result['source_file_after_sha256'] == SOURCE
            and result['private_candidate_sha256'] == CANDIDATE,
            'single native application and recovery evidence differs')
    require(result['native_event']['forward_status_u64'] == result['native_event']['reverse_status_u64'] == 0,
            'native operation failed')
    require(not result['quality_evaluated'] and not result['production_admission']
            and not result['full_norm_report_recomputed_by_this_preview'],
            'preview scope differs')
    output = {'schema': 'hepta.wsp21.actual-budget-evidence-binding.v1', 'passed': True,
              'candidate_id': 'direct_m1', 'candidate_choice_fixed_before_results': True,
              'source_sha256': SOURCE, 'candidate_sha256': CANDIDATE,
              'public_result_sha256': REPORT, 'experiment_lock_sha256': LOCK,
              'attempt_sha256': ATTEMPT, 'native_result_sha256': RESULT,
              'preview_script_sha256': SCRIPT,
              'binding_script_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
              'actual_profile_implementation': report['pinned_verification']['pins'],
              'profile_execution_sources': report['files'],
              'actual_pinned_norm_report': verified['norm_report'],
              'exact_squared_norms_scale_2p298': exact,
              'rechecked_report_integer_layer_pass': layer_pass,
              'rechecked_report_integer_global_pass': global_pass,
              'header_prefix_unchanged_bytes': 472, 'changed_f32_words': len(changed),
              'protected_f32_words': 1611, 'protected_words_changed': 0,
              'native_applications': 1, 'native_restorations': 1, 'source_file_unchanged': True,
              'model_forward_rerun_by_binding': False, 'full_norm_recomputed_from_weights_by_binding': False,
              'quality_evaluated_by_preview_or_binding': False,
              'end_to_end_ndu_verified': False, 'production_admission': False,
              'scope': 'The separate actual budget pipeline provides model-forward and full-profile evidence. This binding checks identities and reported exact integers; the native run supplies only one private byte application/readback/recovery. These are separate executions joined by the exact candidate SHA.'}
    path = ROOT / 'actual_budget_binding.json'
    with path.open('x') as file:
        file.write(json.dumps(output, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'passed': True, 'path': path.name, 'sha256': sha256(path.read_bytes()).hexdigest(),
                      'candidate_sha256': CANDIDATE, 'layer_pass': layer_pass, 'global_pass': global_pass}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('source', 'candidate', 'report'):
        parser.add_argument('--' + name, required=True, type=Path)
    main(parser.parse_args())
