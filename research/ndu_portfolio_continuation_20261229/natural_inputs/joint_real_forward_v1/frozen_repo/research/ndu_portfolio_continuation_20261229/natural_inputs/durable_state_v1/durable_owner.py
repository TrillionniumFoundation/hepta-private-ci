"""Atomic private payload, frontier and outbox completion on one trusted owner."""
import hashlib
from dataclasses import asdict
from pathlib import Path

from .budget_types import (Binding, BudgetError, Cost, Frontier, Ticket,
                           action_set_digest, canonical, digest, identifier, integer)
from .shared_budget import BudgetOwner


PROFILE = 'hepta.durable-forward-state.v1'
MAX_BLOB = 4*1024*1024
MAX_RETAINED = 512*1024*1024
DDL = (
    'CREATE TABLE durable_profile (schema TEXT NOT NULL)',
    'CREATE TABLE durable_limits (run_id TEXT PRIMARY KEY REFERENCES runs(run_id), '
    'maximum_bytes INTEGER NOT NULL, retained_bytes INTEGER NOT NULL)',
    'CREATE TABLE snapshots (run_id TEXT NOT NULL, process_id TEXT NOT NULL, '
    'revision INTEGER NOT NULL, state_digest TEXT NOT NULL, payload_digest TEXT NOT NULL, '
    'payload BLOB NOT NULL, PRIMARY KEY(run_id,process_id), '
    'FOREIGN KEY(run_id,process_id) REFERENCES processes(run_id,process_id))',
    'CREATE TABLE outbox (run_id TEXT NOT NULL, operation_id TEXT NOT NULL, '
    'process_id TEXT NOT NULL, emission_digest TEXT NOT NULL, emission BLOB, '
    'acknowledged INTEGER NOT NULL, PRIMARY KEY(run_id,operation_id), '
    'FOREIGN KEY(run_id,operation_id) REFERENCES operations(run_id,operation_id))',
)


def blob_identity(raw, allow_empty=False):
    if type(raw) is not bytes or len(raw) > MAX_BLOB or (not raw and not allow_empty):
        raise BudgetError('bounded immutable private bytes required')
    return hashlib.sha256(raw).hexdigest()


class DurableOwner(BudgetOwner):
    def __init__(self, path):
        self.path = Path(path).resolve(strict=True)
        with self._connect() as db:
            metadata = db.execute('SELECT schema FROM metadata').fetchone()
            if metadata is None or metadata[0] != PROFILE:
                raise BudgetError('incompatible durable profile')
            row = db.execute('SELECT schema FROM durable_profile').fetchone()
            if row is None or row[0] != PROFILE:
                raise BudgetError('incompatible durable profile')

    @classmethod
    def create(cls, path):
        base = BudgetOwner.create(path)
        with base._transaction() as db:
            for statement in DDL:
                db.execute(statement)
            db.execute('INSERT INTO durable_profile VALUES (?)', (PROFILE,))
            db.execute('UPDATE metadata SET schema=?', (PROFILE,))
        return cls(path)

    @staticmethod
    def _retain(db, run_id, delta):
        row = db.execute('SELECT * FROM durable_limits WHERE run_id=?', (run_id,)).fetchone()
        if row is None or not 0 <= row['retained_bytes']+delta <= row['maximum_bytes']:
            raise BudgetError('durable retained-byte limit')
        db.execute('UPDATE durable_limits SET retained_bytes=retained_bytes+? WHERE run_id=?',
                   (delta, run_id))

    def create_run(self, run_id, limits, objective_digest, maximum_operations=1024,
                   maximum_retained_bytes=64*1024*1024):
        identifier(run_id)
        digest(objective_digest)
        integer(maximum_operations, 'maximum operations')
        integer(maximum_retained_bytes, 'maximum retained bytes')
        if (not isinstance(limits, Cost) or not 1 <= maximum_operations <= 100_000
                or not 1 <= maximum_retained_bytes <= MAX_RETAINED):
            raise BudgetError('invalid durable run limits')
        encoded = canonical(asdict(limits))
        with self._transaction() as db:
            if db.execute('SELECT 1 FROM runs WHERE run_id=?', (run_id,)).fetchone():
                raise BudgetError('run already exists')
            db.execute('INSERT INTO runs VALUES(?,?,?,?,?,0)',
                       (run_id, objective_digest, encoded, encoded, maximum_operations))
            db.execute('INSERT INTO durable_limits VALUES(?,?,0)', (run_id, maximum_retained_bytes))
            self._event(db, run_id, None, 'create_durable_run',
                        dict(limits=asdict(limits), maximum_retained_bytes=maximum_retained_bytes))

    def register(self, *args, **kwargs):
        raise BudgetError('durable profile requires register_state with actual bytes')

    def complete(self, *args, **kwargs):
        raise BudgetError('durable profile requires complete_state or fail_pending')

    def restore(self, *args, **kwargs):
        raise BudgetError('durable profile requires restore_state from the owner database')

    def register_state(self, run_id, process_id, binding, state_digest, payload, allowed_actions):
        identifier(run_id)
        identifier(process_id)
        digest(state_digest)
        payload_digest = blob_identity(payload)
        actions = tuple(allowed_actions)
        if not isinstance(binding, Binding) or binding.legal_actions_digest != action_set_digest(actions):
            raise BudgetError('action binding mismatch')
        frontier = Frontier(run_id, process_id, 0, 0, state_digest)
        with self._transaction() as db:
            run = self._run(db, run_id)
            if run['objective'] != binding.objective_digest:
                raise BudgetError('objective binding mismatch')
            if db.execute('SELECT count(*) FROM processes WHERE run_id=?', (run_id,)).fetchone()[0] >= 64:
                raise BudgetError('process limit exceeded')
            if db.execute('SELECT 1 FROM processes WHERE run_id=? AND process_id=?',
                          (run_id, process_id)).fetchone():
                raise BudgetError('process already exists')
            self._retain(db, run_id, len(payload))
            db.execute("INSERT INTO processes VALUES(?,?,?,?,0,0,?,'active',NULL)",
                       (run_id, process_id, canonical(asdict(binding)), canonical(sorted(actions)), state_digest))
            db.execute('INSERT INTO snapshots VALUES(?,?,0,?,?,?)',
                       (run_id, process_id, state_digest, payload_digest, payload))
            self._event(db, run_id, process_id, 'register_state',
                        dict(frontier=asdict(frontier), payload_bytes=len(payload), payload_digest=payload_digest))
        return frontier

    def _pending(self, db, ticket):
        if not isinstance(ticket, Ticket):
            raise BudgetError('invalid ticket')
        frontier = ticket.frontier
        process = self._process(db, frontier, 'pending')
        row = db.execute('SELECT * FROM operations WHERE run_id=? AND operation_id=?',
                         (frontier.run_id, ticket.operation_id)).fetchone()
        if (row is None or row['outcome'] != 'pending' or row['ticket'] != canonical(asdict(ticket))
                or process['pending_operation'] != ticket.operation_id):
            raise BudgetError('ticket mismatch')
        return process

    def complete_state(self, ticket, state_digest, payload, emission=b'', outcome='succeeded'):
        if not isinstance(ticket, Ticket) or outcome not in ('succeeded', 'stopped'):
            raise BudgetError('invalid durable completion')
        digest(state_digest)
        payload_digest, emission_digest = blob_identity(payload), blob_identity(emission, True)
        old = ticket.frontier
        completed = Frontier(old.run_id, old.process_id, old.epoch, old.revision, state_digest)
        with self._transaction() as db:
            self._pending(db, ticket)
            snapshot = db.execute('SELECT * FROM snapshots WHERE run_id=? AND process_id=?',
                                  (old.run_id, old.process_id)).fetchone()
            if (snapshot is None or snapshot['state_digest'] != old.state_digest
                    or snapshot['revision']+1 != old.revision):
                raise BudgetError('pending predecessor snapshot mismatch')
            self._retain(db, old.run_id, len(payload)-len(snapshot['payload'])+len(emission))
            db.execute('UPDATE snapshots SET revision=?,state_digest=?,payload_digest=?,payload=? '
                       'WHERE run_id=? AND process_id=?',
                       (old.revision, state_digest, payload_digest, payload, old.run_id, old.process_id))
            db.execute('INSERT INTO outbox VALUES(?,?,?,?,?,0)',
                       (old.run_id, ticket.operation_id, old.process_id, emission_digest, emission))
            db.execute('UPDATE processes SET state_digest=?,status=?,pending_operation=NULL '
                       'WHERE run_id=? AND process_id=?',
                       (state_digest, 'active' if outcome == 'succeeded' else 'stopped', old.run_id, old.process_id))
            db.execute('UPDATE operations SET outcome=?,result_digest=? WHERE run_id=? AND operation_id=?',
                       (outcome, state_digest, old.run_id, ticket.operation_id))
            self._event(db, old.run_id, old.process_id, 'complete_state',
                        dict(frontier=asdict(completed), operation_id=ticket.operation_id, outcome=outcome,
                             payload_bytes=len(payload), payload_digest=payload_digest,
                             emission_bytes=len(emission), emission_digest=emission_digest))
        return completed

    def fail_pending(self, ticket):
        if not isinstance(ticket, Ticket):
            raise BudgetError('invalid failed ticket')
        frontier = ticket.frontier
        with self._transaction() as db:
            self._pending(db, ticket)
            db.execute("UPDATE processes SET status='failed',pending_operation=NULL WHERE run_id=? AND process_id=?",
                       (frontier.run_id, frontier.process_id))
            db.execute("UPDATE operations SET outcome='failed',result_digest=? WHERE run_id=? AND operation_id=?",
                       (frontier.state_digest, frontier.run_id, ticket.operation_id))
            self._event(db, frontier.run_id, frontier.process_id, 'fail_pending', asdict(ticket))
        return frontier

    @staticmethod
    def _bound_process(db, run_id, process_id, binding):
        identifier(run_id)
        identifier(process_id)
        if not isinstance(binding, Binding):
            raise BudgetError('invalid immutable binding')
        row = db.execute('SELECT * FROM processes WHERE run_id=? AND process_id=?',
                         (run_id, process_id)).fetchone()
        if row is None or row['binding'] != canonical(asdict(binding)):
            raise BudgetError('unknown process or binding mismatch')
        return row

    def restore_state(self, run_id, process_id, binding):
        with self._transaction() as db:
            process = self._bound_process(db, run_id, process_id, binding)
            if process['status'] != 'active':
                raise BudgetError('only committed active state can resume')
            row = db.execute('SELECT * FROM snapshots WHERE run_id=? AND process_id=?',
                             (run_id, process_id)).fetchone()
            if (row is None or row['revision'] != process['revision']
                    or row['state_digest'] != process['state_digest']
                    or blob_identity(row['payload']) != row['payload_digest']):
                raise BudgetError('committed private state integrity mismatch')
            frontier = Frontier(run_id, process_id, integer(process['epoch']+1, 'epoch'),
                                process['revision'], process['state_digest'])
            db.execute('UPDATE processes SET epoch=? WHERE run_id=? AND process_id=?',
                       (frontier.epoch, run_id, process_id))
            self._event(db, run_id, process_id, 'restore_state', asdict(frontier))
            result = dict(frontier=frontier, payload=row['payload'], payload_digest=row['payload_digest'])
        return result

    def read_committed(self, run_id, operation_id, binding):
        identifier(run_id)
        identifier(operation_id)
        with self._connect() as db:
            db.execute('BEGIN')
            row = db.execute('SELECT * FROM operations WHERE run_id=? AND operation_id=?',
                             (run_id, operation_id)).fetchone()
            if row is None or row['outcome'] not in ('succeeded', 'stopped'):
                raise BudgetError('no committed output for this operation')
            self._bound_process(db, run_id, row['process_id'], binding)
            out = db.execute('SELECT * FROM outbox WHERE run_id=? AND operation_id=?',
                             (run_id, operation_id)).fetchone()
            if out is None or (not out['acknowledged'] and blob_identity(out['emission'], True) != out['emission_digest']):
                raise BudgetError('committed outbox integrity mismatch')
            result = dict(operation_id=operation_id, process_id=row['process_id'], outcome=row['outcome'],
                          state_digest=row['result_digest'], emission=out['emission'],
                          emission_digest=out['emission_digest'], acknowledged=bool(out['acknowledged']))
            db.execute('COMMIT')
        return result

    def acknowledge(self, run_id, operation_id, binding, emission_digest):
        identifier(run_id)
        identifier(operation_id)
        digest(emission_digest)
        with self._transaction() as db:
            out = db.execute('SELECT * FROM outbox WHERE run_id=? AND operation_id=?',
                             (run_id, operation_id)).fetchone()
            if out is None or out['emission_digest'] != emission_digest:
                raise BudgetError('outbox acknowledgement identity mismatch')
            self._bound_process(db, run_id, out['process_id'], binding)
            if out['acknowledged']:
                return False
            if blob_identity(out['emission'], True) != emission_digest:
                raise BudgetError('outbox bytes changed before acknowledgement')
            self._retain(db, run_id, -len(out['emission']))
            db.execute('UPDATE outbox SET acknowledged=1,emission=NULL WHERE run_id=? AND operation_id=?',
                       (run_id, operation_id))
            self._event(db, run_id, out['process_id'], 'acknowledge_local_consumer',
                        dict(operation_id=operation_id, emission_digest=emission_digest))
        return True

    def storage_receipt(self, run_id):
        identifier(run_id)
        with self._connect() as db:
            db.execute('BEGIN')
            row = db.execute('SELECT * FROM durable_limits WHERE run_id=?', (run_id,)).fetchone()
            if row is None:
                raise BudgetError('unknown durable run')
            snapshots = db.execute('SELECT coalesce(sum(length(payload)),0) FROM snapshots WHERE run_id=?', (run_id,)).fetchone()[0]
            outputs = db.execute('SELECT coalesce(sum(length(emission)),0) FROM outbox WHERE run_id=?', (run_id,)).fetchone()[0]
            if snapshots+outputs != row['retained_bytes']:
                raise BudgetError('retained bytes ledger mismatch')
            result = dict(maximum_bytes=row['maximum_bytes'], retained_bytes=row['retained_bytes'],
                          snapshot_bytes=snapshots, unacknowledged_emission_bytes=outputs,
                          physical_database_size_is_not_retained_payload_bytes=True)
            db.execute('COMMIT')
        return result
