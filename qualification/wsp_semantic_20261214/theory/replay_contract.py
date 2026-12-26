"""Small exact accepted-history replay model, independent of NeuralOS code.

This is a synthetic contract check, not a reproduction of the paper's neural
experiments. Its ownable units are scalar coordinates, topology is fixed, and
its optional limit is a componentwise proposal limit. Fractions make the state
transition exact. A separate specified F32 example checks failed subtraction.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as Q
import hashlib
from itertools import product
import json
from pathlib import Path
import struct


def encode(value):
    if isinstance(value, Q):
        return str(value)
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    if isinstance(value, Request):
        return dict(id=value.id, kind=value.kind, args=encode(value.args))
    if isinstance(value, Record):
        return dict(request=encode(value.request), raw=encode(value.raw),
                    effective=encode(value.effective), parent_sha256=value.parent_sha256)
    return value


def canonical(value):
    return json.dumps(encode(value), sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode()


@dataclass(frozen=True)
class Request:
    id: str
    kind: str
    args: tuple


@dataclass(frozen=True)
class Record:
    request: Request
    raw: tuple
    effective: tuple
    parent_sha256: str


def execute(request, theta, owners):
    """All observables are explicit. None denotes a normal capacity refusal."""
    result = [Q(0)] * len(theta)
    a = request.args
    if request.kind == 'constant':
        assert len(a) == len(theta)
        return tuple(map(Q, a))
    if request.kind == 'linear':
        target, source, gain, offset = a
        result[target] = Q(gain) * theta[source] + Q(offset)
    elif request.kind == 'first_free':
        free = next((i for i in range(len(theta)) if i not in owners), None)
        if free is None:
            return None
        result[free] = Q(a[0])
    elif request.kind == 'branch':
        target, source, threshold, high, low = a
        result[target] = Q(high if theta[source] >= Q(threshold) else low)
    elif request.kind == 'raise_below':
        target, source, threshold, value = a
        if theta[source] < Q(threshold):
            raise ArithmeticError('synthetic deterministic program failure')
        result[target] = Q(value)
    else:
        raise ValueError(request.kind)
    return tuple(result)


class Machine:
    def __init__(self, base, policy='none', limit=None):
        assert policy in ('none', 'mask', 'reject')
        self.base = tuple(map(Q, base))
        self.policy = policy
        self.limit = None if limit is None else Q(limit)
        self.log = []

    def weights(self):
        theta = list(self.base)
        for record in self.log:
            theta = [x + dx for x, dx in zip(theta, record.effective, strict=True)]
        return tuple(theta)

    def owners(self):
        owners = {}
        for record in self.log:
            for i, value in enumerate(record.effective):
                if value:
                    owners.setdefault(i, record.request.id)
        return owners

    def snapshot(self):
        return dict(base=self.base, policy=self.policy, limit=self.limit,
                    weights=self.weights(), owners=self.owners(), log=self.log)

    def bytes(self):
        return canonical(self.snapshot())

    def digest(self):
        return hashlib.sha256(self.bytes()).hexdigest()

    def clone(self):
        other = Machine(self.base, self.policy, self.limit)
        other.log = list(self.log)
        return other

    def install(self, request):
        assert all(record.request.id != request.id for record in self.log)
        parent = self.digest()
        theta, owners = self.weights(), self.owners()
        raw = execute(request, theta, owners)
        if raw is None:
            return dict(id=request.id, outcome='capacity')
        conflict = {i for i, v in enumerate(raw) if v and i in owners}
        if self.policy == 'reject' and conflict:
            return dict(id=request.id, outcome='rejected')
        effective = tuple(Q(0) if self.policy == 'mask' and i in conflict else v
                          for i, v in enumerate(raw))
        if self.limit is not None and max(map(abs, effective), default=Q(0)) > self.limit:
            return dict(id=request.id, outcome='limit')
        self.log.append(Record(request, raw, effective, parent))
        return dict(id=request.id, outcome='installed')

    def remove(self, index):
        """Only previously accepted requests participate; replay is sequential."""
        assert 0 <= index < len(self.log)
        saved = list(self.log)
        suffix = [r.request for r in saved[index + 1:]]
        self.log = list(saved[:index])
        try:
            outcomes = [self.install(request) for request in suffix]
        except Exception:
            self.log = saved
            raise
        return outcomes


def fresh_reference(machine, remove_index):
    """No retained updates or prefix records are used by this fresh fold."""
    fresh = Machine(machine.base, machine.policy, machine.limit)
    survivors = [r.request for i, r in enumerate(machine.log) if i != remove_index]
    outcomes = [fresh.install(request) for request in survivors]
    return fresh, outcomes[remove_index:]


def check_removal(machine, index):
    fresh, expected_outcomes = fresh_reference(machine, index)
    replay = machine.clone()
    outcomes = replay.remove(index)
    assert outcomes == expected_outcomes
    assert replay.bytes() == fresh.bytes()
    stale = machine.clone()
    stale.log.pop(index)
    return replay, dict(outcomes=outcomes, weights=replay.weights(), owners=replay.owners(),
                        fresh_state_sha256=fresh.digest(), replay_state_sha256=replay.digest(),
                        stale_weights=stale.weights(),
                        stale_weight_mismatch=stale.weights() != fresh.weights(),
                        stale_owner_mismatch=stale.owners() != fresh.owners())


def examples():
    result = {}
    # A writes x; B reads x but writes y. Write sets are disjoint.
    a = Request('A', 'constant', (1, 0))
    b = Request('B', 'linear', (1, 0, 2, 0))
    machine = Machine((1, 0))
    assert machine.install(a)['outcome'] == machine.install(b)['outcome'] == 'installed'
    replay, record = check_removal(machine, 0)
    assert machine.weights() == (Q(2), Q(4))
    assert replay.weights() == (Q(1), Q(2))
    assert record['stale_weights'] == (Q(1), Q(4))
    record['disjoint_writes'] = True
    record['same_argmax_stale_and_fresh'] = True
    assert max(range(2), key=lambda i: record['stale_weights'][i]) == max(range(2), key=lambda i: replay.weights()[i])
    result['disjoint_writes_state_dependent_read'] = record
    # Fixed topology, but first-free allocation depends on ownership.
    machine = Machine((0, 0, 0), 'reject')
    for name, value in [('A', 1), ('B', 2), ('C', 3)]:
        assert machine.install(Request(name, 'first_free', (value,)))['outcome'] == 'installed'
    replay, record = check_removal(machine, 0)
    assert replay.weights() == (Q(2), Q(3), Q(0))
    assert record['stale_weights'] == (Q(0), Q(2), Q(3))
    result['ownership_sensitive_allocation'] = record
    # Admission must be applied again after the state-dependent proposal changes.
    machine = Machine((1, 0), limit=2)
    machine.install(a)
    machine.install(Request('B', 'branch', (1, 0, 2, 1, 3)))
    replay, record = check_removal(machine, 0)
    assert record['outcomes'] == [dict(id='B', outcome='limit')]
    assert replay.weights() == (Q(1), Q(0))
    result['formerly_accepted_now_refused'] = record
    # A rejected historical submission is outside the accepted-history contract.
    machine = Machine((1, 0), limit=2)
    machine.install(a)
    rejected = Request('REJECTED', 'branch', (1, 0, 2, 3, 1))
    assert machine.install(rejected)['outcome'] == 'limit'
    machine.install(Request('B', 'constant', (0, 1)))
    replay, record = check_removal(machine, 0)
    assert [r.request.id for r in replay.log] == ['B']
    resubmitted = replay.clone()
    assert resubmitted.install(rejected)['outcome'] == 'installed'
    record['accepted_survivors'] = [r.request.id for r in replay.log]
    record['explicit_new_resubmission_weights'] = resubmitted.weights()
    assert resubmitted.weights() != replay.weights()
    result['historical_rejection_not_resurrected'] = record
    # Raw constant proposal is reusable; an already masked effective patch is not.
    machine = Machine((0, 0), 'mask')
    machine.install(a)
    machine.install(Request('B', 'constant', (2, 3)))
    assert machine.log[1].raw == (Q(2), Q(3))
    assert machine.log[1].effective == (Q(0), Q(3))
    replay, record = check_removal(machine, 0)
    assert replay.weights() == (Q(2), Q(3))
    assert record['stale_weights'] == (Q(0), Q(3))
    record['unchanged_raw_proposal'] = True
    result['readmit_raw_not_masked_effective_patch'] = record
    # Unexpected exceptions restore the accepted state, unlike normal refusals.
    machine = Machine((1, 0))
    machine.install(a)
    machine.install(Request('B', 'raise_below', (1, 0, 2, 1)))
    before = machine.bytes()
    try:
        machine.remove(0)
    except ArithmeticError:
        pass
    else:
        raise AssertionError('failure fixture must raise')
    assert machine.bytes() == before
    result['exception_atomicity'] = dict(before_sha256=hashlib.sha256(before).hexdigest(),
                                         after_sha256=machine.digest(), accepted_state_restored=True)
    # Binary32 tie at 1 + 2^-24 rounds to 1; subtraction cannot restore the base.
    def f32(value):
        return struct.unpack('<f', struct.pack('<f', value))[0]
    base = f32(2 ** -24)
    installed = f32(base + 1)
    undone = f32(installed - 1)
    assert installed == 1 and undone == 0 and undone != base
    result['binary32_subtraction_is_not_rollback'] = dict(
        base_exact=str(Q(base)), stored_after_addition=str(Q(installed)),
        stored_after_subtraction=str(Q(undone)),
        base_bytes_hex=struct.pack('<f', base).hex(),
        subtraction_bytes_hex=struct.pack('<f', undone).hex(),
        immutable_base_rematerialization_bytes_hex=struct.pack('<f', base).hex())
    return result


def exhaustive():
    catalogue = [
        ('constant', (1, 0, 0)),
        ('linear', (1, 0, 2, 0)),
        ('first_free', (1,)),
        ('branch', (2, 1, 2, 1, 3)),
        ('constant', (0, 1, -1)),
    ]
    counts = dict(histories=0, attempted_submissions=0, accepted_submissions=0,
                  removals=0, exact_matches=0, stale_weight_mismatches=0,
                  stale_owner_mismatches=0, suffix_refusals=0,
                  nonfinal_removals=0)
    digest = hashlib.sha256()
    per_policy = {}
    for policy in ('none', 'mask', 'reject'):
        local = dict(removals=0, stale_weight_mismatches=0, suffix_refusals=0)
        for limit in (None, Q(2)):
            for length in range(1, 5):
                for sequence in product(range(len(catalogue)), repeat=length):
                    machine = Machine((1, 0, 0), policy, limit)
                    for i, code in enumerate(sequence):
                        kind, args = catalogue[code]
                        machine.install(Request(f'p{i}', kind, args))
                    counts['histories'] += 1
                    counts['attempted_submissions'] += length
                    counts['accepted_submissions'] += len(machine.log)
                    for index in range(len(machine.log)):
                        replay, record = check_removal(machine, index)
                        counts['removals'] += 1
                        counts['exact_matches'] += 1
                        counts['nonfinal_removals'] += index + 1 < len(machine.log)
                        counts['stale_weight_mismatches'] += record['stale_weight_mismatch']
                        counts['stale_owner_mismatches'] += record['stale_owner_mismatch']
                        refusals = sum(q['outcome'] != 'installed' for q in record['outcomes'])
                        counts['suffix_refusals'] += refusals
                        local['removals'] += 1
                        local['stale_weight_mismatches'] += record['stale_weight_mismatch']
                        local['suffix_refusals'] += refusals
                        digest.update(canonical(dict(policy=policy, limit=limit, sequence=sequence,
                                                     removed=index, state=replay.snapshot(),
                                                     outcomes=record['outcomes'])))
                        digest.update(b'\n')
        per_policy[policy] = local
    assert counts['histories'] == 4680
    assert counts['stale_weight_mismatches'] > 0 and counts['suffix_refusals'] > 0
    assert counts['exact_matches'] == counts['removals']
    return dict(**counts, per_policy=per_policy, canonical_check_sha256=digest.hexdigest(),
                scope='All length 1..4 submission sequences over five programs, three policies, two limits, one base. Only accepted requests survive.')


def main():
    result = dict(schema='hepta.wsp.accepted-history-replay-synthetic.v1',
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  reference='https://arxiv.org/html/2612.11933v1',
                  scope='Independent exact toy model; not an author-code or neural-benchmark reproduction.',
                  arithmetic='Fraction for state transitions; one explicitly specified binary32 example.',
                  fixed_topology=True, examples=examples(), exhaustive=exhaustive(),
                  limitations=['No actual Hepta checkpoint was edited by this program.',
                               'No topology growth, external effects, nondeterministic editors, or process crash consistency is implemented.',
                               'Fresh reference and replay use the same deterministic installer but share no stored suffix updates.',
                               'Atomicity is for accepted in-memory state after ordinary Python exceptions; it does not undo external trades.'])
    path = Path(__file__).with_suffix('.json')
    path.write_text(json.dumps(encode(result), indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(output=str(path), **result['exhaustive']), allow_nan=False))


if __name__ == '__main__':
    main()
