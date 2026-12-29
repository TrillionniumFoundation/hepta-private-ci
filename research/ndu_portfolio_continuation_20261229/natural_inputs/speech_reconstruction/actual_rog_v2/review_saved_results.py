"""Reconcile all saved public speech evidence without loading media or weights."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import zipfile

ARCHIVE_SHA = 'b4485673efaeb4a809581c838837075215fba06835e268e37e9eca43f498f6d1'
SUBSET_SHA = 'a3b4cd020fba3a776e2a5ade622128e0dfabc9312881ffc92e2892cb4418cbf9'
SOURCE_SHA = 'beaca4fb849cad13103b2cffba913b3d7fdb5f15222da4ddd07187b3c38a757a'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def audit_source(base, report):
    pins = read(base.parent/'FSDD_RECORDING_PINS.json')
    records = {name: (size, digest) for name, size, digest in pins['records']}
    assert len(records) == pins['record_count'] == 3000
    assert sum(size for size, digest in records.values()) == pins['record_bytes'] == 21128848
    source = report['source']; summaries = {}
    assert source['source_archive_sha256'] == SOURCE_SHA and source['source_archive_bytes'] == 16628041
    assert source['all_3000_source_git_blobs_and_pcm_headers_verified']
    assert source['sample_rate'] == 8000 and source['samples_per_example'] == 4096
    assert source['speaker_disjoint'] and not source['standard_publisher_split_used']
    assert source['original_retained_pcm_unchanged'] and not source['labels_or_speaker_ids_fed_to_model']
    speakers = dict(train=['george','jackson','lucas','nicolas'], validation=['theo'], test=['yweweler'])
    used = set()
    for split, groups in speakers.items():
        record = source['splits'][split]; selected = []
        for speaker in groups:
            candidates = [name for name in records if name.split('_')[1] == speaker]
            ranked = sorted(candidates, key=lambda name: (hashlib.sha256(f'hepta-fsdd-subset-v1:2961:{speaker}:{name}'.encode()).digest(), name))
            selected.extend(ranked[:64])
        rows = record['records']
        assert [row['filename'] for row in rows] == selected and not used.intersection(selected)
        used.update(selected)
        assert len(rows) == record['count'] == 64*len(groups) and record['speakers'] == groups
        for row in rows:
            assert records[row['filename']] == (row['source_bytes'],row['git_blob_sha1'])
            assert row['source_start_sample'] == 0 and row['valid_samples'] == min(4096,row['original_samples'])
            assert row['discarded_tail_samples'] == max(0,row['original_samples']-4096)
        assert record['valid_samples'] == sum(row['valid_samples'] for row in rows)
        assert record['discarded_tail_samples'] == sum(row['discarded_tail_samples'] for row in rows)
        assert record['short_utterances'] == sum(row['original_samples']<4096 for row in rows)
        assert record['clipped_utterances'] == sum(row['original_samples']>4096 for row in rows)
        assert record['digit_counts'] == dict(Counter(str(row['digit']) for row in rows))
        summaries[split] = {key: record[key] for key in ('count','speakers','valid_samples','discarded_tail_samples','short_utterances','clipped_utterances','digit_counts')}
    return summaries


def audit_metric(metric, source_split, signal):
    assert metric['utterances'] == source_split['count'] and metric['valid_samples'] == source_split['valid_samples']
    assert metric['signal_mean_square'] == signal
    digits = metric['per_digit']
    assert sum(row['utterances'] for row in digits.values()) == metric['utterances']
    assert sum(row['valid_samples'] for row in digits.values()) == metric['valid_samples']
    assert {digit: row['utterances'] for digit,row in digits.items()} == source_split['digit_counts']
    weighted = sum(row['valid_samples']*row['mse'] for row in digits.values())/metric['valid_samples']
    assert abs(weighted-metric['mse']) < 2e-14
    assert abs(10*math.log10(signal/metric['mse'])-metric['snr_from_global_signal_and_error_db']) < 2e-12
    assert all(math.isfinite(metric[key]) for key in ('mse','mae','per_utterance_p90_mse','snr_from_global_signal_and_error_db'))


def audit(base, public_archive):
    artifact, receipt, outer = (read(base/name) for name in ('ARTIFACT_REVIEW.json','RUN_RECEIPT.json','ROG_RUN_RECEIPT.json'))
    candidate = read(base.parent/'SPEECH_SOURCE_CANDIDATE_V2.json')
    assert sha((base.parent/'SPEECH_SOURCE_CANDIDATE_V2.json').read_bytes()) == '0c8cab2d3fcba637c3e5dce77fac726d11fabe7dc1804b3dfbc2fcdead2e3305'
    raw = public_archive.read_bytes(); assert len(raw) == 262650 and sha(raw) == ARCHIVE_SHA
    checked_sources = {}
    with zipfile.ZipFile(public_archive) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(set(archive.namelist())) == 27
        assert set(archive.namelist()) == set(artifact['members'])
        for name in archive.namelist():
            value = archive.read(name); identity = dict(bytes=len(value),sha256=sha(value))
            assert artifact['members'][name] == identity
            if name.startswith('source/science_repo/'):
                rel = name.removeprefix('source/science_repo/')
                assert receipt['source_identities']['science_repo/'+rel] == identity
                if rel.startswith('tools/'):
                    assert sha(value) == candidate['upstream'][Path(rel).name]
                elif '/speech_reconstruction/' in rel:
                    relative = rel.split('/speech_reconstruction/')[1]
                    assert (base.parent/relative).read_bytes() == value
                    if relative in candidate['files']:
                        assert candidate['files'][relative]['sha256'] == sha(value)
                else:
                    relative = rel.split('/natural_inputs/')[1]
                    assert sha(value) == candidate['existing_scientific_dependencies'][relative]
                checked_sources[rel] = sha(value)
            else:
                assert (base/name).read_bytes() == value
    assert len(checked_sources) == artifact['source_input_count'] == 14 and artifact['sources_exact']
    assert receipt['execution_passed'] and artifact['execution_passed'] and artifact['all_archive_checks_passed']
    assert outer['exit_code'] == 0 and not outer['timed_out'] and outer['science_source_unchanged']
    assert not outer['environment_modified'] and outer['cpu_affinity_count'] == outer['threads'] == 2
    assert outer['memory_max_bytes'] == 2147483648 and outer['scientific_budget_seconds'] == 240
    assert receipt['private_subset_identity']['sha256'] == outer['private_inputs']['fsdd_subset.zip']['sha256'] == SUBSET_SHA
    for name, identity in artifact['private_archive_checks'].items():
        assert identity['bytes'] <= 4*1024*1024
        assert all(outer['outputs'][name][key] == identity[key] for key in ('bytes','sha256'))
    for name in ('process.stdout.log','process.stderr.log'):
        assert outer['outputs'][name]['sha256'] == sha((base/name).read_bytes())
    for phase, result in receipt['phase_results'].items():
        assert result['exit_code'] == 0 and not result['timed_out']
        for stream in ('stdout','stderr'):
            assert sha((base/'logs'/f'{phase}.{stream}.log').read_bytes()) == result[stream+'_sha256']
    failure = read(base.parent/'execution_failure_v1/RUN_RECEIPT.json')
    failure_review = read(base.parent/'execution_failure_v1/ARTIFACT_REVIEW.json')
    assert not failure['execution_passed'] and failure['phase_results']['train']['exit_code'] == 1
    assert failure['phase_results']['qualifications']['skipped'] and not failure_review['failure_summary']['training_weights_created']
    assert sha((base.parent/'execution_failure_v1/logs/train.stderr.log').read_bytes()) == failure['phase_results']['train']['stderr_sha256']
    assert sha((base.parent/'source_history/speech_models_v1.py').read_bytes()) == '6a033f056269197bda428437388804f27e43df82fd3cedf5440fc80e4ce2fe61'
    report = read(base/'results/AGGREGATE.json')
    assert report['completed'] and report['subset_sha256'] == SUBSET_SHA
    assert report['configuration'] == dict(batch=16,eval_every=50,lr=.001,seed=2963,steps=100,threads=2)
    splits = audit_source(base,report)
    for split, baselines in report['baselines'].items():
        signal = baselines['silence']['mse']
        for metric in baselines.values():
            audit_metric(metric,splits[split],signal)
        assert baselines['silence']['snr_from_global_signal_and_error_db'] == 0
    assert [arm['kind'] for arm in report['runs']] == ['hcsn_state','mlp']
    assert len({arm['training_batch_index_sha256'] for arm in report['runs']}) == 1
    results = {}
    for arm in report['runs']:
        kind, params = arm['kind'], arm['parameters']; config_path = base/'results'/arm['config']['file']
        config, qualification = read(config_path), read(base/'results'/f'{kind}.qualification.json')
        assert sha(config_path.read_bytes()) == arm['config']['sha256'] == qualification['configuration_sha256']
        assert config['checkpoint'] == arm['checkpoint'] and qualification['checkpoint_sha256'] == arm['checkpoint']['sha256']
        assert qualification['reference_sha256'] == arm['reload_reference']['sha256'] and qualification['subset_sha256'] == SUBSET_SHA
        assert qualification['passed'] and all(qualification['gates'].values())
        assert qualification['target_detached_for_input_derivative'] and not qualification['actual_state_detached']
        assert arm['first_update_gradient']['passed'] and arm['selected_parameter_changes']['all_active_groups_updated']
        assert arm['selected_parameter_changes']['inactive_unchanged'] and qualification['trained_parameter_changes'] == arm['selected_parameter_changes']
        assert arm['train_utterance_presentations'] == 1600 and arm['train_valid_sample_targets'] == 5532940
        assert arm['train_max_padded_samples'] == 6553600
        history = arm['validation_history']; assert [entry['step'] for entry in history] == [0,50,100]
        assert min(history,key=lambda entry:(entry['validation']['mse'],entry['step']))['step'] == arm['selected_step'] == 100
        for entry in history:
            audit_metric(entry['validation'],splits['validation'],report['baselines']['validation']['silence']['mse'])
        for metric in arm['test'].values():
            audit_metric(metric,splits['test'],report['baselines']['test']['silence']['mse'])
        assert sum(item['parameters'] for item in params['tensors']) == params['allocated_parameters']
        assert sum(item['parameters'] for item in params['tensors'] if item['trainable']) == params['active_parameters']
        assert all(math.isfinite(v) and v>0 for v in qualification['actual_state_gradient_squared_l2'])
        assert qualification['input_gradient_squared_l2']>0 and qualification['encoded_gradient_squared_l2']>0
        diagnostics = qualification['diagnostics']
        for name in ('independent_reload_max_abs_error','state_only_decode_max_abs_error','swap_matches_donor_output_max_abs_error','zero_state_across_input_output_spread','invalid_padding_output_max_abs_error','invalid_padding_state_max_abs_error','original_padding_input_gradient_max_abs'):
            assert diagnostics[name] == 0
        assert diagnostics['padding_probe_ignored_samples'] == 16499
        assert diagnostics['time_reversal_state_max_abs_change']>0 and diagnostics['time_reversal_output_max_abs_change']>0
        assert qualification['valid_lengths'] == [3942,1933,3074,3638,2320,3733,4096,4096]
        results[kind] = dict(selected_step=arm['selected_step'],test=arm['test'],validation_history=history,parameters=params,
            train_and_validation_seconds=arm['train_and_validation_seconds'],arm_elapsed_seconds=arm['elapsed_seconds'],
            qualification=qualification,intervention_effects=arm['intervention_effects'])
    hcsn, mlp = results['hcsn_state'],results['mlp']; baselines=report['baselines']['test']
    assert hcsn['parameters']['allocated_parameters']-hcsn['parameters']['active_parameters'] == 2112
    return dict(schema='hepta.speech-state-independent-saved-evidence-review.v2',passed=True,
        scientific_models_rerun=0,private_media_or_tensors_loaded=False,public_archive_sha256=ARCHIVE_SHA,
        aggregate_sha256=sha((base/'results/AGGREGATE.json').read_bytes()),all_14_input_sources_pinned=True,
        source_identities=checked_sources,source_splits=splits,subset_sha256=SUBSET_SHA,
        original_cache_failure_preserved=True,v1_optimizer_updates=0,v1_baselines_precomputed_before_failure=True,
        scientific_child_exit_codes=[receipt['phase_results'][name]['exit_code'] for name in ('train','qualify_hcsn_state','qualify_mlp')],
        scientific_wall_seconds=receipt['scientific_elapsed_seconds'],outer_exit_code=outer['exit_code'],
        same_training_stream=True,validation_only_selection=True,baselines=report['baselines'],arms=results,
        both_normal_models_worse_than_silence=all(a['test']['normal']['mse']>baselines['silence']['mse'] for a in results.values()),
        both_normal_models_worse_than_training_mean=all(a['test']['normal']['mse']>baselines['training_mean_waveform']['mse'] for a in results.values()),
        hcsn_swap_minus_normal_test_mse=hcsn['test']['cyclic_swapped_state']['mse']-hcsn['test']['normal']['mse'],
        hcsn_training_and_validation_time_ratio_vs_mlp=hcsn['train_and_validation_seconds']/mlp['train_and_validation_seconds'],
        hcsn_dense_forward_mac_ratio_vs_mlp=hcsn['parameters']['dense_forward_macs_per_example']/mlp['parameters']['dense_forward_macs_per_example'],
        limitations=['Saved evidence arithmetic and provenance audit; raw signal metrics not independently recomputed here.',
            'One seed; short prefixes and nonstandard speaker split; no intelligibility or general quality superiority.',
            'Functional gradients, zero-state sensitivity and reload do not establish useful audio information.',
            'Both learned normal outputs lose to silence and train-only mean; all negative results retained.',
            'No cross-modal pairing, shared backbone, calibrated semantic utility or dynamic NDU policy established.'])


if __name__ == '__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--public-archive',type=Path,required=True)
    parser.add_argument('--base',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--output',type=Path,required=True); args=parser.parse_args()
    result=audit(args.base,args.public_archive)
    if args.output.exists():
        raise ValueError('new independent-review output required')
    raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode(); args.output.write_bytes(raw)
    print(json.dumps(dict(passed=result['passed'],sha256=sha(raw),bytes=len(raw),scientific_models_rerun=0)))
