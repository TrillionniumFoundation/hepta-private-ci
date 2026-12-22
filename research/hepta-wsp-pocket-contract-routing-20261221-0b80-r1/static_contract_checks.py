"""Read pinned source/JSON and verify scalar metadata only; never import model code.

This is not a calibration application, inference, fit or new budget experiment.
It checks the represented binary64 metadata as exact rational numbers. The
derived support statement concerns the real program with these coefficients,
not a proof of every floating-point execution of apply().
"""
from __future__ import annotations
import ast
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PINNED = {
    'bound_artifacts/candidate.original.private.json': '4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9',
    'bound_artifacts/parent.original.private.json': 'e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904',
    'bound_artifacts/job.original.private.json': '22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7',
    'bound_artifacts/prior_saved_calibration_summary.json': '4e918db6f949071b154596bbb73cae034cc7b01e5eae81bd6ff0121ebed4559f',
    'bound_sources/common.py': '09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f',
    'configured_release_566/model.py': 'eb1603de93f3ed833b7cd2f47ea8bb085efb65180ea04a918b470a598ea5910b',
    'configured_release_566/resident_train.py': 'b67a507617edfce113fb0df115d76dae736dbeab3b16ccdacb43f636c3883406',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def data(name):
    return json.loads((ROOT/name).read_bytes())


def segment(source, name):
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(source, node)
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.get_source_segment(source, node)
    raise AssertionError(name)


def represented(x):
    assert type(x) is float
    return F(*x.as_integer_ratio())


def scalar(x):
    return {'saved_decimal': x, 'float_hex': x.hex(),
            'exact_binary64_rational': str(represented(x))}


def main():
    job = data('bound_artifacts/job.original.private.json')
    candidate = data('bound_artifacts/candidate.original.private.json')
    parent = data('bound_artifacts/parent.original.private.json')
    inputs = []
    for name, expected in PINNED.items():
        raw = (ROOT/name).read_bytes()
        assert sha(raw) == expected, name
        inputs.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw),
                       'binding': 'fixed_original_identity'})
    for folder in ('sources', 'bound_sources'):
        for path in sorted((ROOT/folder).glob('*.py')):
            raw = path.read_bytes()
            ast.parse(raw)
            if path.name == 'common.py':
                assert git_blob(raw) == '45b5e2a43d437cb50e4ac41320c4c18181749cda'
                binding = 'pinned_upstream_CODE_BLOBS'
            else:
                assert job['runtime_sha256']['learn/laya_cell/'+path.name] == sha(raw), path.name
                binding = 'original_job.runtime_sha256'
            inputs.append({'path': str(path.relative_to(ROOT)), 'bytes': len(raw),
                           'sha256': sha(raw), 'binding': binding})
    for item in data('runtime_sources/SOURCE_PINS.json'):
        path = ROOT/'runtime_sources'/Path(item['path']).name
        raw = path.read_bytes()
        assert git_blob(raw) == item['git_blob_sha'], item['path']
        inputs.append({'path': str(path.relative_to(ROOT)), 'bytes': len(raw),
                       'sha256': sha(raw), 'binding': item})

    assert candidate['candidate_id'] == '8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a'
    assert candidate['adapter_sha256'] == '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
    assert candidate['parent_id'] == parent['candidate_id'] == job['parent_id']
    assert candidate['profile'] == job['profile']
    assert job['profile']['per_layer_relative_limit'] == .005
    assert job['profile']['global_relative_limit'] == .0025
    assert candidate['automatic_cutover'] is False and job['automatic_trading'] is False
    original = (ROOT/'bound_sources/model.py').read_text()
    installed = (ROOT/'configured_release_566/model.py').read_text()
    assert segment(original, 'norm_report') == segment(installed, 'norm_report')
    assert segment(original, 'PROFILE') == segment(installed, 'PROFILE')
    train = (ROOT/'bound_sources/resident_train.py').read_text()
    assert train.count("optimizer.step();norm=cell.norm_report();applied=norm['within_profile']") == 2
    assert train.count('if not applied:cell.restore_trainable(saved);optimizer.load_state_dict(opt)') == 2
    assert "c.get('profile')!=PROFILE:raise ContractError('RESIDENT_PROFILE_CHANGED')" in train
    predict = (ROOT/'bound_sources/resident_predict.py').read_text()
    assert predict.index('parent_probs,p,a=_prediction_outputs(') < predict.index('probs=price_calibration.apply(')
    assert 'norm_report' not in predict
    calibration = (ROOT/'bound_sources/resident_price_calibration_v3.py').read_text()
    apply_source = segment(calibration, 'apply')
    assert 'prior-weight*mean+weight*value' in apply_source
    assert 'return [v/total for v in values]' in apply_source
    assert 'clip' not in '\n'.join(line for line in apply_source.splitlines() if not line.strip().startswith('#'))

    p = candidate['price_calibration']
    assert p['profile_id'] == '8090d993d55edf69e86639f053f02c78325e3f0e01f4351a76ba85ea89a9ec3c'
    assert p['adapter_sha256'] == candidate['adapter_sha256']
    assert p['training_rows'] == 32 and p['real_target_class_counts'] == [0,5,8,9,5,4,1]
    assert len(candidate['final_price_raw_forward_receipts']) == 32
    assert p['train_prior_probs'] == [(n+1)/39 for n in p['real_target_class_counts']]
    alpha, maximum = map(represented, (p['model_weight'], p['model_weight_max']))
    means = list(map(represented, p['mean_training_raw_probs']))
    priors = list(map(represented, p['train_prior_probs']))
    assert 0 <= alpha <= maximum < F(91,1000)
    assert means[3] < F(41,500)
    assert all(0 <= value <= 1 for value in means+priors)
    excluded = [0,1,4,5,6]
    bounds = []
    for k in excluded:
        assert means[k] > F(1,25)
        # This looser bound is valid for the actual stored dyadics. The exact
        # rational prior difference -4/39 must not silently replace them.
        assert priors[k]-priors[3] < -F(1,10)
        bounds.append({'class': k, 'prior_difference_exact': str(priors[k]-priors[3]),
                       'prior_difference_strict_upper': '-1/10',
                       'mean_strict_lower': '1/25'})
    coarse = -F(1,10)+F(91,1000)*(1-F(1,25)+F(41,500))
    assert coarse == -F(2589,500000) and coarse < 0
    source_ideal = -F(4,39)+F(91,1000)*F(521,500)
    assert source_ideal == -F(150971,19500000)
    result = {
        'schema':'hepta-pocket-contract-source-audit-v1',
        'status':'READ_ONLY_SOURCE_AND_SCALAR_METADATA_CHECKS_PASSED',
        'source_sha256':sha(Path(__file__).read_bytes()),
        'input_pins':inputs,
        'configured_566_PROFILE_and_norm_report_equal_original':True,
        'current_running_service_identity':'NOT_REVERIFIED_NO_LIVE_DEPLOYMENT_CLAIM',
        'old_native_Rust_bridge_implementation':'NOT_SOURCE_REVIEWED',
        'training_guard_revert_occurrences':2,
        'fixed_V3_family':{
            'coefficient_scope':'stored prior and mean; every real alpha in [0, stored model_weight_max]',
            'apply_scope':'ideal real arithmetic with the exact represented metadata values; common positive normalization',
            'alpha':scalar(p['model_weight']), 'alpha_max':scalar(p['model_weight_max']),
            'means':[scalar(x) for x in p['mean_training_raw_probs']],
            'priors':[scalar(x) for x in p['train_prior_probs']],
            'strict_metadata_inequalities':bounds,
            'uniform_strict_upper_vs_class3':str(coarse),
            'excluded_argmax_classes':excluded, 'not_excluded_classes':[2,3],
            'original_train32_correct_count_upper':17,
            'correct_count_upper_is_not_measured_accuracy':True,
            'actual_F64_all_inputs_verification_performed':False,
            'refitted_mean_or_prior_covered':False,
        },
        'counts':{'new_model_forward':0,'new_encoder_forward':0,'new_tail_forward':0,
                  'new_calibration_application':0,'new_fit':0,'new_gradient_step':0,
                  'new_weight_patch':0,'new_budget_event':0,'production_configuration_change':0},
        'original_552_status':'FAILED_CPU_BOUNDARY_AND_NOOP_UNCHANGED',
    }
    out = ROOT/'output';out.mkdir(exist_ok=True)
    raw=(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    with (out/'STATIC_RESULT.json').open('xb') as f:f.write(raw)
    manifest={'STATIC_RESULT.json':{'bytes':len(raw),'sha256':sha(raw)}}
    with (out/'OUTPUT_MANIFEST.json').open('x') as f:json.dump(manifest,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'status':result['status'],'metadata_inputs':len(inputs),
                      'support_upper':str(coarse),'no_model_calibration_or_fit_executed':True}))


if __name__ == '__main__':
    main()
