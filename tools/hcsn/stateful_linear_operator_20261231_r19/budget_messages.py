"""Finite forest elimination with a saturated nonnegative resource coordinate.

No original count state is removed. The cached-message budget is separate from
peak process memory. A supplied arithmetic context also supports small fees.
"""

from fractions import Fraction
import math

NEG_INF = -math.inf


def log_sum(values, arithmetic=math):
    values = list(values)
    high = max(values, default=NEG_INF)
    if high == NEG_INF:
        return high
    return high + arithmetic.log(arithmetic.fsum(arithmetic.exp(value-high) for value in values))


def forest_layout(size, pairs):
    neighbors = [[] for _ in range(size)]
    representatives = list(range(size))
    def find(node):
        while representatives[node] != node:
            node = representatives[node]
        return node
    for left, right, _ in pairs:
        a, b = find(left), find(right)
        if a == b:
            raise ValueError("declared interaction graph must be a forest")
        representatives[b] = a
        neighbors[left].append(right)
        neighbors[right].append(left)
    groups = {}
    for node in range(size):
        groups.setdefault(find(node), []).append(node)
    return neighbors, sorted(groups.values(), key=lambda group: group[0])


def cost_extrema(potential, bounds, neighbors, components):
    """Exact extrema over the complete declared Cartesian count support."""
    def visit(node, parent):
        children = [(child, visit(child, node)) for child in neighbors[node] if child != parent]
        rows = []
        for count in range(bounds[node]+1):
            lower = upper = potential.shifted[node]*count
            for child, table in children:
                edge = potential.edge[node, child]*count
                lower += min(value[0]+edge*other for other, value in enumerate(table))
                upper += max(value[1]+edge*other for other, value in enumerate(table))
            rows.append((lower, upper))
        return rows
    lower = upper = Fraction(0)
    for component in components:
        table = visit(component[0], -1)
        lower += min(value[0] for value in table)
        upper += max(value[1] for value in table)
    return lower, upper


class ForestPartition:
    """Directed messages and global cavities for one fixed conditional state."""
    def __init__(self, probabilities, potential, weights, cap, neighbors, components,
                 *, max_work, max_coefficients, arithmetic=math):
        self.arithmetic, self.probabilities, self.potential = arithmetic, probabilities, potential
        self.weights, self.cap = weights, cap
        self.neighbors, self.components = neighbors, components
        self.max_work, self.max_coefficients = max_work, max_coefficients
        self.work = self.stored = 0
        self.cache = {}
        self.node_logs = [[-self.ratio(potential.shifted[i]*k) for k in range(len(row))]
                          for i, row in enumerate(probabilities)]
        self.component_of = {node:index for index,nodes in enumerate(components) for node in nodes}
        distributions = [self.message(nodes[0],-1)[0] for nodes in components]
        prefixes, suffixes = [{0:0.0}], [{0:0.0}]
        for distribution in distributions:
            prefixes.append(self.convolve(prefixes[-1],distribution))
        for distribution in reversed(distributions):
            suffixes.append(self.convolve(distribution,suffixes[-1]))
        self.distribution = prefixes[-1]
        self.outside = [self.convolve(prefixes[i],suffixes[len(components)-i-1])
                        for i in range(len(components))]

    def ratio(self, value):
        if self.arithmetic is math:
            return self.potential.ratio(value)
        ratio = value/self.potential.temperature
        return self.arithmetic.mpf(ratio.numerator)/ratio.denominator

    def add(self, target, key, value):
        self.work += 1
        if self.work > self.max_work:
            raise ValueError("forest message work budget exceeded")
        if not self.arithmetic.isfinite(value):
            raise ArithmeticError("nonfinite log coefficient")
        previous = target.get(key,NEG_INF)
        target[key] = value if previous == NEG_INF else (
            max(previous,value)+self.arithmetic.log1p(self.arithmetic.exp(-abs(previous-value))))

    def convolve(self, left, right):
        result = {}
        for a,av in left.items():
            for b,bv in right.items():
                self.add(result,min(self.cap,a+b),av+bv)
        return result

    def message(self, node, parent):
        key = node,parent
        if key in self.cache:
            return self.cache[key]
        width = 1 if parent == -1 else len(self.probabilities[parent])
        result = [{} for _ in range(width)]
        incoming = [self.message(other,node) for other in self.neighbors[node] if other != parent]
        for count,probability in enumerate(self.probabilities[node]):
            if probability == 0:
                continue
            distribution = {0:self.arithmetic.log(probability)+self.node_logs[node][count]}
            for table in incoming:
                distribution = self.convolve(distribution,table[count])
            for other_count in range(width):
                edge = 0.0 if parent == -1 else -self.ratio(self.potential.edge[node,parent]*count*other_count)
                for resource,value in distribution.items():
                    self.add(result[other_count],min(self.cap,resource+self.weights[node]*count),value+edge)
        self.stored += sum(len(row) for row in result)
        if self.stored > self.max_coefficients:
            raise ValueError("cached directed-message coefficient budget exceeded")
        self.cache[key] = result
        return result

    def cavities(self, node):
        """Keep this cell's count while excluding its passive probability."""
        rows = []
        incoming = [self.message(other,node) for other in self.neighbors[node]]
        for count in range(len(self.probabilities[node])):
            distribution = {0:self.node_logs[node][count]}
            for table in incoming:
                distribution = self.convolve(distribution,table[count])
            distribution = self.convolve(distribution,self.outside[self.component_of[node]])
            shifted = {}
            for resource,value in distribution.items():
                self.add(shifted,min(self.cap,resource+self.weights[node]*count),value)
            rows.append(shifted)
        return rows
