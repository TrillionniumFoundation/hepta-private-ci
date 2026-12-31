"""Synthetic private states for bounded multi-record transaction qualification."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sqlite3
import time

from durable_state_v1.budget_types import Binding, BudgetError, Cost, Frontier, action_set_digest, canonical
from .joint_owner import CONTROL_ACTIONS, Completion, JointOwner, PROFILE

INITIAL = (b'C'*16, b'M'*128)
FINAL = (b'controller:next=1', b'model:actual-state=1')
MODEL_ACTIONS = ('initialize', 'advance', 'readout', 'stop')
RESERVED = Cost(7, 1, 3, 4)
LIMITS = Cost(70, 10, 30, 40)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def bindings():
    objective = sha(b'joint synthetic objective')
    result = []
    for name, actions in [('controller', CONTROL_ACTIONS), ('model', MODEL_ACTIONS)]:
        result.append((name, Binding(sha(b'fixture generation'), objective,
            action_set_digest(actions), sha(name.encode()), sha(PROFILE.encode()))))
    return tuple(result)


def create(path, limits=LIMITS, maximum_operations=32, maximum_retained_bytes=1024*1024):
    owner = JointOwner.create(path)
    bound = bindings()
    owner.create_run('case', limits, bound[0][1].objective_digest, maximum_operations,
                     maximum_retained_bytes)
    frontiers = []
    for (name, binding), payload, actions in zip(bound, INITIAL, (CONTROL_ACTIONS, MODEL_ACTIONS)):
        frontiers.append(owner.register_state('case', name, binding, sha(payload), payload, actions))
    return owner, tuple(frontiers)


def initial_frontiers():
    return tuple(Frontier('case', name, 0, 0, sha(raw))
                 for (name, _), raw in zip(bindings(), INITIAL))


def requests(frontiers, tag='a', action='initialize'):
    return ((frontiers[0], 'control:'+tag, 'dispatch', Cost()),
            (frontiers[1], 'model:'+tag, action, RESERVED))


def completions(tickets, payloads=FINAL, emission=b'out!', model_outcome='succeeded'):
    return (Completion(tickets[0], sha(payloads[0]), payloads[0]),
            Completion(tickets[1], sha(payloads[1]), payloads[1], emission, model_outcome))


def snapshots(owner):
    with owner._connect() as db:
        db.execute('BEGIN')
        rows = [dict(row) for row in db.execute('SELECT * FROM snapshots WHERE run_id=? ORDER BY process_id', ('case',))]
        db.execute('COMMIT')
    return {row['process_id']:row for row in rows}


def fingerprint(owner):
    raw = snapshots(owner)
    for row in raw.values():
        row['payload'] = sha(row['payload'])
    return sha(canonical(dict(owner=owner.inspect('case'), snapshots=raw,
                              storage=owner.storage_receipt('case'))).encode())


def rejected(function):
    try:
        function()
    except (BudgetError, sqlite3.IntegrityError):
        return
    raise AssertionError('expected rejection')


def write(path, value):
    with Path(path).open('x') as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write('\n')


def wait_file(path, seconds=5):
    deadline = time.monotonic()+seconds
    while not Path(path).exists():
        if time.monotonic() >= deadline:
            raise TimeoutError('fixture barrier was not reached')
        time.sleep(0.005)


def receipt(owner):
    info = owner.inspect('case')
    return dict(remaining=info['run']['remaining'], used_operations=info['run']['used_operations'],
                statuses={p['process_id']:p['status'] for p in info['processes']},
                epochs={p['process_id']:p['epoch'] for p in info['processes']},
                payloads={name:dict(bytes=len(row['payload']), sha256=sha(row['payload']),
                                   revision=row['revision']) for name, row in snapshots(owner).items()},
                retained=owner.storage_receipt('case'), operation_count=len(info['operations']))
