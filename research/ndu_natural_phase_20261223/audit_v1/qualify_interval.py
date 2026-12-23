"""Synthetic standard-library checks against a separate 120-digit Decimal oracle."""
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time

import audit_interval as core


def decimal_value(value):
    return D(value.numerator)/D(value.denominator)


def atom_law(kind):
    rows = []
    for context in range(8):
        for leaf in range(73):
            count = 14 + (leaf < 2)
            if kind == 'zero':
                reward = 0
            elif kind == 'constant':
                reward = -(1 << 30)
            elif kind == 'endpoints':
                reward = (1 if (context+leaf) % 2 else -1)*(1 << 32)
            elif kind == 'dyadic_grid':
                reward = (((context*73+leaf)*37) % 33-16)*(1 << 28)
            else:
                raise ValueError('Unrecognized synthetic case')
            rows.append(dict(count=count, reward_q32_raw=reward,
                             continuation_f64_bits='0000000000000000'))
    return rows


def main():
    started = time.monotonic()
    rows = []
    with localcontext() as context:
        context.prec = 120
        for x in (F(0), F(1, 17), F(1, 2), F(1), F(31, 17), F(2)):
            lo, hi = core.exp_negative(x)
            value = F((-decimal_value(x)).exp())
            assert F(lo, core.GRID) <= value <= F(hi, core.GRID)
            rows.append(dict(case='exp_'+str(x), passed=True))
        for x in (F(1, 8), F(2, 7), F(1, 2), F(7, 8), F(1)):
            lo, hi = core.negative_log(x)
            value = F(-decimal_value(x).ln())
            assert lo <= value <= hi
            rows.append(dict(case='negative_log_'+str(x), passed=True))
        for kind in ('zero', 'constant', 'endpoints', 'dyadic_grid'):
            atoms = atom_law(kind)
            result = core.enclosure(atoms)
            moment = sum(D(a['count'])*(-D(a['reward_q32_raw'])/D(1 << 32)).exp()
                         for a in atoms)/D(8192)
            value = F(-moment.ln())
            if kind in ('zero', 'constant'):
                assert result['lower'] == result['upper'] == F(atoms[0]['reward_q32_raw'], 1 << 32)
                assert abs(value-result['lower']) < F(1, 10**110)
            else:
                assert result['lower'] <= value <= result['upper']
            rows.append(dict(case='law_'+kind, passed=True,
                             enclosure_width=core.pair(result['upper']-result['lower'])))
    bad = atom_law('zero'); bad[0]['count'] = 0
    try:
        core.enclosure(bad)
    except ValueError:
        rows.append(dict(case='zero_mass_rejected', passed=True))
    else:
        raise AssertionError('Invalid zero atom mass accepted')
    root = Path(__file__).resolve().parent
    files = {name: dict(bytes=len((root/name).read_bytes()),
                       sha256=hashlib.sha256((root/name).read_bytes()).hexdigest())
             for name in ('audit_interval.py', 'qualify_interval.py', 'INTERVAL_DERIVATION_ZH.md')}
    report = dict(schema='natural-phase-independent-interval-synthetic-qualification-v1',
        passed=True, checks=len(rows), results=rows, sources=files,
        elapsed_seconds=time.monotonic()-started,
        reference='120-digit Decimal exp/ln; synthetic inputs only',
        natural_bank_read=False, producer_interval_imported=False,
        Torch_imported=False, model_training=False,
        scope='Finite functional checks accompany the rational derivation; no natural empirical outcome was read.')
    destination = root/'INTERVAL_SYNTHETIC_QUALIFICATION.json'
    with destination.open('x') as handle:
        json.dump(report, handle, indent=2, sort_keys=True)
        handle.write('\n')
    print(json.dumps({k: report[k] for k in ('passed', 'checks', 'elapsed_seconds')}))


if __name__ == '__main__':
    main()
