"""Predeclared paired bootstrap of pooled full PMFs; no fitting or world sampling."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import math
import numpy as np

LAWS = ('learned', 'independent')
PRIMARY = 'direct_anchor_occupancy_r0.0001_a0.25'
ADAM = 'adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25'


def exact_tail(pmfs, counts):
    total = sum(counts)
    mixture = defaultdict(F)
    for pmf, count in zip(pmfs, counts):
        for reward, mass in pmf.items():
            mixture[reward] += mass*F(int(count), int(total))
    assert sum(mixture.values(), F(0)) == 1
    remain, value = F(1, 20), F(0)
    for reward, mass in sorted(mixture.items()):
        take = min(remain, mass)
        value -= reward*take
        remain -= take
        if not remain:
            return value*20
    raise ArithmeticError('incomplete exact pooled PMF')


class PooledTail:
    """Recompute the mixed PMF tail at each bootstrap, allowing moving eta."""

    def __init__(self, pmfs):
        self.pmfs = pmfs
        flat = []
        for world, pmf in enumerate(pmfs):
            assert sum(pmf.values(), F(0)) == 1 and all(p >= 0 for p in pmf.values())
            flat.extend((-reward, world, mass) for reward, mass in pmf.items() if mass)
        flat.sort(key=lambda x: x[0], reverse=True)
        self.loss = np.array([float(x[0]) for x in flat])
        self.world = np.array([x[1] for x in flat], dtype=np.int32)
        self.mass = np.array([float(x[2]) for x in flat])
        assert np.all(np.isfinite(self.loss)) and np.all(self.mass > 0)
        self.mass_roundoff_L1 = max(sum(abs(F(float(m))-m) for m in pmf.values()) for pmf in pmfs)
        self.payoff_roundoff = max(abs(F(float(loss))-loss) for loss, _, _ in flat)

    def evaluate(self, counts):
        assert counts.ndim == 2 and counts.shape[1] == len(self.pmfs)
        total = counts.sum(axis=1)
        assert np.all(total == total[0]) and total[0] > 0
        mass = counts[:, self.world]*self.mass[None, :]/total[0]
        before = np.cumsum(mass, axis=1)-mass
        take = np.maximum(0, np.minimum(mass, .05-before))
        result = (take*self.loss[None, :]).sum(axis=1)*20
        assert np.all(np.abs(take.sum(axis=1)-.05) < 1e-12)
        return result


def binomial_ppf(n, probability, quantile):
    """Small-tail inverse CDF; recurrence avoids a SciPy runtime dependency."""
    assert 0 < probability < .5 and 0 < quantile < 1
    mass = math.exp(n*math.log1p(-probability))
    cumulative = mass
    if cumulative >= quantile:
        return 0
    for k in range(n):
        mass *= (n-k)/(k+1)*probability/(1-probability)
        cumulative += mass
        if cumulative >= quantile:
            return k+1
    raise ArithmeticError('binomial recurrence did not reach target')


def quantile_ranks(n, tail, endpoint_family=16, mc_family_alpha=.01):
    delta = mc_family_alpha/(2*endpoint_family)
    lower = binomial_ppf(n, tail, delta)
    upper = binomial_ppf(n, tail, 1-delta)+1
    assert 1 <= lower <= upper <= n
    return dict(lower_tail=[lower, upper], upper_tail=[n+1-upper, n+1-lower],
                one_based=True, expected_tail_count=n*tail,
                simultaneous_MC_family_alpha=mc_family_alpha,
                endpoint_family=endpoint_family)


def prepared(rows):
    n = len(rows)
    arrays, tails, labels, exact_means = [], {}, [], {}
    for law in LAWS:
        values = {arm: np.array([float(F(row['laws'][law][arm]['value'])) for row in rows])
                  for arm in (PRIMARY, ADAM, 'e6')}
        calls = {arm: np.array([float(F(row['laws'][law][arm]['calls'])) for row in rows])
                 for arm in (PRIMARY, ADAM)}
        arrays.extend((values[PRIMARY]-values['e6'], values[PRIMARY]-values[ADAM],
                       np.zeros(n), calls[PRIMARY]-calls[ADAM]))
        labels.extend(law+'/'+x for x in ('primary_minus_e6_mean', 'primary_minus_adam_mean',
                                         'primary_minus_adam_pooled_CVaR95', 'primary_minus_adam_calls'))
        for contrast, base, field in (('primary_minus_e6_mean', 'e6', 'value'),
                                     ('primary_minus_adam_mean', ADAM, 'value'),
                                     ('primary_minus_adam_calls', ADAM, 'calls')):
            differences = [F(row['laws'][law][PRIMARY][field])-F(row['laws'][law][base][field]) for row in rows]
            scale = 10**18
            lower = sum(x.numerator*scale//x.denominator for x in differences)
            upper = sum(-((-x.numerator*scale)//x.denominator) for x in differences)
            exact_means[law+'/'+contrast] = [str(F(lower, n*scale)), str(F(upper, n*scale))]
        for arm in (PRIMARY, ADAM):
            pmfs = [{F(x['payoff']): F(x['mass']) for x in row['laws'][law][arm]['pmf']}
                    for row in rows]
            tails[law, arm] = PooledTail(pmfs)
    return np.array(arrays).T, tails, labels, exact_means


def statistics(counts, arrays, tails):
    result = counts@arrays/counts.sum(axis=1)[:, None]
    for i, law in enumerate(LAWS):
        result[:, 4*i+2] = tails[law, PRIMARY].evaluate(counts)-tails[law, ADAM].evaluate(counts)
    return result


def bootstrap(rows, replicates=20000, seed=202612220901, block=32):
    assert replicates == 20000 and seed == 202612220901
    assert rows and [r['split'] for r in rows] == sorted(r['split'] for r in rows)
    n = len(rows)
    per = n//2
    assert n % 2 == 0 and sum(r['split'] == 'iid' for r in rows) == per
    assert sum(r['split'] == 'ood' for r in rows) == per
    arrays, tails, labels, exact_means = prepared(rows)
    rng = np.random.Generator(np.random.PCG64(seed))
    index_hash = hashlib.sha256()
    draws = np.empty((replicates, 8), dtype=np.float64)
    first_counts = None
    for start in range(0, replicates, block):
        count = min(block, replicates-start)
        indices = rng.integers(0, per, size=(count, 2, per), dtype=np.int32)
        indices[:, 1, :] += per
        indices = indices.reshape(count, n)
        index_hash.update(indices.astype('<i4', copy=False).tobytes(order='C'))
        counts = np.array([np.bincount(row, minlength=n) for row in indices], dtype=np.int32)
        assert np.all(counts[:, :per].sum(axis=1) == per)
        assert np.all(counts[:, per:].sum(axis=1) == per)
        if first_counts is None:
            first_counts = counts[0].copy()
        draws[start:start+count] = statistics(counts, arrays, tails)
    point_counts = np.ones((1, n), dtype=np.int32)
    point = statistics(point_counts, arrays, tails)[0]
    exact_checks = []
    for law in LAWS:
        for arm in (PRIMARY, ADAM):
            tail = tails[law, arm]
            for kind, counts in (('point', point_counts[0]), ('first_bootstrap', first_counts)):
                exact = exact_tail(tail.pmfs, counts)
                approx = float(tail.evaluate(counts[None, :])[0])
                error = abs(F(approx)-exact)
                assert error < F(1, 10**10), 'F64 pooled tail qualification tolerance'
                scale = 10**18
                lower = F(exact.numerator*scale//exact.denominator,scale)
                upper = F(-((-exact.numerator*scale)//exact.denominator),scale)
                exact_checks.append(dict(law=law, arm=arm, case=kind, error=float(error),
                                         exact_enclosure=[str(lower),str(upper)], display=approx))
    return draws, dict(labels=labels, point=point.tolist(), replicates=replicates,
        seed=seed, RNG='NumPy Generator PCG64 / integers dtype int32',
        exact_sample_mean_intervals=exact_means,
        numpy_version=np.__version__, index_stream=dict(sha256=index_hash.hexdigest(),
            bytes=replicates*n*4, format='replicate-major; IID then OOD global row index; int32 little endian'),
        exact_tail_checks=exact_checks, uncertainty_scope='approximate bootstrap; numerical checks are not a general error proof',
        conditional_world_CVaR_not_used_as_pooled_CVaR=True,
        both_laws_share_identical_resampling=True,
        pooled_PMF_entries={law+'/'+arm: len(tail.mass) for (law, arm), tail in tails.items()})


def intervals(draws, receipt, n):
    assert draws.shape == (20000, 8)
    tail = .05/(2*8)
    ranks = quantile_ranks(len(draws), tail)
    output = {}
    for column, label in enumerate(receipt['labels']):
        ordered = np.sort(draws[:, column])
        nominal = [float(ordered[math.ceil(len(draws)*q)-1]) for q in (tail, 1-tail)]
        bands = {side: [float(ordered[k-1]) for k in ranks[side]]
                 for side in ('lower_tail', 'upper_tail')}
        expanded = [bands['lower_tail'][0], bands['upper_tail'][1]]
        if label.endswith('pooled_CVaR95'):
            bounded = [-4.0, 4.0]
            method = 'deterministic range only; no claimed finite-sample CVaR interval'
        else:
            width = 12 if label.endswith('calls') else 8
            scale = 10**18
            target = (3*scale*scale+n-1)//n
            integer = math.isqrt(target)
            integer += integer*integer < target
            radius = width*F(integer, scale)
            assert radius*radius >= F(width*width*3, n)
            mean_lo, mean_hi = map(F, receipt['exact_sample_mean_intervals'][label])
            lower, upper = max(F(-width, 2), mean_lo-radius), min(F(width, 2), mean_hi+radius)
            bounded = [math.nextafter(float(lower), -math.inf), math.nextafter(float(upper), math.inf)]
            method = 'exact mean enclosures; rational upper radius with log(320)<6; Bonferroni Hoeffding'
        output[label] = dict(point=receipt['point'][column], percentile=nominal,
            percentile_MC_bands=bands, MC_expanded_approximate_interval=expanded,
            bounded_interval=bounded, bounded_method=method)
    region = {}
    for name, field in (('bootstrap_approximate', 'MC_expanded_approximate_interval'),
                        ('finite_sample_bounded', 'bounded_interval')):
        region[name] = dict(gamma_nonnegative=True, c_nonnegative=True,
            definition='intersection over both laws: mean_lower - gamma*risk_upper - c*calls_upper > 0',
            halfplanes={law: dict(
                mean_lower=output[law+'/primary_minus_adam_mean'][field][0],
                risk_upper=output[law+'/primary_minus_adam_pooled_CVaR95'][field][1],
                calls_upper=output[law+'/primary_minus_adam_calls'][field][1]) for law in LAWS},
            not_global_optimality=True, no_production_price_binding=True)
    return dict(family_alpha=.05, primary_scalar_family=8, tail_probability=tail,
                MC_order_statistic_ranks=ranks, intervals=output, NDU_regions=region,
                percentile_coverage_is_approximate=True,
                MC_band_coverage_is_conditional_on_empirical_bootstrap_distribution=True)
