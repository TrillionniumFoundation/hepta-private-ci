"""Budget-potential NDU atoms with exact physical accounting and a bounded float backend."""
from dataclasses import dataclass
from fractions import Fraction
import math

@dataclass(frozen=True)
class Atom:
    probability: Fraction
    reward: float
    discount: float
    cost: Fraction
    next_budget: Fraction
    next_state: object

def physical(value):
    if type(value) not in (int, Fraction):
        raise ValueError("Physical budgets, costs and probabilities must be exact")
    result = Fraction(value)
    if result.numerator.bit_length() > 128 or result.denominator.bit_length() > 128:
        raise ValueError("Bounded exact input geometry")
    return result

def parameters(eta, budget, rate, lower):
    if any(type(x) not in (float, int) or not math.isfinite(x) for x in (eta,rate,lower)):
        raise ValueError("Finite scalar parameters")
    b = physical(budget)
    if not (0 <= eta <= 4 and 0 <= b <= 64 and 0 <= rate <= 1 and 0 <= lower <= 1):
        raise ValueError("Registered bounded numerical domain")
    return b, Fraction.from_float(float(rate)), Fraction.from_float(float(lower))

def utility(eta, reward):
    if not (math.isfinite(eta) and 0 <= eta <= 4 and math.isfinite(reward)):
        raise ValueError("Finite utility argument in the registered risk domain")
    return reward if eta == 0 else -math.expm1(-eta*reward)/eta

def potential(budget, rate, lower):
    b, lam, ell = parameters(0, budget, rate, lower)
    return float(lam*b+ell)

def validate_atom(atom, budget, rate, lower):
    b, lam, ell = parameters(0, budget, rate, lower)
    p, cost, following = (physical(v) for v in
                           (atom.probability,atom.cost,atom.next_budget))
    if not (0 <= p <= 1 and 0 <= cost <= b and 0 <= following <= b-cost):
        raise ValueError("Atom probability or physical budget is infeasible")
    r, d = atom.reward, atom.discount
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in (r,d)):
        raise ValueError("Finite reward and discount required")
    rf = Fraction.from_float(float(r))
    if not (-lam*cost <= rf <= 0 and 0 <= d <= 1):
        raise ValueError("The exact represented reward violates the budget bound")
    return b, lam, ell, p, cost, following, rf

def shifted_reward(atom, budget, rate, lower):
    b, lam, ell, _, cost, following, rf = validate_atom(atom,budget,rate,lower)
    # Three nonnegative terms. No clipping of inadmissible costs or losses.
    terms = (float(rf+lam*cost), float(lam*(b-cost-following)),
             (1-atom.discount)*float(lam*following+ell))
    return math.fsum(terms)

def terminal_value(eta, budget, rate, lower, quality, upper=1.0, shifted=True):
    b, lam, ell = parameters(eta,budget,rate,lower)
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in (quality,upper)):
        raise ValueError("Finite terminal payoff bounds required")
    q = Fraction.from_float(float(quality))
    if not (0 <= upper <= 4 and -ell <= q <= Fraction.from_float(float(upper))):
        raise ValueError("Terminal payoff outside registered bounds")
    value = float(q+lam*b+ell) if shifted else float(q)
    return utility(eta,value)

def transform_value(eta, budget, rate, lower, original):
    parameters(eta,budget,rate,lower)
    if not math.isfinite(original):
        raise ValueError("Finite original value required")
    p = potential(budget,rate,lower)
    return math.fsum((utility(eta,p),math.exp(-eta*p)*original))

def backup(eta, budget, rate, lower, atoms, successor_value, shifted=True):
    parameters(eta,budget,rate,lower)
    atoms = tuple(atoms)
    if not atoms or sum((physical(a.probability) for a in atoms),Fraction(0)) != 1:
        raise ValueError("One complete joint probability law required")
    terms = []
    for atom in atoms:
        validate_atom(atom,budget,rate,lower)
        reward = shifted_reward(atom,budget,rate,lower) if shifted else float(atom.reward)
        propagated = 0.0
        if atom.discount != 0:
            child = successor_value(atom.next_state,atom.next_budget,eta*atom.discount)
            if not math.isfinite(child):
                raise ValueError("Finite successor value required")
            propagated = atom.discount*math.exp(-eta*reward)*child
        terms.append(float(atom.probability)*math.fsum((utility(eta,reward),propagated)))
    return math.fsum(terms)
