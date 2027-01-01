"""Joint atomic admission, completion and recovery on one trusted owner."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path

from durable_state_v1.budget_types import (
    Binding, BudgetError, Cost, Frontier, Ticket, canonical, digest, identifier, integer)
from durable_state_v1.durable_owner import DurableOwner, MAX_RETAINED, blob_identity

PROFILE = 'hepta.joint-forward-state.v1'
CONTROL_ACTIONS = ('setup', 'dispatch', 'wait', 'cleanup', 'close')


@dataclass(frozen=True)
class Completion:
    ticket: Ticket
    state_digest: str
    payload: bytes
    emission: bytes = b''
    outcome: str = 'succeeded'


class JointOwner(DurableOwner):
    def __init__(self, path):
        self.path = Path(path).resolve(strict=True)
        with self._connect() as db:
            for table in ('metadata', 'durable_profile', 'joint_profile'):
                row = db.execute('SELECT schema FROM ' + table).fetchone()
                if row is None or row[0] != PROFILE:
                    raise BudgetError('incompatible joint owner profile')

    @classmethod
    def create(cls, path):
        base = DurableOwner.create(path)
        with base._transaction() as db:
            db.execute('CREATE TABLE joint_profile (schema TEXT NOT NULL)')
            db.execute('INSERT INTO joint_profile VALUES (?)', (PROFILE,))
            db.execute('CREATE TABLE joint_runs (run_id TEXT PRIMARY KEY REFERENCES runs(run_id), '
                       'coordinator TEXT NOT NULL)')
            db.execute('CREATE TABLE joint_batches (run_id TEXT NOT NULL REFERENCES runs(run_id), '
                       'batch_id TEXT NOT NULL,tickets TEXT NOT NULL,outcome TEXT NOT NULL, '
                       'PRIMARY KEY(run_id,batch_id))')
            db.execute('CREATE TRIGGER freeze_joint_membership BEFORE INSERT ON processes '
                       'WHEN EXISTS(SELECT 1 FROM joint_batches WHERE run_id=NEW.run_id) '
                       "BEGIN SELECT RAISE(ABORT,'portfolio membership frozen'); END")
            for table in ('metadata', 'durable_profile'):
                db.execute('UPDATE ' + table + ' SET schema=?', (PROFILE,))
        return cls(path)

    def create_run(self, run_id, limits, objective_digest, maximum_operations=1024,
                   maximum_retained_bytes=64*1024*1024, coordinator='controller'):
        identifier(coordinator)
        identifier(run_id)
        digest(objective_digest)
        integer(maximum_operations, 'maximum operations')
        integer(maximum_retained_bytes, 'maximum retained bytes')
        if (not isinstance(limits, Cost) or not 1 <= maximum_operations <= 100_000
                or not 1 <= maximum_retained_bytes <= MAX_RETAINED):
            raise BudgetError('invalid joint run limits')
        encoded = canonical(asdict(limits))
        with self._transaction() as db:
            if db.execute('SELECT 1 FROM runs WHERE run_id=?', (run_id,)).fetchone():
                raise BudgetError('run already exists')
            db.execute('INSERT INTO runs VALUES(?,?,?,?,?,0)',
                       (run_id, objective_digest, encoded, encoded, maximum_operations))
            db.execute('INSERT INTO durable_limits VALUES(?,?,0)', (run_id, maximum_retained_bytes))
            db.execute('INSERT INTO joint_runs VALUES (?,?)', (run_id, coordinator))
            self._event(db, run_id, None, 'create_joint_run',
                        dict(limits=asdict(limits), maximum_retained_bytes=maximum_retained_bytes,
                             coordinator=coordinator))

    def admit(self, *args, **kwargs):
        raise BudgetError('joint profile requires admit_batch')

    def complete_state(self, *args, **kwargs):
        raise BudgetError('joint profile requires complete_batch')

    def fail_pending(self, *args, **kwargs):
        raise BudgetError('joint profile requires fail_batch')

    def restore_state(self, *args, **kwargs):
        raise BudgetError('joint profile requires restore_portfolio')

    @staticmethod
    def _coordinator(db, run_id):
        row = db.execute('SELECT coordinator FROM joint_runs WHERE run_id=?', (run_id,)).fetchone()
        if row is None:
            raise BudgetError('joint run configuration is incomplete')
        return row[0]

    @staticmethod
    def _tickets(tickets):
        tickets = tuple(tickets)
        if not 1 <= len(tickets) <= 5 or any(not isinstance(t, Ticket) for t in tickets):
            raise BudgetError('bounded typed batch required')
        run = tickets[0].frontier.run_id
        if (any(t.frontier.run_id != run for t in tickets)
                or len({t.frontier.process_id for t in tickets}) != len(tickets)
                or len({t.operation_id for t in tickets}) != len(tickets)):
            raise BudgetError('batch requires distinct members of one run')
        return tickets

    @staticmethod
    def _shape(tickets, coordinator):
        first = tickets[0]
        if (first.frontier.process_id != coordinator or first.action not in CONTROL_ACTIONS
                or first.cost != Cost()):
            raise BudgetError('batch must begin with zero-resource coordinator action')
        if (first.action in ('dispatch', 'cleanup')) != (len(tickets) > 1):
            raise BudgetError('coordinator action has the wrong member count')
        if first.action == 'cleanup' and any(t.action != 'stop' for t in tickets[1:]):
            raise BudgetError('cleanup only admits model stop actions')

    def admit_batch(self, batch_id, requests):
        identifier(batch_id)
        requests = tuple(requests)
        if not 1 <= len(requests) <= 5:
            raise BudgetError('bounded batch required')
        tickets = []
        for frontier, operation, action, cost in requests:
            if not isinstance(frontier, Frontier):
                raise BudgetError('invalid frontier')
            pending = Frontier(frontier.run_id, frontier.process_id, frontier.epoch,
                               integer(frontier.revision+1, 'revision'), frontier.state_digest)
            tickets.append(Ticket(pending, operation, action, cost))
        tickets = self._tickets(tickets)
        run_id = tickets[0].frontier.run_id
        with self._transaction() as db:
            self._shape(tickets, self._coordinator(db, run_id))
            run = self._run(db, run_id)
            if run['used_operations']+len(tickets) > run['maximum_operations']:
                raise BudgetError('joint operation limit exceeded')
            if db.execute('SELECT 1 FROM joint_batches WHERE run_id=? AND batch_id=?',
                          (run_id, batch_id)).fetchone():
                raise BudgetError('batch already admitted')
            remaining = Cost(**json.loads(run['remaining']))
            for request, ticket in zip(requests, tickets):
                process = self._process(db, request[0], 'active')
                if ticket.action not in json.loads(process['actions']):
                    raise BudgetError('member action unavailable')
                if db.execute('SELECT 1 FROM operations WHERE run_id=? AND operation_id=?',
                              (run_id, ticket.operation_id)).fetchone():
                    raise BudgetError('operation already admitted')
                remaining = remaining.subtract(ticket.cost)
            db.execute('UPDATE runs SET remaining=?,used_operations=used_operations+? WHERE run_id=?',
                       (canonical(asdict(remaining)), len(tickets), run_id))
            for ticket in tickets:
                f = ticket.frontier
                db.execute("UPDATE processes SET revision=?,status='pending',pending_operation=? "
                           'WHERE run_id=? AND process_id=?',
                           (f.revision, ticket.operation_id, run_id, f.process_id))
                db.execute("INSERT INTO operations VALUES(?,?,?,?,'pending',NULL)",
                           (run_id, ticket.operation_id, f.process_id, canonical(asdict(ticket))))
                self._event(db, run_id, f.process_id, 'admit', asdict(ticket))
            db.execute("INSERT INTO joint_batches VALUES(?,?,?,'pending')",
                       (run_id, batch_id, canonical([asdict(t) for t in tickets])))
            self._event(db, run_id, None, 'admit_batch',
                        dict(batch_id=batch_id, operation_ids=[t.operation_id for t in tickets]))
        return tickets

    def _pending_batch(self, db, batch_id, tickets):
        identifier(batch_id)
        tickets = self._tickets(tickets)
        run_id = tickets[0].frontier.run_id
        self._shape(tickets, self._coordinator(db, run_id))
        row = db.execute('SELECT * FROM joint_batches WHERE run_id=? AND batch_id=?',
                         (run_id, batch_id)).fetchone()
        if (row is None or row['outcome'] != 'pending'
                or row['tickets'] != canonical([asdict(t) for t in tickets])):
            raise BudgetError('whole pending batch identity required')
        for ticket in tickets:
            self._pending(db, ticket)
        return run_id

    def _write_completion(self, db, item, completed, payload_digest, emission_digest):
        old = item.ticket.frontier
        db.execute('UPDATE snapshots SET revision=?,state_digest=?,payload_digest=?,payload=? '
                   'WHERE run_id=? AND process_id=?',
                   (old.revision, item.state_digest, payload_digest, item.payload,
                    old.run_id, old.process_id))
        db.execute('INSERT INTO outbox VALUES(?,?,?,?,?,0)',
                   (old.run_id, item.ticket.operation_id, old.process_id, emission_digest, item.emission))
        db.execute('UPDATE processes SET state_digest=?,status=?,pending_operation=NULL '
                   'WHERE run_id=? AND process_id=?',
                   (item.state_digest, 'active' if item.outcome == 'succeeded' else 'stopped',
                    old.run_id, old.process_id))
        db.execute('UPDATE operations SET outcome=?,result_digest=? WHERE run_id=? AND operation_id=?',
                   (item.outcome, item.state_digest, old.run_id, item.ticket.operation_id))
        self._event(db, old.run_id, old.process_id, 'complete_state',
                    dict(frontier=asdict(completed), operation_id=item.ticket.operation_id,
                         outcome=item.outcome, payload_bytes=len(item.payload),
                         payload_digest=payload_digest, emission_bytes=len(item.emission),
                         emission_digest=emission_digest))

    def complete_batch(self, batch_id, completions):
        items = tuple(completions)
        if not 1 <= len(items) <= 5 or any(not isinstance(i, Completion) for i in items):
            raise BudgetError('bounded complete-state batch required')
        tickets = self._tickets(i.ticket for i in items)
        identities = []
        for item in items:
            digest(item.state_digest)
            if item.outcome not in ('succeeded', 'stopped'):
                raise BudgetError('invalid joint completion outcome')
            identities.append((blob_identity(item.payload), blob_identity(item.emission, True)))
        expected_control = 'stopped' if tickets[0].action == 'close' else 'succeeded'
        if items[0].outcome != expected_control or items[0].emission:
            raise BudgetError('invalid coordinator outcome or output')
        if any(i.ticket.action == 'stop' and i.outcome != 'stopped' for i in items[1:]):
            raise BudgetError('model stop must terminate')
        completed = []
        with self._transaction() as db:
            run_id = self._pending_batch(db, batch_id, tickets)
            retained_delta = 0
            for item in items:
                f = item.ticket.frontier
                old = db.execute('SELECT * FROM snapshots WHERE run_id=? AND process_id=?',
                                 (run_id, f.process_id)).fetchone()
                if (old is None or old['revision']+1 != f.revision
                        or old['state_digest'] != f.state_digest
                        or blob_identity(old['payload']) != old['payload_digest']):
                    raise BudgetError('joint predecessor snapshot mismatch')
                retained_delta += len(item.payload)-len(old['payload'])+len(item.emission)
                completed.append(Frontier(run_id, f.process_id, f.epoch, f.revision, item.state_digest))
            self._retain(db, run_id, retained_delta)
            for item, frontier, identities_row in zip(items, completed, identities):
                self._write_completion(db, item, frontier, *identities_row)
            if tickets[0].action == 'close' and db.execute(
                    "SELECT 1 FROM processes WHERE run_id=? AND process_id<>? AND status<>'stopped'",
                    (run_id, tickets[0].frontier.process_id)).fetchone():
                raise BudgetError('cannot close while a model is not stopped')
            db.execute("UPDATE joint_batches SET outcome='committed' WHERE run_id=? AND batch_id=?",
                       (run_id, batch_id))
            self._event(db, run_id, None, 'complete_batch', dict(batch_id=batch_id,
                        frontiers=[asdict(f) for f in completed], retained_delta=retained_delta))
        return tuple(completed)

    def fail_batch(self, batch_id, tickets):
        tickets = self._tickets(tickets)
        with self._transaction() as db:
            run_id = self._pending_batch(db, batch_id, tickets)
            for ticket in tickets:
                f = ticket.frontier
                db.execute("UPDATE processes SET status='failed',pending_operation=NULL "
                           'WHERE run_id=? AND process_id=?', (run_id, f.process_id))
                db.execute("UPDATE operations SET outcome='failed',result_digest=? "
                           'WHERE run_id=? AND operation_id=?',
                           (f.state_digest, run_id, ticket.operation_id))
                self._event(db, run_id, f.process_id, 'fail_pending', asdict(ticket))
            db.execute("UPDATE joint_batches SET outcome='failed' WHERE run_id=? AND batch_id=?",
                       (run_id, batch_id))
            self._event(db, run_id, None, 'fail_batch', dict(batch_id=batch_id))

    def inspect_batch(self, run_id, batch_id):
        identifier(run_id)
        identifier(batch_id)
        with self._connect() as db:
            row = db.execute('SELECT * FROM joint_batches WHERE run_id=? AND batch_id=?',
                             (run_id, batch_id)).fetchone()
            if row is None:
                raise BudgetError('unknown batch')
            return dict(run_id=run_id, batch_id=batch_id, outcome=row['outcome'],
                        tickets=json.loads(row['tickets']))

    def restore_portfolio(self, run_id, bindings):
        identifier(run_id)
        bindings = tuple(bindings)
        if not 1 <= len(bindings) <= 64 or len({p for p, _ in bindings}) != len(bindings):
            raise BudgetError('all distinct registered portfolio members required')
        result = []
        with self._transaction() as db:
            coordinator = self._coordinator(db, run_id)
            actual = {row[0] for row in db.execute('SELECT process_id FROM processes WHERE run_id=?', (run_id,))}
            if {p for p, _ in bindings} != actual or bindings[0][0] != coordinator:
                raise BudgetError('restore requires complete portfolio with coordinator first')
            for process_id, binding in bindings:
                process = self._bound_process(db, run_id, process_id, binding)
                allowed = ('active',) if process_id == coordinator else ('active', 'stopped')
                if process['status'] not in allowed:
                    raise BudgetError('portfolio contains pending, failed, or closed state')
                row = db.execute('SELECT * FROM snapshots WHERE run_id=? AND process_id=?',
                                 (run_id, process_id)).fetchone()
                if (row is None or row['revision'] != process['revision']
                        or row['state_digest'] != process['state_digest']
                        or blob_identity(row['payload']) != row['payload_digest']):
                    raise BudgetError('portfolio snapshot integrity mismatch')
                f = Frontier(run_id, process_id, integer(process['epoch']+1, 'epoch'),
                             process['revision'], process['state_digest'])
                result.append(dict(frontier=f, payload=row['payload'],
                                   payload_digest=row['payload_digest'], status=process['status']))
            for row in result:
                f = row['frontier']
                db.execute('UPDATE processes SET epoch=? WHERE run_id=? AND process_id=?',
                           (f.epoch, run_id, f.process_id))
            self._event(db, run_id, None, 'restore_portfolio',
                        dict(frontiers=[asdict(row['frontier']) for row in result]))
        return tuple(result)
