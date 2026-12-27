"""Freeze, explicitly prepare, and score old worker TEST once; never fit/select."""
import argparse
import collections
import json
import os
from pathlib import Path
import re
import sys
import time
import zipfile
import numpy as np
from retrospective_core import (
    ARMS, BASELINES, CHUNK_SIZE, CLASSES, COUNTS, DATA_SHA, FIELDS, METRICS,
    PHASE_HASHES, PLAN_SHA, PRED_KEYS, SCHEMA, SPLIT_NAMES, all_scores,
    array_digest, check_ids, check_indices, check_predictions, check_raw,
    check_test_labels, checked_binding, checked_json, digest, duplicate_summary,
    file_binding, import_phase, novelty_cohorts, protocol_definition, selected_rows,
    sha_file, source_hashes, timestamp, write_json, write_npz,
)


def source_references(obj):
    """Find explicitly recorded additional fitter/helper source SHA values."""
    result = set()
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) and ('source' in key or 'fitter' in key or key.endswith('.py')):
                result.add(value)
            result.update(source_references(value))
    elif isinstance(obj, list):
        for value in obj:
            result.update(source_references(value))
    return result


def patch_arrays(binding, selection_sha=None, width=16, baseline_kind=None):
    checked_binding(binding)
    with np.load(binding['path'], allow_pickle=False) as a:
        if selection_sha is not None and ('selection_sha256' not in a.files or str(a['selection_sha256']) != selection_sha):
            raise ValueError('patch does not bind the frozen selection')
        if baseline_kind is not None and ('baseline_kind' not in a.files or str(a['baseline_kind']) != baseline_kind):
            raise ValueError('fixed baseline formula kind differs')
        patch = {k: a[k].copy() for k in ('cost_weight', 'cost_bias', 'exit_weight', 'exit_bias')}
    for key, shape in (('cost_weight', (1, width)), ('cost_bias', (1,)), ('exit_weight', (2, width)), ('exit_bias', (2,))):
        if patch[key].shape != shape or patch[key].dtype != np.float32 or not np.isfinite(patch[key]).all():
            raise ValueError('invalid frozen FP32 patch schema')
    return patch


def check_selection(value, name):
    if value.get('arm') != name or value.get('phase_sources') != PHASE_HASHES or value.get('plan_sha256') != PLAN_SHA:
        raise ValueError('selection arm/source/plan identity mismatch')
    if value.get('worker_test_used') is not False or value.get('development_used_for_selection') is not False:
        raise ValueError('selection was not declared TRAIN-only')


def check_artifact_metadata(binding, selection_binding, patch_binding, patch, receipt, norm):
    """CPU mmap only: verify lineage and small heads without model forward/GPU."""
    import torch
    artifact = torch.load(binding['path'], map_location='cpu', weights_only=True, mmap=True)
    lineage = artifact['lineage']
    if artifact['schema'] != 'hepta.hcsn.stem.worker-cost-role.v1' or artifact['phase_sources'] != PHASE_HASHES:
        raise ValueError('artifact runtime schema/source differs')
    if artifact['normalization'] != norm or artifact['collector_profile'] != receipt['profile'] or artifact['parent_sources'] != receipt['parent_sources']:
        raise ValueError('artifact normalization/profile/model sources differ')
    if artifact['config'] != receipt['config'] or sum(t.numel() for t in artifact['model'].values()) != receipt['actual_parameters']:
        raise ValueError('artifact config/physical tensor count differs')
    if lineage['plan_sha256'] != PLAN_SHA or lineage['worker_dataset_sha256'] != DATA_SHA or lineage['selection_sha256'] != selection_binding['sha256'] or lineage['patch_sha256'] != patch_binding['sha256']:
        raise ValueError('artifact lineage differs from frozen selection/patch/data')
    if lineage['parent_checkpoint_sha256'] != receipt['parent_sha256'] or lineage['initial_body'] is not receipt['initial_body']:
        raise ValueError('artifact imported parent/initial-body lineage differs')
    if lineage['worker_test_used'] is not False or lineage['development_used_for_selection'] is not False:
        raise ValueError('artifact lineage not declared TRAIN-only')
    names = {'heads.cost_log.weight': 'cost_weight', 'heads.cost_log.bias': 'cost_bias', 'heads.exit_class.weight': 'exit_weight', 'heads.exit_class.bias': 'exit_bias'}
    for name, key in names.items():
        if artifact['model'][name].dtype != torch.float32 or not torch.equal(artifact['model'][name], torch.from_numpy(patch[key])):
            raise ValueError('materialized artifact head is not the selected patch')
    del artifact
    checked_binding(binding)


def freeze(args):
    """No dataset archive, model forward or GPU; checkpoints are CPU mmap audited."""
    spec = json.loads(Path(args.bindings).read_text())
    protocol = json.loads(Path(args.protocol).read_text())
    if protocol != protocol_definition():
        raise ValueError('protocol differs from predeclared definition')
    if set(spec['arms']) != set(ARMS) or set(spec['baselines']) != set(BASELINES):
        raise ValueError('all six arms and three explicit baseline statuses required')
    phase_source = str(Path(spec['phase_source']).resolve())
    common, unused_fit = import_phase(phase_source)
    plan_binding = checked_binding(spec['normalization_plan'])
    if plan_binding['sha256'] != PLAN_SHA:
        raise ValueError('normalization plan was not frozen original')
    plan = checked_json(plan_binding)
    if plan['sources'] != PHASE_HASHES or plan['dataset_sha256'] != DATA_SHA or plan['worker_test_targets_materialized']:
        raise ValueError('wrong plan/data/source scope')
    if plan['train_rows'] != COUNTS['train'] or plan['development_rows'] != COUNTS['development']:
        raise ValueError('wrong plan partition counts')
    norm = plan['final']['normalization']
    if digest(norm) != plan['final']['normalization_digest']:
        raise ValueError('normalization digest mismatch')
    manifest_binding = checked_binding(spec['dataset_manifest'])
    manifest = checked_json(manifest_binding)
    if manifest_binding['sha256'] != plan['dataset_manifest_sha256'] or manifest['dataset_sha256'] != DATA_SHA or manifest['rows'] != COUNTS['rows']:
        raise ValueError('dataset manifest differs from original plan')
    if manifest['feature_raw_columns'] != FIELDS or manifest['split_statistics']['retrospective_test']['active_duration_labels'] != COUNTS['retrospective_test']:
        raise ValueError('wrong archived feature/cohort contract')
    arms = {}
    model_source = str(Path(spec['model_source']).resolve())
    for name in ARMS:
        item = spec['arms'][name]
        bindings = {key: checked_binding(item[key]) for key in ('artifact', 'selection', 'head_patch', 'feature_receipt', 'fit_report', 'materialization')}
        selection = checked_json(bindings['selection'])
        receipt = checked_json(bindings['feature_receipt'])
        materialization = checked_json(bindings['materialization'])
        fit_report = checked_json(bindings['fit_report'])
        check_selection(selection, name)
        if selection['feature_receipt'] != receipt or receipt['plan_sha256'] != PLAN_SHA:
            raise ValueError('selected feature receipt changed')
        initial = name.endswith('_initial')
        scale = {'0p1b': '0.1B', '0p5b': '0.5B', '1b': '1B'}[name.split('_')[0]]
        if receipt['initial_body'] is not initial or receipt['scale'] != scale or receipt['config']['input_dim'] != 16:
            raise ValueError('wrong scale, initial-body condition, or frontend')
        if receipt['config']['heads'] != {'cost_log': {'kind': 'mse', 'dim': 1}, 'exit_class': {'kind': 'ce', 'dim': 2}}:
            raise ValueError('wrong typed worker heads')
        nominal = {'0.1B': 1e8, '0.5B': 5e8, '1B': 1e9}[scale]
        if abs(receipt['actual_parameters'] / nominal - 1) > .05:
            raise ValueError('not the declared physical parameter scale')
        for filename, expected in receipt['parent_sources'].items():
            if Path(filename).name != filename or sha_file(Path(model_source) / filename) != expected:
                raise ValueError('frozen model implementation source changed')
        artifact_binding = materialization['artifact']
        if artifact_binding['sha256'] != bindings['artifact']['sha256'] or artifact_binding['bytes'] != bindings['artifact']['bytes']:
            raise ValueError('materialization binds a different worker artifact')
        if materialization.get('qualified') is not True or materialization['worker_test_used'] is not False:
            raise ValueError('artifact not qualified before TEST')
        if materialization['actual_parameters'] != receipt['actual_parameters']:
            raise ValueError('parameter count changed across materialization')
        if fit_report['selection_sha256'] != bindings['selection']['sha256'] or fit_report['patch_sha256'] != bindings['head_patch']['sha256'] or fit_report['worker_test_used'] is not False:
            raise ValueError('fit report selection/patch binding changed')
        patch = patch_arrays(bindings['head_patch'], bindings['selection']['sha256'], receipt['config']['width'])
        check_artifact_metadata(bindings['artifact'], bindings['selection'], bindings['head_patch'], patch, receipt, norm)
        aux = [checked_binding(v) for v in item.get('training_auxiliary_sources', [])]
        lineage = [checked_binding(v) for v in item.get('training_lineage', [])]
        references = source_references(selection)
        for v in lineage:
            references.update(source_references(checked_json(v)))
        known = set(PHASE_HASHES.values()) | set(receipt['parent_sources'].values()) | {v['sha256'] for v in aux}
        if not references <= known:
            raise ValueError('executed fitting helper source is not additionally locked')
        required_profile = receipt['profile']
        if required_profile['batch'] != 1 or required_profile['time'] != 1 or required_profile['state'] != 'cold per request' or required_profile['cpu_threads'] != 2:
            raise ValueError('wrong cold T1 runtime profile')
        arms[name] = dict(bindings, required_profile=required_profile, actual_parameters=receipt['actual_parameters'], width=receipt['config']['width'],
                          parent_sources=receipt['parent_sources'], initial_body=initial, scale=scale,
                          training_auxiliary_sources=aux, training_lineage=lineage)
    baselines = {}
    for name in BASELINES:
        item = spec['baselines'][name]
        if item.get('status') == 'unavailable':
            if name == 'metadata' or not item.get('reason'):
                raise ValueError('metadata required; optional unavailable baseline needs reason')
            baselines[name] = dict(status='unavailable', reason=item['reason'])
            continue
        if item.get('status') != 'available':
            raise ValueError('baseline status must be explicit')
        patch_binding = checked_binding(item['head_patch'])
        selection_binding = checked_binding(item['selection'])
        selection = checked_json(selection_binding)
        check_selection(selection, 'metadata')
        patch_arrays(patch_binding, selection_binding['sha256'], baseline_kind=name if name != 'metadata' else None)
        entry = dict(status='available', head_patch=patch_binding, selection=selection_binding)
        if name != 'metadata':
            materialization_binding = checked_binding(item['parameter_materialization'])
            materialization = checked_json(materialization_binding)
            if materialization.get('worker_test_used') is not False or materialization.get('future_metrics_used') is not False or materialization.get('plan_sha256') != PLAN_SHA:
                raise ValueError('fixed baseline parameters lack TRAIN-only provenance')
            # The immutable receipt must explicitly identify this newly serialized
            # NPZ; old candidate-head statistics are not a substitute for bytes.
            if materialization.get('parameters', {}).get(name, {}).get('sha256') != patch_binding['sha256']:
                raise ValueError('baseline parameter receipt does not bind patch')
            if materialization.get('full_train_metric_dictionaries_exactly_reproduced') is not True or materialization.get('train_view') != plan['views']['final']['fit']:
                raise ValueError('predefined baseline lacks exact original TRAIN validation')
            entry['parameter_materialization'] = materialization_binding
            entry['training_auxiliary_sources'] = [checked_binding(v) for v in item.get('training_auxiliary_sources', [])]
            refs = source_references(materialization)
            known = set(PHASE_HASHES.values()) | {v['sha256'] for v in entry['training_auxiliary_sources']}
            if not refs <= known:
                raise ValueError('baseline serialization source not locked')
        baselines[name] = entry
    for first, second in (('0p1b_transfer', '0p1b_initial'), ('0p5b_transfer', '0p5b_initial'), ('1b_transfer', '1b_initial')):
        if arms[first]['actual_parameters'] != arms[second]['actual_parameters'] or arms[first]['required_profile'] != arms[second]['required_profile']:
            raise ValueError('matched scale arms differ in size/profile')
    frozen = dict(schema=SCHEMA + '.freeze', created_utc=timestamp(), protocol=file_binding(args.protocol), source_hashes=source_hashes(),
                  binding_spec=file_binding(args.bindings), normalization_plan=plan_binding, normalization=norm, normalization_digest=digest(norm),
                  dataset_manifest=manifest_binding, dataset_path=str(Path(spec['dataset_path']).resolve()), dataset_sha256=DATA_SHA,
                  phase_source=phase_source, phase_source_hashes=PHASE_HASHES, model_source=model_source, arms=arms, baselines=baselines,
                  expected_counts=COUNTS, final_freeze_before_test_arrays=True, test_arrays_opened=False, models_run=0,
                  artifact_cpu_mmap_metadata_and_selected_head_checks=True, gpu_used=False,
                  dataset_file_hashed_or_opened_by_freeze=False, fitting_performed=False,
                  protocol_preparation_saw_published_manifest_aggregates=True)
    write_json(args.output, frozen)
    print(json.dumps(dict(event='final_binding_freeze_written', path=str(Path(args.output).resolve()), sha256=sha_file(args.output), test_arrays_opened=False, models_run=0)), flush=True)


def all_sha_values(obj):
    if isinstance(obj, str):
        return [obj] if re.fullmatch('[0-9a-f]{64}', obj) else []
    if isinstance(obj, dict):
        return [v for x in obj.values() for v in all_sha_values(x)]
    if isinstance(obj, list):
        return [v for x in obj for v in all_sha_values(x)]
    return []


def load_freeze(args):
    frozen = checked_json(dict(path=args.freeze, sha256=args.freeze_sha256))
    if frozen['schema'] != SCHEMA + '.freeze' or frozen['source_hashes'] != source_hashes() or frozen['expected_counts'] != COUNTS:
        raise ValueError('frozen evaluator source/schema/counts changed')
    if checked_json(frozen['protocol']) != protocol_definition() or not frozen['final_freeze_before_test_arrays'] or frozen['test_arrays_opened']:
        raise ValueError('invalid pretest freeze')
    if frozen['normalization_plan']['sha256'] != PLAN_SHA or digest(frozen['normalization']) != frozen['normalization_digest']:
        raise ValueError('normalization binding changed')
    plan = checked_json(frozen['normalization_plan'])
    if plan['final']['normalization'] != frozen['normalization'] or plan['sources'] != PHASE_HASHES:
        raise ValueError('normalization/phase source mismatch')
    for name, expected in PHASE_HASHES.items():
        if sha_file(Path(frozen['phase_source']) / name) != expected:
            raise ValueError('frozen runtime source changed')
    for item in frozen['arms'].values():
        for key in ('selection', 'head_patch', 'feature_receipt', 'fit_report', 'materialization'):
            checked_binding(item[key])
        for binding in item['training_auxiliary_sources'] + item['training_lineage']:
            checked_binding(binding)
    for item in frozen['baselines'].values():
        if item['status'] == 'available':
            checked_binding(item['selection'])
            checked_binding(item['head_patch'])
            if 'parameter_materialization' in item:
                checked_binding(item['parameter_materialization'])
            for binding in item.get('training_auxiliary_sources', []):
                checked_binding(binding)
    return frozen


def prepare(args):
    if not args.acknowledge_test_read:
        raise ValueError('TEST access requires root-reviewed frozen publication and explicit acknowledgment')
    frozen = load_freeze(args)
    common, unused_fit = import_phase(frozen['phase_source'])
    out = Path(args.output)
    if (out / 'prepared.json').exists() or (out / 'test_private.npz').exists():
        raise FileExistsError('prepared output already exists; verify immutable receipt instead of rerunning')
    manifest = checked_json(frozen['dataset_manifest'])
    dataset = Path(frozen['dataset_path'])
    if sha_file(dataset) != DATA_SHA:
        raise ValueError('old worker dataset bytes changed')
    indices = {}
    with np.load(dataset, allow_pickle=False) as a:
        for name in SPLIT_NAMES:
            indices[name] = a[name + '_indices'].copy()
        masks = {key: a[key].copy() for key in ('split_id', 'duration_mask', 'exit_nonzero_mask', 'measurement_mask')}
    check_indices(masks['split_id'], masks['duration_mask'], masks['exit_nonzero_mask'], masks['measurement_mask'], indices)
    n = COUNTS['rows']
    norm = frozen['normalization']
    raw, normalized, quantized, clipping = {}, {}, {}, {}
    all_ids = np.arange(n, dtype=np.int64)
    with zipfile.ZipFile(dataset) as a:
        source = selected_rows(a, 'source_id', all_ids, n, 'S64')
        group = selected_rows(a, 'request_group_id', all_ids, n, 'S64')
        check_ids(source, group, masks['split_id'])
        for name in SPLIT_NAMES:
            raw[name] = selected_rows(a, 'features_raw', indices[name], n, np.float64)
            feature_mask = selected_rows(a, 'feature_mask', indices[name], n, np.bool_)
            normalized[name], quantized[name], clipping[name] = check_raw(raw[name], feature_mask, common.normalize, norm)
        keys = {'duration_ms': np.float64, 'exit_nonzero': np.int8, 'start_unix_ms': np.int64, 'end_unix_ms': np.int64, 'disposition': 'S40'}
        data = {key: selected_rows(a, key, indices['retrospective_test'], n, dtype) for key, dtype in keys.items()}
        all_test_ids = np.flatnonzero(masks['split_id'] == 2).astype(np.int64)
        all_test_disposition = selected_rows(a, 'disposition', all_test_ids, n, 'S40')
    check_test_labels(data)
    test = 'retrospective_test'
    cohorts = novelty_cohorts(raw[test], quantized[test], raw['train'], raw['development'], quantized['train'], quantized['development'])
    unique_q, first_q, inverse_q = np.unique(quantized[test], axis=0, return_index=True, return_inverse=True)
    unique_metadata, first_metadata, inverse_metadata = np.unique(normalized[test], axis=0, return_index=True, return_inverse=True)
    data.update(features_raw=raw[test], normalized_unclipped=normalized[test], input_q24=quantized[test],
                unique_q24=unique_q, worker_first=first_q.astype(np.int64), worker_inverse=inverse_q.astype(np.int64),
                unique_metadata=unique_metadata, metadata_first=first_metadata.astype(np.int64), metadata_inverse=inverse_metadata.astype(np.int64),
                test_indices=indices[test], source_id=source[indices[test]], request_group_id=group[indices[test]],
                cohort_mask=np.stack(list(cohorts.values())), cohort_names=np.asarray(list(cohorts)))
    target = out / 'test_private.npz'
    write_npz(target, **data)
    receipt = dict(schema=SCHEMA + '.prepared', created_utc=timestamp(), freeze_sha256=args.freeze_sha256,
                   source_hashes=source_hashes(), dataset_sha256=DATA_SHA, normalization_digest=frozen['normalization_digest'],
                   private_npz=file_binding(target), array_hashes={k: array_digest(v) for k, v in data.items()},
                   rows=COUNTS[test], total_source_rows=n, source_test_rows=len(all_test_ids),
                   source_test_excluded_by_original_masks=len(all_test_ids) - COUNTS[test], source_purged_rows=int((masks['split_id'] == 3).sum()),
                   source_test_dispositions=dict(collections.Counter(v.decode() for v in all_test_disposition)),
                   request_groups=len(np.unique(data['request_group_id'])), source_job_identities=len(np.unique(data['source_id'])),
                   qualified_nonzero_exits=int(data['exit_nonzero'].sum()), source_group_cross_split_intersections=[0, 0, 0],
                   physical_dedup_scope='independent source/job ID uniqueness rechecked; host+job+nonce physical dedup remains the frozen builder evidence, nonce not exported here',
                   cohort_names=list(cohorts), cohort_rows={k: int(v.sum()) for k, v in cohorts.items()},
                   raw_input_repetition=duplicate_summary(raw[test]), q24_input_repetition=duplicate_summary(quantized[test]),
                   unique_worker_inputs=len(unique_q), unique_metadata_inputs=len(unique_metadata), clipping=clipping[test],
                   test_targets_opened=True, train_or_development_targets_loaded=False, metadata_json_loaded=False,
                   normalization_refit=False, weights_fit=False, outcome_dependent_row_selection=False,
                   published_aggregate_exposure_acknowledged=True, protocol=protocol_definition())
    write_json(out / 'prepared.json', receipt)
    print(json.dumps(dict(event='frozen_test_prepared', path=str((out / 'prepared.json').resolve()), sha256=sha_file(out / 'prepared.json'), rows=COUNTS[test], metrics_in_stdout=False)), flush=True)


def load_prepared(args, frozen):
    receipt = checked_json(dict(path=args.prepared, sha256=args.prepared_sha256))
    if receipt['schema'] != SCHEMA + '.prepared' or receipt['freeze_sha256'] != args.freeze_sha256 or receipt['rows'] != COUNTS['retrospective_test']:
        raise ValueError('prepared TEST receipt mismatch')
    if receipt['dataset_sha256'] != DATA_SHA or receipt['normalization_digest'] != frozen['normalization_digest'] or receipt['source_hashes'] != source_hashes():
        raise ValueError('prepared source/dataset/normalization mismatch')
    checked_binding(receipt['private_npz'])
    with np.load(receipt['private_npz']['path'], allow_pickle=False) as a:
        data = {key: a[key].copy() for key in a.files}
    if {k: array_digest(v) for k, v in data.items()} != receipt['array_hashes']:
        raise ValueError('prepared array binding changed')
    if list(data['cohort_names']) != protocol_definition()['cohorts'] or data['cohort_mask'].shape != (len(data['cohort_names']), COUNTS['retrospective_test']):
        raise ValueError('prepared cohort contract changed')
    check_test_labels(data)
    return receipt, data


def configure_torch(required=None):
    import torch
    torch.set_num_threads(2)
    if required is not None:
        if str(torch.__version__) != required['torch_version'] or sys.version.split()[0] != required['python_version']:
            raise ValueError('frozen Python/Torch numerical environment differs')
        torch.set_float32_matmul_precision(required['float32_matmul_precision'])
        torch.use_deterministic_algorithms(required['deterministic_algorithms'])
        torch.backends.cuda.matmul.allow_tf32 = required['cuda_matmul_allow_tf32']
    return torch


def contract_for(frozen, args, receipt, data):
    worker = args.arm in ARMS
    binding = frozen['arms'][args.arm] if worker else frozen['baselines'][args.arm]
    return dict(schema=SCHEMA + '.prediction-contract', freeze_sha256=args.freeze_sha256, prepared_sha256=args.prepared_sha256,
                arm=args.arm, binding=binding, normalization_digest=frozen['normalization_digest'],
                source_hashes=source_hashes(), phase_source_hashes=PHASE_HASHES,
                unique_input_array_sha256=array_digest(data['unique_q24'] if worker else data['unique_metadata']),
                rows=receipt['rows'], unique_inputs=receipt['unique_worker_inputs'] if worker else receipt['unique_metadata_inputs'],
                cache_key='exact Q24/cold state/arm weights/norm/profile' if worker else 'exact unclipped normalized metadata/frozen FP32 patch',
                state='cold per request', profile=binding['required_profile'] if worker else 'original fit.infer, CPU FP32, threads=2',
                no_parameter_update=True)


def immutable_contract(path, contract):
    path = Path(path)
    if path.exists():
        if json.loads(path.read_text()) != contract:
            raise ValueError('resumed cache contract changed')
    else:
        write_json(path, contract)
    return sha_file(path)


def base_report(args, frozen, receipt, contract_hash):
    return dict(schema=SCHEMA + '.arm-report', arm=args.arm, created_utc=timestamp(), freeze_sha256=args.freeze_sha256,
                prepared_sha256=args.prepared_sha256, contract_sha256=contract_hash, source_hashes=source_hashes(),
                rows_required=COUNTS['retrospective_test'], request_groups=receipt['request_groups'],
                test_arrays_used_for_evaluation=True, training_or_selection=False, weights_fit=False, normalization_refit=False,
                quality_threshold_used=False, original_censor_masks_preserved=True, protocol_kind='retrospective historical conditional process cost/exit',
                online_prediction=False, prelaunch_decision=False, task_success_or_utility=False, calibration_claim=False)


def failure_report(args, frozen, receipt, contract_hash, reason, covered_unique):
    report = base_report(args, frozen, receipt, contract_hash)
    report.update(status='unevaluable_output_contract', failure_reason=reason, physical_rows_scored=0, rows_removed=0,
                  cached_valid_unique_inputs=covered_unique, full_required_cohort_preserved=True,
                  cohorts={name: dict(status='unavailable_arm_coverage_failure', rows=int(receipt['cohort_rows'][name]), metrics={k: None for k in METRICS}) for name in receipt['cohort_names']})
    write_json(Path(args.output) / args.arm / 'report.json', report)
    print(json.dumps(dict(event='arm_unevaluable_output_contract', arm=args.arm, report_sha256=sha_file(Path(args.output) / args.arm / 'report.json'), metrics_in_stdout=False)), flush=True)


def score_arm(args):
    frozen = load_freeze(args)
    receipt, data = load_prepared(args, frozen)
    folder = Path(args.output) / args.arm
    report_path = folder / 'report.json'
    if report_path.exists():
        report = json.loads(report_path.read_text())
        if report['freeze_sha256'] != args.freeze_sha256 or report['prepared_sha256'] != args.prepared_sha256:
            raise ValueError('completed arm has different bindings')
        print(json.dumps(dict(event='arm_already_terminal', arm=args.arm, status=report['status'], path=str(report_path), sha256=sha_file(report_path), metrics_in_stdout=False)), flush=True)
        return
    if args.arm in BASELINES and frozen['baselines'][args.arm]['status'] == 'unavailable':
        report = base_report(args, frozen, receipt, None)
        report.update(status='unavailable_before_test', reason=frozen['baselines'][args.arm]['reason'], physical_rows_scored=0, rows_removed=0, cohorts={})
        write_json(report_path, report)
        print(json.dumps(dict(event='baseline_unavailable_before_test', arm=args.arm, report_sha256=sha_file(report_path))), flush=True)
        return
    contract = contract_for(frozen, args, receipt, data)
    contract_hash = immutable_contract(folder / 'contract.json', contract)
    common, fit = import_phase(frozen['phase_source'])
    worker = args.arm in ARMS
    negative_count = 0
    if worker:
        binding = frozen['arms'][args.arm]
        checked_binding(binding['artifact'])
        configure_torch(binding['required_profile'])
        unused_common, unused_fit, phase = import_phase(frozen['phase_source'], runtime=True)
        runtime = phase.WorkerCostRuntime(binding['artifact']['path'], binding['artifact']['sha256'], frozen['model_source'], args.device)
        if runtime.profile != binding['required_profile'] or runtime.binding['normalization_digest'] != frozen['normalization_digest']:
            raise ValueError('required numerical profile/normalization differs; no TEST prediction permitted')
        if sum(p.numel() for p in runtime.model.parameters()) != binding['actual_parameters']:
            raise ValueError('loaded model parameter count mismatch')
        unique = data['unique_q24']
        representatives = data['features_raw'][data['worker_first']]
        unused, q_check, unused_clip = common.normalize(representatives, frozen['normalization'])
        if not np.array_equal(unique, q_check):
            raise ValueError('Q24 representatives do not match frozen cache')
        chunks = []
        started = time.perf_counter()
        newly_forwarded = 0
        for begin in range(0, len(unique), CHUNK_SIZE):
            end = min(begin + CHUNK_SIZE, len(unique))
            path = folder / 'chunks' / (str(begin).zfill(8) + '.npz')
            row_path = path.with_suffix('.json')
            if row_path.exists():
                row = json.loads(row_path.read_text())
                if row['contract_sha256'] != contract_hash or row['start'] != begin or row['stop'] != end or row['input_sha256'] != array_digest(unique[begin:end]):
                    raise ValueError('cached chunk contract/index/input changed')
                checked_binding(row['predictions'])
                with np.load(path, allow_pickle=False) as a:
                    pred = {k: a[k].copy() for k in PRED_KEYS}
                    negative = a['negative_log_mask'].copy()
                check_predictions(pred, end - begin)
                if negative.dtype != np.bool_ or negative.shape != (end - begin,):
                    raise ValueError('invalid cached negative projection flag')
            else:
                if path.exists():
                    raise ValueError('uncommitted prediction chunk; do not overwrite')
                tick = time.perf_counter()
                try:
                    decoded = runtime.predict(representatives[begin:end])['decoded']
                    pred = {k: np.asarray(decoded[k], np.float64) for k in PRED_KEYS}
                    check_predictions(pred, end - begin)
                except ValueError as exc:
                    # Only the original decoder/checker output-contract failures
                    # become scientific coverage failures. Other exceptions are fatal.
                    if str(exc) not in ('nonfinite hidden', 'nonfinite head output', 'duration exceeds declared int64-ms scope', 'nonfinite or wrong-shape prediction', 'prediction outside frozen decoder range', 'back-transformed prediction differs from original decoder'):
                        raise
                    runtime.check()
                    checked_binding(binding['artifact'])
                    failure_report(args, frozen, receipt, contract_hash, str(exc), begin)
                    return
                negative = np.asarray(decoded['negative_log_mask'], dtype=bool)
                runtime.check()
                write_npz(path, **pred, negative_log_mask=negative)
                row = dict(start=begin, stop=end, contract_sha256=contract_hash, input_sha256=array_digest(unique[begin:end]), predictions=file_binding(path), seconds=time.perf_counter() - tick)
                write_json(row_path, row)
                newly_forwarded += end - begin
            chunks.append(row)
            if end < len(unique) and (time.perf_counter() - started >= args.time_budget or newly_forwarded >= args.max_new_inputs):
                runtime.check()
                checked_binding(binding['artifact'])
                print(json.dumps(dict(event='arm_bounded_segment_paused', arm=args.arm, completed_through=end, total_unique_inputs=len(unique), new_forwards=newly_forwarded, metrics_in_stdout=False)), flush=True)
                return
        predictions = {key: [] for key in PRED_KEYS}
        negative_values = []
        for row in chunks:
            checked_binding(row['predictions'])
            with np.load(row['predictions']['path'], allow_pickle=False) as a:
                for key in PRED_KEYS:
                    predictions[key].append(a[key].copy())
                negative_values.append(a['negative_log_mask'].copy())
        predictions = {key: np.concatenate(value) for key, value in predictions.items()}
        inverse = data['worker_inverse']
        negative_count = int(np.concatenate(negative_values)[inverse].sum())
        runtime.check()
        checked_binding(binding['artifact'])
        actual_profile = runtime.profile
        unique_count = len(unique)
    else:
        binding = frozen['baselines'][args.arm]
        configure_torch(frozen['arms']['0p1b_transfer']['required_profile'])
        patch = patch_arrays(binding['head_patch'], binding['selection']['sha256'], baseline_kind=args.arm if args.arm != 'metadata' else None)
        unique = data['unique_metadata']
        try:
            decoded = fit.infer(unique, patch)
            predictions = {key: np.asarray(decoded[key], np.float64) for key in PRED_KEYS}
            check_predictions(predictions, len(unique))
        except ValueError as exc:
            if str(exc) not in ('nonfinite head output', 'duration exceeds declared int64-ms scope', 'nonfinite or wrong-shape prediction', 'prediction outside frozen decoder range', 'back-transformed prediction differs from original decoder'):
                raise
            failure_report(args, frozen, receipt, contract_hash, str(exc), 0)
            return
        inverse = data['metadata_inverse']
        negative_count = int(np.asarray(decoded['negative_log_mask'])[inverse].sum())
        checked_binding(binding['head_patch'])
        import torch
        actual_profile = dict(device='cpu', dtype='float32', threads=torch.get_num_threads(), torch_version=str(torch.__version__), function='frozen fit.infer', input='unclipped normalized metadata', batch_unique_inputs=len(unique))
        unique_count = len(unique)
    expanded = {key: value[inverse] for key, value in predictions.items()}
    if any(len(value) != COUNTS['retrospective_test'] for value in expanded.values()):
        raise ValueError('mandatory physical cohort not fully covered')
    cohorts = all_scores(data, expanded, receipt['cohort_names'])
    target = folder / 'predictions_private.npz'
    write_npz(target, **predictions)
    report = base_report(args, frozen, receipt, contract_hash)
    report.update(status='scored_complete_cohort', physical_rows_scored=COUNTS['retrospective_test'], rows_removed=0,
                  unique_inputs_evaluated=unique_count, negative_log_predictions_projected=negative_count,
                  actual_runtime_profile=actual_profile, cohorts=cohorts, predictions=file_binding(target),
                  inverse_array_sha256=array_digest(inverse), input_repetition=receipt['q24_input_repetition'] if worker else receipt['raw_input_repetition'],
                  source_parameter_binding=binding)
    write_json(report_path, report)
    print(json.dumps(dict(event='frozen_test_arm_scored', arm=args.arm, path=str(report_path.resolve()), sha256=sha_file(report_path), metrics_in_stdout=False, physical_rows=COUNTS['retrospective_test'])), flush=True)


def finish(args):
    frozen = load_freeze(args)
    receipt, unused_data = load_prepared(args, frozen)
    reports, report_bindings = {}, {}
    for name in ARMS + BASELINES:
        path = Path(args.output) / name / 'report.json'
        report = json.loads(path.read_text())
        if report['schema'] != SCHEMA + '.arm-report' or report['arm'] != name or report['freeze_sha256'] != args.freeze_sha256 or report['prepared_sha256'] != args.prepared_sha256:
            raise ValueError('mixed arm report identities')
        if report['status'] not in ('scored_complete_cohort', 'unevaluable_output_contract', 'unavailable_before_test'):
            raise ValueError('all preregistered arms must reach terminal evaluation status')
        if report['status'] == 'scored_complete_cohort' and (report['physical_rows_scored'] != COUNTS['retrospective_test'] or report['rows_removed'] != 0):
            raise ValueError('partial scoring cannot enter comparison')
        if report['source_hashes'] != source_hashes():
            raise ValueError('arm evaluator source changed')
        reports[name] = report
        report_bindings[name] = file_binding(path)
    pairs = [(name, 'metadata') for name in ARMS + ('constant', 'exe_shrink20')]
    pairs += [(scale + '_transfer', scale + '_initial') for scale in ('0p1b', '0p5b', '1b')]
    pairs += [('0p5b_transfer', '0p1b_transfer'), ('1b_transfer', '0p1b_transfer')]
    comparisons = {}
    for first, second in pairs:
        both = all(reports[name]['status'] == 'scored_complete_cohort' for name in (first, second))
        rows = {}
        for cohort in receipt['cohort_names']:
            nonempty = receipt['cohort_rows'][cohort] > 0
            rows[cohort] = {key: reports[first]['cohorts'][cohort]['metrics'][key] - reports[second]['cohorts'][cohort]['metrics'][key] if both and nonempty else None for key in METRICS}
        comparisons[first + '_minus_' + second] = dict(status='paired_same_physical_cohort' if both else 'unavailable_arm_coverage', cohorts=rows)
    result = dict(schema=SCHEMA + '.final-report', created_utc=timestamp(), freeze_sha256=args.freeze_sha256, prepared_sha256=args.prepared_sha256,
                  source_hashes=source_hashes(), dataset_sha256=DATA_SHA, normalization_digest=frozen['normalization_digest'],
                  cohort_rows=receipt['cohort_rows'], primary_rows=COUNTS['retrospective_test'], request_groups=receipt['request_groups'],
                  raw_input_repetition=receipt['raw_input_repetition'], q24_input_repetition=receipt['q24_input_repetition'],
                  original_censor_and_purge_denominators={key: receipt[key] for key in ('total_source_rows', 'source_test_rows', 'source_test_excluded_by_original_masks', 'source_purged_rows', 'source_test_dispositions')},
                  arm_reports=report_bindings, arm_status={name: row['status'] for name, row in reports.items()}, comparisons=comparisons,
                  all_preregistered_arms_reported=True, best_arm_selected_on_test=False, repeated_search_or_refit=False,
                  protocol=protocol_definition(), report_contains_aggregate_metrics_only=True)
    target = Path(args.output) / 'REPORT.json'
    write_json(target, result)
    print(json.dumps(dict(event='frozen_test_comparison_complete', path=str(target.resolve()), sha256=sha_file(target), metrics_in_stdout=False)), flush=True)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('freeze')
    for key in ('bindings', 'protocol', 'output'):
        p.add_argument('--' + key, required=True)
    for name in ('prepare', 'score', 'finish'):
        p = sub.add_parser(name)
        for key in ('freeze', 'freeze-sha256', 'output'):
            p.add_argument('--' + key, required=True)
        if name == 'prepare':
            p.add_argument('--acknowledge-test-read', action='store_true')
        else:
            for key in ('prepared', 'prepared-sha256'):
                p.add_argument('--' + key, required=True)
        if name == 'score':
            p.add_argument('--arm', choices=ARMS + BASELINES, required=True)
            p.add_argument('--device', default='cuda')
            p.add_argument('--time-budget', type=float, default=150.)
            p.add_argument('--max-new-inputs', type=int, default=256)
    args = parser.parse_args()
    if args.command == 'score' and (not 0 < args.time_budget <= 240 or args.max_new_inputs < 1):
        parser.error('invalid bounded execution request')
    return {'freeze': freeze, 'prepare': prepare, 'score': score_arm, 'finish': finish}[args.command](args)


if __name__ == '__main__':
    main()
