"""Bounded, exact host composition over an unchanged one-step finite belief core."""
from dataclasses import dataclass, field
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from types import ModuleType
import json
import sys

COMMIT = 'f1ed9b4708b50828590ca4a82996b8d679c01470'
PINS = {
    "__init__.py": "a491bae1ea05751180adaab0669c43240b8b33050978edf67dfcc103919d9d27",
    "contract.py": "3b2f78cea98e494b2f8c3d1881d2ab6cc345814658d6abc8237d344748179e6d",
    "exact_update.py": "64de3f6c6c4770570c36b3b03b6035a3b86d7917680f08092a32e95a31f93f66"
}


def pinned(root):
    """Read, pin all three files, then load the same bytes without a checkout import."""
    blobs = {}
    for name, expected in PINS.items():
        with (Path(root) / name).open('rb') as f:
            content = f.read(65537)
        if sha256(content).hexdigest() != expected:
            raise ValueError('SOURCE_DIGEST')
        blobs[name] = content
    package = '_belief_mix_' + COMMIT
    if any(name == package or name.startswith(package + '.') for name in sys.modules):
        raise ValueError('LOAD_ONCE_PER_PROCESS')
    modules = []
    for name in ('__init__.py', 'contract.py', 'exact_update.py'):
        full = package if name == '__init__.py' else package + '.' + name[:-3]
        mod = ModuleType(full)
        mod.__package__ = package
        if full == package:
            mod.__path__ = []
        sys.modules[full] = mod
        exec(compile(blobs[name], name, 'exec'), mod.__dict__)
        modules.append(mod)
    return modules[1], modules[2]


def wire(x):
    if type(x) is F:
        return [str(x.numerator), str(x.denominator)]
    if type(x) in (list, tuple):
        return [wire(v) for v in x]
    if type(x) is dict:
        return {k: wire(v) for k, v in x.items()}
    return x


def digest(x):
    return sha256(json.dumps(wire(x), sort_keys=True, ensure_ascii=True,
                             allow_nan=False, separators=(',', ':')).encode('ascii')).hexdigest()


class Rejected(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise Rejected(code)


@dataclass(frozen=True)
class Budget:
    calls: int = 8
    bits: int = 4096
    operations: int = 4096


@dataclass
class Meter:
    limit: Budget = Budget()
    host: dict = field(default_factory=lambda: dict(add=0, mul=0, div=0, int_add=0,
        int_mul=0, reductions=0, raw_bits=0, fraction_bits=0))
    original: dict = field(default_factory=dict)
    calls: list = field(default_factory=list)
    started: bool = False

    def __post_init__(self):
        for x, cap in ((self.limit.bits, 4096), (self.limit.calls, 8),
                       (self.limit.operations, 4096)):
            require(type(x) is int and 1 <= x <= cap, 'HOST_LIMIT')
        self.maxint = (1 << self.limit.bits) - 1

    def fraction(self, z):
        require(type(z) is F and 0 <= z.numerator <= z.denominator, 'HOST_FRACTION')
        n = max(z.numerator.bit_length(), z.denominator.bit_length())
        require(n <= self.limit.bits, 'HOST_BITS')
        self.host['fraction_bits'] = max(self.host['fraction_bits'], n)
        return z

    def raw(self, x, y, plus=False):
        if plus:
            require(x <= self.maxint - y, 'RAW_BITS')
            z = x + y
            self.host['int_add'] += 1
        else:
            require(not y or x <= self.maxint // y, 'RAW_BITS')
            z = x * y
            self.host['int_mul'] += 1
        self.host['raw_bits'] = max(self.host['raw_bits'], z.bit_length())
        return z

    def op(self, kind, left, right):
        require(sum(self.host[k] for k in ('add','mul','div')) < self.limit.operations,
                'HOST_OPERATIONS')
        self.host[kind] += 1
        a, b = self.fraction(left).as_integer_ratio()
        c, d = self.fraction(right).as_integer_ratio()
        if kind == 'add':
            n, den = self.raw(self.raw(a,d), self.raw(b,c), True), self.raw(b,d)
        elif kind == 'mul':
            n, den = self.raw(a,c), self.raw(b,d)
        else:
            require(kind == 'div' and c > 0, 'HOST_DIVISION')
            n, den = self.raw(a,d), self.raw(b,c)
        self.host['reductions'] += 1
        return self.fraction(F(n, den))

    def normalized(self, v):
        total = F(0)
        for x in v:
            total = self.op('add', total, x)
        require(total == 1, 'HOST_SUM')

    def record(self, contract, work):
        for k, v in work:
            if k == 'maximum_result_bits':
                require(v <= contract.INTERMEDIATE_BITS, 'CORE_INTERMEDIATE')
                self.original[k] = max(self.original.get(k, 0), v)
            else:
                require(v <= contract.WORK_LIMITS[k], 'CORE_WORK')
                self.original[k] = self.original.get(k, 0) + v

    def call(self, core, request, index):
        contract, model = core
        require(len(self.calls) < self.limit.calls, 'HOST_CALLS')
        row = dict(index=index, status='ATTEMPTED')
        self.calls.append(row)
        try:
            result = model.update(request)
        except contract.BeliefContractError as exc:
            row.update(status=exc.code, request=exc.request_sha256)
            self.record(contract, exc.work)
            raise Rejected('CORE_' + exc.code) from exc
        row.update(status=result.status, request=dict(result.bindings)['request_sha256'],
                   result=result.result_sha256)
        self.record(contract, result.work)
        require(sha256(result.input_record).hexdigest() == row['request'] and
                sha256(result.result_record).hexdigest() == row['result'], 'CORE_RECEIPT')
        return result


def combine(core, request, meter):
    """One logical observation. This fixture uses local synthetic origins, never credentials."""
    require(not meter.started and not meter.calls, 'FRESH_METER')
    meter.started = True
    require(type(request) is dict and set(request) == core[0].REQUEST_KEYS, 'FIELDS')
    h, prior, ys = (request[k] for k in ('hidden_states','prior','outcomes'))
    require(type(h) is tuple and type(prior) is tuple and 1 <= len(h) == len(prior) <= 8,
            'HOST_STATES')
    require(type(ys) is tuple and 1 <= len(ys) <= 16, 'HOST_OUTCOMES')
    meter.normalized(prior)
    active = [i for i, p in enumerate(prior) if p]
    require(len(active) <= meter.limit.calls, 'HOST_CALLS')
    source = request['origins']
    require(type(source) is dict and source.get('prior_sha256') == digest([h, prior]),
            'PARENT_PRIOR')
    parent = source['prior_sha256']
    # Every active component is charged for the complete kernel. Only prior and its origin change.
    zero = F(0)
    q = [zero] * len(ys)
    joint = [[zero] * len(h) for _ in ys]
    observed = request['observed_outcome']
    for i in active:
        basis = tuple(F(int(i == j)) for j in range(len(h)))
        origin = digest(['synthetic-basis-v1', parent, i, h, basis])
        branch = dict(request, prior=basis, origins=dict(source, prior_sha256=origin))
        result = meter.call(core, branch, i)
        require(result.outcome_keys == ys and result.observed_outcome == observed, 'CATALOG')
        for y, (p, posterior) in enumerate(zip(result.predicted_q, result.branch_posteriors,
                                              strict=True)):
            if not p:
                require(posterior is None, 'ZERO_SUPPORT')
                continue
            require(posterior is not None and len(posterior) == len(h), 'POSTERIOR')
            w = meter.op('mul', prior[i], p)
            q[y] = meter.op('add', q[y], w)
            for j, v in enumerate(posterior):
                term = meter.op('mul', w, v)
                joint[y][j] = meter.op('add', joint[y][j], term)
    meter.normalized(q)
    post = []
    for p, row in zip(q, joint, strict=True):
        if p:
            v = tuple(meter.op('div', x, p) for x in row)
            meter.normalized(v)
            post.append(v)
        else:
            require(not any(row), 'IMPOSSIBLE_JOINT')
            post.append(None)
    idx = None if observed is None else ys.index(observed)
    status = 'PREDICTED_ONLY' if idx is None else ('UPDATED' if q[idx] else 'SUPPORT_MISMATCH')
    ok = status == 'UPDATED'
    return dict(status=status, q=tuple(q), branches=tuple(post),
                observed_q=q[idx] if idx is not None else None,
                posterior=post[idx] if ok else None,
                visible=observed[0] if ok else None,
                step=request['context']['step'] + 1 if ok else None)
