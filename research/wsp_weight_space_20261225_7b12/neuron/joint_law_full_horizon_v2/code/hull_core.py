"""Exact two-law value envelopes; shared actions, no hidden-law oracle."""
from fractions import Fraction as F

MAX_BITS = 65536
MAX_LINES = 128
MAX_CANDIDATES = 4096
MAX_CHECKED_SCALARS = 2000000


class Algebra:
    def __init__(self, counts):
        self.counts = counts

    def checked(self, value):
        assert type(value) is F
        assert max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= MAX_BITS
        self.counts['checked_Fraction_results'] += 1
        assert self.counts['checked_Fraction_results'] <= MAX_CHECKED_SCALARS
        return value

    def add(self, left, right):
        self.counts['explicit_Fraction_additions'] += 1
        return self.checked(left + right)

    def mul(self, left, right):
        self.counts['explicit_Fraction_multiplications'] += 1
        return self.checked(left * right)

    def at(self, vector, theta):
        return self.add(vector[1], self.mul(theta, self.add(vector[0], -vector[1])))

    def upper(self, vectors):
        assert 1 <= len(vectors) <= MAX_CANDIDATES
        self.counts['upper_envelope_calls'] += 1
        self.counts['upper_input_vectors'] += len(vectors)
        distinct = sorted(set(tuple(self.checked(x) for x in row) for row in vectors))
        assert all(len(row) == 2 for row in distinct)
        # Same slope: only the largest intercept matters for value, not action ties.
        by_slope = {}
        for vector in distinct:
            slope = self.add(vector[0], -vector[1])
            if slope not in by_slope or vector[1] > by_slope[slope][1]:
                by_slope[slope] = vector
        hull = []
        starts = []
        slopes = []
        for slope, vector in sorted(by_slope.items()):
            crossing = None
            while hull:
                crossing = self.checked((hull[-1][1] - vector[1]) / (slope - slopes[-1]))
                self.counts['hull_line_intersections'] += 1
                if len(hull) > 1 and crossing <= starts[-1]:
                    hull.pop(); starts.pop(); slopes.pop()
                else:
                    break
            hull.append(vector); slopes.append(slope); starts.append(crossing)
        retained = []
        for i, vector in enumerate(hull):
            left = F(0) if starts[i] is None else max(F(0), starts[i])
            right = F(1) if i + 1 == len(hull) else min(F(1), starts[i + 1])
            if left < right:
                retained.append(vector)
        assert 1 <= len(retained) <= MAX_LINES
        cuts = [F(0)]
        for before, after in zip(retained, retained[1:]):
            crossing = self.checked((before[1] - after[1]) /
                ((after[0] - after[1]) - (before[0] - before[1])))
            assert cuts[-1] < crossing < 1
            cuts.append(crossing)
        cuts.append(F(1))
        self.counts['upper_retained_vectors'] += len(retained)
        return {'vectors': tuple(retained), 'cuts': tuple(cuts)}

    def value(self, hull, theta):
        assert type(theta) is F and 0 <= theta <= 1
        self.counts['envelope_value_queries'] += 1
        return max(self.at(vector, theta) for vector in hull['vectors'])

    def active(self, hull, theta):
        values = [self.at(vector, theta) for vector in hull['vectors']]
        return hull['vectors'][max(range(len(values)), key=lambda i: values[i])]

    def certificate(self, hull, original):
        """Membership plus exact endpoint inequalities proves equality on all theta."""
        assert 1 <= len(original) <= MAX_CANDIDATES
        originals = set(original)
        assert all(vector in originals for vector in hull['vectors'])
        assert len(hull['cuts']) == len(hull['vectors']) + 1
        assert hull['cuts'][0] == 0 and hull['cuts'][-1] == 1
        inequalities = 0
        for index, active in enumerate(hull['vectors']):
            low, high = hull['cuts'][index:index + 2]
            assert low < high
            for vector in originals:
                for theta in (low, high):
                    assert self.at(vector, theta) <= self.at(active, theta)
                    inequalities += 1
        self.counts['all_theta_certificate_inequalities'] += inequalities
        return {'original_vectors': len(originals), 'retained_vectors': len(hull['vectors']),
                'endpoint_inequalities': inequalities, 'membership': True, 'all_theta': True}


def utility(reward, eta):
    return reward - 5 * max(-reward - eta, F(0))


class Compiler:
    def __init__(self, laws, eta, call_cost, counts, completed_node=None):
        assert len(laws) == 2 and len(laws[0]) == len(laws[1])
        assert type(eta) is F and type(call_cost) is F and call_cost >= 0
        self.laws = laws
        self.eta = eta
        self.call_cost = call_cost
        self.counts = counts
        self.algebra = Algebra(counts)
        self.cache = {}
        self.completed_node = completed_node

    def terminal(self, index, action):
        values = []
        for law in self.laws:
            node = law[index]
            fee, positive = node['fee'], node['positive']
            if action == 0:
                value = utility(-fee, self.eta)
            else:
                win = positive if action == 5 else 1 - positive
                value = win * utility(1 - fee, self.eta) + (1 - win) * utility(-1 - fee, self.eta)
            values.append(self.algebra.checked(value - self.call_cost))
        self.counts['terminal_coefficient_pairs'] += 1
        return tuple(values)

    def compile(self, index, depth):
        key = (index, depth)
        self.counts['compiler_node_requests'] += 1
        if key in self.cache:
            self.counts['compiler_cache_hits'] += 1
            return self.cache[key]
        assert 0 <= depth <= 6 and len(self.cache) < 396
        node = self.laws[0][index]
        actions = {action: self.algebra.upper([self.terminal(index, action)]) for action in (0, 4, 5)}
        if depth:
            for action in sorted(node['edges']):
                branch_hulls = []
                other = self.laws[1][index]['edges'][action]
                for (prob0, child), (prob1, child1) in zip(node['edges'][action], other):
                    assert child == child1 and child > index
                    sub = self.compile(child, depth - 1)['value']
                    transformed = [tuple(self.algebra.mul(prob, component) for prob, component in zip((prob0, prob1), vector))
                                   for vector in sub['vectors']]
                    branch_hulls.append(self.algebra.upper(transformed))
                    self.counts['conditional_branch_transforms'] += 1
                cuts = sorted({cut for hull in branch_hulls for cut in hull['cuts']})
                assert cuts[0] == 0 and cuts[-1] == 1 and len(cuts) <= 385
                candidates = []
                for low, high in zip(cuts, cuts[1:]):
                    theta = self.algebra.checked((low + high) / 2)
                    vector = [-self.call_cost, -self.call_cost]
                    for hull in branch_hulls:
                        selected = self.algebra.active(hull, theta)
                        vector = [self.algebra.add(a, b) for a, b in zip(vector, selected)]
                    candidates.append(tuple(vector))
                    self.counts['noncartesian_sum_segments'] += 1
                actions[action] = self.algebra.upper(candidates)
        result = {'actions': actions, 'value': self.algebra.upper([vector for action in sorted(actions) for vector in actions[action]['vectors']])}
        assert len(self.cache) < 396
        self.cache[key] = result
        self.counts['compiler_nodes_completed'] += 1
        self.counts['compiler_action_heads_completed'] += len(actions)
        if self.completed_node is not None:
            self.completed_node(key, result)
        return result


def action_at(algebra, heads, theta):
    scores = {action: algebra.value(hull, theta) for action, hull in heads['actions'].items()}
    best = min(scores)
    for action in sorted(scores):
        if scores[action] > scores[best]:
            best = action
    return best, scores


def partition(algebra, heads):
    cuts = sorted({cut for hull in [heads['value'], *heads['actions'].values()] for cut in hull['cuts']})
    assert 2 <= len(cuts) <= 385
    points = []
    intervals = []
    for theta in cuts:
        best, scores = action_at(algebra, heads, theta)
        points.append({'theta': theta, 'action': best, 'scores': scores})
    for low, high in zip(cuts, cuts[1:]):
        theta = algebra.checked((low + high) / 2)
        best, scores = action_at(algebra, heads, theta)
        coefficients = {action: algebra.active(hull, theta) for action, hull in heads['actions'].items()}
        winner = coefficients[best]
        for action, vector in coefficients.items():
            for end in (low, high):
                assert algebra.at(vector, end) <= algebra.at(winner, end)
        intervals.append({'low': low, 'high': high, 'action': best, 'coefficients': coefficients,
                          'midpoint_scores': scores, 'endpoints_not_included': True})
    return {'points': points, 'open_intervals': intervals}
