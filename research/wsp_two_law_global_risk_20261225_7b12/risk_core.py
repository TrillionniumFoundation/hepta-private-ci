"""Exact finite-catalogue two-law mean/CVaR/call-cost optimization.

No model execution, fitting, graph expansion, gradients or random sampling.
The supplied catalogue contains frozen, complete (reward, total_calls) PMFs.
"""
from fractions import Fraction as F
from math import gcd, isqrt, lcm


def need(condition, message):
    if not condition:
        raise ValueError(message)


def count(stats, name, amount=1):
    stats[name] = stats.get(name, 0) + amount


def checked_catalog(catalog, alpha, gamma, cost):
    need(all(type(x) is F for x in (alpha, gamma, cost)), 'exact rational risk parameters')
    need(0 < alpha < 1 and gamma > 0 and cost >= 0, 'risk parameter domain')
    need(type(catalog) is list and 1 <= len(catalog) <= 8, 'one to eight controllers')
    clean = []
    for laws in catalog:
        need(len(laws) == 2, 'exactly two component laws')
        pair = []
        for pmf in laws:
            need(type(pmf) is dict and 1 <= len(pmf) <= 128, 'bounded complete joint PMF')
            copied = {}
            for (reward, calls), probability in pmf.items():
                need(type(reward) is F and type(probability) is F, 'exact rational PMF')
                need(type(calls) is int and calls >= 0 and probability > 0, 'PMF atom domain')
                need(max(reward.numerator.bit_length(), reward.denominator.bit_length(),
                         probability.numerator.bit_length(), probability.denominator.bit_length()) <= 65536,
                     'input rational size')
                copied[(reward, calls)] = probability
            need(sum(copied.values(), F()) == 1, 'complete unit probability')
            pair.append(copied)
        clean.append(pair)
    knots = sorted({-reward for laws in clean for pmf in laws for reward, _ in pmf})
    need(len(knots) <= 128, 'global loss support bound')
    return clean, knots


def affine(pmf, eta, alpha, gamma, cost):
    """The affine branch containing eta; both adjacent branches agree at knots."""
    lam = gamma / (1 - alpha)
    mean = sum((reward - cost*calls)*p for (reward, calls), p in pmf.items())
    tail_mass = sum((p for (reward, _), p in pmf.items() if -reward > eta), F())
    tail_loss = sum((-reward*p for (reward, _), p in pmf.items() if -reward > eta), F())
    return mean - lam*tail_loss, -gamma + lam*tail_mass


def value(line, eta):
    return line[0] + line[1]*eta


def lines(catalog, eta, alpha, gamma, cost):
    return [[affine(pmf, eta, alpha, gamma, cost) for pmf in laws] for laws in catalog]


def vector_lp(vectors, stats):
    """Maximize the smaller coordinate over the convex hull; exact support <=2."""
    count(stats, 'fixed_eta_LPs')
    size = len(vectors)
    best = None
    for index, vector in enumerate(vectors):
        weights = tuple(F(int(k == index)) for k in range(size))
        candidate = {'value': min(vector), 'weights': weights, 'support': (index,)}
        if best is None or candidate['value'] > best['value']:
            best = candidate
    for i in range(size):
        for j in range(i + 1, size):
            di, dj = vectors[i][0] - vectors[i][1], vectors[j][0] - vectors[j][1]
            if di*dj < 0:
                q = -dj / (di - dj)
                weights = tuple(q if k == i else 1-q if k == j else F() for k in range(size))
                a = q*vectors[i][0] + (1-q)*vectors[j][0]
                b = q*vectors[i][1] + (1-q)*vectors[j][1]
                need(a == b and 0 < q < 1, 'exact balanced pair')
                candidate = {'value': a, 'weights': weights, 'support': (i, j)}
                if candidate['value'] > best['value']:
                    best = candidate
    return best


def mixed_pmf(catalog, weights, law):
    out = {}
    need(len(weights) == len(catalog) and sum(weights, F()) == 1 and min(weights) >= 0,
         'root lottery probability domain')
    for laws, weight in zip(catalog, weights):
        if weight:
            for atom, p in laws[law].items():
                out[atom] = out.get(atom, F()) + weight*p
    return out


def tail_metrics(pmf, alpha, gamma, cost, stats):
    """Independent CVaR implementation by filling the worst 1-alpha mass."""
    count(stats, 'exact_tail_CVaR_evaluations')
    need(sum(pmf.values(), F()) == 1, 'complete mixed PMF')
    remain, loss_sum = 1-alpha, F()
    for (reward, _), probability in sorted(pmf.items(), key=lambda item: -item[0][0], reverse=True):
        take = min(remain, probability)
        loss_sum -= reward*take
        remain -= take
        if remain == 0:
            break
    need(remain == 0, 'complete upper tail')
    mean = sum(reward*p for (reward, _), p in pmf.items())
    calls = sum(F(n)*p for (_, n), p in pmf.items())
    cvar = loss_sum / (1-alpha)
    return {'mean': mean, 'calls': calls, 'CVaR': cvar, 'J': mean-gamma*cvar-cost*calls}


def fixed_policy_worst_prior(catalog, weights, knots, alpha, gamma, cost, stats):
    """Exact primal eta and dual theta witnesses for one fixed complete policy."""
    count(stats, 'fixed_policy_worst_prior_solves')
    pmfs = [mixed_pmf(catalog, weights, law) for law in range(2)]
    points = set(knots)
    for lo, hi in zip(knots, knots[1:]):
        pair = [affine(pmf, (lo+hi)/2, alpha, gamma, cost) for pmf in pmfs]
        intercept, slope = pair[0][0]-pair[1][0], pair[0][1]-pair[1][1]
        if slope:
            eta = -intercept/slope
            if lo < eta < hi:
                points.add(eta)
    best = None
    for eta in sorted(points):
        pair = [value(affine(pmf, eta, alpha, gamma, cost), eta) for pmf in pmfs]
        candidate = {'eta': eta, 'value': min(pair), 'component_values': pair}
        if best is None or candidate['value'] > best['value']:
            best = candidate
    low, high = F(), F(1)
    inequalities = []
    for eta in knots:
        a, b = [value(affine(pmf, eta, alpha, gamma, cost), eta) for pmf in pmfs]
        slope = a-b
        if slope > 0:
            high = min(high, (best['value']-b)/slope)
        elif slope < 0:
            low = max(low, (best['value']-b)/slope)
        else:
            need(b <= best['value'], 'constant dual constraint')
        inequalities.append((eta, a, b))
    need(0 <= low <= high <= 1, 'nonempty worst-prior dual interval')
    theta = (low+high)/2
    need(max(theta*a+(1-theta)*b for _, a, b in inequalities) == best['value'],
         'exact eta/theta dual equality')
    combined = {}
    for pmf, weight in zip(pmfs, (theta, 1-theta)):
        if weight:
            for atom, probability in pmf.items():
                combined[atom] = combined.get(atom, F())+weight*probability
    metrics = tail_metrics(combined, alpha, gamma, cost, stats)
    need(metrics['J'] == best['value'], 'direct mixed PMF risk equals dual value')
    return {**best, 'theta_interval': (low, high), 'theta': theta, 'metrics': metrics,
            'dual_loss_knot_inequalities': len(inequalities),
            'complete_PMF_risk_identity': True}


def add_interval(a, b):
    return a[0]+b[0], a[1]+b[1]


def multiply_interval(a, b):
    products = [x*y for x in a for y in b]
    return min(products), max(products)


def polynomial_interval(coefficients, interval):
    answer = (F(), F())
    for coefficient in reversed(coefficients):
        answer = add_interval(multiply_interval(answer, interval), (coefficient, coefficient))
    return answer


def rational_interval(numerator, denominator, interval):
    n = polynomial_interval(numerator, interval)
    d = polynomial_interval(denominator, interval)
    need(d[1] < 0 or d[0] > 0, 'branch denominator must be separated from zero')
    quotients = [x/y for x in n for y in d]
    return min(quotients), max(quotients)


def real_roots(coefficients):
    """Return exact rational roots or normalized (-B +/- sqrt(D))/(2A) data."""
    c, b, a = coefficients
    if a == 0:
        return [] if b == 0 else [{'rational': -c/b}]
    denominator = lcm(a.denominator, b.denominator, c.denominator)
    aa, bb, cc = [int(x*denominator) for x in (a, b, c)]
    divisor = gcd(gcd(abs(aa), abs(bb)), abs(cc))
    aa, bb, cc = aa//divisor, bb//divisor, cc//divisor
    if aa < 0:
        aa, bb, cc = -aa, -bb, -cc
    discriminant = bb*bb-4*aa*cc
    if discriminant < 0:
        return []
    floor = isqrt(discriminant)
    if floor*floor == discriminant:
        return [{'rational': q} for q in sorted({F(-bb-floor, 2*aa), F(-bb+floor, 2*aa)})]
    return [{'A': aa, 'B': bb, 'D': discriminant, 'sign': sign} for sign in (-1, 1)]


def root_interval(root, bits):
    if 'rational' in root:
        return root['rational'], root['rational']
    scale = 1 << bits
    low = isqrt(root['D'] << (2*bits))
    need(low*low <= root['D']*scale*scale < (low+1)*(low+1), 'integer sqrt enclosure')
    a, b = F(low, scale), F(low+1, scale)
    if root['sign'] < 0:
        a, b = -b, -a
    return ((-root['B']+a)/(2*root['A']), (-root['B']+b)/(2*root['A']))


def multiply_lines(a, b):
    return [a[0]*b[0], a[0]*b[1]+a[1]*b[0], a[1]*b[1]]


def solve(catalog, *, alpha=F(19,20), gamma=F(1,4), cost=F(1,100), tolerance=F(1,10**18)):
    """Global value interval plus rational controller/eta and exact worst-prior witness."""
    catalog, knots = checked_catalog(catalog, alpha, gamma, cost)
    need(type(tolerance) is F and tolerance > 0, 'positive exact tolerance')
    stats = {}
    all_same = all(laws == catalog[0] for laws in catalog)
    if all_same:
        weights = tuple(F(int(k == 0)) for k in range(len(catalog)))
        worst = fixed_policy_worst_prior(catalog, weights, knots, alpha, gamma, cost, stats)
        return {'lower': worst['value'], 'upper': worst['value'], 'gap': F(), 'weights': weights,
                'worst_prior': worst, 'distribution_degeneracy_proved': True,
                'root_lottery_search_skipped': True, 'stats': stats}
    candidates, seen = [], set()
    def at(eta):
        if eta in seen:
            return
        seen.add(eta)
        v = [[value(line, eta) for line in pair] for pair in lines(catalog, eta, alpha, gamma, cost)]
        solved = vector_lp(v, stats)
        candidates.append({'kind': 'rational', 'eta': eta, 'upper': solved['value'],
                           'lower': solved['value'], 'weights': solved['weights']})
        need(len(candidates) <= 20000, 'candidate-count budget')
    for knot in knots:
        at(knot)
    for left, right in zip(knots, knots[1:]):
        entries = lines(catalog, (left+right)/2, alpha, gamma, cost)
        differences = [(pair[0][0]-pair[1][0], pair[0][1]-pair[1][1]) for pair in entries]
        partition = {left, right}
        for intercept, slope in differences:
            if slope:
                point = -intercept/slope
                if left < point < right:
                    partition.add(point)
                    at(point)
        ordered = sorted(partition)
        for lo, hi in zip(ordered, ordered[1:]):
            mid = (lo+hi)/2
            for i in range(len(catalog)):
                for j in range(i+1, len(catalog)):
                    if value(differences[i], mid)*value(differences[j], mid) >= 0:
                        continue
                    count(stats, 'admissible_mixed_cells')
                    first = multiply_lines(entries[i][0], entries[j][1])
                    second = multiply_lines(entries[j][0], entries[i][1])
                    numerator = [a-b for a, b in zip(first, second)]
                    denominator = [a-b for a, b in zip(differences[i], differences[j])]
                    n0, n1, n2 = numerator
                    d0, d1 = denominator
                    derivative = [n1*d0-n0*d1, 2*n2*d0, n2*d1]
                    for root in real_roots(derivative):
                        count(stats, 'stationary_roots_considered')
                        if 'rational' in root:
                            if lo < root['rational'] < hi:
                                at(root['rational'])
                            continue
                        finished = False
                        for bits in (64, 128, 256, 512, 1024, 2048):
                            interval = root_interval(root, bits)
                            if interval[1] <= lo or interval[0] >= hi:
                                finished = True
                                break
                            if not (lo < interval[0] <= interval[1] < hi):
                                continue
                            den = polynomial_interval(denominator, interval)
                            if den[0] <= 0 <= den[1]:
                                continue
                            bound = rational_interval(numerator, denominator, interval)
                            eta = sum(interval, F())/2
                            vectors = [[value(line, eta) for line in pair] for pair in entries]
                            witness = vector_lp(vectors, stats)
                            if bound[1]-witness['value'] <= tolerance:
                                candidates.append({'kind': 'quadratic_root', 'root': root,
                                    'root_interval': interval, 'bits': bits, 'branch': (i,j),
                                    'eta': eta, 'upper': max(bound[1], witness['value']), 'lower': witness['value'],
                                    'weights': witness['weights']})
                                need(len(candidates) <= 20000, 'candidate-count budget')
                                finished = True
                                break
                        need(finished, 'unresolved root within frozen precision budget')
    best = max(candidates, key=lambda item: item['lower'])
    upper = max(item['upper'] for item in candidates)
    worst = fixed_policy_worst_prior(catalog, best['weights'], knots, alpha, gamma, cost, stats)
    lower = worst['value']
    need(upper >= lower >= best['lower'], 'global interval and feasible witness consistency')
    need(upper-lower <= tolerance, 'global gap bound')
    return {'lower': lower, 'upper': upper, 'gap': upper-lower, 'weights': best['weights'],
            'worst_prior': worst, 'distribution_degeneracy_proved': False,
            'root_lottery_search_skipped': False, 'candidates': candidates,
            'loss_knots': knots, 'stats': stats}


def quantize_two_support(catalog, result, *, bits=48, alpha=F(19,20), gamma=F(1,4), cost=F(1,100)):
    """RNE grid probability; exact risk recheck and a uniform analytic loss bound."""
    catalog, knots = checked_catalog(catalog, alpha, gamma, cost)
    need(bits == 48, 'fixed Q48 implementation profile')
    weights = result['weights']
    support = [k for k, weight in enumerate(weights) if weight]
    need(1 <= len(support) <= 2, 'two-controller support')
    if len(support) == 1:
        return {'weights': weights, 'probability_error': F(), 'uniform_J_error_bound': F(),
                'risk_receipt_reused': True, 'worst_prior': result['worst_prior']}
    i, j = support
    scaled = weights[i]*(1 << bits)
    word, remainder = divmod(scaled.numerator, scaled.denominator)
    if 2*remainder > scaled.denominator or (2*remainder == scaled.denominator and word % 2):
        word += 1
    q = F(word, 1 << bits)
    rounded = tuple(q if k == i else 1-q if k == j else F() for k in range(len(weights)))
    rewards = [r for laws in catalog for pmf in laws for r, _ in pmf]
    calls = [n for laws in catalog for pmf in laws for _, n in pmf]
    error = abs(q-weights[i])
    bound = error*((1+gamma/(1-alpha))*(max(rewards)-min(rewards))+cost*(max(calls)-min(calls)))
    stats = {}
    worst = fixed_policy_worst_prior(catalog, rounded, knots, alpha, gamma, cost, stats)
    need(worst['value'] >= result['lower']-bound, 'Q48 uniform risk bound')
    return {'weights': rounded, 'probability_word': word, 'probability_error': error,
            'uniform_J_error_bound': bound, 'worst_prior': worst, 'stats': stats,
            'risk_receipt_reused': False, 'new_random_draws': 0, 'new_native_calls': 0}
