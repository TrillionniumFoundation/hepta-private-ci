"""Audit saved public image evidence; never run models or load private tensors."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import zipfile

ARCHIVE_SHA = '48d7c001e32521164f55c0419cbbd35919b8492d2254f712aa44b44814f91e6a'
SUBSET_SHA = 'db5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def audit(base, public_archive):
    artifact, receipt, outer = (read(base/name) for name in ('ARTIFACT_REVIEW.json','RUN_RECEIPT.json','ROG_RUN_RECEIPT.json'))
    candidate = read(base.parent/'IMAGE_SOURCE_CANDIDATE.json')
    assert sha((base.parent/'IMAGE_SOURCE_CANDIDATE.json').read_bytes()) == '8bc0cb7cba790b460458a1371e1cbde8d75fc36735e76a5b2bbf4858b2833dfa'
    raw = public_archive.read_bytes()
    assert len(raw) == 48668 and sha(raw) == ARCHIVE_SHA
    checked_sources = {}
    with zipfile.ZipFile(public_archive) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist())) == 24
        assert set(archive.namelist()) == set(artifact['public_files'])
        for name in archive.namelist():
            value = archive.read(name)
            assert artifact['public_files'][name] == dict(bytes=len(value),sha256=sha(value))
            if name.startswith('source/science_repo/'):
                rel = name.removeprefix('source/science_repo/')
                assert receipt['source_identities']['science_repo/'+rel] == dict(bytes=len(value),sha256=sha(value))
                if rel.startswith('tools/'):
                    assert sha(value) == candidate['dependency_sources'][rel]
                elif rel.endswith('/text_models.py'):
                    assert sha(value) == candidate['dependency_sources']['../text_models.py']
                else:
                    assert (base.parent/Path(rel).name).read_bytes() == value
                checked_sources[rel] = sha(value)
            else:
                assert (base/name).read_bytes() == value
    assert len(checked_sources) == 11
    assert receipt['execution_passed'] and artifact['all_scientific_child_exit_codes_zero']
    assert not artifact['source_changed'] and not artifact['scientific_rerun']
    assert receipt['private_subset_identity']['sha256'] == SUBSET_SHA
    assert receipt['private_subset_identity']['bytes'] == 1148663
    assert outer['private_inputs']['fashion_subset.zip']['sha256'] == SUBSET_SHA
    assert outer['exit_code'] == 1 and not outer['timed_out']
    assert outer['outputs']['image_state_private_results.zip']['bytes'] == 4935850
    assert outer['outputs']['image_state_private_results.zip']['bytes'] > 4*1024*1024
    assert artifact['private_fragments_created'] == 3 and artifact['original_archives_unchanged']
    assert artifact['private_reassembled_sha256'] == outer['outputs']['image_state_private_results.zip']['sha256']
    for name in ('process.stdout.log','process.stderr.log'):
        value = (base/name).read_bytes()
        assert outer['outputs'][name]['bytes'] == len(value) and outer['outputs'][name]['sha256'] == sha(value)
    assert b'AssertionError' in (base/'process.stderr.log').read_bytes()
    assert read(base/'source_preparation/ORIGINAL_PREPARE_JOB_STATUS.json')['exit_code'] == 1
    corrected = read(base/'source_preparation/corrected_readback.stdout.log')
    assert corrected['canonical_roundtrip_verified'] and corrected['archive_sha256'] == SUBSET_SHA
    for phase, result in receipt['phase_results'].items():
        assert result['exit_code'] == 0 and not result['timed_out']
        for stream in ('stdout','stderr'):
            assert sha((base/'logs'/f'{phase}.{stream}.log').read_bytes()) == result[stream+'_sha256']
    assert outer['cpu_affinity_count'] == outer['threads'] == 2
    assert outer['memory_max_bytes'] == 2147483648 and not outer['environment_modified']
    report = read(base/'results/AGGREGATE.json')
    assert report['completed'] and report['subset_sha256'] == SUBSET_SHA
    assert report['configuration'] == dict(batch=32,eval_every=50,lr=.001,seed=2953,steps=100,threads=2)
    assert report['source']['split_ranking_seed'] == 2951
    assert report['source']['original_pixels_unchanged'] and not report['source']['labels_used_for_training_or_selection']
    assert report['source']['splits'] == corrected['splits']
    assert [arm['kind'] for arm in report['runs']] == ['hcsn_state','mlp']
    assert len({arm['training_batch_index_sha256'] for arm in report['runs']}) == 1
    results = {}
    for arm in report['runs']:
        kind = arm['kind']; params = arm['parameters']
        config_path = base/'results'/arm['config']['file']; config=read(config_path)
        qualification = read(base/'results'/f'{kind}.QUALIFICATION.json')
        assert sha(config_path.read_bytes()) == arm['config']['sha256'] == qualification['configuration_sha256']
        assert config['checkpoint'] == arm['checkpoint']
        assert qualification['checkpoint_sha256'] == arm['checkpoint']['sha256']
        assert qualification['reference_sha256'] == arm['reload_reference']['sha256']
        assert qualification['subset_sha256'] == SUBSET_SHA
        assert qualification['passed'] and all(qualification['gates'].values())
        assert qualification['raw_pixel_target_detached_for_input_derivative'] and not qualification['actual_state_detached']
        assert arm['first_update_gradient']['passed'] and arm['selected_parameter_changes']['all_active_groups_updated']
        assert arm['selected_parameter_changes']['inactive_unchanged']
        assert qualification['trained_parameter_changes'] == arm['selected_parameter_changes']
        assert arm['train_image_presentations'] == 3200 and arm['train_pixel_targets'] == 2508800
        history = arm['validation_history']
        assert [entry['step'] for entry in history] == [0,50,100]
        assert min(history,key=lambda entry:(entry['validation']['mse'],entry['step']))['step'] == arm['selected_step'] == 100
        assert sum(item['parameters'] for item in params['tensors']) == params['allocated_parameters']
        assert sum(item['parameters'] for item in params['tensors'] if item['trainable']) == params['active_parameters']
        for metric in arm['test'].values():
            assert metric['images'] == 256 and metric['pixels'] == 200704
            assert sum(value['count'] for value in metric['per_class'].values()) == 256
            weighted = sum(value['count']*value['mse'] for value in metric['per_class'].values())/256
            assert abs(weighted-metric['mse']) < 2e-14
            assert abs(-10*math.log10(metric['mse'])-metric['psnr_from_global_mse_db']) < 2e-13
        assert all(math.isfinite(value) and value>0 for value in qualification['actual_state_gradient_squared_l2'])
        assert qualification['input_gradient_squared_l2'] > 0 and qualification['encoded_intermediate_gradient_squared_l2'] > 0
        for name in ('independent_reload_max_abs_error','state_only_decode_max_abs_error','swap_matches_donor_output_max_abs_error','zero_state_across_input_output_spread'):
            assert qualification['diagnostics'][name] == 0
        results[kind] = dict(selected_step=arm['selected_step'],test=arm['test'],parameters=params,
            train_and_validation_seconds=arm['train_and_validation_seconds'],arm_elapsed_seconds=arm['elapsed_seconds'],
            qualification=qualification,intervention_effects=arm['intervention_effects'])
    hcsn, mlp = results['hcsn_state'], results['mlp']
    assert hcsn['parameters']['allocated_parameters']-hcsn['parameters']['active_parameters'] == 2112
    baseline = report['training_mean_image_baseline']['test']
    return dict(schema='hepta.image-state-independent-saved-evidence-review.v1',passed=True,
        scientific_models_rerun=0,private_media_or_tensors_loaded=False,public_archive_sha256=ARCHIVE_SHA,
        all_11_scientific_and_provenance_sources_pinned=True,source_identities=checked_sources,
        local_live_upstream_not_assumed_equal_to_historical_run=True,subset_sha256=SUBSET_SHA,
        same_training_stream=True,validation_only_selection=True,both_actual_state_qualifications_passed=True,
        scientific_child_exit_codes=[receipt['phase_results'][name]['exit_code'] for name in ('train','qualify_hcsn_state','qualify_mlp')],
        scientific_wall_seconds=receipt['scientific_elapsed_seconds'],original_outer_exit_code=outer['exit_code'],
        original_source_prepare_failure_preserved=True,original_packaging_failure_preserved=True,
        artifact_split_verified_from_runtime_receipt=True,private_artifact_reassembled_independently_here=False,
        training_mean_image_test=baseline,arms=results,
        hcsn_relative_mse_reduction_vs_mlp=1-hcsn['test']['normal']['mse']/mlp['test']['normal']['mse'],
        hcsn_relative_mse_reduction_vs_train_mean=1-hcsn['test']['normal']['mse']/baseline['mse'],
        hcsn_training_and_validation_time_ratio_vs_mlp=hcsn['train_and_validation_seconds']/mlp['train_and_validation_seconds'],
        hcsn_dense_forward_mac_ratio_vs_mlp=hcsn['parameters']['dense_forward_macs_per_image']/mlp['parameters']['dense_forward_macs_per_image'],
        limitations=['One seed and one small fixed subset; not a broad superiority claim.',
            '28x28 grayscale reconstruction only; no text-to-image, shared multimodal generator or NDU policy.',
            'HCSN uses substantially more forward MACs and measured training time than MLP here.',
            'Saved-report and source-identity audit; no independent repeat of private-image inference.',
            'Fashion-MNIST had prior project exposure; held out for this run is not source-new.'])


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--public-archive',type=Path,required=True)
    parser.add_argument('--base',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=audit(args.base,args.public_archive)
    if args.output.exists():
        raise ValueError('new independent-review output required')
    raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    args.output.write_bytes(raw)
    print(json.dumps(dict(passed=result['passed'],sha256=sha(raw),bytes=len(raw),scientific_models_rerun=0)))
