"""Bounded process fixtures for transaction durability; no neural computation."""
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import subprocess
import sys

from .budget_types import (Binding, BudgetError, Cost, Frontier, action_set_digest,
                           digest_json, ticket_from_mapping)
from .durable_owner import DurableOwner
from .shared_budget import BudgetOwner


STATE0 = b'{"phase":0,"counter":0,"rng_word":17}'
STATE1 = b'{"phase":1,"counter":1,"rng_word":29}'
EMISSION = b'out'
ACTIONS = ('advance', 'stop')
STEP = Cost(7, 1, 1, len(EMISSION))
LIMIT = Cost(100, 10, 10, 100)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def binding():
    return Binding(digest_json('fixture-model'), digest_json('fixture-objective'),
                   action_set_digest(ACTIONS), digest_json('fixture-support'),
                   digest_json('fixture-resource-envelope'))


def write(path, value):
    with Path(path).open('x') as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write('\n')


def fixture(folder, maximum_bytes=4096, maximum_operations=16):
    folder.mkdir(mode=0o700)
    owner = DurableOwner.create(folder/'owner.sqlite')
    owner.create_run('run', LIMIT, binding().objective_digest, maximum_operations, maximum_bytes)
    frontier = owner.register_state('run', 'process', binding(), sha(STATE0), STATE0, ACTIONS)
    return owner, frontier


def denied(function):
    try:
        function()
    except BudgetError as error:
        return str(error)
    raise AssertionError('operation unexpectedly accepted')


class CrashBeforeCommit(DurableOwner):
    @staticmethod
    def _event(db, run, process, kind, payload):
        BudgetOwner._event(db, run, process, kind, payload)
        if kind == 'complete_state':
            os._exit(41)


def child(mode, database, ticket_file):
    if mode == 'recover':
        owner = DurableOwner(database)
        restored = owner.restore_state('run', 'process', binding())
        cached = owner.read_committed('run', 'one', binding())
        if restored['payload'] != STATE1 or cached['emission'] != EMISSION:
            raise AssertionError('fresh process did not recover exact stored bytes')
        from dataclasses import asdict
        print(json.dumps(dict(frontier=asdict(restored['frontier']), payload_digest=restored['payload_digest'],
                              emission_digest=cached['emission_digest'], manual_snapshot_files_read=0)), flush=True)
        return 0
    ticket = ticket_from_mapping(json.loads(Path(ticket_file).read_text()))
    owner = CrashBeforeCommit(database) if mode == 'before_commit' else DurableOwner(database)
    if mode == 'after_admit':
        if owner.inspect('run')['processes'][0]['status'] != 'pending':
            raise AssertionError('admission was not durable')
        os._exit(43)
    owner.complete_state(ticket, sha(STATE1), STATE1, EMISSION)
    if mode == 'after_commit':
        os._exit(42)
    raise ValueError('unknown crash mode')


def run_child(mode, folder, ticket_file=None):
    command = [sys.executable, '-B', '-m', __package__+'.qualify_durable', '--child', mode,
               '--database', str(folder/'owner.sqlite')]
    if ticket_file is not None:
        command += ['--ticket', str(ticket_file)]
    try:
        run = subprocess.run(command, capture_output=True, timeout=10)
    except subprocess.TimeoutExpired as error:
        (folder/(mode+'.stdout.log')).write_bytes(error.stdout or b'')
        (folder/(mode+'.stderr.log')).write_bytes(error.stderr or b'')
        write(folder/(mode+'.receipt.json'), dict(timed_out=True, timeout_seconds=10))
        raise
    (folder/(mode+'.stdout.log')).write_bytes(run.stdout)
    (folder/(mode+'.stderr.log')).write_bytes(run.stderr)
    receipt = dict(mode=mode, returncode=run.returncode, timed_out=False,
                   stdout_bytes=len(run.stdout), stdout_sha256=sha(run.stdout),
                   stderr_bytes=len(run.stderr), stderr_sha256=sha(run.stderr))
    write(folder/(mode+'.receipt.json'), receipt)
    return run, receipt


def racing_worker(database, frontier, label, barrier, output):
    from dataclasses import asdict
    owner = DurableOwner(database)
    barrier.wait(timeout=10)
    admitted, simulated_calls = False, 0
    try:
        ticket = owner.admit(Frontier(**frontier), label, 'advance', STEP)
        admitted, simulated_calls = True, 1
        state = json.dumps(dict(phase=1, winner=label),sort_keys=True).encode('ascii')
        completed = owner.complete_state(ticket, sha(state), state, EMISSION)
        result = dict(admitted=True, committed=True, frontier=asdict(completed))
    except BudgetError as error:
        result = dict(admitted=admitted, committed=False, error=str(error))
    write(output, dict(result, simulated_calls=simulated_calls, neural_model_calls=0))


def race(folder, owner, frontier):
    from dataclasses import asdict
    context = multiprocessing.get_context('spawn')
    barrier = context.Barrier(3)
    paths = [folder/f'worker_{index}.json' for index in range(2)]
    processes = [context.Process(target=racing_worker, args=(str(owner.path), asdict(frontier),
                 f'worker{index}', barrier, str(paths[index]))) for index in range(2)]
    for process in processes:
        process.start()
    barrier.wait(timeout=10)
    for process in processes:
        process.join(timeout=10)
        if process.is_alive():
            process.terminate()
            process.join(timeout=2)
            raise TimeoutError('bounded concurrent admission worker')
    rows = [json.loads(path.read_text()) for path in paths]
    if any(process.exitcode != 0 for process in processes):
        raise AssertionError('concurrent worker exited unsuccessfully')
    if (sum(row['admitted'] for row in rows) != 1 or sum(row['committed'] for row in rows) != 1
            or sum(row['simulated_calls'] for row in rows) != 1):
        raise AssertionError('exactly one admission and one simulated operation required')
    return dict(workers=rows, exit_codes=[process.exitcode for process in processes])
