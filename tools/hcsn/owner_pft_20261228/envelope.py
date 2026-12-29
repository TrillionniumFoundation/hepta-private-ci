"""Conditional, deterministic Q24 readout bound, independent of all owner outcomes."""
import json
from fractions import Fraction
from field import UNIT, SIZES, digest, need, numbers, parent, read, solve


def quant(blob):
    return [round(z*UNIT) for z in numbers(blob)]


def divided(x):
    return (1 if x>=0 else -1)*(abs(x)//UNIT)


def envelope(size, s, limit):
    # |h_i| <= limit*UNIT for integer Q24 coordinates.
    old = parent(SIZES[size])
    row = solve(old, s)[0]
    w, z = quant(old), quant(row)
    p = Fraction(s+1,6)
    coeff = [2*v-u for u,v in zip(w[:-1],z[:-1])]
    need(max(map(abs,coeff)) <= 1, 'unexpected rounding gap')
    intercept = z[-1]-Fraction(w[-1],2)-p*UNIT/2
    error0 = abs(intercept)+Fraction(sum(map(abs,coeff))*limit,2)
    # The exact signed corner attains error0 without division error.
    hidden = [(1 if c>=0 else -1)*(1 if intercept>=0 else -1)*limit*UNIT for c in coeff]
    def pred(q):
        need(UNIT*(limit*sum(map(abs,q[:-1]))+abs(q[-1])) < 2**63, 'i64 extension')
        return divided(sum(a*b for a,b in zip(hidden,q[:-1]))+q[-1]*UNIT)
    direct = pred(z)
    readonly = Fraction(pred(w),2)+p*UNIT/2
    need(abs(direct-readonly)==error0, 'wrong corner')
    bound = (error0+Fraction(3,2))/UNIT
    return dict(size=size,successes=s,patch=digest(row),hidden_abs_bound=limit,
                odd_weights=sum(map(abs,coeff)),bias_gap_q24=str(intercept),
                corner_abs_error_q24=str(error0),output_bound_exclusive=float(bound),
                brier_and_root_bound_exclusive=float(2*bound))


def replay():
    from consume import REPORT, INDEX
    cases = [json.loads(x) for x in read(REPORT/'CANDIDATES.jsonl',INDEX).splitlines()]
    report = []
    for case in cases:
        for limit in [1,8]:
            result = envelope(case['size'],case['successes'],limit)
            need(result['patch']==case['patch'], 'unknown candidate')
            report.append(result)
    return report


if __name__ == '__main__':
    print(json.dumps(replay(),indent=2))
