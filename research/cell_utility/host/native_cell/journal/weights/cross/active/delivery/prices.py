"""Supported affine costs for all h >= 1, with exact rational crossings."""
from fractions import Fraction
from time import perf_counter_ns

from ..action import Action, Price
from ..tree import members


def objective(line, price):
    # (p, q) means h = p/q. q = 0 selects the action-first limit.
    p, q = price
    return p*line.errors+q*line.reads, line.errors, line.reads, line.demos


def key(h):
    if h is None:
        return (1, 0)
    h = Fraction(h)
    if h < 1:
        raise ValueError("h >= 1")
    return (h.numerator, h.denominator)


def crossing(left, right):
    if not (left.errors > right.errors and left.reads < right.reads):
        raise ValueError("incomparable lines")
    return Fraction(right.reads-left.reads, left.errors-right.errors)


def lower_lines(solve):
    def refine(left, right):
        if left == right:
            return [left]
        h = crossing(left, right)
        trial = solve(h)
        a = objective(trial, key(h))[0]
        b = objective(left, key(h))[0]
        if a == b:
            if trial != right:
                raise ValueError("right endpoint tie")
            return [left, right]
        if a > b or not (left.errors > trial.errors > right.errors):
            raise ValueError("non-concave frontier")
        return refine(left, trial)[:-1]+refine(trial, right)
    return refine(solve(1), solve(None))


class Reuse(Action):
    def _cost(self, state, depth, price):
        best = Price(self.loss(state), 0, 0)
        if depth and best.errors:
            for a, b in self.transitions(state):
                line = self._sum(a, b, depth, price)
                if objective(line, price) < objective(best, price):
                    best = line
        return best

    def tree(self, depth, h):
        """Materialize legal questions, never the simulated world or service label."""
        price = key(h)
        nodes = {}
        leaves = []
        queue = [(self.universe, ())]
        while queue:
            state, path = queue.pop()
            question = self.next_question(state, depth-len(path), price)
            nodes[state] = question
            if question is None:
                leaves.append((state, path))
                continue
            if any(x == question for x, _ in path):
                raise ValueError("duplicate inquiry")
            for bit, child in enumerate(self.split(state, question)):
                queue.append((child, path+((question, bit),)))
        worlds = errors = reads = demos = 0
        for state, path in leaves:
            if state & worlds:
                raise ValueError("overlapping leaves")
            worlds |= state
            errors += self.direct_loss(state)
            reads += sum(1+bit for _, bit in path)*state.bit_count()
            demos += len(path)*state.bit_count()
        total = Price(errors, reads, demos)
        if worlds != self.universe or total != self.cost(self.universe, depth, price):
            raise ValueError("leaf audit")
        return total, nodes, leaves

    def candidates(self, state):
        return tuple(self.hypotheses[i] for i in members(state))

    def envelope(self, depth):
        start = perf_counter_ns()
        solved = {}

        def solve(h):
            price = key(h)
            if price not in solved:
                if self.cost.cache_info().currsize > 240000:
                    self.cost.cache_clear()
                solved[price] = self.cost(self.universe, depth, price)
            return solved[price]

        lines = lower_lines(solve)
        starts = [Fraction(1)] + [crossing(a, b) for a, b in zip(lines, lines[1:])]
        if any(x >= y for x, y in zip(starts, starts[1:])):
            raise ValueError("unordered crossings")
        for h in [1, 2, 3, 4, 8, 16, 64, *starts, starts[-1]+1,
                  *((a+b)/2 for a, b in zip(starts, starts[1:]))]:
            if solve(h) != min(lines, key=lambda line: objective(line, key(h))):
                raise ValueError("cost audit")
        elapsed = perf_counter_ns()-start
        return list(zip(starts, lines)), dict(solve_ns=elapsed, prices=len(solved))
