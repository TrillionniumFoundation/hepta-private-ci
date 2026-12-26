"""Observer-owned SQLite qualification store. No transport, tool dispatch or rewards.

The local host must ensure authentic callbacks and currently authorized use.
Only immutable projections enter the store. No arbitrary JSON ingestion endpoint.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import sqlite3
from enum import Enum
from typing import NamedTuple

Q = 1 << 24


class Propensity(Enum):
    UNKNOWN = "unknown"


class Inadmissible(ValueError):
    pass


def need(ok, why):
    if not ok:
        raise Inadmissible(why)


def canonical(x):
    return json.dumps(x, allow_nan=False, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def digest(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()


def identifier(value):
    need(type(value) is str and 1 <= len(value.encode()) <= 256 and
         all(c.isprintable() for c in value), "identifier")
    return value


def d32(value):
    need(type(value) is str and len(value) == 64 and value != '0' * 64 and
         all(c in "0123456789abcdef" for c in value), "digest")
    return value


def natural(i):
    need(type(i) is int and 0 <= i < 2**31, "ordinal")
    return i


def refs(arg):
    need(type(arg) in (list, tuple) and len(arg) <= 128, "reference list")
    out = [identifier(v) for v in arg]
    need(len(out) == len(set(out)), "duplicate reference")
    return out


@dataclass(frozen=True)
class Epoch:
    consumer: str
    model: str
    encoder: str
    generation: int
    width: int
    roster: tuple[str, ...]
    semantic_profile: str
    observation_kind: str

    def __post_init__(self):
        identifier(self.consumer)
        identifier(self.model)
        d32(self.encoder)
        need(natural(self.generation) > 0, "generation")
        need(0 < natural(self.width) <= 4096, "input dimension")
        need(isinstance(self.roster, tuple) and 1 <= len(refs(self.roster)) <= 16, "roster")
        d32(self.semantic_profile)
        need(self.observation_kind in ("archived_head", "simulated_teacher",
                                       "projected_host"), "origin kind")


class Sample(NamedTuple):
    decision: str
    provider_attempt: str
    ordinal: int
    raw_call_id: str
    input_digest: str
    features: tuple[int, ...]
    action_index: int
    propensity: Propensity
    verified: bool
    dispatches: tuple[str, ...]


class Cut(NamedTuple):
    epoch: str
    frontier: str
    rows: tuple[Sample, ...]


SCHEMA = """
CREATE TABLE IF NOT EXISTS facts(
 seq INTEGER PRIMARY KEY AUTOINCREMENT,
 kind TEXT NOT NULL,
 tag TEXT NOT NULL,
 body TEXT NOT NULL,
 UNIQUE(kind,tag)
);
"""


class Unit:
    """A short-lived transaction. Trusted local owner callbacks, no user-sent grants."""
    def __init__(self, db, epoch):
        self.db = db
        self.epoch = epoch

    def _get(self, kind, tag, optional=False):
        row = self.db.execute("SELECT body FROM facts WHERE kind=? AND tag=?",
                              (kind, canonical(tag))).fetchone()
        if not optional:
            need(row is not None, 'missing ' + kind)
        return json.loads(row[0]) if row else None

    def _all(self, kind):
        for k, v in self.db.execute("SELECT tag,body FROM facts WHERE kind=? ORDER BY seq", (kind,)):
            yield json.loads(k), json.loads(v)

    def _put(self, kind, tag, body, guard=lambda: None):
        raw = canonical(body)
        old = self._get(kind, tag, True)
        if old is not None:
            need(canonical(old) == raw, 'conflicting ' + kind)
            return False
        guard()
        self.db.execute("INSERT INTO facts(kind,tag,body) VALUES (?,?,?)",
                        (kind, canonical(tag), raw))
        return True

    def allow(self, grant, scope, owner_permission_receipt):
        """Record permission already checked by the owner. Permanent revoke wins."""
        identifier(grant)
        need(not self._get('revoked', grant, True), 'grant revoked')
        return self._put('grant', grant, dict(scope=identifier(scope),
                         receipt=d32(owner_permission_receipt), epoch=digest(vars(self.epoch))))

    def revoke(self, grant):
        self._get('grant', identifier(grant))
        return self._put('revoked', grant, True)

    def withdraw(self, request):
        self._get('input', identifier(request))
        return self._put('withdrawn', request, True)

    def _active(self, request, memo):
        # A legal sealed history can outgrow Python's call stack. Keep the same
        # ordered, short-circuit dependency check in an explicit DFS stack.
        stack = [(request, None, 0)]
        visiting = set()
        while stack:
            current, parents, index = stack[-1]
            if current in memo:
                stack.pop()
                visiting.discard(current)
                continue
            if parents is None:
                x = self._get('input', current)
                if (self._get('withdrawn', current, True)
                        or self._get('revoked', x['grant'], True)):
                    memo[current] = False
                    continue
                parents = x['parents']
                visiting.add(current)
                stack[-1] = (current, parents, 0)
            if index == len(parents):
                memo[current] = True
                continue
            parent = parents[index]
            if parent in memo:
                if not memo[parent]:
                    memo[current] = False
                else:
                    stack[-1] = (current, parents, index + 1)
            else:
                # The public callbacks only admit existing sealed parents;
                # a cycle therefore indicates an inconsistent stored history.
                need(parent not in visiting, 'cyclic history')
                stack.append((parent, None, 0))
        return memo[request]

    def _current(self, request):
        need(self._active(request, {}), 'inactive source or history')

    def begin(self, request, grant, scope, turn, snapshot_digest, projection_digest,
              visible_options, x_q24, parents=()):
        """Only pre-decision data. Parents are the direct dependencies declared by the host."""
        identifier(request)
        g = self._get('grant', identifier(grant))
        need(not self._get('revoked', grant, True) and g['scope'] == scope, 'use scope')
        need(not self._get('withdrawn', request, True), 'withdrawn request')
        parents = refs(parents)
        for parent in parents:
            self._current(parent)
            self._get('sealed', parent)
            need(self._get('input', parent)['scope'] == scope, 'parent scope')
        need(type(x_q24) in (list, tuple) and len(x_q24) == self.epoch.width and
             all(type(v) is int and abs(v) <= 8 * Q for v in x_q24), 'features')
        need(type(visible_options) in (list, tuple) and
             len(visible_options) == len(self.epoch.roster), 'support width')
        options = [[identifier(a), d32(v)] for a, v in visible_options]
        need(tuple(a for a, _ in options) == self.epoch.roster, 'visible roster')
        need(len(set(v for _, v in options)) == len(options), 'ambiguous option bodies')
        body = dict(grant=grant, scope=scope, turn=identifier(turn),
                    snapshot=d32(snapshot_digest), projection=d32(projection_digest),
                    options=options, x=list(x_q24), parents=parents)
        self._put('input', request, body)
        return digest(body)

    def _open(self, request):
        self._current(request)
        need(not self._get('sealed', request, True), 'sealed request')

    def attempt(self, request, pid, pre_digest, model, wire_digest):
        self._current(request)
        need(d32(pre_digest) == digest(self._get('input', request)), 'pre-state mismatch')
        need(model == self.epoch.model, 'model epoch')
        def guard():
            need(not self._get('terminal', request, True), 'late attempt')
        self._put('attempt', identifier(pid), dict(request=request, pre=pre_digest,
                  model=model, wire=d32(wire_digest)), guard)

    def item(self, pid, ordinal, response_item_digest, *, proposal=None):
        request = self._get('attempt', identifier(pid))['request']
        self._current(request)
        natural(ordinal)
        row = dict(pid=pid, ordinal=ordinal, digest=d32(response_item_digest), proposal=None)
        if proposal is not None:
            call, action, content, decision = proposal
            opt = self._get('input', request)['options']
            need([identifier(action), d32(content)] in opt, 'action binding')
            row['proposal'] = dict(call=identifier(call), action=action, content=content,
                                    decision=d32(decision))
        def guard():
            need(not self._get('finish', pid, True), 'late output')
            items = [v for _, v in self._all('item') if v['pid'] == pid]
            need(len(items) == ordinal, 'item order')
            if proposal:
                need(not any(v['proposal'] and v['proposal']['call'] == call for v in items),
                     'repeated call within attempt')
        self._put('item', (pid, ordinal), row, guard)
        return digest(row)

    def finish(self, pid, status, ordered_projection_hash):
        need(status in ('complete', 'cancelled', 'failed'), 'provider stop')
        request = self._get('attempt', identifier(pid))['request']
        self._current(request)
        items = [digest(v) for _, v in self._all('item') if v['pid'] == pid]
        need(d32(ordered_projection_hash) == digest(items), 'item batch')
        return self._put('finish', pid, dict(status=status, ordered=ordered_projection_hash))

    def terminal(self, request, ordered_pids, winner):
        self._current(request)
        pids = refs(ordered_pids)
        need(pids and pids == [k for k, v in self._all('attempt') if v['request'] == request],
             'provider manifest')
        completed = [p for p in pids if self._get('finish', p)['status'] == 'complete']
        need((winner is None and not completed) or completed == [winner], 'ambiguous completion')
        return self._put('terminal', request, dict(pids=pids, winner=winner))

    def dispatch(self, dispatch_id, pid, ordinal, call, action, proposed_content,
                 admitted_payload, authorized_payload):
        p = self._get('item', (identifier(pid), natural(ordinal)))['proposal']
        need(p and (p['call'], p['action'], p['content']) == (call, action, proposed_content),
             'dispatch proposal')
        request = self._get('attempt', pid)['request']
        self._current(request)
        return self._put('dispatch', identifier(dispatch_id),
                         dict(request=request, pid=pid, ordinal=ordinal, call=call,
                              admitted=d32(admitted_payload), authorized=d32(authorized_payload)),
                         lambda: self._open(request))

    def outcome(self, dispatch_id, item_reference, status, result_digest):
        """Handler completion by itself never provides a positive training target."""
        row = self._get('dispatch', identifier(dispatch_id))
        self._current(row['request'])
        need(status in ('executed', 'not_executed', 'unknown'), 'execution state')
        need(canonical(item_reference) == canonical([row['pid'], row['ordinal'], row['call']]),
             'outcome origin')
        return self._put('outcome', dispatch_id, dict(status=status, result=d32(result_digest)),
                         lambda: self._open(row['request']))

    def evaluate(self, dispatch_id, request, executed_content, result_digest, verdict,
                 assessment_digest):
        """Independent evaluation plus binding to the actual semantic content evaluated."""
        row = self._get('dispatch', identifier(dispatch_id))
        self._current(request)
        terminal = self._get('outcome', dispatch_id)
        need(row['request'] == request and terminal['status'] == 'executed'
             and terminal['result'] == result_digest, 'assessment outcome')
        proposal = self._get('item', (row['pid'], row['ordinal']))['proposal']
        need(executed_content == proposal['content'], 'changed executed content')
        need(type(verdict) is bool, 'evaluation type')
        return self._put('assessment', dispatch_id, dict(verdict=verdict,
                         content=executed_content, assessment=d32(assessment_digest)),
                         lambda: self._open(request))

    def seal(self, request, ordered_dispatches):
        self._current(request)
        manifest = refs(ordered_dispatches)
        self._get('terminal', request)
        need(manifest == [k for k, v in self._all('dispatch') if v['request'] == request],
             'dispatch manifest')
        for did in manifest:
            self._get('outcome', did)
        return self._put('sealed', request, dict(dispatches=manifest))

    def cut(self):
        """All-or-reject current input. At most one active row per immutable decision."""
        ordered = list(self.db.execute('SELECT seq,kind,tag,body FROM facts ORDER BY seq'))
        frontier = digest(ordered)
        memo = {}
        items, dispatches = {}, {}
        for _, v in self._all('item'):
            if v['proposal']:
                items.setdefault(v['pid'], []).append(v)
        for did, v in self._all('dispatch'):
            dispatches[did] = v
        out = []
        for rid, terminal in self._all('terminal'):
            pid = terminal['winner']
            if not pid or not self._active(rid, memo):
                continue
            x = self._get('input', rid)
            sealed = self._get('sealed', rid, True)
            dids = sealed['dispatches'] if sealed else []
            prior_unclear = any(
                dispatches[d]['pid'] != pid and
                self._get('outcome', d)['status'] != 'not_executed'
                for d in dids)
            for item in items.get(pid, []):
                p = item['proposal']
                match = [d for d in dids if dispatches[d]['pid'] == pid and
                         dispatches[d]['ordinal'] == item['ordinal']]
                possible = [d for d in match if self._get('outcome', d)['status'] != 'not_executed']
                # Multiple distinct proposals share pre-state. An isolated selected-action
                # effect cannot be inferred if another call may have changed the state.
                ok = False
                affected = [d for d in dids if self._get('outcome', d)['status'] != 'not_executed']
                if not prior_unclear and len(possible) == 1 and affected == possible:
                    evaluation = self._get('assessment', possible[0], True)
                    ok = bool(evaluation and evaluation['verdict'])
                out.append(Sample(p['decision'], pid, item['ordinal'], p['call'],
                                  digest(x), tuple(x['x']), self.epoch.roster.index(p['action']),
                                  Propensity.UNKNOWN, ok, tuple(match)))
        need(len({s.decision for s in out}) == len(out), 'aliased decision')
        return Cut(digest(vars(self.epoch)), frontier, tuple(out))


class Store:
    """Local serialization only. Caller owns grant validation and source truth."""
    def __init__(self, path, epoch: Epoch):
        self.path = path
        self.epoch = epoch
        db = sqlite3.connect(path, timeout=10)
        try:
            db.executescript(SCHEMA)
        finally:
            db.close()
        with self.tx() as u:
            u._put('epoch', 'v1', vars(epoch))

    @contextmanager
    def tx(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=10)
        try:
            db.execute('BEGIN IMMEDIATE')
            unit = Unit(db, self.epoch)
            prior = unit._get('epoch', 'v1', True)
            if prior is not None:
                need(canonical(prior) == canonical(vars(self.epoch)), 'epoch')
            yield unit
            # Abort a batch whose newly completed entries contain aliased decisions.
            duplicate = db.execute("""
                SELECT 1 FROM facts i JOIN facts t
                   ON json_extract(t.body,'$.winner')=json_extract(i.body,'$.pid')
                  WHERE i.kind='item' AND t.kind='terminal'
                    AND json_extract(i.body,'$.proposal.decision') IS NOT NULL
                  GROUP BY json_extract(i.body,'$.proposal.decision')
                 HAVING COUNT(*)>1 LIMIT 1
            """).fetchone()
            need(not duplicate, 'reused evidence')
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def current(self):
        with self.tx() as u:
            return u.cut()

    def apply_current(self, old: Cut, fn):
        """Read-current and invoke isolated computation within a single local transaction."""
        with self.tx() as u:
            view = u.cut()
            need(old == view, 'stale or foreign cut')
            return fn(view)
