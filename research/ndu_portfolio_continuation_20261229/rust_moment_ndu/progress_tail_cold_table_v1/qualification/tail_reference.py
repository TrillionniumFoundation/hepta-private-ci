"""Independent exact linear / Decimal Newton reference, invoked after sealing."""
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import product
import json

SCALE = 10_000_000_000


class ScalarReference:
    def __init__(self, case, ledger):
        self.exact = case["profile"][2] == 0
        self.convert = Fraction.from_float if self.exact else Decimal.from_float
        self.rho, self.lam = [self.convert(case["profile"][j]) for j in (1, 2)]
        self.bound = self.convert(case["profile"][4])
        self.a = 1+self.rho
        self.ledger, self.cache = ledger, {}
        self.calls, self.max_residual, self.max_iterations = 0, Decimal(0), 0

    def ticks(self, x):
        return Fraction(x, SCALE) if self.exact else Decimal(x)/Decimal(SCALE)

    def root(self, rhs):
        if rhs in self.cache:
            return self.cache[rhs]
        if self.exact:
            result, residual, iterations = rhs/self.a, Fraction(0), 0
        elif self.lam == 0 or rhs == 0:
            result, residual, iterations = rhs/self.a, Decimal(0), 0
        else:
            lo, hi, result = -self.bound, Decimal(0), rhs/self.a
            for iterations in range(1, 81):
                ep, en = result.exp(), (-result).exp()
                residual = self.a*result+self.lam*((ep+en)/2).ln()-rhs
                if abs(residual) <= Decimal('1e-85'):
                    break
                if residual > 0:
                    hi = result
                else:
                    lo = result
                derivative = self.a+self.lam*(ep-en)/(ep+en)
                proposed = result-residual/derivative
                if not lo < proposed < hi:
                    proposed = (lo+hi)/2
                result = proposed
            else:
                raise ValueError("independent Decimal Newton residual gate")
        if not -self.bound <= result <= 0:
            raise ValueError("reference value outside admitted domain")
        self.calls += 1
        self.max_residual = max(self.max_residual, Decimal(0) if self.exact else abs(residual))
        self.max_iterations = max(self.max_iterations, iterations)
        self.ledger.write(json.dumps(dict(rhs=str(rhs), value=str(result), residual=str(residual),
            iterations=iterations, exact=self.exact), sort_keys=True)+'\n')
        self.cache[rhs] = result
        return result

    def tail(self, node, remaining):
        terminal, fee = self.ticks(node["terminal"]), self.ticks(node["wait_fee"])
        if self.exact:
            q = 1/self.a
            return terminal*q**remaining-fee*sum((q**j for j in range(1, remaining+1)), Fraction(0))
        value = terminal
        for _ in range(remaining):
            value = self.root(value-fee)
        return value


def policy_values(case, choices, arithmetic):
    values = [None]*len(case["nodes"])
    for n in reversed(case["nodes"]):
        i = n["id"]; remaining = case["layers"]-1-n["layer"]
        if remaining == 0:
            values[i] = arithmetic.ticks(n["terminal"])
        elif choices[i] == "TAIL":
            values[i] = arithmetic.tail(n, remaining)
        else:
            a = n["actions"][choices[i]]
            values[i] = arithmetic.root(values[a["next"]]-arithmetic.ticks(a["fee"]))
    return values


def reference(case, native, ledger, policy_file):
    """Small cases enumerate every global policy; large cases use separate DP."""
    with localcontext() as context:
        context.prec = 100
        arithmetic = ScalarReference(case, ledger)
        nodes = case["nodes"]
        if case["full_enumeration"]:
            decisions = [n for n in nodes if n["layer"] < case["layers"]-1]
            alternatives = [list(range(len(n["actions"])))+["TAIL"] for n in decisions]
            optimal, policy_count = [None]*len(nodes), 0
            for selected in product(*alternatives):
                choices = dict(zip((n["id"] for n in decisions), selected))
                values = policy_values(case, choices, arithmetic); policy_count += 1
                for i, value in enumerate(values):
                    if optimal[i] is None or value > optimal[i]:
                        optimal[i] = value
                policy_file.write(json.dumps(dict(choices=choices, values=list(map(str, values))),
                                             sort_keys=True)+'\n')
        else:
            optimal, policy_count = [None]*len(nodes), None
            for n in reversed(nodes):
                remaining = case["layers"]-1-n["layer"]
                proposals = [arithmetic.tail(n, remaining)]
                proposals += [arithmetic.root(optimal[a["next"]]-arithmetic.ticks(a["fee"]))
                              for a in n["actions"]]
                optimal[n["id"]] = max(proposals)
        choices = {i: n["choice"] for i, n in enumerate(native["states"])}
        selected = policy_values(case, choices, arithmetic)
        allowance = Fraction(0) if arithmetic.exact else Decimal('1e-75')
        checks = 0
        def contains(interval, value):
            nonlocal checks
            lo, hi = map(arithmetic.convert, interval); checks += 1
            if not lo-allowance <= value <= hi+allowance:
                raise ValueError("independent value outside native interval")
        values_record = []
        for n, actual in zip(nodes, native["states"]):
            i = n["id"]; remaining = case["layers"]-1-n["layer"]
            contains(actual["optimal"], optimal[i]); contains(actual["policy"], selected[i])
            tail = arithmetic.tail(n, remaining)
            actions = [arithmetic.root(optimal[a["next"]]-arithmetic.ticks(a["fee"])) for a in n["actions"]]
            if remaining:
                contains(actual["tail"], tail)
                for interval, value in zip(actual["actions"], actions):
                    contains(interval, value)
            values_record.append(dict(id=i, optimal=str(optimal[i]), selected=str(selected[i]),
                                      tail=str(tail), actions=list(map(str, actions))))
        loss = optimal[case["initial"]]-selected[case["initial"]]
        if loss < -allowance or loss > arithmetic.convert(native["gap"])+allowance:
            raise ValueError("full-policy loss exceeds native root bound")
        if case["kind"] == "forced":
            wrong = arithmetic.root(optimal[case["initial"]])
            if not arithmetic.convert(native["optimal"][1])+allowance < wrong:
                raise ValueError("fixture does not exclude an erroneous extra g")
        if case["kind"] == "pruning" and not (native["states"][0]["pruned"] and choices[0] == 0):
            raise ValueError("strict pruning fixture did not select the exact zero service")
        return dict(exact=arithmetic.exact, decimal_precision=None if arithmetic.exact else 100,
            decimal_comparison_allowance=str(allowance), decimal_allowance_is_formal_roundoff_bound=False,
            policy_enumeration_count=policy_count, scalar_roots=arithmetic.calls,
            max_newton_residual=str(arithmetic.max_residual), max_newton_iterations=arithmetic.max_iterations,
            containment_checks=checks, selected_loss=str(loss), values=values_record)
