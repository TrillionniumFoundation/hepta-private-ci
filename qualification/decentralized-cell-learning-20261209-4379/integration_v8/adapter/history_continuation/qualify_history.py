"""Focused normal-history equivalence checks for the isolated owner change."""
from __future__ import annotations

from dataclasses import replace
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def setup(module, path, parents):
    digest = module.digest
    epoch = module.Epoch('history-consumer', 'model', digest('encoder'), 1, 2,
                         ('read', 'stop'), digest('fixed-profile'), 'simulated_teacher')
    store = module.Store(path, epoch)
    options = [('read', digest('read')), ('stop', digest('stop'))]
    with store.tx() as unit:
        for request, predecessors in parents.items():
            grant, pid = 'grant-' + request, 'attempt-' + request
            unit.allow(grant, 'scope', digest(['permission', request]))
            pre = unit.begin(request, grant, 'scope', 'turn-' + request,
                             digest(['state', request]), digest(['projection', request]),
                             options, (module.Q, 0), predecessors)
            unit.attempt(request, pid, pre, epoch.model, digest(['wire', request]))
            row = unit.item(pid, 0, digest(['item', request]),
                            proposal=('call-' + request, 'read', digest('read'),
                                      digest(['decision', request])))
            unit.finish(pid, 'complete', digest([row]))
            unit.terminal(request, [pid], pid)
            unit.seal(request, [])
    return store, epoch


def representation(cut):
    return dict(epoch=cut.epoch, frontier=cut.frontier,
                rows=[dict(row._asdict(), propensity=row.propensity.value) for row in cut.rows])


def active_reference(parents, withdrawn, revoked):
    # Independent topological Boolean recurrence over the frozen legal graph.
    active = {}
    for name, predecessors in parents.items():
        active[name] = (name not in withdrawn and name not in revoked
                        and all(active[parent] for parent in predecessors))
    return {name for name, value in active.items() if value}


def inspect_chain(module, store, target):
    with store.tx() as unit:
        original_get = unit._get
        trace = []

        def observe(kind, tag, optional=False):
            trace.append((kind, tag, optional))
            return original_get(kind, tag, optional)

        unit._get = observe
        memo = {}
        result = unit._active(target, memo)
    return dict(result=result, memo=memo, read_trace=trace)


def main(original_path, candidate_path, output):
    started = perf_counter()
    original = load('owner_history_original', original_path)
    candidate = load('owner_history_candidate', candidate_path)
    graph = {'a': (), 'b': (), 'left': ('a',), 'right': ('a',),
             'diamond': ('left', 'right'), 'cross': ('right', 'b'),
             'final': ('diamond', 'cross'), 'unrelated': ('b',)}
    scenarios = [(set(), set())]
    scenarios += [({name}, set()) for name in graph]
    scenarios += [(set(), {'a'}), (set(), {'b'}), ({'left', 'right'}, set()),
                  ({'a', 'b'}, set()), ({'left'}, {'b'})]
    result = {'schema': 'hepta.owner.normal-history-qualification.v1',
              'source_sha256': hashlib.sha256(original_path.read_bytes()).hexdigest(),
              'candidate_sha256': hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
              'dag_scenarios': [], 'control_chain': {}, 'rollback': {},
              'model_calls': 0, 'cloud_jobs': 0, 'production_adoption': False}
    with TemporaryDirectory(prefix='hepta-owner-history-') as temp:
        temp = Path(temp)
        for case, (withdrawn, revoked) in enumerate(scenarios):
            snapshots, traces = [], []
            expected = active_reference(graph, withdrawn, revoked)
            for label, module in [('original', original), ('candidate', candidate)]:
                store, _ = setup(module, temp / f'{label}-{case}.sqlite3', graph)
                with store.tx() as unit:
                    for name in sorted(withdrawn):
                        unit.withdraw(name)
                    for name in sorted(revoked):
                        unit.revoke('grant-' + name)
                cut = store.current()
                observed = {row.provider_attempt.removeprefix('attempt-') for row in cut.rows}
                assert observed == expected
                snapshots.append(representation(cut))
                traces.append(inspect_chain(module, store, 'final'))
            assert snapshots[0] == snapshots[1]
            assert traces[0] == traces[1]
            result['dag_scenarios'].append(dict(withdrawn=sorted(withdrawn), revoked=sorted(revoked),
                                               active=sorted(expected), exact_cut_equal=True,
                                               short_circuit_trace_equal=True))

        chain = {f'r{i}': () if i == 0 else (f'r{i-1}',) for i in range(64)}
        controls = []
        for label, module in [('original', original), ('candidate', candidate)]:
            store, _ = setup(module, temp / f'{label}-control.sqlite3', chain)
            controls.append(representation(store.current()))
        assert controls[0] == controls[1]
        result['control_chain'] = dict(events=64, exact_cut_equal=True,
                                       frontier=controls[0]['frontier'])

        # Preserve short-circuiting even when a later dependency is unavailable
        # to this observation. The stored graph itself remains an ordinary DAG.
        short_circuit = []
        for label, module in [('original', original), ('candidate', candidate)]:
            guarded, _ = setup(module, temp / f'{label}-guarded.sqlite3', graph)
            with guarded.tx() as unit:
                unit.withdraw('left')
                original_get = unit._get

                def reject_unneeded_read(kind, tag, optional=False):
                    if kind == 'input' and tag == 'cross':
                        raise AssertionError('read after inactive first parent')
                    return original_get(kind, tag, optional)

                unit._get = reject_unneeded_read
                memo = {}
                assert unit._active('final', memo) is False
                assert 'cross' not in memo
                short_circuit.append(memo)
        assert short_circuit[0] == short_circuit[1]
        result['short_circuit_guard'] = dict(first_parent_inactive=True,
                                             later_parent_not_read=True,
                                             exact_memo_equal=True)

        store, epoch = setup(candidate, temp / 'rollback.sqlite3', graph)
        before = store.current()
        try:
            with store.tx() as unit:
                unit.withdraw('a')
                unit.allow('rolled-back-grant', 'scope', candidate.digest('receipt'))
                raise RuntimeError('intentional local transaction abort')
        except RuntimeError:
            pass
        assert store.current() == before
        with store.tx() as unit:
            unit.withdraw('a')
        after = store.current()
        assert len(after.rows) == 2
        try:
            store.apply_current(before, lambda _: 'not reached')
        except candidate.Inadmissible as error:
            assert str(error) == 'stale or foreign cut'
        else:
            raise AssertionError('stale cut accepted')
        try:
            candidate.Store(store.path, replace(epoch, generation=2))
        except candidate.Inadmissible as error:
            assert str(error) == 'epoch'
        else:
            raise AssertionError('different feature generation accepted')
        assert store.current() == after
        with store.tx() as unit:
            assert unit.withdraw('a') is False
        assert store.current() == after
        result['rollback'] = dict(aborted_changes_discarded=True, prior_cut_rejected=True,
                                  changed_epoch_rejected=True, repeated_withdrawal_idempotent=True,
                                  unrelated_branch_rows=2)
    result['elapsed_seconds'] = perf_counter() - started
    result['passed'] = True
    output.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run this qualification without Python optimization.')
    parser = argparse.ArgumentParser()
    parser.add_argument('--original-source', type=Path)
    parser.add_argument('--candidate-source', type=Path, default=ROOT.parent / 'local_owner.py')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with TemporaryDirectory(prefix='hepta-history-baseline-') as baseline_dir:
        original_path = args.original_source
        if original_path is None:
            baseline = subprocess.run(
                ['git', '-C', str(ROOT), 'show',
                 '446d13f04462858e0136720574533212edd27e15:'
                 'qualification/decentralized-cell-learning-20261209-4379/'
                 'integration_v8/adapter/local_owner.py'],
                check=True, capture_output=True).stdout
            original_path = Path(baseline_dir) / 'local_owner.py'
            original_path.write_bytes(baseline)
        expected = '2841ac272c5cac424e5ed491f7e795a2054ebcd6d4b4f247df987efad15c5c71'
        if hashlib.sha256(original_path.read_bytes()).hexdigest() != expected:
            raise ValueError('The original source is not the frozen reviewed baseline.')
        main(original_path, args.candidate_source, args.output)
