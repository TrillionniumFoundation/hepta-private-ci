"""Run the actual frozen bridge step methods against explicit boundary doubles.

No neural model, Torch serialization, database, native kernel, solver or H job runs.
Full source modules are imported; step implementations are never copied here.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import types
from unittest.mock import patch

ROOT = Path('/tmp/ndu_bridge_primary_error_peer_r347_282018_0ure1t2f')
OUT = Path(__file__).parent
PINS = {
    'original/durable_bridge.py': '2cf30594196dd9ed62cd88af617e28698662923f5189182f54a7f5c069fc4bbd',
    'original/owner_bridge.py': '7dc9ae8bb9a034ced032e28e1964036f005beec9d467bdfe2389b6db0cffd516',
    'proposed/durable_bridge.py': '3d6efbaea3c086022014f163312ac21fadf81cc655b7bdda46a0c17f8591aa1e',
    'proposed/owner_bridge.py': '02a2e21bfb853bff7f9126fbf14112b499990d9c279157152b64c1af1a2ae9cb',
}

def identity(path):
    data = path.read_bytes()
    st = path.stat()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'metadata': [str(getattr(st, x)) for x in ('st_dev','st_ino','st_mode',
                         'st_nlink','st_size','st_mtime_ns','st_ctime_ns')]}

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

def forbidden(*args, **kwargs):
    raise AssertionError('out-of-scope dependency was invoked')

def stub(name, **fields):
    module = types.ModuleType(name)
    module.__dict__.update(fields)
    return module

class Cost:
    def __init__(self, **values):
        self.values = values

class PrimaryFailure(Exception):
    pass

class CloseFailure(Exception):
    pass

class ControlFailure(BaseException):
    pass

class CloseControl(BaseException):
    pass

class BadMessage(Exception):
    def __str__(self):
        raise AssertionError('error text must not be formatted')
    def __repr__(self):
        raise AssertionError('error repr must not be formatted')

def import_actual(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def load_pair(version):
    codec = stub('state_codec', MAX_BYTES=1024, clone_tree=copy.deepcopy,
                 tree_digest=digest, read_snapshot=forbidden, write_snapshot=forbidden,
                 tensor_storage_receipt=forbidden)
    prefix = 'experiments.multimodal_output_portfolio.forward_process_interface_20261229'
    modules = {'state_codec': codec, 'torch': stub('torch',save=forbidden,load=forbidden),
               'model_store': stub('model_store',RESOURCE_PROFILE={}),
               'real_adapters': stub('real_adapters',NeuralAdapter=object,canonical_digest=digest),
               prefix+'.budget_types': stub(prefix+'.budget_types',Cost=Cost,Frontier=object),
               'durable_state_v1.budget_types': stub('durable_state_v1.budget_types',Binding=object,Cost=Cost)}
    durable_owner = stub('durable_state_v1.durable_owner',PROFILE={})
    modules['durable_state_v1'] = stub('durable_state_v1',durable_owner=durable_owner)
    with patch.dict(sys.modules, modules):
        owner = import_actual(ROOT/version/'owner_bridge.py','r348_'+version+'_owner_bridge')
        with patch.dict(sys.modules, {'owner_bridge':owner}):
            durable = import_actual(ROOT/version/'durable_bridge.py','r348_'+version+'_durable_bridge')
    return {'owner': owner, 'durable': durable}

def exercise(module, kind, version, mode, close_fails=True, bad_text=False, control=False):
    primary = BadMessage() if bad_text else ControlFailure() if control else PrimaryFailure()
    secondary = BadMessage() if bad_text else CloseControl() if control else CloseFailure()
    calls = {'quote':0,'admit':0,'execute':0,'validate':0,'fail_pending':0,
             'complete_failed':0,'complete_success':0,'encode':0}
    quote = {'compute':7,'logical_time':1,'state_bytes':16,'output_bytes':8}
    payload = {'phase':'ACTIVE','action_index':0,'value':1}
    next_payload = {'phase':'ACTIVE','action_index':1,'value':2}
    old_frontier = types.SimpleNamespace(process_id='p',run_id='r',state_digest=digest(payload))
    failed_frontier = types.SimpleNamespace(process_id='p',run_id='r',state_digest=digest(payload))
    next_frontier = types.SimpleNamespace(process_id='p',run_id='r',state_digest=digest(next_payload))
    ticket = object()
    emitted = {'value':[2,3]}
    class Adapter:
        physical_calls = 0
        def quote(self, action, state):
            calls['quote'] += 1
            assert action == 'advance' and state is payload
            return copy.deepcopy(quote)
        def execute_admitted(self, action, state, raw):
            calls['execute'] += 1
            self.physical_calls += 1
            if mode == 'execute':
                raise primary
            return {'payload':next_payload,'state_digest':digest(next_payload),
                    'observed_cost':copy.deepcopy(quote),'emission':emitted,'elapsed_seconds':0.0}
        def validate(self, state):
            calls['validate'] += 1
            if mode == 'validate':
                raise primary
    class Owner:
        failure_side_effect_observed = False
        def admit(self, frontier, operation, action, cost):
            calls['admit'] += 1
            assert frontier is old_frontier and cost.values == quote
            assert operation == 'p:000' and action == 'advance'
            return ticket
        def fail_pending(self, observed):
            calls['fail_pending'] += 1
            assert observed is ticket
            self.failure_side_effect_observed = True
            if close_fails:
                raise secondary
        def complete(self, observed, state_digest, outcome):
            assert observed is ticket
            if outcome == 'failed':
                calls['complete_failed'] += 1
                assert state_digest == old_frontier.state_digest
                self.failure_side_effect_observed = True
                if close_fails:
                    raise secondary
                return failed_frontier
            calls['complete_success'] += 1
            assert state_digest == next_frontier.state_digest and outcome == 'succeeded'
            if mode == 'commit':
                raise primary
            return next_frontier
        def complete_state(self, observed, state_digest, state_bytes, emission_bytes, outcome):
            assert state_bytes == b'encoded' and emission_bytes == b'encoded'
            return self.complete(observed,state_digest,outcome)
    def fake_encode(value):
        calls['encode'] += 1
        if (mode == 'state_encode' and calls['encode'] == 1
                or mode == 'emission_encode' and calls['encode'] == 2):
            raise primary
        return b'encoded'
    if kind == 'durable':
        module.encode = fake_encode
    cls = module.DurableProcess if kind == 'durable' else module.OwnerProcess
    obj = cls.__new__(cls)
    obj.owner, obj.adapter = Owner(), Adapter()
    obj.binding, obj.payload, obj.frontier = object(), payload, old_frontier
    obj.physical_history, obj.failed = [], False
    result = caught = None
    try:
        result = obj.step('advance')
    except BaseException as exc:
        caught = exc
    baseline_bug = version == 'original' and mode == 'execute' and close_fails
    if mode == 'success':
        assert caught is None and not obj.failed and obj.frontier is next_frontier
        assert obj.payload is next_payload and len(obj.physical_history) == 1
        assert result.record is obj.physical_history[0]
        assert result.record['outcome'] == 'succeeded'
        assert result.emission == emitted and result.emission is not emitted
        assert 'primary_error_type' not in result.record
        assert calls['complete_success'] == 1 and not obj.owner.failure_side_effect_observed
    elif mode == 'commit':
        assert caught is primary and obj.failed and obj.frontier is old_frontier
        assert len(obj.physical_history) == 1
        assert obj.physical_history[0]['outcome'] == 'commit_unconfirmed'
        assert calls['complete_success'] == 1
        assert calls['complete_failed'] == calls['fail_pending'] == 0
    elif baseline_bug:
        assert caught is secondary and caught.__context__ is primary
        assert obj.failed and obj.physical_history == []
    else:
        assert caught is primary and obj.failed and len(obj.physical_history) == 1
        history = obj.physical_history[0]
        assert history['primary_error_type'] == type(primary).__name__
        assert history['failure_record_error_type'] == (type(secondary).__name__ if close_fails else None)
        assert history['owner_failure_commit_confirmed'] is (not close_fails)
        assert history['reserved_cost'] == quote and history['observed_neural_calls'] == 1
        assert obj.owner.failure_side_effect_observed
        assert calls['complete_success'] == 0
        assert calls['fail_pending'] == (1 if kind == 'durable' else 0)
        assert calls['complete_failed'] == (1 if kind == 'owner' else 0)
        expected_frontier = failed_frontier if kind == 'owner' and not close_fails else old_frontier
        assert obj.frontier is expected_frontier
        if mode == 'validate': assert calls['encode'] == 0
        if mode == 'state_encode': assert calls['encode'] == 1
        if mode == 'emission_encode': assert calls['encode'] == 2
    assert calls['admit'] == calls['execute'] == 1 and obj.adapter.physical_calls == 1
    if obj.failed:
        before = dict(calls)
        try:
            obj.step('advance')
        except ValueError:
            pass
        else:
            raise AssertionError('failed process admitted a second step')
        assert calls == before
    return {'version':version,'kind':kind,'mode':mode,'close_fails':close_fails,
            'bad_text':bad_text,'control_base_exception':control,'passed':True,
            'observed_existing_bug':baseline_bug,'primary_identity_preserved':caught is primary,
            'secondary_failure_does_not_establish_rollback':obj.owner.failure_side_effect_observed,
            'history_count':len(obj.physical_history),'calls':calls}

def main():
    started = time.perf_counter()
    before = {name:identity(ROOT/name) for name in PINS}
    assert all(before[name]['sha256'] == pin for name,pin in PINS.items())
    rows = []
    originals, proposed = load_pair('original'), load_pair('proposed')
    for kind in ('owner','durable'):
        rows.append(exercise(originals[kind],kind,'original','execute'))
        for mode in ('success','commit'):
            rows.append(exercise(originals[kind],kind,'original',mode))
            rows.append(exercise(proposed[kind],kind,'proposed',mode))
        for close_fails in (False,True):
            rows.append(exercise(proposed[kind],kind,'proposed','execute',close_fails))
        rows.append(exercise(proposed[kind],kind,'proposed','execute',bad_text=True))
        rows.append(exercise(proposed[kind],kind,'proposed','execute',control=True))
    for mode in ('validate','state_encode','emission_encode'):
        rows.append(exercise(proposed['durable'],'durable','proposed',mode))
    after = {name:identity(ROOT/name) for name in PINS}
    assert before == after
    report = {'schema':'ndu.bridge-primary-error.boundary-regression.actual.v1',
              'complete':True,'passed':True,'cases':rows,'case_count':len(rows),
              'observed_existing_bug_cases':sum(row['observed_existing_bug'] for row in rows),
              'source_before':before,'source_after':after,'full_source_modules_imported':4,
              'step_method_copies':0,'fake_dependency_boundaries':True,
              'new_real_model_calls':0,'new_Torch_serializations':0,'real_databases':0,
              'native_kernels':0,'control_solves':0,'H_jobs':0,
              'scope':'actual source step control flow with boundary doubles; not durable database integration',
              'elapsed_seconds':time.perf_counter()-started,'first_error':None}
    data=(json.dumps(report,sort_keys=True,indent=2)+'\n').encode()
    with (OUT/'ACTUAL_RESULT.json').open('xb') as f:
        f.write(data)
    print(json.dumps({'complete':True,'cases':len(rows),'original_bug_cases':2,
                      'result_bytes':len(data),'result_sha256':hashlib.sha256(data).hexdigest(),
                      'elapsed_seconds':report['elapsed_seconds']}))

if __name__ == '__main__':
    main()
