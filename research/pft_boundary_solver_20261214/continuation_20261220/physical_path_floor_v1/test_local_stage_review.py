"""Controller-only synthetic review: opaque toy files, no real matrices/jobs.

Numerical process_phase is replaced; actual registration, transport-result
binding, phase-controller chains, run_stage and finalization execute unchanged.
"""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import run_local_stage as L

ORIGINAL_HERE = L.HERE
SOURCE_NAMES = ('owner_worker.py', 'coordinator.py', 'run_local_stage.py', 'PROTOCOL.json',
                'test_physical_target_gram.py', 'test_local_stage_review.py', 'FRESH_SOURCE_IDENTITY.json',
                '../path_probability_floor/v2/path_probability_floor.py',
                '../path_probability_floor/v2/newton_cg_refinement.py',
                '../path_probability_floor/v2/PROTOCOL_V2.json')
records = []


def check(name, condition):
    records.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise AssertionError(name)


def rejected(name, function):
    try:
        function()
    except (ValueError, RuntimeError, FileExistsError, FileNotFoundError, KeyError):
        check(name, True)
        return
    check(name, False)


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, allow_nan=False))


class Fixture:
    def __enter__(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pft_controller_synthetic_')
        self.base = Path(self.temp.name)
        self.here = self.base/'continuation'/'physical_path_floor_v1'
        self.model, self.run = self.base/'model', self.base/'run'
        self.here.mkdir(parents=True); self.model.mkdir(); self.run.mkdir()
        for name in SOURCE_NAMES:
            path = self.here/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ORIGINAL_HERE/name).read_bytes())
        for name in L.REQUIRED_INPUTS:
            path = self.here/name
            path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(('synthetic '+name).encode())
        model_hashes = {}
        for name in L.MODEL_SHA:
            (self.model/name).write_bytes(('synthetic model placeholder '+name).encode())
            model_hashes[name] = L.digest(self.model/name)
        self.fresh_binding = {'case_id': 'case_03', 'source_commit': 'f'*40,
                              'source_freeze_sha256': L.digest(self.here/'fresh_case03_inputs/SOURCE_FREEZE.json'),
                              'files': {name: L.digest(self.here/name) for name in L.REQUIRED_INPUTS}}
        self.patches = patch.multiple(L, HERE=self.here, MODEL_SHA=model_hashes,
                                      FRESH_BINDING=self.fresh_binding, FRESH=self.here/'fresh_case03_inputs')
        self.patches.start()
        self.freeze = {'files': {name: L.digest(self.here/name) for name in SOURCE_NAMES},
                       'input_files': self.fresh_binding['files'].copy(), 'model': model_hashes,
                       'fresh_source_identity': self.fresh_binding}
        put(self.here/'SOURCE_FREEZE.json', self.freeze)
        self.freeze_sha = L.digest(self.here/'SOURCE_FREEZE.json'); self.commit = 'a'*40
        (self.run/'COORDINATOR_INPUTS.npz').write_bytes(b'opaque synthetic matrix placeholder, never loaded')
        (self.run/'REFERENCE_INPUTS.npz').write_bytes(b'opaque synthetic reference, never opened')
        put(self.run/'PROBLEM_IDENTITY.json', {'registered_fresh_identity': self.fresh_binding,
            'physical_source_commit': self.commit, 'physical_source_freeze_sha256': self.freeze_sha})
        self.problem_sha = L.digest(self.run/'PROBLEM_IDENTITY.json')
        for owner in L.OWNERS:
            packet = {'schema': L.SCHEMA, 'case': 'case_03', 'run_id': L.RUN_ID,
                      'owner_id': owner, 'source_commit': self.commit, 'problem_identity_sha256': self.problem_sha,
                      'worker_sha256': L.digest(self.here/'owner_worker.py'),
                      'feature_columns': [0, 64] if owner == 'owner_0' else [64, 128]}
            put(self.run/owner/'INPUT.json', packet); self.request(owner, 1)
        bindings = {}; L.capture_bindings(self.run, L.initial_names(), bindings)
        self.manifest = {'schema': 'pft.physical-path-floor.registration.v1', 'protocol': L.PROTOCOL_ID,
                         'run_id': L.RUN_ID, 'source_commit': self.commit, 'source_freeze_sha256': self.freeze_sha,
                         'owners': L.OWNERS, 'model_directory': str(self.model.resolve()),
                         'registered_source_and_input_hashes': self.freeze, 'local_bindings': bindings,
                         'problem_identity_sha256': self.problem_sha}
        put(self.run/'RUN_MANIFEST.json', self.manifest)
        put(self.run/'DISPATCH_REGISTRATION.json', {'manifest_sha256': L.digest(self.run/'RUN_MANIFEST.json'),
            'source_commit': self.commit, 'published_input_manifest_commit': 'b'*40})
        outputs = {}; L.capture_bindings(self.run, L.stage_output_names('prepare'), outputs)
        put(self.run/'PREPARE_CONTROLLER.json', {'schema': L.CONTROLLER_SCHEMA, 'stage': 'prepare',
            'complete': True, 'prepared': True, 'integrity_errors': [], 'source_commit': self.commit,
            'source_freeze_sha256': self.freeze_sha, 'run_manifest_sha256': L.digest(self.run/'RUN_MANIFEST.json'),
            'input_bindings': {}, 'output_bindings': outputs})
        self.process_calls = 0
        return self

    def __exit__(self, *unused):
        self.patches.stop(); self.temp.cleanup()

    def request(self, owner, phase):
        put(self.run/owner/f'phase_{phase}_request.json', {'schema': L.SCHEMA, 'phase': phase,
            'run_id': L.RUN_ID, 'owner_id': owner, 'worker_sha256': L.digest(self.here/'owner_worker.py'),
            'input_sha256': L.digest(self.run/owner/'INPUT.json'),
            'previous_receipt_sha256': None if phase == 1 else L.digest(self.run/owner/f'phase_{phase-1}_result.json')})

    def incoming(self, phase):
        ledger = []
        for owner in L.OWNERS:
            request = json.loads((self.run/owner/f'phase_{phase}_request.json').read_text())
            result = {'schema': L.SCHEMA, 'phase': phase, 'run_id': L.RUN_ID, 'owner_id': owner,
                      'complete': True, 'integrity_errors': [], 'source_commit': self.commit,
                      'problem_identity_sha256': self.problem_sha,
                      'input_sha256': L.digest(self.run/owner/'INPUT.json'),
                      'request_sha256': L.digest(self.run/owner/f'phase_{phase}_request.json'),
                      'worker_sha256': L.digest(self.here/'owner_worker.py'),
                      'previous_receipt_sha256': request['previous_receipt_sha256'],
                      'model_loads': 0, 'model_forwards': 0, 'network_calls_by_worker': 0,
                      'limits': {'address_space_bytes': 256*1024*1024, 'cpu_affinity': [0],
                                 'wall_alarm_seconds': 55, 'cpu_hard_seconds': 55}}
            put(self.run/owner/f'phase_{phase}_result.json', result)
            ledger.append({'owner_id': owner, 'host_alias': L.OWNERS[owner], 'phase': phase,
                           'state': 'succeeded', 'exit_code': 0, 'timed_out': False,
                           'job_id': 'synthetic_never_launched_'+owner+'_'+str(phase),
                           'readback_worker_sha256': L.digest(self.here/'owner_worker.py'),
                           'readback_input_sha256': L.digest(self.run/owner/'INPUT.json'),
                           'readback_request_sha256': L.digest(self.run/owner/f'phase_{phase}_request.json'),
                           'downloaded_result_sha256': L.digest(self.run/owner/f'phase_{phase}_result.json')})
        put(self.run/f'phase_{phase}_transport.json', ledger)

    def process(self, args, phase):
        self.process_calls += 1
        L.transported_results(self.run, phase)
        for name in L.stage_output_names('phase'+str(phase)):
            path = self.run/name
            if name.endswith('_request.json'):
                self.request(name.split('/')[0], phase+1)
            elif name.endswith('.json'):
                put(path, {'synthetic_stage': phase})
            else:
                path.write_bytes(('opaque synthetic output '+name).encode())
        return {'phase': phase, 'accepted': True, 'remote_jobs': 0, 'fixture_only_no_remote_execution': True}

    def run_phase(self, phase, process=None):
        self.incoming(phase)
        args = SimpleNamespace(stage='phase'+str(phase), output=self.run, model=self.model, source_commit=None)
        with patch.object(L, 'process_phase', process or self.process), contextlib.redirect_stdout(io.StringIO()):
            return L.run_stage(args)


with Fixture() as f:
    frozen, _ = L.check_freeze(f.model)
    check('complete_synthetic_freeze_accepts', frozen == f.freeze)
    for name in sorted(L.REQUIRED_INPUTS):
        bad = copy.deepcopy(f.freeze); bad['input_files'].pop(name)
        put(f.here/'SOURCE_FREEZE.json', bad)
        rejected('missing_required_input_rejected:'+name, lambda: L.check_freeze(f.model))
    bad = copy.deepcopy(f.freeze); bad['model']['model.safetensors'] = '0'*64
    put(f.here/'SOURCE_FREEZE.json', bad)
    rejected('unapproved_model_identity_rejected', lambda: L.check_freeze(f.model))
    bad = copy.deepcopy(f.freeze); bad['model'].pop('config.json')
    put(f.here/'SOURCE_FREEZE.json', bad)
    rejected('missing_model_mapping_rejected', lambda: L.check_freeze(f.model))
    put(f.here/'SOURCE_FREEZE.json', f.freeze)
    for mutate, name in ((lambda m: m['local_bindings'].pop('COORDINATOR_INPUTS.npz'), 'missing_local_matrix_binding'),
                         (lambda m: m['local_bindings'].pop('owner_1/phase_1_request.json'), 'missing_owner_request_binding'),
                         (lambda m: m.update(source_commit='not_a_commit'), 'invalid_source_commit'),
                         (lambda m: m.update(problem_identity_sha256='0'*64), 'different_problem_identity'),
                         (lambda m: m.update(model_directory='/different/model'), 'different_model_directory'),
                         (lambda m: m.update(registered_source_and_input_hashes={}), 'different_registered_freeze_snapshot')):
        bad = copy.deepcopy(f.manifest); mutate(bad); put(f.run/'RUN_MANIFEST.json', bad)
        rejected(name, lambda: L.validate_run(f.run, f.model, f.freeze_sha, f.freeze))
    put(f.run/'RUN_MANIFEST.json', f.manifest)
    check('valid_initial_manifest_accepts', L.validate_run(f.run, f.model, f.freeze_sha, f.freeze) == f.manifest)
    f.incoming(1)
    ledger = json.loads((f.run/'phase_1_transport.json').read_text())
    for key, value in (('state', 'unknown'), ('timed_out', None), ('exit_code', 1),
                       ('host_alias', 'unbound_host'), ('readback_request_sha256', '0'*64)):
        bad = copy.deepcopy(ledger); bad[0][key] = value; put(f.run/'phase_1_transport.json', bad)
        rejected('transport_'+key+'_rejected', lambda: L.transported_results(f.run, 1))

with Fixture() as f:
    for phase in (1, 2, 3):
        result = f.run_phase(phase)
        check('phase'+str(phase)+'_records_complete_hash_chain', result['complete'] and result['accepted']
              and L.stage_input_names(phase) <= set(result['input_bindings'])
              and L.stage_output_names('phase'+str(phase)) <= set(result['output_bindings']))
    before = (f.run/'PHASE1_CONTROLLER.json').read_bytes()
    rejected('completed_stage_cannot_replay', lambda: f.run_phase(1))
    check('replay_preserves_original_terminal_and_records_rejection', (f.run/'PHASE1_CONTROLLER.json').read_bytes() == before
          and len(list(f.run.glob('PHASE1_CONTROLLER_REJECTED_*.json'))) == 1 and f.process_calls == 3)

for changed, phase, name in (('PROJECTION.npz', 2, 'changed_B_rejected_before_phase2'),
                             ('owner_0/phase_1_result.json', 2, 'changed_prior_owner_statistic_rejected'),
                             ('PULLBACK.npz', 3, 'changed_C_rejected_before_phase3'),
                             ('REFERENCE_INPUTS.npz', 3, 'changed_fresh_reference_rejected_before_phase3'),
                             ('PROBLEM_IDENTITY.json', 2, 'changed_fresh_identity_rejected_before_phase2')):
    with Fixture() as f:
        for prior in range(1, phase):
            f.run_phase(prior)
        (f.run/changed).write_bytes(b'changed synthetic bytes'); calls = f.process_calls
        rejected(name, lambda: f.run_phase(phase))
        terminal = json.loads((f.run/f'PHASE{phase}_CONTROLLER.json').read_text())
        check(name+'_keeps_false_terminal', not terminal['complete'] and not terminal['accepted'] and f.process_calls == calls)

with Fixture() as f:
    def mutate_during(args, phase):
        result = f.process(args, phase)
        (f.run/'phase_1_transport.json').write_bytes(b'changed during controller computation')
        return result
    rejected('mid_stage_transport_mutation_invalidates_success', lambda: f.run_phase(1, mutate_during))
    terminal = json.loads((f.run/'PHASE1_CONTROLLER.json').read_text())
    check('raw_acceptance_retained_but_final_success_cleared', terminal['observed_algorithm_acceptance'] is True
          and not terminal['accepted'] and not terminal['complete'] and terminal['integrity_errors'])

with Fixture() as f:
    f.run_phase(1)
    def mutate_prior(args, phase):
        result = f.process(args, phase)
        (f.run/'PROJECTION.npz').write_bytes(b'B changed after validation')
        return result
    rejected('mid_phase2_previous_B_mutation_detected_at_finalize', lambda: f.run_phase(2, mutate_prior))
    check('mid_phase2_failure_writes_terminal', not json.loads((f.run/'PHASE2_CONTROLLER.json').read_text())['complete'])

with Fixture() as f:
    f.run_phase(1)
    prior = json.loads((f.run/'PHASE1_CONTROLLER.json').read_text())
    prior['output_bindings'].pop('PROJECTION.npz'); put(f.run/'PHASE1_CONTROLLER.json', prior)
    rejected('prior_controller_missing_B_binding_rejected', lambda: f.run_phase(2))

with Fixture() as f:
    def fail_body(args, phase):
        raise RuntimeError('synthetic original body failure')
    rejected('body_failure_retained', lambda: f.run_phase(1, fail_body))
    terminal = json.loads((f.run/'PHASE1_CONTROLLER.json').read_text())
    check('body_failure_has_immutable_false_terminal', 'synthetic original body failure' in terminal['error']
          and not terminal['complete'] and not terminal['accepted'])

with Fixture() as f:
    (f.run/'PHASE1_CONTROLLER_STARTED.json').write_text('ambiguous previous start')
    rejected('ambiguous_started_stage_cannot_replay', lambda: f.run_phase(1))
    check('ambiguous_stage_runs_no_numerical_callback', f.process_calls == 0)

with Fixture() as f:
    destination = f.base/'never_prepared'
    args = SimpleNamespace(stage='prepare', output=destination, model=f.model, source_commit='a'*40)
    with patch.object(L, 'check_freeze', side_effect=ValueError('synthetic preflight rejection')), contextlib.redirect_stdout(io.StringIO()):
        rejected('preflight_error_before_run_directory_is_retained', lambda: L.run_stage(args))
    terminal = json.loads((destination/'PREPARE_CONTROLLER.json').read_text())
    check('preflight_failure_writes_non_overwriting_terminal', not terminal['complete'] and not terminal['accepted'])

result = {'schema': 'pft.physical-floor-controller-synthetic-review.v1',
          'all_passed': all(record['passed'] for record in records), 'count': len(records), 'records': records,
          'actual_saved_matrix_reads': 0, 'actual_checkpoint_reads': 0, 'actual_head_or_model_calls': 0,
          'remote_dispatches': 0,
          'method': 'Opaque toy byte/JSON fixtures; actual controller binding/control flow; numerical phase callback replaced; no owner arithmetic retest.',
          'source_sha256': {name: hashlib.sha256((ORIGINAL_HERE/name).read_bytes()).hexdigest()
                            for name in ('run_local_stage.py', 'test_local_stage_review.py', 'owner_worker.py', 'coordinator.py')}}
(ORIGINAL_HERE/'SYNTHETIC_CONTROLLER_REVIEW.json').write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
print(json.dumps({'all_passed': result['all_passed'], 'count': result['count'],
                  'actual_saved_matrix_reads': 0, 'actual_head_or_model_calls': 0, 'remote_dispatches': 0}))
