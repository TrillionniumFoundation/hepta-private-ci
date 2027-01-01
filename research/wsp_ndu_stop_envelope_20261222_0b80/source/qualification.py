"""Independent breakpoint/corner reference; no PMF, neural model, or optimizer."""
from fractions import Fraction as F
from itertools import product
from envelope import Line, contains, region, rational, c_stop_witness


def exact(name, mu, risk):
    return Line(name, F(mu), F(mu), F(risk), F(risk))


def points(lines, extra=()):
    breaks = {F(0), *extra}
    for i in lines:
        for j in lines:
            if i.risk_low != j.risk_low:
                k = (i.mean_low-j.mean_low)/(i.risk_low-j.risk_low)
                if k >= 0:
                    breaks.add(k)
    ordered = sorted(breaks)
    return sorted(breaks | {(a+b)/2 for a, b in zip(ordered, ordered[1:])} |
                  {ordered[-1]+1})


def winners(lines, k):
    values = [x.mean_low-k*x.risk_low for x in lines]
    return {i for i, value in enumerate(values) if value == max(values)}


def qualify():
    stop = exact('STOP', 0, 0)
    exact_families = memberships = dominance_checks = 0
    for a, ar, b, br in product(range(-2, 3), repeat=4):
        lines = [exact('a', a, ar), exact('b', b, br), stop]
        regs = [(region(lines, i, True), region(lines, i, False)) for i in range(3)]
        witness = c_stop_witness(lines[0], lines[1])
        for k in points(lines):
            actual = winners(lines, k)
            for i, (outer, inner) in enumerate(regs):
                assert contains(outer, k) == (i in actual) == contains(inner, k)
                memberships += 1
            if witness['proved']:
                gap = max(lines[1].bounds(k)[0], F(0))-lines[0].bounds(k)[1]
                assert gap >= 0
                if witness['strict_everywhere']:
                    assert gap > 0
                dominance_checks += 1
        exact_families += 1
    specs = [
        ((-1, 2, -2, 1), (-2, 1, -1, 2)),
        ((0, 1, 0, 1), (1, 2, 1, 2)),
        ((-2, -1, 0, 1), (0, 1, -2, -1)),
        ((1, 3, 1, 4), (2, 4, 2, 5)),
    ]
    corner_families = corner_checks = 0
    for spec in specs:
        uncertain = [Line(name, *map(F, v)) for name, v in zip(('a', 'b'), spec)] + [stop]
        regs = [(region(uncertain, i, True), region(uncertain, i, False)) for i in range(3)]
        extra = []
        for pair in regs:
            for r in pair:
                if not r['empty']:
                    extra.extend(F(r[e]) for e in ('lower', 'upper') if r[e] is not None)
        for choices in product((0, 1), repeat=4):
            lines = [exact(name, v[choices[2*i]], v[2+choices[2*i+1]])
                     for i, (name, v) in enumerate(zip(('a', 'b'), spec))] + [stop]
            for k in points(lines, extra):
                actual = winners(lines, k)
                for i, (outer, inner) in enumerate(regs):
                    assert i not in actual or contains(outer, k)
                    assert not contains(inner, k) or i in actual
                    corner_checks += 1
            corner_families += 1
    bad = [lambda: rational('2/4'), lambda: rational('inf'), lambda: rational(1),
           lambda: rational('1/0'), lambda: rational(str(2**4097)),
           lambda: Line('x', F(1), F(0), F(0), F(1)),
           lambda: Line('x', F(0), F(1), F(1), F(0)),
           lambda: region([], 0, True), lambda: region([stop, stop], 0, True),
           lambda: stop.bounds(F(-1))]
    for fn in bad:
        try:
            fn()
        except ValueError:
            pass
        else:
            raise AssertionError('BAD_INPUT_ACCEPTED')
    assert exact_families == 625 and corner_families == 64
    return {'exact_families': exact_families, 'exact_region_membership_checks': memberships,
            'dominance_checks': dominance_checks, 'interval_families': len(specs),
            'corner_families': corner_families, 'corner_membership_checks': corner_checks,
            'bad_inputs_rejected': len(bad), 'independent_reference': 'direct utilities at all breakpoints and open cells',
            'all_passed': True}
