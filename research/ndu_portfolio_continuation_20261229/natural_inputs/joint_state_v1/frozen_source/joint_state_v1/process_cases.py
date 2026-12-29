"""Process exits, committed recovery and admission races."""
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys
from .qualification_helpers import (FINAL, INITIAL, LIMITS, RESERVED, bindings,
    create, receipt, rejected, snapshots, wait_file, write)


def launch(mode, db, directory, label, worker='0'):
    code = ("import runpy,sys;sys.path.insert(0,sys.argv.pop(1));"
            "runpy.run_module('joint_state_v1.child_actions',run_name='__main__')")
    command = [sys.executable, '-I', '-S', '-B', '-c', code,
        str(Path(__file__).resolve().parents[1]), '--mode', mode, '--db', str(db),
        '--directory', str(directory), '--worker', worker]
    with (directory/(label+'.stdout')).open('xb') as out, (directory/(label+'.stderr')).open('xb') as err:
        process = subprocess.Popen(command, stdout=out, stderr=err)
    try:
        write(directory/(label+'.launch.json'), dict(pid=process.pid, command=command))
    except BaseException:
        process.kill(); process.wait(timeout=3)
        raise
    return process


def finish(process, expected):
    try:
        code = process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill(); process.wait(timeout=3)
        raise
    if code != expected:
        raise AssertionError(f'child {process.pid} returned {code}; expected {expected}')
    return dict(pid=process.pid, exit_code=code)


def stop_owned(processes):
    for process in processes:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=3)


def crash_case(path, mode):
    db = path/'owner.sqlite'; owner, _ = create(db)
    children = []; intermediate = None
    try:
        process = launch(mode, db, path, 'crash'); children.append(process)
        if mode == 'mid_commit':
            wait_file(path/'READY.json')
            old = snapshots(owner)
            assert tuple(old[k]['payload'] for k in ('controller', 'model')) == INITIAL
            assert all(p['status'] == 'pending' for p in owner.inspect('case')['processes'])
            intermediate = dict(reader_saw_both_old_snapshots=True,
                first_write=json.loads((path/'READY.json').read_text()))
            with (path/'GO').open('xb'):
                pass
        child = finish(process, {'after_admit':65, 'mid_commit':67, 'after_commit':69}[mode])
        assert owner.inspect('case')['run']['remaining'] == asdict(LIMITS.subtract(RESERVED))
        assert owner.inspect('case')['run']['used_operations'] == 2
        if mode == 'after_commit':
            assert tuple(snapshots(owner)[k]['payload'] for k in ('controller', 'model')) == FINAL
            assert owner.inspect_batch('case', 'crash')['outcome'] == 'committed'
            resume = launch('resume', db, path, 'resume'); children.append(resume)
            resumed = finish(resume, 0)
            assert resumed['pid'] != child['pid']
            evidence = json.loads((path/'RESUME.json').read_text())
            assert evidence['passed'] and evidence['manual_snapshot_restore_reads'] == 0
            assert evidence['post_restore_summary_reads_database_snapshots'] is True
        else:
            assert tuple(snapshots(owner)[k]['payload'] for k in ('controller', 'model')) == INITIAL
            assert all(p['status'] == 'pending' for p in owner.inspect('case')['processes'])
            assert owner.inspect_batch('case', 'crash')['outcome'] == 'pending'
            rejected(lambda: owner.restore_portfolio('case', bindings()))
            rejected(lambda: owner.read_committed('case', 'model:crash', bindings()[1][1]))
            evidence = dict(pending_refuses_free_retry=True)
        return dict(child=child, intermediate_visibility=intermediate,
                    recovery=evidence, final=receipt(owner), model_calls=0)
    finally:
        stop_owned(children)


def race_rounds(path):
    rounds = []
    for index in range(4):
        directory = path/f'round-{index}'; directory.mkdir()
        db = directory/'owner.sqlite'; owner, _ = create(db); children = []
        try:
            for worker in ('0', '1'):
                children.append(launch('race', db, directory, 'worker-'+worker, worker))
            for worker in ('0', '1'):
                wait_file(directory/('READY-'+worker+'.json'))
            with (directory/'GO').open('xb'):
                pass
            statuses = [finish(child, 0) for child in children]
            results = [json.loads((directory/('RESULT-'+w+'.json')).read_text()) for w in ('0', '1')]
            assert sum(r['won'] for r in results) == sum(r['simulated_steps'] for r in results) == 1
            assert all(r['model_calls'] == 0 for r in results)
            assert owner.inspect('case')['run']['used_operations'] == 2
            assert owner.inspect('case')['run']['remaining'] == asdict(LIMITS.subtract(RESERVED))
            assert tuple(snapshots(owner)[k]['payload'] for k in ('controller', 'model')) == FINAL
            with owner._connect() as connection:
                assert connection.execute('SELECT count(*) FROM joint_batches').fetchone()[0] == 1
            rounds.append(dict(round=index, children=statuses, results=results, owner=receipt(owner)))
        finally:
            stop_owned(children)
    return dict(rounds=rounds, actual_processes=8, model_calls=0)
