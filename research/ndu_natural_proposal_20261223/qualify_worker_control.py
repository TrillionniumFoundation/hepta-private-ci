"""Stdlib control/retention qualification; model, numerics and actual laws are mocks."""
import argparse
from fractions import Fraction as F
import hashlib
import importlib
import json
import os
from pathlib import Path
import struct
import sys
import time
import traceback
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent/'ndu_natural_phase_20261223'
OWN = ('proposal_worker.py', 'proposal_store.py', 'proposal_types.py',
       'proposal_sites.py', 'proposal_constraints.py', 'qualify_worker_control.py')
OLD = ('run_worker.py', 'output_store.py', 'source_bootstrap.py')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def put(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('xb') as stream:
        path.chmod(0o600)
        if stream.write(raw) != len(raw):
            raise OSError('Incomplete qualification-original write')
        stream.flush()
        os.fsync(stream.fileno())


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def sources(pin):
    raw = (ROOT/'WORKER_CONTROL_SOURCE_MANIFEST.json').read_bytes()
    if sha(raw) != pin:
        raise ValueError('Externally fixed worker-control qualification source manifest')
    value = json.loads(raw)
    paths = {'candidate/'+n: ROOT/n for n in OWN}
    paths.update({'base/'+n: BASE/n for n in OLD})
    paths['transport/zip_volumes.py'] = BASE/'transport_v2/zip_volumes.py'
    assert value['schema'] == 'natural-proposal-worker-control-source-v1'
    assert set(value['files']) == set(paths)
    protocol = (ROOT/'WORKER_CONTROL_PROTOCOL.json').read_bytes()
    assert value['protocol'] == dict(name='WORKER_CONTROL_PROTOCOL.json', bytes=len(protocol), sha256=sha(protocol))
    document = (ROOT/'WORKER_CONTROL_QUALIFICATION_ZH.md').read_bytes()
    assert value['documentation'] == dict(name='WORKER_CONTROL_QUALIFICATION_ZH.md', bytes=len(document), sha256=sha(document))
    bodies = {}
    for name, path in paths.items():
        assert path.resolve() == path and path.is_file() and not path.is_symlink()
        body = path.read_bytes()
        assert value['files'][name] == dict(bytes=len(body), sha256=sha(body))
        bodies[name] = body
    return bodies


def activate(bodies):
    order = (('source_bootstrap', 'base/source_bootstrap.py'),
             ('output_store', 'base/output_store.py'), ('zip_volumes', 'transport/zip_volumes.py'),
             ('run_worker', 'base/run_worker.py'), ('proposal_types', 'candidate/proposal_types.py'),
             ('proposal_sites', 'candidate/proposal_sites.py'),
             ('proposal_constraints', 'candidate/proposal_constraints.py'),
             ('proposal_store', 'candidate/proposal_store.py'), ('proposal_worker', 'candidate/proposal_worker.py'))
    result = {}
    for name, key in order:
        assert name not in sys.modules, 'Fresh standard-library qualification process required'
        folder = ROOT if key.startswith('candidate/') else BASE if key.startswith('base/') else BASE/'transport_v2'
        path = folder/key.rsplit('/', 1)[1]
        module = ModuleType(name)
        module.__file__ = str(path)
        sys.modules[name] = module
        exec(compile(bodies[key], str(path), 'exec'), module.__dict__)
        result[name] = module
    return result


class FixtureModel:
    """Eight explicit fake bytes, never a scientific-model checkpoint."""
    def __init__(self, head=0.0, other=0.0, raw=None):
        self.raw = raw if raw is not None else struct.pack('<ff', head, other)

    def checkpoint(self):
        return self.raw, dict(schema='mock-control-checkpoint-not-scientific',
            sha256=sha(self.raw), layout=[
                dict(name='base.head0_w', shape=[1], offset=0, bytes=4),
                dict(name='base.mock_nonhead', shape=[1], offset=4, bytes=4)])


def evaluation(types, checkpoint, prefix, text=F(0), ce=F(0), complete=False, changed_node=False):
    modal = (text, F(3, 4), F(3, 4), F(3, 4))
    joint, fee = sum(modal)/8+min(modal)/2, F(5, 32)
    return types.ActualEvaluation(prefix, checkpoint, types.CONTEXTS,
        tuple(tuple('a'*64 for _ in range(4)) for _ in range(8)),
        tuple('b'*64 for _ in range(8)), 'c'*64, 'd'*64,
        F(0 if complete else 1), modal, joint, fee, joint-fee,
        (F(1), F(0), F(0)), ce, ce, text == 0, text == 0,
        tuple(b'changed' if changed_node else b'mocked public node' for _ in range(8)),
        tuple(tuple(b'mocked nontext payload' for _ in range(57)) for _ in range(8)))


def control_case(root, name, worker, storage, types, scenario):
    """Exercise real worker branch logic with explicitly mocked science."""
    store = storage.Store(root/name, 30)
    events, report = [], {}
    progress = dict(stage='mock-initial', pending=None, actual_batches=1, actual_trees=8)
    model = FixtureModel()
    initial, layout = worker.save_checkpoint(model, store, 'checkpoints/initial')
    baseline = evaluation(types, initial['sha256'], 'actual/initial')
    module = ModuleType('proposal_training')
    def milestone(stage, step, head, other=0.0):
        item, meta = worker.save_checkpoint(FixtureModel(head, other), store,
                                           'checkpoints/%s_%02d' % (stage, step))
        return types.Milestone(stage, step, types.ArtifactRef.from_dict(item), types.canonical(meta))
    def supervised(_model, _sites, _labels, _store, _save, *, prefix):
        assert prefix == 'supervised'
        first = milestone('supervised', 8, 1, 1 if scenario == 'nonhead_error' else 0)
        if scenario == 'missing_milestone':
            events.append('mock_incomplete_head_trajectory_returned')
            return (first,)
        second = milestone('supervised', 32, 2)
        events.append('mock_complete_32_step_head_trajectory_returned')
        return first, second
    def joint(_model, _packets, _api, _store, _save, *, prefix):
        assert prefix == 'joint'
        rows = (milestone('joint', 1, 3), milestone('joint', 2, 4))
        events.append('mock_complete_two_step_joint_trajectory_returned')
        return rows
    module.supervised_trajectory, module.joint_trajectory = supervised, joint
    def actual(candidate, _packets, item, _store, prefix, _modules, current):
        assert sha(candidate.checkpoint()[0]) == item['sha256']
        events.append('actual:'+prefix)
        current['actual_batches'] += 1
        current['actual_trees'] += 8
        stage, step = prefix.rsplit('/', 1)[-1].rsplit('_', 1)
        step = int(step)
        success = not (scenario == 'head_none' or
                       (stage == 'supervised' and step == 8 and scenario == 'second_both'))
        ce = F(1, 10) if stage == 'supervised' else F(1, 5)
        if stage == 'joint' and (scenario == 'joint_none' or (step == 1 and scenario == 'second_both')):
            ce = F(1, 10)
        value = evaluation(types, item['sha256'], prefix,
            text=F(1, 2) if success else F(0), ce=ce, complete=success,
            changed_node=scenario == 'node_error' and stage == 'supervised' and step == 8)
        store.json('mock_actual/'+stage+'_%02d.json' % step, value.as_dict(), 65536)
        return value, (), {}
    def restore(_template, raw, saved_layout):
        candidate = FixtureModel(raw=raw)
        assert candidate.checkpoint()[1] == saved_layout
        events.append('restore:'+sha(raw))
        return candidate
    api = SimpleNamespace(restore=restore)
    real_select = worker.constraints.select_first
    def selected(anchor, candidates, stage):
        steps = (8, 32) if stage == 'supervised' else (1, 2)
        names = ['actual:actual/%s_%02d' % (stage, step) for step in steps]
        marker = ('mock_complete_32_step_head_trajectory_returned' if stage == 'supervised'
                  else 'mock_complete_two_step_joint_trajectory_returned')
        assert tuple(row[0] for row in candidates) == steps
        assert all(event in events for event in names)
        assert events.index(marker) < events.index(names[0]) < events.index(names[1])
        events.append('select:'+stage)
        result = real_select(anchor, candidates, stage)
        events.append('selected:%s:%s' % (stage, result.selected_step))
        return result
    expected_error = scenario in ('nonhead_error', 'node_error', 'missing_milestone')
    error_record = None
    assert 'proposal_training' not in sys.modules
    with patch.dict(sys.modules, {'proposal_training': module}), patch.object(worker, 'actual', actual), \
            patch.object(worker.constraints, 'select_first', selected):
        try:
            worker.train_candidates(model, tuple(range(8)), initial, layout, baseline,
                                    None, None, api, store, {}, report, progress)
        except BaseException as error:
            full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
                max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
            put(root/('worker_exceptions/'+name+'.txt'), full)
            error_record = dict(type=type(error).__name__, sha256=sha(full), bytes=len(full))
            expected_type = worker.constraints.FixedSiteInvariantError if scenario != 'missing_milestone' else ValueError
            if not expected_error or not isinstance(error, expected_type):
                raise
    assert 'proposal_training' not in sys.modules
    assert bool(error_record) == expected_error
    actual_events = [event for event in events if event.startswith('actual:')]
    selections = [event for event in events if event.startswith('select:')]
    if expected_error:
        expected_actual = ([] if scenario != 'node_error' else
                           ['actual:actual/supervised_08', 'actual:actual/supervised_32'])
        assert actual_events == expected_actual
        assert selections == ([] if scenario != 'node_error' else ['select:supervised'])
        assert not any('joint' in event for event in events)
        assert 'selection/supervised.json' not in store.files
        assert 'checkpoints/supervised_08.f32le' in store.files
        assert ('checkpoints/supervised_32.f32le' in store.files) == (scenario != 'missing_milestone')
        assert progress['actual_batches'] == (3 if scenario == 'node_error' else 1)
    else:
        head_step = 32 if scenario == 'second_both' else None if scenario == 'head_none' else 8
        assert report['supervised_selection']['selected_step'] == head_step
        expected_joint = 2 if scenario == 'second_both' else None if scenario == 'joint_none' else 1
        if head_step is None:
            assert report['joint_stage_skipped'] and report['joint_steps'] == 0
            assert report['updates_committed'] == 0 and report['final_checkpoint'] == initial
            assert not any('joint' in event for event in events)
            assert progress['actual_batches'] == 3
            assert selections == ['select:supervised']
        else:
            assert report['joint_selection']['selected_step'] == expected_joint
            assert report['joint_steps'] == 2 and not report['joint_stage_skipped']
            assert report['updates_committed'] == (1 if expected_joint is None else 2)
            expected_name = ('checkpoints/supervised_%02d.f32le' % head_step if expected_joint is None
                             else 'checkpoints/joint_%02d.f32le' % expected_joint)
            assert report['final_checkpoint']['name'] == expected_name
            assert progress['actual_batches'] == 5
            assert selections == ['select:supervised', 'select:joint']
        expected_actual = ['actual:actual/supervised_08', 'actual:actual/supervised_32']
        if head_step is not None:
            expected_actual += ['actual:actual/joint_01', 'actual:actual/joint_02']
        assert actual_events == expected_actual
        assert report['supervised_steps'] == 32 and report['supervised_site_rows'] == 4864
    assert progress['actual_trees'] == 8*progress['actual_batches']
    for item in store.files.values():
        raw = (store.root/item['name']).read_bytes()
        assert len(raw) == item['bytes'] and sha(raw) == item['sha256']
    outcome = dict(schema='natural-proposal-mocked-worker-control-case-v1', case=name,
        scenario=scenario, passed=True, events=events, worker_report=report,
        progress=progress, expected_worker_failure=error_record,
        real_store_save_restore_and_first_pass_functions_executed=True,
        model_checkpoint_and_numerical_training_and_actual_law_mocked=True,
        fake_checkpoint_bytes=8, scientific_model_layout_or_numeric_update_validated=False)
    store.finish(dict(outcome))
    put(root/('cases/'+name+'.json'), canonical(outcome))
    return outcome


def rejection(root, name, function, attempted=None):
    if attempted is not None:
        put(root/('attempted_inputs/'+name+'.bin'), attempted)
    try:
        function()
    except ValueError as error:
        raw = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
        put(root/('expected_rejections/'+name+'.txt'), raw)
        return dict(type=type(error).__name__, bytes=len(raw), sha256=sha(raw))
    raise AssertionError('Expected bounded Store rejection did not occur')


def store_cases(root, storage, types):
    store = storage.Store(root/'store_sites', 30)
    def padded(size):
        raw = types.canonical(dict(padding='x'*(size-len(types.canonical(dict(padding=''))))))
        assert len(raw) == size and not raw.endswith(b'\n') and types.canonical(json.loads(raw)) == raw
        return raw
    site, labels, excessive = padded(60000), padded(5536), padded(5537)
    store.write('sites/frozen_sites.json', site, 60000)
    rejected = [rejection(root, 'site_partition_one_byte',
        lambda: store.write('sites/labels.json', excessive, 5537), excessive)]
    assert not (store.root/'sites/labels.json').exists() and store.total == 60000
    label_item = store.write('sites/labels.json', labels, 5536)
    assert store.total == 65536 and store.partition_bytes['sites'] == 65536
    before = store.total, dict(store.partition_bytes), dict(store.partition_files), dict(store.files)
    assert store.write('sites/labels.json', labels, 5536) == label_item
    assert before == (store.total, store.partition_bytes, store.partition_files, store.files)
    changed = labels.replace(b'x', b'y', 1)
    rejected.append(rejection(root, 'changed_duplicate',
        lambda: store.write('sites/labels.json', changed, 5536), changed))
    rejected.append(rejection(root, 'unallocated_binary',
        lambda: store.write('unallocated.bin', b'x', 1), b'x'))
    assert (store.root/'sites/labels.json').read_bytes() == labels and not (store.root/'unallocated.bin').exists()
    assert before == (store.total, store.partition_bytes, store.partition_files, store.files)
    first = dict(case='combined_sites_exact_boundary_duplicates_and_unknown_binary', passed=True,
        exact_site_bytes=60000, exact_label_bytes=5536, combined_bytes=65536,
        idempotent_duplicate_counted_once=True, full_expected_rejections=rejected,
        canonical_input_schema_is_capacity_mock=True)
    store.finish(dict(first))
    put(root/'cases/store_sites.json', canonical(first))
    counted = storage.Store(root/'store_counts', 30)
    for number in range(256):
        counted.write('metadata/%03d.json' % number, b'{}', 2)
    meta_error = rejection(root, 'metadata_257', lambda: counted.write('metadata/256.json', b'{}', 2))
    for number in range(128):
        counted.write('evidence/source/%03d.py' % number, b'pass\n', 5)
    source_error = rejection(root, 'source_129', lambda: counted.write('evidence/source/128.py', b'pass\n', 5))
    assert counted.partition_files['metadata'] == 256 and counted.partition_files['sources'] == 128
    assert len(counted.files) == 384 and not (counted.root/'metadata/256.json').exists()
    assert not (counted.root/'evidence/source/128.py').exists()
    second = dict(case='independent_metadata_256_and_source_128_caps', passed=True,
        metadata_files=256, source_files=128, full_expected_rejections=[meta_error, source_error],
        finalization_uses_its_separate_reserve=True)
    counted.finish(dict(second))
    assert len(counted.files) == 386
    put(root/'cases/store_counts.json', canonical(second))
    return [first, second]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    root = args.output.absolute()
    assert root.resolve() == root and not root.exists() and not root.is_relative_to(ROOT)
    bodies = sources(args.source_manifest_sha256)
    manifest = (ROOT/'WORKER_CONTROL_SOURCE_MANIFEST.json').read_bytes()
    protocol = (ROOT/'WORKER_CONTROL_PROTOCOL.json').read_bytes()
    document = (ROOT/'WORKER_CONTROL_QUALIFICATION_ZH.md').read_bytes()
    root.mkdir(mode=0o700, parents=True)
    put(root/'source/WORKER_CONTROL_SOURCE_MANIFEST.json', manifest)
    put(root/'source/WORKER_CONTROL_PROTOCOL.json', protocol)
    put(root/'source/WORKER_CONTROL_QUALIFICATION_ZH.md', document)
    for name, raw in bodies.items():
        put(root/'source'/name, raw)
    put(root/'SOURCE_IDENTITIES_BEFORE.json', canonical({name: dict(bytes=len(raw), sha256=sha(raw))
                                                       for name, raw in bodies.items()}))
    started, rows = time.monotonic(), []
    result = dict(schema='natural-proposal-worker-control-qualification-v1', passed=False,
        source_manifest_sha256=sha(manifest), protocol_sha256=sha(protocol), checks=rows,
        real_model_numerics_actual_laws_and_target_qualities_mocked=True,
        real_store_save_checkpoint_restored_and_first_pass_executed=True,
        scientific_model_layout_or_actual_training_qualification_claimed=False,
        real_bank_or_outcomes_read=False, ML_imported=False, source_before_after_equal=False)
    try:
        modules = activate(bodies)
        worker, storage, types = (modules[name] for name in ('proposal_worker', 'proposal_store', 'proposal_types'))
        rows.extend(store_cases(root, storage, types))
        scenarios = ('first_both', 'second_both', 'head_none', 'joint_none',
                     'nonhead_error', 'node_error', 'missing_milestone')
        for number, scenario in enumerate(scenarios):
            row = control_case(root, 'worker_%02d_%s' % (number, scenario), worker, storage, types, scenario)
            rows.append(dict(case=scenario, passed=row['passed'], expected_worker_failure=row['expected_worker_failure']))
        assert len(rows) == 9
        assert not any(name.split('.')[0] in {'torch', 'numpy', 'scipy', 'mpmath',
            'proposal_numerics', 'proposal_training', 'model_bridge', 'neural_media_model',
            'neural_media_tree', 'neural_media_codecs', 'phase_initial'} for name in sys.modules)
        result['passed'] = True
    except BaseException as error:
        raw = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
        put(root/'QUALIFICATION_FAILURE_TRACEBACK.txt', raw)
        sys.stderr.write(raw.decode())
        result.update(error_type=type(error).__name__, failure_trace_sha256=sha(raw))
    try:
        after = sources(args.source_manifest_sha256)
        assert after == bodies and (ROOT/'WORKER_CONTROL_PROTOCOL.json').read_bytes() == protocol
        put(root/'SOURCE_IDENTITIES_AFTER.json', canonical({name: dict(bytes=len(raw), sha256=sha(raw))
                                                          for name, raw in after.items()}))
        result['source_before_after_equal'] = True
    except BaseException as error:
        result['passed'] = False
        raw = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
        put(root/'SOURCE_POSTCHECK_FAILURE_TRACEBACK.txt', raw)
        sys.stderr.write(raw.decode())
    listing = {}
    def onerror(error):
        raise error
    for base, directories, files in os.walk(root, followlinks=False, onerror=onerror):
        assert all(not (Path(base)/name).is_symlink() for name in directories+files)
        for name in files:
            path = Path(base)/name
            raw = path.read_bytes()
            listing[path.relative_to(root).as_posix()] = dict(bytes=len(raw), sha256=sha(raw))
    assert len(listing) <= 1024 and sum(item['bytes'] for item in listing.values()) <= 16*1024**2
    inventory = canonical(dict(schema='natural-proposal-complete-worker-control-originals-v1', files=listing))
    put(root/'FILE_MANIFEST.json', inventory)
    result.update(completed_cases=len(rows), wall_seconds=time.monotonic()-started,
        original_files=len(listing), original_bytes=sum(item['bytes'] for item in listing.values()),
        file_manifest_sha256=sha(inventory), original_process_exit_still_required=True)
    put(root/'QUALIFICATION.json', canonical(result))
    print(json.dumps({key: result[key] for key in ('passed', 'completed_cases', 'wall_seconds')}, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
