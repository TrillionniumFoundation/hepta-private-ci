"""Fixed exact-rational qualification; no checkpoint, fit, world or Actor."""
import hashlib, importlib.util, json, os, resource, signal, sys, time, traceback
from fractions import Fraction as F
from pathlib import Path
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def point(x): return (F(x), F(x))
def add(a, b): return (a[0] + b[0], a[1] + b[1])
def neg(a): return (-a[1], -a[0])
def sub(a, b): return add(a, neg(b))
def mul(a, b):
    c = [x*y for x in a for y in b]
    return min(c), max(c)
def scale(a, b): return mul(a, point(b))
def abs_upper(a): return max(abs(a[0]), abs(a[1]))


def exp_interval(x):
    x = F(x)
    if x < 0:
        lo, hi = exp_interval(-x)
        return 1/hi, 1/lo
    term, total = F(1), F(1)
    for n in range(512):
        following = term*x/(n+1)
        if n+2 > x:
            remainder = following/(1-x/(n+2))
            if remainder <= F(1, 2**100):
                return total, total+remainder
        term = following
        total += term
    raise AssertionError('fixed rational exponential budget exhausted')


def tanh_interval(x):
    lo, hi = exp_interval(2*F(x))
    return (lo-1)/(lo+1), (hi-1)/(hi+1)


def pin(path):
    b = path.read_bytes()
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def timeout(*_): raise TimeoutError('fixed belief qualification limit')


def main():
    protocol_path = HERE/'BELIEF_EDIT_BOUNDS_PROTOCOL.json'
    protocol = json.loads(protocol_path.read_text())
    assert protocol['schema'] == 'hepta-belief-edit-bounds-qualification-v1'
    for name, identity in protocol['sources'].items():
        assert pin(HERE/name) == identity
    output = HERE/'belief_bounds_q1'
    output.mkdir(mode=0o700, exist_ok=False)
    signal.signal(signal.SIGALRM, timeout)
    signal.signal(signal.SIGXCPU, timeout)
    signal.alarm(20)
    resource.setrlimit(resource.RLIMIT_CPU, (12, 13))
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.setpriority(os.PRIO_PROCESS, 0, 19)
    wall, cpu = time.monotonic(), time.process_time()
    result = {'schema': 'hepta-belief-edit-bounds-result-v1', 'passed': False,
              'checkpoint_reads': 0, 'worlds': 0, 'Actor_calls': 0, 'fits': 0,
              'native_calls': 0, 'protocol': pin(protocol_path),
              'scope': 'exact finite mathematical fixtures; not a machine Actor or market guarantee'}
    try:
        spec = importlib.util.spec_from_file_location('belief_bounds', HERE/'belief_edit_bounds.py')
        bound = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bound)
        assert bound.protected_counts(85, 48, 4) == {
            'belief_parameters': 4177, 'other_head_parameters': 147, 'total_parameters': 4324}
        assert F(16, 27) < F(16, 25)
        original = bound.structure([[1, 0], [2, 0]], [0, 0], [1, 2])
        permuted = bound.structure([[-2, 0], [1, 0]], [0, 0], [-2, 1])
        changed = bound.structure([[1, F(1,4)], [2, F(-1,8)]], [0,0], [1,2])
        assert original['irreducible'] and permuted['irreducible'] and changed['irreducible']
        assert original['canonical_units'] == permuted['canonical_units']
        assert original['zero_input_columns'] == permuted['zero_input_columns'] == (1,)
        assert changed['zero_input_columns'] == ()
        assert not bound.structure([[1,0], [-1,0]], [0,0], [1,2])['irreducible']
        assert not bound.structure([[0,0], [2,0]], [1,0], [1,2])['irreducible']
        assert not bound.structure([[1,0], [2,0]], [0,0], [0,2])['irreducible']
        assert not bound.structure([[1,0], [2,0], [0,1]], [0,0,0], [1,2,0])['irreducible']
        z_grid = [F(k,2) for k in range(-4,5)]
        shifts = [F(-1),F(-1,2),F(-1,8),F(-1,64),F(1,64),F(1,8),F(1,2),F(1)]
        count = 0
        for z in z_grid:
            h = tanh_interval(z)
            derivative = sub(point(1),mul(h,h))
            for t in shifts:
                after = tanh_interval(z+t)
                remainder = sub(sub(after,h),scale(derivative,t))
                assert abs_upper(remainder) <= F(2,5)*t*t
                v = [F(-2),F(-1,4),F(1),F(3)][count % 4]
                dv = [F(-1,2),F(0),F(1,2)][count % 3]
                delta = sub(scale(after,v+dv),scale(h,v))
                linear = add(scale(h,dv),scale(derivative,v*t))
                actual_remainder = sub(delta,linear)
                budget = bound.error_bound([v],[dv],[abs(t)],abs_upper(linear))
                assert abs_upper(actual_remainder) <= budget['curvature']+budget['cross']
                assert abs_upper(delta) <= budget['logit_abs_upper']
                count += 1
        assert count == 72
        counters = []
        for eps in (F(1,4),F(1,2),F(1)):
            delta = sub(tanh_interval(eps),scale(tanh_interval(eps/2),2))
            assert delta[1] < 0
            budget = bound.error_bound([1,2],[0,0],[eps,eps/2],0)
            assert abs_upper(delta) <= budget['logit_abs_upper']
            counters.append({'epsilon': str(eps), 'strictly_negative': True,
                             'linear_term': '0', 'logit_abs_upper': str(budget['logit_abs_upper'])})
        cross_witness = tanh_interval(F(1,4))
        cross_budget = bound.error_bound([0],[1],[F(1,4)],0)
        assert cross_witness[0] > 0 and cross_budget['curvature'] == 0
        assert cross_witness[1] <= cross_budget['cross'] == F(1,4)
        invalid = [lambda: bound.protected_counts(True,2,3),
                   lambda: bound.protected_counts(1,0,3),
                   lambda: bound.structure([[1],[2,3]],[0,0],[1,1]),
                   lambda: bound.structure([[1]],[0,1],[1]),
                   lambda: bound.error_bound([1],[1],[-1],0),
                   lambda: bound.error_bound([1],[1],[1],-1)]
        rejected = 0
        for f in invalid:
            try: f()
            except ValueError: rejected += 1
            else: raise AssertionError('invalid interface accepted')
        for name, identity in protocol['sources'].items(): assert pin(HERE/name) == identity
        result.update(passed=True, interval_cases=count, structural_fixtures=7,
                      tangent_counterexamples=counters, omitted_cross_term_counterexample=True,
                      invalid_cases_rejected=rejected, exact_rational_exp_tail=True,
                      source_bytes_unchanged=True, statistical_or_generalization_claim=False)
    except BaseException as e:
        result.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
    finally:
        result.update(cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall,
                      max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      resources={'cpu':list(resource.getrlimit(resource.RLIMIT_CPU)),
                                 'address_space':list(resource.getrlimit(resource.RLIMIT_AS)),
                                 'nice':os.getpriority(os.PRIO_PROCESS,0)})
        with (output/'RESULT.json').open('x') as f:
            json.dump(result,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
        signal.alarm(0)
        print(json.dumps(result,sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__': raise SystemExit(main())
