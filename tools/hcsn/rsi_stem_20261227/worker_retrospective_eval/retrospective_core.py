"""Predeclared retrospective worker TEST contracts; no fitting or GPU import."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import os
import re
import sys
import zipfile
import numpy as np

SCHEMA = 'hepta.worker.frozen-retrospective-test.v1'
DATA_SHA = 'cefbf1043cd34b9a2b269b6039197a98eacfd98f6b381f5e55cbb56f91148405'
PLAN_SHA = 'f38776908f6915a60f5413c04f0819e8483766160bbcd6674907cc88593ac393'
PHASE_HASHES = {
    'common.py': 'a16e1282c1747409203c6175a7a271df18e99ec6f90c9456a847842d2967591b',
    'data.py': '6f5c32a76aca28e1986ef79fd9808a7487dd8a4acd5b82acf8dd2331ee2b15d5',
    'fit.py': '18ea33b015c5155cde0376afa9376d90b867b3db85e152eecddeacc039ab4d67',
    'phase.py': '0c8f7c11718db8ac06375ec466a2e2540521b1ecc0001a2d6f89556a8ff5bcc4',
}
ARMS = ('0p1b_transfer', '0p1b_initial', '0p5b_transfer', '0p5b_initial', '1b_transfer', '1b_initial')
BASELINES = ('metadata', 'constant', 'exe_shrink20')
CLASSES = ('python', 'shell', 'build_tool', 'repository_tool', 'filesystem_inspection', 'system_tool', 'other_language_runtime', 'hepta_binary')
FIELDS = ['exe_' + c for c in CLASSES] + ['timeout_seconds', 'cpu_quota_percent', 'memory_max_bytes', 'nice'] + ['present_' + c for c in ('timeout_seconds', 'cpu_quota_percent', 'memory_max_bytes', 'nice')]
PRED_KEYS = ('log_location', 'back_transformed_log_location_ms', 'nonzero_exit_probability')
METRICS = ('log_MSE', 'log_MAE', 'Brier', 'binary_log_loss_nats', 'request_group_mean_log_MSE', 'request_group_mean_Brier', 'raw_backtransformed_log_location_MAE_ms')
SOURCE_FILES = ('retrospective_core.py', 'evaluate.py', 'qualify.py', 'make_bindings.py', 'materialize_predefined_baselines.py')
COUNTS = dict(rows=73631, train=39974, development=6682, retrospective_test=26712)
SPLIT_NAMES = ('train', 'development', 'retrospective_test')
CUTS = tuple(int(dt.datetime(2026, 12, day, tzinfo=dt.timezone.utc).timestamp() * 1000) for day in (4, 16, 21, 27))
MAX_LOG = float(np.log1p((2**63 - 1) / 1000.))
CHUNK_SIZE = 16


def protocol_definition():
    return dict(
        schema=SCHEMA, stage='protocol_and_implementation_before_test_array_read',
        evaluation_kind='one frozen retrospective historical TEST evaluation',
        required_arms=list(ARMS), baselines=list(BASELINES),
        optional_baselines='constant/exe_shrink20 require independently frozen TRAIN parameter materialization before final freeze; otherwise unavailable',
        baseline_selection_reference='fixed baseline NPZ selection_sha256 identifies original metadata TRAIN provenance only; baseline_kind fixes constant/exe_shrink20 formula and does not claim selection as a winner',
        dataset_sha256=DATA_SHA, normalization_plan_sha256=PLAN_SHA,
        expected_counts=COUNTS, input_fields=FIELDS, input_width=16,
        test_interval_utc=['2026-12-21T00:00:00+00:00', '2026-12-27T00:00:00+00:00'],
        primary='all 26712 archived retrospective_test_indices, identical to split_id=2 and both usable masks; no outcome-dependent row deletion',
        labels=dict(duration='log1p((end_unix_ms-start_unix_ms)/1000); supervisor wall elapsed',
                    exit='qualified normal uncensored durable process exit != 0',
                    pending_timeout_cancel_signal='excluded by original frozen masks; never zero duration or success'),
        decoder='unchanged frozen common.decode: max(cost_log,0), 1000*expm1; reject above log1p((2**63-1)/1000); sigmoid(logit1-logit0)',
        metrics=list(METRICS), logarithm='natural', log_loss_epsilon=1e-15,
        physical_weight='one per qualified physical execution, including repeated inputs',
        request_group_weight='arithmetic mean of within-group mean error; each observed request group has equal weight',
        novelty_reference='qualified TRAIN and qualified TRAIN+development inputs only; no labels from these references are loaded by evaluator',
        cohorts=['primary_all_test'] + [space + '_' + novelty + '_' + reference for space in ('raw', 'q24') for reference in ('train', 'train_development') for novelty in ('seen', 'new')] + ['exe_' + c for c in CLASSES],
        subgroup_policy='all listed cohorts reported, including empty unavailable cohorts; no selecting the best subgroup',
        comparisons=['each available arm/baseline minus metadata', 'transfer minus matched initial at each of three scales', '0p5b_transfer minus 0p1b_transfer', '1b_transfer minus 0p1b_transfer'],
        source_blinding_scope='TEST row arrays are not read during protocol/source preparation. Published source manifest aggregates were already available and are not claimed blinded.',
        final_freeze='all six qualified materializations, artifact/selection/head/feature receipts, four runtime sources, actual training helper sources, model sources, normalization and available baselines must bind before TEST opens',
        authorization='root reviews and publishes final freeze before explicit --acknowledge-test-read prepare; this program creates no schedule and makes no GPU call at freeze',
        source_profile='exact frozen WorkerCostRuntime; batch=1,time=1,cold per request; full width latent and original decoder',
        worker_cache='only identical normalized/clipped/f32/Q24 int32 inputs under the same arm, weights, normalization, source and numerical profile; preserve inverse multiplicities',
        metadata_cache='exact unclipped normalized inputs; frozen FP32 patch through original fit.infer, CPU threads=2',
        bounded_execution=dict(one_arm_per_process=True, unique_inputs_per_chunk=CHUNK_SIZE, max_requested_time_budget_seconds=240, no_automatic_restart=True),
        failure_policy='nonfinite/out-of-declared-range prediction makes the entire arm unevaluable with no partial metric or row removal; infrastructure interruption remains incomplete and resumable with exact bindings',
        no_refit=True, no_normalization_update=True, no_threshold_update=True, no_test_checkpoint_selection=True,
        prior_development_exposure='development metrics were available during research; final choices were recorded from declared TRAIN-only procedures and are frozen for this test',
        limitations=['one host and historical mixtures of workloads', 'publication/availability time of historical metadata is not fully established', 'not prospective, online, prelaunch, counterfactual routing, CPU/GPU cost, task success or task utility', 'request group separation does not prove separation of unknown user-task episodes', 'inputs may repeat across request groups; novelty diagnostics do not add independent samples', 'no calibration, general foundation-model capability or full RSI credit-assignment claim'],
    )


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def array_digest(a):
    a = np.ascontiguousarray(a)
    return hashlib.sha256(json.dumps(dict(shape=list(a.shape), dtype=a.dtype.str), sort_keys=True).encode() + a.tobytes()).hexdigest()


def timestamp():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(str(path))
    tmp = path.with_name(path.name + '.tmp')
    with open(tmp, 'x', encoding='utf-8') as f:
        json.dump(value, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_npz(path, **arrays):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'xb') as f:
        np.savez_compressed(f, **arrays)
        f.flush()
        os.fsync(f.fileno())


def checked_binding(binding):
    if not isinstance(binding, dict) or not re.fullmatch('[0-9a-f]{64}', binding.get('sha256', '')):
        raise ValueError('invalid SHA binding')
    path = Path(binding['path'])
    if not path.is_absolute() or not path.is_file() or sha_file(path) != binding['sha256']:
        raise ValueError('file identity differs from binding')
    if 'bytes' in binding and path.stat().st_size != binding['bytes']:
        raise ValueError('bound file size changed')
    return dict(path=str(path.resolve()), sha256=binding['sha256'], bytes=path.stat().st_size)


def checked_json(binding):
    b = checked_binding(binding)
    return json.loads(Path(b['path']).read_text())


def file_binding(path):
    path = Path(path).resolve()
    return dict(path=str(path), sha256=sha_file(path), bytes=path.stat().st_size)


def source_hashes():
    root = Path(__file__).parent
    return {name: sha_file(root / name) for name in SOURCE_FILES}


def import_phase(path, runtime=False):
    path = Path(path).resolve()
    for name, expected in PHASE_HASHES.items():
        if sha_file(path / name) != expected:
            raise ValueError('frozen worker runtime source changed')
    for name in ('common', 'data', 'fit', 'phase'):
        if name in sys.modules and Path(sys.modules[name].__file__).resolve().parent != path:
            raise ValueError('conflicting generic worker module import')
    sys.path.insert(0, str(path))
    import common
    import fit
    if runtime:
        import phase
        return common, fit, phase
    return common, fit


def selected_rows(archive, name, ids, expected_rows=None, expected_dtype=None):
    """Only requested row bytes are materialized; object and Fortran arrays refused."""
    ids = np.asarray(ids)
    if ids.ndim != 1 or ids.dtype != np.int64 or len(np.unique(ids)) != len(ids):
        raise ValueError('invalid explicit row whitelist')
    with archive.open(name + '.npy') as f:
        version = np.lib.format.read_magic(f)
        if version not in ((1, 0), (2, 0)):
            raise ValueError('unsupported NPY version')
        reader = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
        shape, fortran, dtype = reader(f)
        if not shape or fortran or dtype.hasobject or (expected_rows is not None and shape[0] != expected_rows):
            raise ValueError('array layout or leading dimension mismatch')
        if expected_dtype is not None and dtype != np.dtype(expected_dtype):
            raise ValueError('array dtype mismatch')
        if np.any(ids < 0) or np.any(ids >= shape[0]):
            raise ValueError('out-of-range whitelist')
        width = int(np.prod(shape[1:])) * dtype.itemsize
        begin = f.tell()
        out = np.empty((len(ids),) + shape[1:], dtype=dtype)
        order = np.argsort(ids)
        at = 0
        while at < len(ids):
            end = at + 1
            while end < len(ids) and ids[order[end]] == ids[order[end - 1]] + 1:
                end += 1
            f.seek(begin + int(ids[order[at]]) * width)
            raw = f.read((end - at) * width)
            if len(raw) != (end - at) * width:
                raise ValueError('truncated selected array')
            out[order[at:end]] = np.frombuffer(raw, dtype=dtype).reshape((end - at,) + shape[1:])
            at = end
    return out


def check_indices(split, duration_mask, exit_mask, measurement_mask, indices, counts=COUNTS):
    n = counts['rows']
    if split.shape != (n,) or split.dtype != np.int8 or not np.isin(split, (0, 1, 2, 3)).all():
        raise ValueError('invalid split schema')
    for mask in (duration_mask, exit_mask, measurement_mask):
        if mask.shape != (n,) or mask.dtype != np.bool_:
            raise ValueError('invalid target mask schema')
    if not np.array_equal(duration_mask, exit_mask) or not np.array_equal(duration_mask, measurement_mask & (split < 3)):
        raise ValueError('original censor and purge masks differ')
    for code, name in enumerate(SPLIT_NAMES):
        ids = indices[name]
        if ids.dtype != np.int64 or ids.ndim != 1 or len(ids) != counts[name]:
            raise ValueError('fixed split count/dtype mismatch')
        if not np.array_equal(ids, np.flatnonzero((split == code) & duration_mask)):
            raise ValueError('fixed split whitelist differs from complete active cohort')


def check_ids(source, group, split):
    n = len(split)
    for a in (source, group):
        if a.dtype != np.dtype('S64') or a.shape != (n,) or not all(re.fullmatch(b'[0-9a-f]{64}', bytes(v)) for v in a):
            raise ValueError('invalid opaque identity schema')
    if len(np.unique(source)) != n:
        raise ValueError('duplicate source/job identity')
    sets = [set(group[split == code]) for code in range(3)]
    if any(sets[a] & sets[b] for a, b in ((0, 1), (0, 2), (1, 2))):
        raise ValueError('cross-split request group overlap')


def check_raw(raw, mask, normalize, norm):
    if raw.dtype != np.float64 or raw.ndim != 2 or raw.shape[1] != 16 or mask.shape != raw.shape or mask.dtype != np.bool_:
        raise ValueError('raw feature schema mismatch')
    expected = np.ones(raw.shape, dtype=bool)
    expected[:, 8:12] = raw[:, 12:16] == 1
    if not np.array_equal(mask, expected):
        raise ValueError('raw mask/presence mismatch')
    return normalize(raw, norm)


def check_test_labels(data, start=CUTS[2], stop=CUTS[3]):
    n = len(data['duration_ms'])
    if data['duration_ms'].dtype != np.float64 or data['exit_nonzero'].dtype != np.int8:
        raise ValueError('target dtype mismatch')
    for name in ('start_unix_ms', 'end_unix_ms'):
        if data[name].dtype != np.int64 or data[name].shape != (n,):
            raise ValueError('timestamp dtype/shape mismatch')
    if data['duration_ms'].shape != (n,) or data['exit_nonzero'].shape != (n,):
        raise ValueError('target shape mismatch')
    a, b = data['start_unix_ms'], data['end_unix_ms']
    if np.any(a < start) or np.any(b >= stop) or np.any(b < a):
        raise ValueError('TEST time interval or end/start order changed')
    if not np.isfinite(data['duration_ms']).all() or not np.array_equal(data['duration_ms'], b - a):
        raise ValueError('duration is not finite exact source wall interval')
    if not np.isin(data['exit_nonzero'], (0, 1)).all():
        raise ValueError('unknown/censored exit entered cohort')
    expected = np.where(data['exit_nonzero'] == 0, b'observed_zero_exit', b'observed_nonzero_exit')
    if data['disposition'].dtype != np.dtype('S40') or not np.array_equal(data['disposition'], expected):
        raise ValueError('normal qualified disposition differs from label')


def row_keys(x):
    x = np.ascontiguousarray(x.copy())
    if x.ndim != 2 or x.dtype.hasobject:
        raise ValueError('numeric matrix required')
    if x.dtype.kind == 'f':
        if not np.isfinite(x).all():
            raise ValueError('nonfinite row key')
        x[x == 0] = 0.  # numeric equality treats signed zero identically
    return [row.tobytes() for row in x]


def novelty_cohorts(raw, q24, train_raw, dev_raw, train_q24, dev_q24):
    n = len(raw)
    result = {'primary_all_test': np.ones(n, dtype=bool)}
    for name, test, train, dev in (('raw', raw, train_raw, dev_raw), ('q24', q24, train_q24, dev_q24)):
        test_keys = row_keys(test)
        train_keys = set(row_keys(train))
        combined_keys = train_keys | set(row_keys(dev))
        for reference, keys in (('train', train_keys), ('train_development', combined_keys)):
            seen = np.asarray([v in keys for v in test_keys], dtype=bool)
            result[name + '_seen_' + reference] = seen
            result[name + '_new_' + reference] = ~seen
    for i, name in enumerate(CLASSES):
        result['exe_' + name] = raw[:, i] == 1
    if list(result) != protocol_definition()['cohorts']:
        raise AssertionError('cohort ordering differs from protocol')
    return result


def check_predictions(pred, n):
    for key in PRED_KEYS:
        value = np.asarray(pred[key])
        if value.shape != (n,) or value.dtype.kind != 'f' or not np.isfinite(value).all():
            raise ValueError('nonfinite or wrong-shape prediction')
    log, ms, p = (np.asarray(pred[k], np.float64) for k in PRED_KEYS)
    if np.any(log < 0) or np.any(log > MAX_LOG) or np.any((p < 0) | (p > 1)):
        raise ValueError('prediction outside frozen decoder range')
    if not np.array_equal(ms, np.expm1(log) * 1000.):
        raise ValueError('back-transformed prediction differs from original decoder')


def grouped_mean(values, groups):
    _, inverse, counts = np.unique(groups, return_inverse=True, return_counts=True)
    return float(np.mean(np.bincount(inverse, weights=values) / counts))


def score(duration, exit_nonzero, groups, pred):
    duration = np.asarray(duration)
    exit_nonzero = np.asarray(exit_nonzero)
    groups = np.asarray(groups)
    n = len(duration)
    if duration.shape != (n,) or exit_nonzero.shape != (n,) or groups.shape != (n,):
        raise ValueError('metric label/group shape mismatch')
    if not np.isfinite(duration).all() or np.any(duration < 0) or not np.isin(exit_nonzero, (0, 1)).all():
        raise ValueError('unknown labels must not be imputed or silently removed')
    check_predictions(pred, n)
    if not n:
        return dict(status='unavailable_empty_cohort', rows=0, request_groups=0, qualified_nonzero_exits=0, metrics={k: None for k in METRICS})
    b = exit_nonzero.astype(np.float64)
    error = np.asarray(pred['log_location'], np.float64) - np.log1p(duration / 1000.)
    p = np.asarray(pred['nonzero_exit_probability'], np.float64)
    pc = np.clip(p, 1e-15, 1 - 1e-15)
    squared = error**2
    brier = (p - b)**2
    values = dict(log_MSE=float(squared.mean()), log_MAE=float(np.abs(error).mean()), Brier=float(brier.mean()),
                  binary_log_loss_nats=float(np.mean(-(b * np.log(pc) + (1 - b) * np.log1p(-pc)))),
                  request_group_mean_log_MSE=grouped_mean(squared, groups), request_group_mean_Brier=grouped_mean(brier, groups),
                  raw_backtransformed_log_location_MAE_ms=float(np.mean(np.abs(np.asarray(pred['back_transformed_log_location_ms']) - duration))))
    if not all(np.isfinite(v) for v in values.values()):
        raise ValueError('nonfinite metric; no partial metric permitted')
    return dict(status='scored', rows=n, request_groups=len(np.unique(groups)), qualified_nonzero_exits=int(b.sum()), metrics=values)


def all_scores(data, pred, cohort_names):
    n = len(data['duration_ms'])
    check_predictions(pred, n)  # validate ALL physical rows before taking subgroups
    if data['cohort_mask'].shape != (len(cohort_names), n) or data['cohort_mask'].dtype != np.bool_ or not data['cohort_mask'][0].all():
        raise ValueError('invalid complete primary cohort')
    return {name: score(data['duration_ms'][mask], data['exit_nonzero'][mask], data['request_group_id'][mask],
                        {k: pred[k][mask] for k in PRED_KEYS}) for name, mask in zip(cohort_names, data['cohort_mask'])}


def duplicate_summary(x):
    _, counts = np.unique(x, axis=0, return_counts=True)
    return dict(rows=len(x), unique_inputs=len(counts), presentations_above_one_per_input=int(np.maximum(counts - 1, 0).sum()),
                largest_multiplicity=int(counts.max()) if len(counts) else 0,
                multiplicity_histogram={str(int(v)): int((counts == v).sum()) for v in np.unique(counts)})
