"""Exact arithmetic checks for represented-step bounds; no fitting or native calls."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time


def represented(old, delta):
    floor, remainder = divmod(256 * old + delta, 256)
    new = floor + int(remainder > 128 or (remainder == 128 and floor % 2))
    return new, 256 * (new - old)


def norm_accept(delta_squared, baseline_squared, ppm):
    return baseline_squared > 0 and delta_squared * 10**12 <= baseline_squared * ppm**2


def lower(g, eps, step, curvature):
    return sum(a*b - c*abs(b) for a,b,c in zip(g,step,eps)) - curvature*sum(b*b for b in step)/2


def main():
    if not __debug__:
        raise SystemExit('Assertions must be enabled')
    start = time.perf_counter()
    vectors = []
    for offset in range(17):
        old = [(-1 if j % 2 else 1) * (201+j+offset) for j in range(17)]
        raw = [(j-8)*128 + offset*17 for j in range(17)]
        effective = [represented(w,d)[1] for w,d in zip(old,raw)]
        assert all(abs(a-b) <= 128 for a,b in zip(raw,effective))
        direct = sum(d*d for d in effective)
        conservative = sum(d*d for d in raw) + 256*sum(abs(d) for d in raw) + 16384*len(raw)
        assert direct <= conservative
        vectors.append({'offset':offset, 'actual_squared_norm':direct, 'conservative_squared_norm':conservative})
    old, raw = 201, 128
    new, effective = represented(old,raw)
    baseline = (256*old)**2
    assert new == 202 and effective == 256
    assert norm_accept(raw**2,baseline,2500)
    assert not norm_accept(effective**2,baseline,2500)
    assert norm_accept(effective**2,baseline,5000)
    target = 256*old+94
    utility = lambda x: -(x-target)**2
    initial = utility(256*old)
    raw_gain = utility(256*old+raw)-initial
    represented_gain = utility(256*new)-initial
    assert raw_gain == 7680 and represented_gain == -17408
    maximum_step_squared = 2048*(2**33)**2+(2**36)**2
    maximum_baseline_squared = 2048*(2**32)**2+(2**35)**2
    assert maximum_step_squared < 2**78
    assert maximum_step_squared*10**12 < 2**118 < 2**128
    assert maximum_baseline_squared < 2**76
    assert maximum_baseline_squared*5000**2 < 2**101 < 2**128
    # The transfer inequality holds for scalar exact norms; no sqrt approximations.
    cases = 0
    for g in (F(-3,2),F(0),F(5,4)):
        for eps in (F(0),F(1,3)):
            for r in (F(-1,4),F(0),F(1,8)):
                for e in (F(-1,32),F(0),F(1,32)):
                    for curvature in (F(0),F(1),F(7,2)):
                        lhs = lower([g],[eps],[r+e],curvature)
                        margin = (abs(g)+eps)*abs(e)+curvature*abs(r)*abs(e)+curvature*e*e/2
                        assert lhs >= lower([g],[eps],[r],curvature)-margin
                        cases += 1
    result = {'schema':'hepta.q24.effective-step.exact-checks.v1','passed':True,
              'scope':'integer/rational checks of stated derivations; no Rust/HIA/native, training or adoption',
              'vector_norm_bound_cases':vectors, 'scalar_margin_transfer_cases':cases,
              'trust_counterexample':{'old_q24':old,'raw_delta_q32':raw,'new_q24':new,'effective_delta_q32':effective,
                 'baseline_squared_q64':baseline,'raw_global_2500ppm':True,'effective_global_2500ppm':False,
                 'effective_layer_5000ppm':True},
              'quadratic_counterexample':{'raw_gain':raw_gain,'represented_gain':represented_gain},
              'maximum_actual_step_squared_q64':maximum_step_squared,
              'maximum_actual_parent_squared_q64':maximum_baseline_squared,
              'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'wall_seconds':time.perf_counter()-start}
    output = Path(__file__).with_name('RESULT.json')
    with output.open('x') as stream:
        json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps(result,sort_keys=True))


if __name__ == '__main__':
    main()
