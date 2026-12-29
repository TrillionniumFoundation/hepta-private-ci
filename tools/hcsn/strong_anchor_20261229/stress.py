"""Independent finite-state contract and quality counterexamples.
No checkpoint or tensor library needed. Never import an unpinned controller.
"""
import sys
import json
import math
import types
import hashlib
from pathlib import Path
from collections import Counter
from fractions import Fraction as F

SOURCE = 'experiments/multimodal_output_portfolio/baseline_preserving_memory_20261229/controller.py'
PIN = '1b4f5a0f78d314c24779ffae8339c051c5315b20ebf20bf1c180311a1f31e3ca'


class Flag:
    def __init__(self, ok):
        self.ok = ok

    def __or__(self, other):
        return Flag(self.ok or other.ok)

    def any(self):
        return self.ok

    def all(self):
        return self.ok


class Chunk:
    ndim = 2
    dtype = 'long'

    def __init__(self, n):
        self.shape = (1, n)

    def __lt__(self, x):
        return Flag(65 < x)

    def __ge__(self, x):
        return Flag(65 >= x)


class Value:
    """Uniform value in a known shape. No neural arithmetic is simulated."""
    def __init__(self, x, shape=(1, 16)):
        self.x, self.shape = x, shape

    def __rmul__(self, r):
        return Value(r*self.x, self.shape)

    def __add__(self, other):
        assert self.shape == other.shape
        return Value(self.x+other.x, self.shape)


def load_controller():
    body = Path(SOURCE).read_bytes()
    if hashlib.sha256(body).hexdigest() != PIN:
        raise ValueError('pinned controller source required')
    stub = types.ModuleType('torch')
    stub.Tensor, stub.long = Chunk, Chunk.dtype
    stub.isfinite = lambda x: Flag(math.isfinite(x.x))
    module = types.ModuleType('dispatch_test')
    saved = sys.modules.get('torch')
    sys.modules['torch'] = stub
    try:
        exec(compile(body, SOURCE, 'exec'), module.__dict__)
    finally:
        if saved is None:
            del sys.modules['torch']
        else:
            sys.modules['torch'] = saved
    return module


def paths(n):
    if n == 0:
        yield ()
    for m in range(1, min(2, n)+1):
        for rest in paths(n-m):
            for a in ('BASE', 'MEMORY'):
                yield ((m, a),) + rest


def check_case(mod, plan, n, slack, fault, tally):
    calls = Counter()
    fast_cache = None
    memory_cache = None
    last = None

    def fast(chunk, cache):
        nonlocal fast_cache, last
        assert cache is fast_cache
        calls['base'] += chunk.shape[1]
        if fault == 'last_base' and calls['base'] == n:
            raise RuntimeError('final input')
        fast_cache = object()
        last = {'state': fast_cache, 'logits': Value(2., (1, chunk.shape[1], 256))}
        return last

    def factory():
        calls['init'] += 1
        if fault == 'constructor':
            raise RuntimeError('factory')

        def memory(chunk, cache):
            nonlocal memory_cache
            assert cache is memory_cache
            calls['mem'] += chunk.shape[1]
            calls['calls'] += 1
            if fault == 'forward':
                raise RuntimeError('optional')
            x = math.nan if fault == 'nan' else 1.
            fresh = tuple((Value(1), Value(2)) for _ in range(2))
            if fault != 'nan':
                memory_cache = fresh
            return {'logits': Value(x, (1, chunk.shape[1], 256)), 'state': fresh}

        return memory

    policy = mod.OptionalMemoryController(fast, factory)
    st = mod.ControlState(n, 4*n+slack)
    reference = Counter()
    warm = False
    accepted = completed = 0
    for size, action in plan:
        before = (4*(n-reference['base'])+slack)
        token = Chunk(size)
        wants = action == 'MEMORY'
        if wants and slack < 2*size+3*int(not warm):
            saved = (vars(st).copy(), calls.copy(), policy.memory_forward_attempts)
            try:
                policy.step(token, action, st)
                raise AssertionError('reserve lost')
            except ValueError:
                assert (vars(st), calls, policy.memory_forward_attempts) == saved
            action = 'BASE'
            wants = False
            tally['rejections'] += 1
        reference['base'] += size
        poison = fault == 'last_base' and reference['base'] == n
        if not poison:
            accepted += size
        outcome = 'baseline_failed' if poison else 'base'
        if wants and not poison:
            if not warm:
                slack -= 3
                reference['init'] += 1
                warm = fault != 'constructor'
            if warm:
                slack -= 2*size
                reference['mem'] += size
                reference['calls'] += 1
            if fault in ('constructor', 'forward', 'nan'):
                outcome = 'explicit_base_fallback'
            else:
                outcome = 'memory'
                completed += size
        try:
            result, event = policy.step(token, action, st)
        except RuntimeError:
            assert poison and st.terminated and st.fast is None and st.memory is None
            event = st.last_event
            saved = (vars(st).copy(), calls.copy(), policy.memory_forward_attempts)
            for retry in ('BASE', 'MEMORY'):
                try:
                    policy.step(token, retry, st)
                    raise AssertionError('poisoned retry returned')
                except RuntimeError:
                    assert (vars(st), calls, policy.memory_forward_attempts) == saved
                    tally['poisoned_retry_rejections'] += 1
        else:
            assert not poison and st.fast is fast_cache and st.memory is memory_cache
            assert result['state'] is st.fast
            if outcome == 'memory':
                assert result is not last and result['logits'].x == 2.05
            else:
                assert result is last
        assert st.terminated == poison and event['outcome'] == outcome
        assert st.future_inputs == n-reference['base'] and slack >= 0
        assert st.remaining == 4*st.future_inputs + slack
        assert event['budget_before'] == before == st.remaining + event['charged']
        assert event['remaining'] == st.remaining and event['base_reserve'] == 4*st.future_inputs
        assert reference == calls and st.base_tokens == st.consumed_inputs == reference['base']
        assert st.memory_init_attempts == reference['init']
        assert st.memory_attempt_tokens == reference['mem']
        assert st.memory_completed_tokens == completed and st.base_completed_tokens == accepted
        assert policy.memory_forward_attempts == reference['calls']
        tally[outcome] += 1
    tally['paths'] += 1


def ledger():
    mod = load_controller()
    out = {}
    for fault in ('none', 'constructor', 'forward', 'nan', 'last_base'):
        tally = Counter()
        for n in range(1, 6):
            for plan in paths(n):
                for slack in range(2*n+4):
                    check_case(mod, plan, n, slack, fault, tally)
        out[fault] = dict(tally)
    return out


def pressure():
    # A compact analytic test of normalized probabilities on 256 outputs.
    # Equal non-gold logits are aggregated after normalization.
    p = .99
    others = 255
    gold = math.exp(math.log(p)-.05)
    each = math.exp(math.log((1-p)/others)+.05)
    q = gold/(gold+others*each)
    delta = math.log(p/q)
    expected = p*delta+(1-p)*math.log((1-p)/(1-q))
    assert expected > 0 and delta > 0
    return dict(anchor=p, optional=q, gold_excess=delta,
                expected_excess=expected, base_other_each=(1-p)/others)


def model_error():
    # Δ=ρ=β=M=R=1, λ=0. Good and bad have exact absorbing values 0 and -1.
    # At the start, reward=0 and p is the probability of bad.
    # Bounds below are rational. Only the final display rounds to floats.
    scale = 10**40

    def start(p):
        v = 1+p*(1-p)
        lo = math.isqrt(v.numerator*scale**2//v.denominator)
        a, b = F(lo, scale), F(lo+1, scale)
        assert a*a <= v < b*b
        return ((1-p-b)/2, (1-p-a)/2)

    def gap(x, y):
        return x[0]-y[1], x[1]-y[0]

    def display(x):
        assert x[1]-x[0] <= F(1, scale)
        return float(sum(x)/2)

    c, tv = F(1, 2), F(2, 100)
    eps = c*(1+c)*tv
    uniform = 2*eps/(1-c)
    base = start(F(1, 2))
    rows = []
    for h in (49, 45):
        p = F(h, 100)
        estimate, truth = start(p), start(p+tv)
        forecast, actual = gap(estimate, base), gap(truth, base)
        assert forecast[0] > 0 and forecast[1] < uniform
        assert -eps <= gap(truth, estimate)[0] <= gap(truth, estimate)[1] <= eps
        one_use = forecast[0] > eps
        assert (actual[0] > 0 if one_use else actual[1] < 0)
        assert actual[0] >= forecast[0]-eps
        rows.append(dict(estimated_p_bad=float(p), actual_p_bad=float(p+tv),
                         estimated_gain=display(forecast), actual_gain=display(actual),
                         global_lower=display(forecast)-float(uniform),
                         single_use_lower=display(forecast)-float(eps),
                         single_use_accept=one_use))
    return dict(global_transfer=float(uniform), one_action_bound=float(eps),
                margin_interval_width_at_most='1e-40', cases=rows)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('requires assertions')
    print(json.dumps(dict(controller_sha256=PIN, finite_contract=ledger(),
                          synthetic_pressure=pressure(), risk=model_error()),
                     sort_keys=True, indent=2))
