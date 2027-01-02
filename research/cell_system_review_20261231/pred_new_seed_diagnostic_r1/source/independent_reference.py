"""Independent saved-state equations; imports no actor or frozen frame module."""
from fractions import Fraction
import json
import math

from diagnostic_contract import require


def uniform_integral(successes, failures, side):
    # Integrate x^s(1-x)^f over a half interval using a beta/binomial tail.
    degree = successes+failures+1
    tail = sum(math.comb(degree, j) for j in range(successes+1))
    if side == "lower":
        tail = (1 << degree)-tail
    beta = Fraction(math.factorial(successes)*math.factorial(failures),
                    math.factorial(degree))
    return beta*Fraction(tail, 1 << degree)


def independent_tables():
    result = {}
    for axis, side in (("p", "upper"), ("h", "lower")):
        exact = []
        for total in range(65):
            exact.append(tuple(uniform_integral(s+1, total-s, side) /
                               uniform_integral(s, total-s, side)
                               for s in range(total+1)))
        result[axis] = tuple(tuple(float(x) for x in r) for r in exact)
        result[axis+"_not"] = tuple(tuple(float(1-x) for x in r) for r in exact)
    return result


def direct_step(previous, cursor, observation, tables):
    p, pn, h, hn = (tables[k] for k in ("p", "p_not", "h", "h_not"))
    if cursor == 0:
        values = [0.0]*4
        for sign in range(2):
            matched = int(observation == (1 if sign else -1))
            values[2*sign+matched] = previous[sign]*(p[0][0] if matched else pn[0][0])
        forecast = math.fsum((previous[0]*pn[0][0], previous[1]*p[0][0]))
    else:
        t, nt = cursor, cursor+1
        values = [0.0]*(2*nt*(nt+1))
        # Gather both predecessors for each child, rather than the actor's scatter.
        for sign in range(2):
            matched = int(observation == (1 if sign else -1))
            for flips in range(nt):
                for correct in range(nt+1):
                    old_correct = correct-matched
                    if not 0 <= old_correct <= t:
                        continue
                    terms = []
                    if flips < t:
                        index = (sign*t+flips)*(t+1)+old_correct
                        terms.append(previous[index]*hn[t-1][flips])
                    if flips:
                        index = ((1-sign)*t+flips-1)*(t+1)+old_correct
                        terms.append(previous[index]*h[t-1][flips-1])
                    likelihood = p[t][old_correct] if matched else pn[t][old_correct]
                    values[(sign*nt+flips)*(nt+1)+correct] = math.fsum(terms)*likelihood
        forecasts = []
        for sign in range(2):
            for flips in range(t):
                positive = hn[t-1][flips] if sign else h[t-1][flips]
                negative = h[t-1][flips] if sign else hn[t-1][flips]
                for correct in range(t+1):
                    mass = previous[(sign*t+flips)*(t+1)+correct]
                    forecasts.append(mass*(positive*p[t][correct]+negative*pn[t][correct]))
        forecast = math.fsum(forecasts)
    evidence = math.fsum(values)
    require(0 < evidence <= 1 and 0 < forecast < 1, "independent direct probability")
    return tuple(x/evidence for x in values), forecast, evidence


def rule_literals(p_raw, h_raw):
    def unpack(raw):
        rows = json.loads(raw)["nodes"]
        return tuple(float.fromhex(x["f64_node_hex"]) for x in rows), tuple(
            float.fromhex(x["f64_weight_hex"]) for x in rows)
    p, wp = unpack(p_raw)
    h, wh = unpack(h_raw)
    require(len(p) == len(h) == 33, "fixed independent rule shape")
    return p, h, wp, wh


def gaussian_initial(literals):
    _, _, wp, wh = literals
    products = tuple(p*h for p in wp for h in wh)
    norm = math.fsum(products)
    half = tuple(.5*(x/norm) for x in products)
    return half+half


def gaussian_step(previous, cursor, observation, literals):
    p, h, _, _ = literals
    negative, positive, forecasts = [], [], []
    for i in range(33):
        for j in range(33):
            index = 33*i+j
            minus, plus = previous[index], previous[1089+index]
            if cursor:
                minus, plus = math.fsum((minus*(1-h[j]), plus*h[j])), math.fsum((
                    plus*(1-h[j]), minus*h[j]))
            forecasts.append(math.fsum((plus*p[i], minus*(1-p[i]))))
            negative.append(minus*((1-p[i]) if observation == 1 else p[i]))
            positive.append(plus*(p[i] if observation == 1 else (1-p[i])))
    values = negative+positive
    evidence = math.fsum(values)
    require(0 < evidence <= 1, "independent Gaussian probability")
    return tuple(x/evidence for x in values), math.fsum(forecasts), evidence


def independent_summary(masses, cursor, method, tables, literals):
    terms = [[] for _ in range(6)]
    positive = []
    if method == "gaussian":
        pnodes, hnodes = literals[:2]
        entries = ((sign, p, h, masses[sign*1089+i*33+j])
                   for sign in range(2) for i, p in enumerate(pnodes)
                   for j, h in enumerate(hnodes))
    elif cursor == 0:
        entries = ((sign, tables["p"][0][0], tables["h"][0][0], masses[sign])
                   for sign in range(2))
    else:
        entries = ((sign, tables["p"][cursor][correct],
                    tables["h"][cursor-1][flips],
                    masses[(sign*cursor+flips)*(cursor+1)+correct])
                   for sign in range(2) for flips in range(cursor)
                   for correct in range(cursor+1))
    for sign, p, h, mass in entries:
        z = 2*sign-1
        positive.append(mass*sign)
        for bucket, value in zip(terms, (mass*p, mass*h, mass*p*z, mass*h*z, mass*p*h, mass)):
            bucket.append(value)
    plus = math.fsum(positive)
    ep, eh, epz, ehz, eph, _ = (math.fsum(x) for x in terms)
    ez = 2*plus-1
    return (plus, ep, eh, epz-ep*ez, ehz-eh*ez, eph-ep*eh)


def integer_oracle_step(plus, minus, observation, cursor, hazard_denominator):
    if cursor:
        plus, minus = ((hazard_denominator-1)*plus+minus,
                       plus+(hazard_denominator-1)*minus)
    forecast = Fraction(4*plus+minus, 5*(plus+minus))
    plus, minus = (4*plus, minus) if observation == 1 else (plus, 4*minus)
    return plus, minus, forecast, Fraction(plus, plus+minus)


def baseline_initial(arrays):
    prior = [float(x) for x in arrays["prior"].ravel()]
    norm = math.fsum(prior)
    return tuple(x/norm for x in prior)


def baseline_step(arrays, previous, cursor, observation):
    transition, emission = arrays["transition"], arrays["emission"]
    rho = float(arrays["reset"][0]) if cursor else 0.0
    redraw = tuple(float(x) for x in arrays["regime_prior"])
    scale = math.fsum(redraw)
    sign_mass = tuple(math.fsum(previous[2*k+s] for k in range(12)) for s in range(2))
    mixed = [(1-rho)*previous[2*k+s]+rho*(redraw[k]/scale)*sign_mass[s]
             for k in range(12) for s in range(2)]
    predicted = []
    for k in range(12):
        for sign in range(2):
            predicted.append(math.fsum(float(transition[k, sign, old])*mixed[2*k+old]
                                        for old in range(2)) if cursor else mixed[2*k+sign])
    forecast = math.fsum(predicted[2*k+s]*float(emission[k, 1, s])
                         for k in range(12) for s in range(2))
    column = (observation+1)//2
    values = [predicted[2*k+s]*float(emission[k, column, s])
              for k in range(12) for s in range(2)]
    evidence = math.fsum(values)
    require(evidence > 0, "independent baseline evidence")
    state = tuple(x/evidence for x in values)
    output = tuple(math.fsum(float(arrays["readout"][j, i])*state[i] for i in range(24))
                   for j in range(2))
    return state, forecast, output, evidence
