"""One durable experiment family on the existing R13 five-witness log.

Assumes a trusted, uniquely bootstrapped roster and truthful parties. There are
no external actions, grants, rewards, network endpoints or consensus changes.
"""
from fractions import Fraction as Q
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
QUAL = Path(os.getenv('HEPTA_QUALIFICATION', HERE.parents[1])).resolve()
WIT = QUAL / 'decentralized-cell-learning-r13-20261212/continuity'
CHECK = QUAL / 'decentralized-cell-learning-r14-20261213/chain'
for path, wanted in (
    (WIT / 'witness.py', 'a9f9c11ab40c77376c555886e6cdd8f528b66a1a6680f9553d89b14ef5406389'),
    (CHECK / 'verify_chain.py', '42e41cac87a783b853a422174ee56049b597630501fb339234b3d06d8b12f7ef'),
    (CHECK / 'family_replay.py', '57cc5bc1e706a350e260cf9debeadf8db3550cdba8fd2d1eb298e5245c5515aa'),
):
    if hashlib.sha256(path.read_bytes()).hexdigest() != wanted:
        raise RuntimeError('predecessor changed: ' + path.name)
sys.path[:0] = [str(WIT), str(CHECK)]
from witness import Log, MEMBERS, bootstrap
from family_replay import audit, decode, digest, encode, inventory, pin, ratio, require, wire
from verify_chain import chain_source, CAP

DOMAIN = 'hepta.r15.usefulness.family.v1'
MAX_ROWS = 4096


def key(*args):
    return digest(encode([DOMAIN, *args]).encode())


def plan(source, purpose, parent, candidate, design, members, cost_cap=Q(1, 4), margin=Q(0)):
    """A single irreversible reservation, including all future and pending slots."""
    return [source, purpose, parent, candidate, design, list(members), wire(cost_cap), wire(margin)]


def check_plan(spec):
    source, purpose, parent, candidate, design, members, cap, margin = spec
    for value in (source, purpose, parent, candidate, design):
        pin(value)
    require(type(members) is list and 1 <= len(members) <= MAX_ROWS, 'roster size')
    require(len(set(map(pin, members))) == len(members), 'duplicate in roster')
    require(0 < ratio(cap) and 0 <= ratio(margin) < 1 + ratio(cap), 'terms')


def measurement(member, *values):
    return [member, *map(wire, values)]


class Prefix:
    """Deterministic fold. One source owns grades per trial. Epoch fences all graders."""
    def __init__(self, family):
        self.family = family
        self.epoch = 0
        self.plans = {}
        self.rows = {}
        self.members = set()
        self.retired = set()
        self.used = set()
        self.failed = {}

    def apply(self, cmd):
        op, epoch, *args = cmd
        if op == 'read':
            return 'read'
        if op == 'withdraw':
            # Irrevocable source notice, independent of the current grader.
            self.retired.add(pin(args[0]))
            return 'withdrawn'
        if epoch != self.epoch:
            return 'old epoch'
        if op == 'handoff':
            self.epoch += 1
            return 'moved'
        if op == 'reserve':
            spec, = args
            source, purpose, _, _, _, members, _, _ = spec
            if source in self.retired:
                return 'retired'
            if purpose in self.plans:
                return 'repeat' if self.plans[purpose] == spec else 'occupied'
            if not self.members.isdisjoint(members):
                return 'exposed'
            if len(self.members) + len(members) > MAX_ROWS:
                return 'family full'
            self.plans[purpose] = spec
            self.rows[purpose] = []
            self.members.update(members)
            return 'reserved'
        source, purpose, *body = args
        if source in self.retired:
            return 'retired'
        if purpose not in self.plans or self.plans[purpose][0] != source:
            return 'unassigned'
        spec = self.plans[purpose]
        rows = self.rows[purpose]
        if purpose in self.failed:
            return 'unresolved'
        if op == 'unresolved':
            if len(rows) == len(spec[5]):
                return 'complete'
            self.failed[purpose] = 'missing grade or cost'
            return 'unresolved'
        if op == 'grades':
            start, batch = body
            stop = start + len(batch)
            if stop > len(spec[5]) or [r[0] for r in batch] != spec[5][start:stop]:
                return 'wrong roster'
            if start < len(rows):
                return 'repeat' if rows[start:stop] == batch else 'conflict'
            if start > len(rows):
                return 'gap'
            if any(ratio(c) > ratio(spec[6]) for row in batch for c in row[3:]):
                self.failed[purpose] = 'cost outside contract'
                return self.failed[purpose]
            rows.extend(batch)
            return 'graded'
        if op == 'observe':
            # This records a declared shadow consumption, never authorizes one.
            if len(rows) != len(spec[5]) or body != [key('done', self.family, spec, rows)]:
                return 'unmatched'
            if purpose in self.used:
                return 'repeat'
            self.used.add(purpose)
            return 'recorded'
        raise ValueError('unexpected operation')


def validate(cmd):
    op, epoch, *args = cmd
    require(type(epoch) is int and 0 <= epoch < 2**31, 'bad epoch')
    if op in ('handoff', 'read'):
        require(not args, 'unexpected body')
    elif op == 'withdraw':
        source, = args
        pin(source)
    elif op == 'reserve':
        spec, = args
        check_plan(spec)
    elif op == 'unresolved':
        require(len(args) == 2 and all(map(pin, args)), 'unresolved')
    elif op == 'observe':
        require(len(args) == 3 and all(map(pin, args)), 'observation')
    elif op == 'grades':
        source, purpose, start, batch = args
        pin(source)
        pin(purpose)
        require(type(start) is int and 0 <= start < MAX_ROWS and type(batch) is list
                and 1 <= len(batch) <= 256, 'batch bounds')
        for member, p, c, pc, cc in batch:
            pin(member)
            require(0 <= ratio(p) <= 1 and 0 <= ratio(c) <= 1
                    and ratio(pc) >= 0 and ratio(cc) >= 0, 'measurement bounds')
    else:
        raise ValueError('unknown command')


def initialize(base, family):
    bootstrap(base)
    with Log(base) as log:
        log.append(encode([DOMAIN, pin(family), str(CAP)]).encode())


def request(base, family, cmd, *, peers=MEMBERS, cut=None):
    """Return a prefix through the requested decision. Lost replies are unresolved."""
    genesis = encode([DOMAIN, pin(family), str(CAP)]).encode()
    raw = encode([DOMAIN, family, cmd])
    require(len(raw) <= 400_000, 'oversize command')
    validate(decode(raw)[2])
    with Log(base, peers) as log:
        history = log.append(raw.encode(), cut=cut, limit=20000)
    require(history[0] == genesis, 'wrong genesis')
    state = Prefix(family)
    for record in history[1:]:
        tag, scope, command = decode(record.decode())
        require(tag == DOMAIN, 'wrong domain')
        if scope != family:
            continue
        result = state.apply(command)
    return result, state


def project(chain, state):
    """New disposable projection on every call, independently rechecked after closing."""
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve() / 'v2'
        chain.create_mixture_namespace(root, dict(
            schema=chain.ALLOCATION_SCHEMA, declared_owner_scope_sha256=state.family,
            allocation_id_sha256=key('single', state.family), alpha=wire(CAP)))
        family = inventory([root], CAP)[0]
        db = chain.MixtureEvidenceLedger(root / 'ledger.sqlite3')
        out = []
        try:
            for ordinal, (purpose, spec) in enumerate(state.plans.items(), 1):
                source, _, parent, candidate, design, members, cap, margin = spec
                n = len(members)
                terms = chain.MixtureTerms(
                    parent, candidate, key('order', state.family, spec), design,
                    cost_weight=Q(1), cost_cap=ratio(cap), net_margin=ratio(margin),
                    minimum_clusters=n, maximum_clusters=n)
                trial = db.reserve(terms)
                for j, member in enumerate(members):
                    cid = key('cluster', member)
                    require(db.commit_cluster(trial, cid, (member,)) == j + 1, 'ordinal')
                    if j == len(state.rows[purpose]):
                        break
                    m, *values = state.rows[purpose][j]
                    row = chain.Measurement(m, *(chain.Interval(x, x) for x in map(ratio, values)))
                    db.complete_cluster(trial, cid, (row,))
                obs = db.observation(trial)
                require(obs['ordinal'] == ordinal and obs['closed_clusters'] == len(state.rows[purpose])
                        and obs['alpha'] == wire(CAP / (ordinal * (ordinal + 1))), 'upstream drift')
                crossed = obs['conditional_status'] == 'crossed'
                declared = purpose in state.used
                num, den = obs['exact_wealth']
                value = Q(int(num, 16), int(den, 16))
                out.append(dict(trial=trial, alpha=str(CAP / (ordinal * (ordinal + 1))),
                                wealth=float(value) if value < (1<<1023) else 'over 2^1023',
                                unresolved=state.failed.get(purpose),
                                observed=declared, withdrawn=source in state.retired,
                                historical_match=declared and crossed,
                                closed=len(state.rows[purpose]), outstanding=n-len(state.rows[purpose]),
                                observation_digest=key(obs), status=obs['conditional_status']))
            spent = db.budget_observation()['allocated_alpha']
        finally:
            db.close()
        checked = audit([root], CAP, family)
        verified = checked['observations'][0]['trials']
        require(len(out) == len(verified) and spent == wire(CAP * len(out) / (len(out)+1)), 'budget')
        for a, b in zip(out, verified, strict=True):
            require((a['trial'], a['closed'], a['status'], a['outstanding'] > 0)
                    == (b['trial_sha256'], b['closed'], b['conditional_status'], b['pending']), 'replay')
        return dict(family=state.family, epoch=state.epoch, reserved_members=len(state.members),
                    risk_spent=str(CAP * len(out) / (len(out)+1)), trials=out,
                    sampling_verified=False, physical_cost_verified=False,
                    useful_work_authorized=False, settlement_authorized=False)
