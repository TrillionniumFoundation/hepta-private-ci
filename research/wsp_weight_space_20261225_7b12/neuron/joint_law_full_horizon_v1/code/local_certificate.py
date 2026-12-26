"""Independent all-prior Bellman certificate, no envelope constructor."""
from bisect import bisect_left, bisect_right
from fractions import Fraction as F

MAX_BITS = 65536
MAX_LINES = 128
MAX_SCALARS = 4000000
MAX_MERGED_CUTS = 513


class Verifier:
    def __init__(self, laws, eta, call_cost, counts):
        assert len(laws) == 2 and len(laws[0]) == len(laws[1]) <= 396
        assert type(eta) is F and type(call_cost) is F and call_cost >= 0
        self.laws = laws
        self.eta = eta
        self.call_cost = call_cost
        self.counts = counts
        self.verified = {}

    def checked(self, value):
        assert type(value) is F
        assert max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= MAX_BITS
        self.counts['certificate_checked_Fraction_results'] += 1
        assert self.counts['certificate_checked_Fraction_results'] <= MAX_SCALARS
        return value

    def line(self, vector, theta):
        return self.checked(vector[1] + theta * (vector[0]-vector[1]))

    def canonical(self, head):
        vectors = tuple(tuple(row) for row in head['vectors'])
        cuts = tuple(head['cuts'])
        assert 1 <= len(vectors) <= MAX_LINES and len(cuts) == len(vectors)+1
        assert all(len(v) == 2 for v in vectors)
        for value in [x for row in vectors for x in row] + list(cuts):
            self.checked(value)
        assert cuts[0] == 0 and cuts[-1] == 1
        assert all(a < b for a,b in zip(cuts,cuts[1:]))
        slopes = tuple(self.checked(v[0]-v[1]) for v in vectors)
        assert all(a < b for a,b in zip(slopes,slopes[1:]))
        for i in range(1,len(vectors)):
            assert self.line(vectors[i-1],cuts[i]) == self.line(vectors[i],cuts[i])
            self.counts['certificate_adjacent_crossing_identities'] += 1
        self.counts['certificate_canonical_heads'] += 1
        return dict(vectors=vectors,cuts=cuts,slopes=slopes)

    def value(self, head, theta):
        assert type(theta) is F and 0 <= theta <= 1
        index = min(len(head['vectors'])-1,bisect_right(head['cuts'],theta)-1)
        assert 0 <= index < len(head['vectors'])
        self.counts['certificate_head_value_queries'] += 1
        return self.line(head['vectors'][index],theta)

    def terminal(self, index, action):
        result = []
        for rows in self.laws:
            row = rows[index]
            fee, positive = row['fee'], row['positive']
            assert type(fee) is F and type(positive) is F and 0 <= positive <= 1
            def utility(reward):
                return self.checked(reward-5*max(-reward-self.eta,F(0)))
            if action == 0:
                value = utility(-fee)
            elif action in (4,5):
                win = positive if action == 5 else 1-positive
                value = self.checked(win*utility(1-fee)+(1-win)*utility(-1-fee))
            else:
                raise AssertionError('not a terminal action')
            result.append(self.checked(value-self.call_cost))
        return tuple(result)

    def transformed_value(self, head, p0, p1, theta):
        left = self.checked(theta*p0)
        right = self.checked((1-theta)*p1)
        mass = self.checked(left+right)
        if not mass:
            self.counts['certificate_zero_mass_branches'] += 1
            return F(0)
        posterior = self.checked(left/mass)
        index = min(len(head['vectors'])-1,bisect_right(head['cuts'],posterior)-1)
        vector = head['vectors'][index]
        return self.checked(left*vector[0]+right*vector[1])

    def continuation(self, index, depth, action, claimed):
        left, right = (rows[index]['edges'][action] for rows in self.laws)
        assert len(left) == len(right) and 1 <= len(left) <= 3
        cuts = set(claimed['cuts'])
        branches = []
        for (p0,child), (p1,other_child) in zip(left,right):
            assert child == other_child and child > index
            assert type(p0) is F and type(p1) is F and 0 <= p0 <= 1 and 0 <= p1 <= 1
            head = self.verified[(child,depth-1)]['value']
            branches.append((p0,p1,head))
            if p0 == p1 == 0:
                continue
            for posterior in head['cuts'][1:-1]:
                denominator = self.checked(p0*(1-posterior)+p1*posterior)
                assert denominator > 0
                theta = self.checked(posterior*p1/denominator)
                assert 0 <= theta <= 1
                cuts.add(theta)
                self.counts['certificate_inverse_Bayes_knots'] += 1
        assert len(cuts) <= MAX_MERGED_CUTS
        for theta in sorted(cuts):
            expected = -self.call_cost
            for p0,p1,head in branches:
                expected = self.checked(expected+self.transformed_value(head,p0,p1,theta))
            assert self.value(claimed,theta) == expected
            self.counts['certificate_continuation_endpoint_identities'] += 1
        return len(cuts)

    def maximum(self, claimed, actions):
        inputs = {vector for head in actions.values() for vector in head['vectors']}
        assert all(vector in inputs for vector in claimed['vectors'])
        for vector in sorted(inputs):
            slope = self.checked(vector[0]-vector[1])
            position = bisect_left(claimed['slopes'],slope)
            theta = F(0) if position == 0 else (F(1) if position == len(claimed['slopes']) else claimed['cuts'][position])
            assert self.line(vector,theta) <= self.value(claimed,theta)
            self.counts['certificate_global_line_dominance_checks'] += 1
        return len(inputs)

    def verify_node(self, index, depth, heads):
        assert type(index) is int and 0 <= index < len(self.laws[0])
        assert type(depth) is int and 0 <= depth <= 6
        assert (index,depth) not in self.verified and len(self.verified) < 396
        expected_actions = {0,4,5} | (set(self.laws[0][index]['edges']) if depth else set())
        assert set(heads['actions']) == expected_actions
        actions = {a:self.canonical(heads['actions'][a]) for a in sorted(expected_actions)}
        value = self.canonical(heads['value'])
        for action in (0,4,5):
            assert actions[action]['vectors'] == (self.terminal(index,action),)
            self.counts['certificate_terminal_pairs'] += 1
        identities = 0
        if depth:
            for action in sorted(self.laws[0][index]['edges']):
                identities += self.continuation(index,depth,action,actions[action])
        inputs = self.maximum(value,actions)
        result = dict(actions=actions,value=value)
        self.verified[(index,depth)] = result
        self.counts['certificate_nodes_completed'] += 1
        return dict(node=index,depth=depth,canonical_heads=len(actions)+1,
            continuation_endpoint_identities=identities,input_lines_checked=inputs,
            all_theta_Bellman_identity=True,policy_ties_must_use_all_action_heads=True)
