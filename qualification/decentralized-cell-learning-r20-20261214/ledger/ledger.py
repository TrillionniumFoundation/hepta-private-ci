"""Local residual-attempt evidence. No authentication, deployment or payments."""
from contextlib import contextmanager
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import time

SCHEMA = 'hepta-r20-residual-attempt-accounting-v1'
P = 2**61-1
BETA = F(1, 2**100)
MAX_ATTEMPTS = 4096
PINS = {
    'witness': 'd7b812fe87a8a51c919f8a3da908639f35eb528563d23ab5037171b4c5d73417',
    'v2': '264d9268b13783e9ee3ad4e3d66ed309f84121b4a954988ed2692e001d4db40c',
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def pin(value):
    require(type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value), 'digest')
    return value


def exact(value):
    require(type(value) in (int, F), 'exact cost required')
    out = F(value)
    require(0 <= out and out.numerator <= 10**12 and out.denominator <= 10**12, 'cost range')
    return out


def interval(lo, hi):
    lo, hi = exact(lo), exact(hi)
    require(lo <= hi, 'interval order')
    return [str(lo), str(hi)]


def schedule(j):
    require(type(j) is int and 1 <= j <= MAX_ATTEMPTS, 'attempt cap')
    allocated = BETA / (j*(j+1))
    pairs = 1
    while F(1, P**(2*pairs)) > allocated:
        pairs += 1
    return allocated, pairs


def modules(witness_path, chain_path):
    sys.dont_write_bytecode = True
    out = []
    for label, path in [('witness', Path(witness_path)), ('v2', Path(chain_path)/'scripts/dev_clustered_usefulness.py')]:
        require(hashlib.sha256(path.read_bytes()).hexdigest() == PINS[label], label+' source')
        spec = importlib.util.spec_from_file_location('r20_pinned_'+label, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        out.append(module)
    return tuple(out)


class State:
    """Deterministic fold of accepted local events."""
    def __init__(self):
        self.episodes = {}
        self.attempts = {}
        self.tickets = {}

    def episode(self, key):
        require(key in self.episodes, 'episode absent')
        return self.episodes[key]

    def writable(self, episode):
        require(self.episode(episode)['closed'] is None, 'episode frozen')

    def live(self, key, token):
        require(key in self.attempts and token in self.tickets, 'execution target missing')
        t = self.tickets[token]
        self.writable(t['episode'])
        require(t['attempt'] == key and t['phase'] == 'predecision' and t['launched'] and t['cost'] is None,
                'execution receipt is not live')

    def apply(self, event):
        op, x = event['op'], event['body']
        if op == 'episode':
            require(x['key'] not in self.episodes, 'episode already exists')
            self.episodes[x['key']] = dict(**x, closed=None)
        elif op == 'reserve':
            self.writable(x['episode'])
            require(x['key'] not in self.attempts, 'attempt already exists')
            j = len(self.attempts)+1
            allocation, pairs = schedule(j)
            self.attempts[x['key']] = dict(**x, ordinal=j, allocation=str(allocation), pairs=pairs,
                                          prepared=None, challenges=None, result=None)
        elif op == 'start':
            self.writable(x['episode'])
            require(x['token'] not in self.tickets, 'execution token already exists')
            if x['attempt'] is not None:
                require(x['attempt'] in self.attempts and self.attempts[x['attempt']]['episode'] == x['episode'],
                        'execution belongs elsewhere')
                require(x['phase'] == 'predecision', 'numeric execution phase')
            else:
                require(x['phase'] == 'external-predecision', 'external execution phase')
            self.tickets[x['token']] = dict(**x, cost=None, launched=False)
        elif op == 'launch':
            t = self.tickets[x['token']]
            self.writable(t['episode'])
            require(t['attempt'] in self.attempts and t['phase'] == 'predecision', 'numeric execution target')
            require(t['cost'] is None and not t['launched'], 'execution cannot be relaunched')
            t['launched'] = True
        elif op == 'finish':
            t = self.tickets[x['token']]
            require(t['cost'] is None, 'execution already measured')
            require(self.episode(t['episode'])['closed'] is None, 'episode cost frozen')
            t['cost'] = x['cost']
        elif op in ('prepared', 'challenge', 'resolved'):
            a = self.attempts[x['key']]
            self.writable(a['episode'])
            if op != 'resolved' or x['value']['stage'] != 'cancelled':
                self.live(x['key'], x['token'])
            else:
                require(x['token'] is None, 'cancel cannot claim a work receipt')
            if op == 'prepared':
                require(a['result'] is None and a['prepared'] is None, 'precheck terminal')
                a['prepared'] = x['value']
            elif op == 'challenge':
                require(a['prepared'] is not None and a['challenges'] is None and a['result'] is None, 'challenge order')
                require(x['commitment'] == a['prepared']['commitment_sha256'], 'challenge commitment')
                k = a['input']['trusted']['binding']['shape'][1]
                require(type(x['vectors']) is list and len(x['vectors']) == 2*a['pairs'], 'challenge count')
                require(all(type(v) is list and len(v) == k and all(type(y) is int and 0 <= y < P for y in v)
                            for v in x['vectors']), 'challenge domain')
                a['challenges'] = x['vectors']
            else:
                require(a['result'] is None, 'already resolved')
                if x['value']['stage'] == 'checked':
                    require(a['challenges'] is not None, 'result before challenge')
                a['result'] = x['value']
        elif op == 'close':
            self.writable(x['key'])
            self.episodes[x['key']]['closed'] = x['value']
        else:
            raise ValueError('unknown event')

    def costs(self, episode):
        total = [F(0), F(0)]
        pending = []
        for token, row in self.tickets.items():
            if row['episode'] != episode:
                continue
            require(row['cost'] is not None or row['cap'] is not None, 'unbounded unfinished execution')
            if row['cost'] is None:
                pending.append(token)
            lo, hi = map(F, row['cost'] or ['0', row['cap']])
            require(row['cap'] is None or hi <= F(row['cap']), 'reported cost exceeded declared cap')
            total[0] += lo
            total[1] += hi
        return total, pending


class Ledger:
    """One local durable risk lineage. Copied databases are outside this scope."""
    def __init__(self, path, witness, v2):
        self.witness, self.v2 = witness, v2
        self.db = sqlite3.connect(Path(path).resolve(strict=True), isolation_level=None, timeout=30)
        self.db.execute('PRAGMA synchronous=FULL')
        configuration = json.loads(self.db.execute('SELECT body FROM config').fetchone()[0])
        require(configuration == self.configuration(), 'ledger configuration')

    @staticmethod
    def configuration():
        return dict(schema=SCHEMA, numerical_budget=str(BETA), prime=P, maximum_attempts=MAX_ATTEMPTS,
                    sources=PINS, cost_units='caller-predeclared-nonnegative-utility-v1')

    @classmethod
    def create(cls, path, witness, v2):
        path = Path(path)
        with path.open('xb') as f:
            f.flush()
            os.fsync(f.fileno())
        db = sqlite3.connect(path)
        db.execute('PRAGMA synchronous=FULL')
        db.executescript('CREATE TABLE config(body TEXT NOT NULL); CREATE TABLE events(n INTEGER PRIMARY KEY, body TEXT NOT NULL, hash TEXT NOT NULL);')
        db.execute('INSERT INTO config VALUES(?)', (canonical(cls.configuration()).decode(),))
        db.commit()
        db.close()
        fd = os.open(path.parent, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return cls(path, witness, v2)

    def close(self):
        self.db.close()

    def read(self):
        state = State()
        head = digest(self.configuration())
        for ordinal, (n, raw, expected) in enumerate(self.db.execute('SELECT n,body,hash FROM events ORDER BY n'), 1):
            require(n == ordinal, 'event sequence')
            event = json.loads(raw)
            require(raw.encode() == canonical(event), 'event encoding')
            head = digest([head, n, event])
            require(head == expected, 'event chain')
            state.apply(event)
        return state, head

    @contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    def _append(self, state, head, op, body):
        event = dict(op=op, body=body)
        state.apply(event)
        n = self.db.execute('SELECT COUNT(*) FROM events').fetchone()[0]+1
        head = digest([head, n, event])
        self.db.execute('INSERT INTO events VALUES(?,?,?)', (n, canonical(event).decode(), head))
        return head

    def open_episode(self, key, member, context, terms):
        value = dict(key=pin(key), member=pin(member), context=pin(context), terms=terms.wire())
        with self.transaction():
            state, head = self.read()
            if key in state.episodes:
                require(canonical({k: state.episodes[key][k] for k in value}) == canonical(value), 'episode conflict')
            else:
                require(not any(x['member'] == member for x in state.episodes.values()), 'member already enrolled')
                self._append(state, head, 'episode', value)

    def reserve(self, key, episode, trusted, claim):
        body = dict(key=pin(key), episode=pin(episode), input=dict(trusted=trusted, claim=claim))
        require(len(canonical(body)) <= 2**20, 'local input bound')
        with self.transaction():
            state, head = self.read()
            if key in state.attempts:
                require(canonical({k: state.attempts[key][k] for k in body}) == canonical(body), 'attempt conflict')
            else:
                self._append(state, head, 'reserve', body)
            return state.attempts[key]['ordinal']

    def start(self, token, episode, attempt=None, cap=None, phase='predecision'):
        require(phase in ('predecision', 'external-predecision'), 'cost phase')
        body = dict(token=pin(token), episode=pin(episode), attempt=pin(attempt) if attempt is not None else None,
                    cap=str(exact(cap)) if cap is not None else None, phase=phase)
        with self.transaction():
            state, head = self.read()
            require(token not in state.tickets, 'execution token cannot execute again')
            self._append(state, head, 'start', body)

    def finish(self, token, lower, upper):
        value = interval(lower, upper)
        with self.transaction():
            state, head = self.read()
            prior = state.tickets[token]['cost']
            if prior is not None:
                require(prior == value, 'cost receipt conflict')
            else:
                self._append(state, head, 'finish', dict(token=token, cost=value))

    def _launch(self, key, token):
        with self.transaction():
            state, head = self.read()
            require(key in state.attempts and state.tickets[token]['attempt'] == key, 'wrong execution target')
            self._append(state, head, 'launch', dict(token=token))

    def _prepare(self, key, token):
        state, _ = self.read()
        a, ticket = state.attempts[key], state.tickets[token]
        state.live(key, token)
        require(a['result'] is None, 'attempt already terminal')
        try:
            sealed, prepared = self.witness.prepare(a['input']['trusted'], a['input']['claim'])
        except ValueError as error:
            self._resolve(key, dict(stage='precheck', passed=False, reason=str(error)), token)
            return None
        with self.transaction():
            state, head = self.read()
            old = state.attempts[key]['prepared']
            if old is not None:
                require(old == prepared, 'prepared identity')
            else:
                self._append(state, head, 'prepared', dict(key=key, token=token, value=prepared))
        return sealed

    def challenge(self, key, token=None):
        with self.transaction():
            state, head = self.read()
            a = state.attempts[key]
            if a['challenges'] is None:
                require(a['prepared'] is not None, 'precheck before randomness')
                state.live(key, token)
                k = a['input']['trusted']['binding']['shape'][1]
                vectors = [[secrets.randbelow(P) for _ in range(k)] for _ in range(2*a['pairs'])]
                self._append(state, head, 'challenge', dict(key=key, token=token, vectors=vectors,
                             commitment=a['prepared']['commitment_sha256']))
            return state.attempts[key]['challenges']

    def _resolve(self, key, result, token=None):
        with self.transaction():
            state, head = self.read()
            if result['stage'] != 'cancelled':
                state.live(key, token)
            old = state.attempts[key]['result']
            if old is not None:
                require(old == result, 'result conflict')
            else:
                self._append(state, head, 'resolved', dict(key=key, token=token, value=result))
        return result

    def calculate(self, key, token):
        """Each caller obtains a new execution ticket before this computation."""
        self._launch(key, token)
        begin = time.process_time_ns()
        state, _ = self.read()
        a, ticket = state.attempts[key], state.tickets[token]
        require(ticket['attempt'] == key and ticket['cost'] is None, 'execution receipt is not live')
        if a['result'] is not None:
            require(a['result']['stage'] == 'checked', 'only checked claims can be rechecked')
            sealed, prepared = self.witness.prepare(a['input']['trusted'], a['input']['claim'])
            require(prepared == a['prepared'], 'replay precheck identity')
        else:
            sealed = self._prepare(key, token)
            if sealed is None:
                return dict(result=self.read()[0].attempts[key]['result'], cpu_ns=time.process_time_ns()-begin)
        vectors = self.challenge(key, token)
        a = self.read()[0].attempts[key]
        checks = [self.witness.check_sealed(sealed, a['prepared']['commitment_sha256'], vectors[i:i+2])
                  for i in range(0, len(vectors), 2)]
        result = dict(stage='checked', passed=all(x['passed'] for x in checks), checks=checks)
        self._resolve(key, result, token)
        return dict(result=result, cpu_ns=time.process_time_ns()-begin)

    def cancel(self, key):
        return self._resolve(key, dict(stage='cancelled', passed=False))

    def close_episode(self, key, selected, parent_loss, candidate_loss, parent_cost, followup_cost, context):
        """All supplied intervals are conditional on complete external measurement."""
        wire = dict(selected=selected, parent_loss=interval(*parent_loss), candidate_loss=interval(*candidate_loss),
                    parent_cost=interval(*parent_cost), followup_cost=interval(*followup_cost), context=pin(context))
        with self.transaction():
            state, head = self.read()
            ep = state.episode(key)
            require(context == ep['context'], 'terminal context mismatch')
            if ep['closed'] is not None:
                require(ep['closed']['terminal'] == wire, 'closed terminal conflict')
                return ep['closed']
            if selected is not None:
                a = state.attempts[selected]
                require(a['episode'] == key and a['result'] is not None and a['result']['passed'], 'selected numeric evidence absent')
            cost, pending = state.costs(key)
            candidate = tuple(a+F(b) for a, b in zip(cost, wire['followup_cost'], strict=True))
            v2 = self.v2
            row = v2.Measurement(ep['member'], v2.Interval(*map(F, wire['parent_loss'])),
                                 v2.Interval(*map(F, wire['candidate_loss'])), v2.Interval(*map(F, wire['parent_cost'])),
                                 v2.Interval(*candidate))
            bounds = row.bounds(v2.unpair(ep['terms']['cost_cap']), v2.unpair(ep['terms']['cost_weight']))
            value = dict(terminal=wire, measurement=row.wire(), lower=str(bounds[0]), upper=str(bounds[1]),
                         unknown_execution_costs=pending, attempt_cost=list(map(str, cost)),
                         complete_cost_authenticity_verified=False, owner_currentness_verified=False,
                         useful_work_authorized=False, adoption_authorized=False, settlement_authorized=False)
            self._append(state, head, 'close', dict(key=key, value=value))
            return value

    def export(self):
        state, head = self.read()
        count = len(state.attempts)
        return dict(configuration=self.configuration(), head=head, attempts=state.attempts,
                    executions=state.tickets, episodes=state.episodes,
                    numerical_risk=dict(allocated=str(BETA*count/(count+1)),
                                        error_bound=str(sum((F(1, P**(2*a['pairs'])) for a in state.attempts.values()), F(0)))),
                    statistics_risk_unchanged=True, owner_authenticity_verified=False,
                    sampling_authenticity_verified=False, complete_cost_authenticity_verified=False,
                    remote_rollback_resistance=False, useful_work_authorized=False,
                    adoption_authorized=False, settlement_authorized=False)
