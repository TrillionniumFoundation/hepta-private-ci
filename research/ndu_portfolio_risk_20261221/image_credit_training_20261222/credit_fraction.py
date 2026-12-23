"""Independent rational finite-kernel checks; no Torch, model, or data import."""
from fractions import Fraction as F
from itertools import product


class Dual:
    def __init__(self, value, derivative=0):
        self.v, self.d = F(value), F(derivative)

    def __add__(self, other):
        other = lift(other)
        return Dual(self.v+other.v, self.d+other.d)

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.v, -self.d)

    def __sub__(self, other):
        return self+-lift(other)

    def __rsub__(self, other):
        return lift(other)+-self

    def __mul__(self, other):
        other = lift(other)
        return Dual(self.v*other.v, self.d*other.v+self.v*other.d)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = lift(other)
        return Dual(self.v/other.v, (self.d*other.v-self.v*other.d)/other.v**2)


def lift(value):
    return value if isinstance(value, Dual) else Dual(value)


def enumerate_cells(probability, size):
    """Reference scans every midpoint rather than applying a boundary formula."""
    cdf, running = [], F(0)
    for p in probability:
        running += p
        cdf.append(running)
    counts = [0]*len(probability)
    for cell in range(size):
        u = F(2*cell+1, 2*size)
        chosen = sum(u >= boundary for boundary in cdf)
        counts[chosen] += 1
    return tuple(F(value, size) for value in counts)


def endpoint_counts(probability, size):
    cdf, running = [0], F(0)
    for p in probability:
        running += p
        bound = size*running-F(1, 2)
        cdf.append(min(size, max(0, -(-bound.numerator//bound.denominator))))
    return tuple(F(hi-lo, size) for lo, hi in zip(cdf, cdf[1:]))


def kernel(theta, cost_scale):
    """Shared theta enters prefix, both suffix kernels, and continuous quality."""
    t = Dual(theta, 1)
    prefix = (1+t)/3
    p = (1-t, t)
    action = ((1-(1+t)/2, (1+t)/2), (1-t/2, t/2))
    cost = (F(cost_scale, 10), F(cost_scale, 5))
    quality = ((1+t)/2, (1+2*t)/3)
    rewards = tuple(tuple(quality[a]-cost[a] if j else Dual(-cost[a])
                          for a in range(2)) for j in range(2))
    direct = t-F(cost_scale, 20)
    atoms = [(None, None, 1-prefix, direct)]
    atoms += [(j, a, prefix*p[j]*action[j][a], rewards[j][a]) for j, a in product(range(2), repeat=2)]
    return prefix, p, action, cost, rewards, atoms


def compare_kernel(theta, cost_scale, grid_size=None):
    prefix, p, action, cost, rewards, atoms = kernel(theta, cost_scale)
    critic = F(1, 7)
    original = [r.d+(r.v-critic)*prob.d/prob.v for _, _, prob, r in atoms]
    if grid_size is None:
        masses = tuple(prob.v for _, _, prob, _ in atoms)
        c = p[1]*sum((action[1][a]*(rewards[1][a]+cost[a]) for a in range(2)), Dual(0))
        additions = c.d+c.v*prefix.d/prefix.v
    else:
        root = enumerate_cells((1-prefix.v, prefix.v), grid_size)
        token = enumerate_cells(tuple(x.v for x in p), grid_size)
        moves = tuple(enumerate_cells(tuple(x.v for x in row), grid_size) for row in action)
        masses = (root[0],)+tuple(root[1]*token[j]*moves[j][a] for j, a in product(range(2), repeat=2))
        additions = sum(token[1]*moves[1][a]*(rewards[1][a].d
            +(rewards[1][a].v+cost[a])*(prefix.d/prefix.v+p[1].d/p[1].v
                                       +action[1][a].d/action[1][a].v)) for a in range(2))
    residual = [original[0]]
    residual += [(-cost[a]-critic)*prob.d/prob.v+additions for j, a, prob, _ in atoms[1:]]
    mean = sum(m*g for m, g in zip(masses, original))
    changed = sum(m*g for m, g in zip(masses, residual))
    closed = ((1-prefix)*atoms[0][3]+prefix*p[1]*sum(
        (action[1][a]*rewards[1][a] for a in range(2)), Dual(0))
        +prefix*p[0]*sum((action[0][a]*rewards[0][a] for a in range(2)), Dual(0)))
    return dict(theta=theta, cost_scale=cost_scale, grid_size=grid_size, masses=masses,
                original=original, residual=residual, mean=mean, changed=changed,
                closed_derivative=closed.d,
                score_mean=sum(prob.v*prob.d/prob.v for _, _, prob, _ in atoms))


def run(records=None, checks=None):
    records = [] if records is None else records
    checks = [] if checks is None else checks
    def check(name, condition):
        checks.append(dict(name=name, passed=bool(condition)))
        if not condition:
            raise AssertionError(name)
    distributions = [(x, 1-x) for x in (F(0), F(1, 4), F(1, 3), F(1, 2), F(3, 4), F(1))]
    distributions += [(F(1, 4), F(1, 2), F(1, 4)), (F(0), F(1), F(0)), (F(1, 3),)*3]
    for index, (probability, size) in enumerate(product(distributions, (2, 4, 8))):
        first, second = enumerate_cells(probability, size), endpoint_counts(probability, size)
        records.append(dict(kind='grid', probability=probability, grid=size, mass=first))
        check(f'grid/{index}/two_algorithms', first == second)
        check(f'grid/{index}/mass', sum(first) == 1)
        check(f'grid/{index}/illegal', all(q == 0 for p, q in zip(probability, first) if p == 0))
    for index, (theta, cost_scale, size) in enumerate(product((F(1, 3), F(1, 2), F(2, 3)), (0, 1), (None, 2, 4, 8))):
        row = compare_kernel(theta, cost_scale, size)
        row['kind'] = 'kernel'
        records.append(row)
        check(f'kernel/{index}/mass', sum(row['masses']) == 1)
        check(f'kernel/{index}/residual_mean', row['changed'] == row['mean'])
        if size is None:
            check(f'kernel/{index}/score_mean', row['score_mean'] == 0)
            check(f'kernel/{index}/closed_derivative', row['mean'] == row['closed_derivative'])
    mean, variance = F(1, 32)*2, F(1, 32)*4-F(1, 16)**2
    naive = 2*F(1, 4)*(F(1, 4)*F(1, 8)+F(3, 4)*F(3, 4))
    check('counter/image_mean', mean == F(1, 16))
    check('counter/image_variance', variance == F(31, 256))
    check('counter/naive_route_substitution', naive == F(19, 64) and naive != mean)
    q = enumerate_cells((F(1, 3), F(2, 3)), 2)[0]
    check('counter/grid_p_score_bias', q*3 == F(3, 2) and F(1, 3)*3 == 1)
    records.append(dict(kind='counterexamples', image_mean=mean, image_variance=variance,
                        image_rb_variance=F(0), naive_image_mean=naive,
                        original_grid_score_mean=q*3, ideal_score_mean=F(1)))
    check('plan/records', len(records) == 52)
    check('plan/checks', len(checks)+1 == 147)
    return dict(records=records, checks=checks, passed=True)
