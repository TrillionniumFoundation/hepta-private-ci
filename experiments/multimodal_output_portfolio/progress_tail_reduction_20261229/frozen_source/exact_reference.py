"""Independent path enumeration and progress recursion for a linear NDU slice."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import product


@dataclass(frozen=True)
class Problem:
    maxima: tuple
    horizon: int
    rho: F
    budget: int
    quota_slack: int
    holding: bool = True

    @property
    def maximum_operations(self):
        return 1+self.horizon+len(self.maxima)+2+self.quota_slack

    def cost(self, kind, position):
        return 2+3*kind+position

    def cleanup(self, progress):
        pending = sum(x < maximum for x, maximum in zip(progress, self.maxima))
        return pending+int(pending > 0)+1

    def spent(self, progress):
        return sum(self.cost(i, j) for i, count in enumerate(progress) for j in range(count))

    def holding_ticks(self, progress):
        if not self.holding:
            return 0
        total = 0
        for i, (position, maximum) in enumerate(zip(progress, self.maxima)):
            for j in range(position, maximum):
                value = self.rho*self.cost(i, j)
                total += -((-value.numerator)//value.denominator)+1
        return total

    def terminal_ticks(self, progress):
        return self.cleanup(progress)+sum(20+5*i for i, (x, m) in
            enumerate(zip(progress, self.maxima)) if x < m)

    def declaration(self):
        return dict(maxima=list(self.maxima), horizon=self.horizon, rho=str(self.rho),
            lambda_value=0, scale=100, budget=self.budget, quota_slack=self.quota_slack,
            maximum_operations=self.maximum_operations, holding=self.holding)


def original_enumeration(problem):
    """Enumerate every action string, then independently check each actual prefix."""
    dimensions = len(problem.maxima)
    best, best_path, feasible, count, best_has_inversion = None, None, 0, 0, False
    rejected = dict(unavailable=0, resource=0, quota=0)
    for actions in product(range(dimensions+1), repeat=problem.horizon):
        count += 1
        progress, used, balance, fees = [0]*dimensions, 1, problem.budget, []
        reason = None
        for slot, selected in enumerate(actions):
            common = 1+problem.holding_ticks(progress)
            price = 0
            if selected != dimensions:
                if progress[selected] == problem.maxima[selected]:
                    reason = 'unavailable'
                    break
                price = problem.cost(selected, progress[selected])
                if price > balance:
                    reason = 'resource'
                    break
                balance -= price
                progress[selected] += 1
            used += 1+int(selected != dimensions)
            if problem.maximum_operations-used < problem.horizon-slot-1+problem.cleanup(progress):
                reason = 'quota'
                break
            fees.append(F(common+price, 100))
        if reason is not None:
            rejected[reason] += 1
            continue
        feasible += 1
        value = -F(problem.terminal_ticks(progress), 100)
        for fee in reversed(fees):
            value = (value-fee)/(1+problem.rho)
        inversion = any(actions[j] == dimensions and actions[j+1] != dimensions
                        for j in range(problem.horizon-1))
        if best is None or value > best:
            best, best_path, best_has_inversion = value, actions, inversion
        elif value == best:
            best_has_inversion |= inversion
    if best is None:
        raise ValueError('declared problem has no feasible path')
    return dict(value=best, path=list(best_path), feasible_paths=feasible,
        enumerated_strings=count, rejection_counts=rejected, some_optimal_path_has_inversion=best_has_inversion)


def tail_closed(problem, progress, count):
    terminal = -F(problem.terminal_ticks(progress), 100)
    fee = F(1+problem.holding_ticks(progress), 100)
    if problem.rho == 0:
        return terminal-count*fee
    discount = (1+problem.rho)**(-count)
    return terminal*discount-fee*(1-discount)/problem.rho


def reduced_recursion(problem):
    """No WAIT edge in the search; a closed-form suffix is a direct candidate."""
    choices, tails, service_edges = {}, {}, []

    @lru_cache(maxsize=None)
    def value(progress):
        depth = sum(progress)
        if depth > problem.horizon:
            raise ValueError('progress exceeds horizon')
        if problem.maximum_operations-(1+problem.horizon+depth) < problem.cleanup(progress):
            raise ValueError('state cannot reserve its unchanged WAIT suffix and cleanup')
        best = tail_closed(problem, progress, problem.horizon-depth)
        selected = 'tail'
        tails[progress] = best
        if depth < problem.horizon:
            for kind, maximum in enumerate(problem.maxima):
                if progress[kind] == maximum:
                    continue
                price = problem.cost(kind, progress[kind])
                if problem.spent(progress)+price > problem.budget:
                    continue
                following = list(progress)
                following[kind] += 1
                following = tuple(following)
                quota_after = problem.maximum_operations-1-2*(depth+1)
                if quota_after < problem.horizon-depth-1+problem.cleanup(following):
                    continue
                service_edges.append((progress, kind))
                proposal = (value(following)-F(1+problem.holding_ticks(progress)+price,100))/(1+problem.rho)
                if proposal > best:
                    best, selected = proposal, kind
        choices[progress] = selected
        return best

    initial = (0,)*len(problem.maxima)
    optimum = value(initial)
    path, progress = [], initial
    while choices[progress] != 'tail':
        selected = choices[progress]
        path.append(selected)
        following = list(progress)
        following[selected] += 1
        progress = tuple(following)
    path += [len(problem.maxima)]*(problem.horizon-len(path))
    return dict(value=optimum, path=path, states=value.cache_info().currsize,
                service_edges=len(service_edges), tail_values=tails)


def fraction_record(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))
