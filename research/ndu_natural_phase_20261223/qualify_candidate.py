"""Standard-library control-flow/retention checks; no Torch or natural inputs.

These mocks do not qualify gradients, codecs, model numerics or host resources.
Only named definitions are compiled; no worker main or scientific import runs.
"""
import argparse
import ast
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent


def definitions(filename, names, namespace):
    tree = ast.parse((HERE/filename).read_text())
    chosen = [x for x in tree.body if isinstance(x, (ast.FunctionDef, ast.ClassDef))
              and x.name in names]
    if {x.name for x in chosen} != set(names):
        raise ValueError('Expected reviewed definitions are missing')
    exec(compile(ast.Module(body=chosen, type_ignores=[]), filename, 'exec'), namespace)
    return namespace


def module(filename, name):
    spec = importlib.util.spec_from_file_location(name, HERE/filename)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def rejected(call):
    try:
        call()
    except (ValueError, FileNotFoundError):
        return
    raise AssertionError('Invalid input was accepted')


def scheduling(mode, choices, destination, store_api):
    events, gradient_inputs, updates = [], [], []
    class Model:
        def __init__(self, value=0):
            self.value = value
            self.counts = dict(initial=0, head=0, policy=0, advance=0, phase_rows=0)
        def checkpoint(self):
            raw = struct.pack('<i', self.value)
            return raw, dict(sha256=hashlib.sha256(raw).hexdigest(), mock=True)
    class Bank:
        def __init__(self, root):
            self.access_log, self.identities = [], {}
            events.append('manifest-only')
        def load(self, split):
            if split == 'eval':
                if mode == 'pilot' or len(updates) != 4:
                    raise AssertionError('Evaluation opened before all four updates')
            events.append('load:'+split)
            self.access_log.append(dict(split=split))
            return [dict(index=i, split=split) for i in range(8)]
        def postcheck(self):
            events.append('postcheck')
    def initialized(arm, engine):
        return Model(), dict(mock_initialization=True)
    def gradient(model, packets):
        gradient_inputs.append(model.value)
        events.append('gradient')
        return [model.value], b'mock-full-gradient', dict(mock=True), 0.125
    def update(model, values, scale):
        if mode == 'pilot':
            raise AssertionError('Pilot called update')
        updates.append(model.value)
        return Model(model.value+1), [dict(mock=True)]
    def restore(template, raw, layout):
        assert hashlib.sha256(raw).hexdigest() == layout['sha256']
        return Model(struct.unpack('<i', raw)[0])
    def batch(model, packets, store, prefix, core, progress):
        events.append('batch:'+prefix)
        for i in range(8):
            store.json(prefix+'/tree_%02d.json' % i, dict(mock=True))
        progress['actual_trees'] += 8
        progress['actual_batches'] += 1
        return [dict(mock=True)]*8, dict(value=model.value), dict(wall_seconds=0.0)
    gates = []
    def improvement(old, new):
        result = choices[len(gates)] if len(gates) < 4 else new['value'] > old['value']
        gates.append(result)
        return dict(strictly_accepted=result)
    api = SimpleNamespace(initialized=initialized, gradient=gradient, update=update, restore=restore)
    modules = dict(model_bridge=api, bank_input=SimpleNamespace(Bank=Bank),
        tree_records=SimpleNamespace(batch=batch), empirical_entropic_interval=None,
        neural_media_tree=SimpleNamespace(improvement=improvement,
                                         oracle=lambda *_: dict(mock=True)))
    scope = definitions('run_worker.py', ('save_checkpoint', 'restored', 'run'),
                        dict(time=time, Path=Path, hashlib=hashlib))
    zero = Model().checkpoint()[0]
    binding = dict(mode=mode, arm='phase_trainable', bank_root='mock-never-opened',
                   expected_initial_sha256=hashlib.sha256(zero).hexdigest(),
                   expected_base_sha256=hashlib.sha256(zero).hexdigest())
    store = store_api.Store(str(destination), 60)
    report, progress = {}, dict(stage='mock', actual_trees=0, actual_batches=0, pending=None)
    scope['run'](binding, modules, None, store, report, progress)
    if mode == 'pilot':
        assert not updates and 'load:eval' not in events and len(gradient_inputs) == 1
        assert report['pilot']['parameter_words_before_after_equal']
        assert progress['actual_trees'] == 8 and progress['actual_batches'] == 1
        assert len([n for n in store.files if n.startswith('gradients/') and n.endswith('.f32le')]) == 1
    else:
        expected, state = [], 0
        for accepted in choices:
            expected.append(state)
            state += int(accepted)
        assert gradient_inputs == expected and updates == expected
        assert events.index('load:eval') > events.index('batch:round_04/actual')
        assert progress['actual_trees'] == 56 and progress['actual_batches'] == 7
        assert len([n for n in store.files if n.startswith('checkpoints/') and n.endswith('.f32le')]) == 5
        assert len([n for n in store.files if n.startswith('gradients/') and n.endswith('.f32le')]) == 4
        assert report['updates_committed'] == sum(choices)
        final = destination/report['final_checkpoint']['name']
        assert struct.unpack('<i', final.read_bytes())[0] == state
    return dict(mode=mode, synthetic_choices=choices, observed_gradient_states=gradient_inputs,
                recorded_completed_files=len(store.files))


def retention(destination, store_api):
    store = store_api.Store(str(destination), 60)
    fake = SimpleNamespace(emit=lambda mode, values: b'emitted-before-decode')
    tree = SimpleNamespace(codec=fake, pair=lambda value: [str(value.numerator), str(value.denominator)])
    scope = definitions('tree_records.py', ('RecordingCodec', 'partial_record', 'batch'),
        dict(F=Fraction, time=time, tree_api=tree, sha=store_api.sha,
             CAPS=(64,3172,32044,12616), EXTENSIONS=('.txt','.png','.wav','.avi')))
    def fail_during_build(*args):
        tree.codec.emit(0, None)
        raise ValueError('mock decoder failure after original emission')
    tree.build_tree = fail_during_build
    progress = dict(pending=None, actual_trees=0, actual_batches=0)
    model = SimpleNamespace(counts=dict(initial=0))
    packet = dict(index=0, embedding=None, mask=None, targets=None)
    rejected(lambda: scope['batch'](model, [packet]*8, store, 'mock', None, progress))
    assert tree.codec is fake
    partial = scope['partial_record'](progress['pending'])
    assert len(partial['saved_emissions']) == 1
    item = partial['saved_emissions'][0]
    assert (destination/item['name']).read_bytes() == b'emitted-before-decode'
    before = store.total
    store.write(item['name'], b'emitted-before-decode', 64)
    assert store.total == before
    rejected(lambda: store.write(item['name'], b'conflicting-bytes', 64))
    rejected(lambda: store.write('../escape', b'x', 64))
    rejected(lambda: store.write('oversized', b'123', 2))
    store.finish(dict(completed=False, mock_expected_failure=True))
    manifest = json.loads((destination/'ARTIFACT_MANIFEST.json').read_bytes())
    assert manifest['partial_files_require_directory_collection']
    return dict(saved_emissions=1, original_codec_restored=True,
                completed_prefix_retained=True, silent_overwrite_rejected=True)


def closure_checks(destination, bootstrap, store_api):
    names = set(bootstrap.LOCAL) | {'upstream/'+n for n in bootstrap.UPSTREAM}
    names |= {'phase/'+n for n in bootstrap.PHASE} | {'reference/'+n for n in bootstrap.REFERENCE}
    files = {}
    for name in names:
        path = destination/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'# synthetic source gate fixture\n')
        raw = path.read_bytes()
        files[name] = dict(bytes=len(raw), sha256=store_api.sha(raw))
    raw = store_api.canonical(dict(schema='natural-phase-source-closure-v1', files=files))
    (destination/'SOURCE_MANIFEST.json').write_bytes(raw)
    expected = store_api.sha(raw)
    bootstrap.verify(destination, expected)
    target = destination/'model_bridge.py'
    original = target.read_bytes()
    target.write_bytes(original+b'# changed\n')
    rejected(lambda: bootstrap.verify(destination, expected))
    target.write_bytes(original)
    rejected(lambda: bootstrap.verify(destination, '0'*64))
    target.unlink()
    target.symlink_to(destination/'run_worker.py')
    rejected(lambda: bootstrap.verify(destination, expected))
    target.unlink()
    rejected(lambda: bootstrap.verify(destination, expected))
    return dict(exact_names=len(names), changed_source_rejected=True,
                changed_outer_identity_rejected=True, symlink_rejected=True, missing_rejected=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--output', required=True)
    args = ap.parse_args()
    if any(n in sys.modules for n in ('torch','numpy','scipy','mpmath')):
        raise ValueError('Use a fresh standard-library-only Python process')
    store_api = module('output_store.py', '_natural_mock_store')
    bootstrap = module('source_bootstrap.py', '_natural_mock_bootstrap')
    with tempfile.TemporaryDirectory(prefix='natural-source-qualification-') as temp:
        root = Path(temp)
        rows = [scheduling('pilot', [], root/'pilot', store_api)]
        for i, choices in enumerate(([False]*4, [True,False,True,False], [True]*4)):
            rows.append(scheduling('train', choices, root/('train_%d' % i), store_api))
        kept = retention(root/'retention', store_api)
        closure = closure_checks(root/'source', bootstrap, store_api)
    assert not any(n in sys.modules for n in ('torch','numpy','scipy','mpmath'))
    names = ('model_bridge.py','bank_input.py','output_store.py','tree_records.py',
             'source_bootstrap.py','run_worker.py','build_candidate.py','qualify_candidate.py')
    result = dict(schema='natural-phase-stdlib-qualification-v1', passed=True,
        scope='control-flow, failure-prefix storage and source gates with explicit mocks',
        natural_inputs_opened=False, scientific_libraries_imported=False,
        worker_main_executed=False, model_or_gradient_numerics_qualified=False,
        native_resources_qualified=False, pilot_or_training_executed=False,
        schedules=rows, retention=kept, source_gate=closure,
        source_sha256={n: store_api.sha((HERE/n).read_bytes()) for n in names})
    output = Path(args.output)
    with output.open('xb') as stream:
        stream.write(store_api.canonical(result))
    output.chmod(0o600)
    print(json.dumps(dict(passed=True, scope=result['scope'], cases=len(rows)+2)))


if __name__ == '__main__':
    main()
