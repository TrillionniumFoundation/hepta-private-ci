"""Declared synthetic finite H3 kernels; not an HCSN or fitted-model evaluation."""
from fractions import Fraction as F
from ce_math import WORK, Dual, ce_dual, dec

THETA_POINTS = ((F(-1, 4), F(1, 3), F(1, 5)),
                (F(0), F(-1, 4), F(1, 10)),
                (F(1, 4), F(1, 2), F(-1, 5)))

def family(theta, gamma, route="direct"):
    assert route in ("direct", "recursive")
    WORK["family_"+route] += 1
    e, b, f = [Dual(x, tuple(int(i == j) for j in range(3)))
               for i, x in enumerate(theta)]
    x = e+e*e/2
    encoder_fee = (1+x*x)/100
    physical_p = Dual(1)/2+x/8
    beta = dec(F(3, 4))
    leaves, initial_rows = [], []
    assert 0 < physical_p.v < 1
    for z in (0, 1):
        pz = physical_p if z else 1-physical_p
        first_fee = (1+z+x*x)/50
        u1 = f+x/3+F(z, 4)
        hidden = b*x+u1/2+F(z, 5)
        mu = Dual(1)/2+hidden/16
        assert 0 < mu.v < 1
        action_rows = []
        for a in (0, 1):
            pa = mu if a else 1-mu
            u2 = F(3, 4)*u1+(a-F(1, 2))*f/4
            y0, y1 = hidden+b*a/5, (x-u2)/3+b/4
            w = 1/(1+(-u2).exp())
            psi = w*(1-y0*y0)+(1-w)*(1-y1*y1)-(y0-y1)*(y0-y1)/5
            last_fee = F(2+a, 100)+f*f/200
            complete_return = -encoder_fee-beta*first_fee-beta*beta*last_fee+beta**3*psi
            leaves.append((pz*pa, complete_return))
            action_rows.append((pa, -last_fee+beta*psi))
        if route == "recursive":
            child = ce_dual(action_rows, gamma*beta*beta)
            initial_rows.append((pz, -first_fee+beta*child))
    value = (ce_dual(leaves, gamma) if route == "direct" else
             -encoder_fee+beta*ce_dual(initial_rows, gamma*beta))
    return value, leaves

def clock_profile(beta=F(1, 2), risky_p=F(3, 4)):
    nodes = []
    def node(key, remaining, mask, budget, actions, payoff=None):
        nodes.append(dict(key=key, remaining=remaining, mask=mask, budget=[str(budget)],
                          actions=actions, payoff=None if payoff is None else str(payoff),
                          committed=payoff is not None))
    def outcome(receipt, probability, duration, charge, flow, child):
        return dict(receipt=receipt, probability=str(probability), duration=duration,
                    charge=[str(charge)], flow=str(flow), child=child)
    wait = []
    for duration in (1, 2):
        at, actions = "at_"+str(duration), []
        wait.append(outcome(str(duration), F(1, 2), duration, 0, 0, at))
        for name, distribution in (("safe", ((F(1), F(1, 2)),)),
                                   ("risky", ((1-risky_p, F(0)), (risky_p, F(1))))):
            draws = []
            for j, (p, payoff) in enumerate(distribution):
                after = at+"/"+name+"/"+str(j)
                terminal = after+"/settled"
                draws.append(outcome(str(j), p, 1, 1, 0, after))
                node(terminal, 2-duration, 3, 0, [], payoff)
                stop = dict(name="stop", stop=True,
                            outcomes=[outcome("settled", 1, 0, 0, 0, terminal)])
                node(after, 2-duration, 3, 0, [stop])
            actions.append(dict(name=name, stop=False, outcomes=draws))
        node(at, 3-duration, 0, 1, actions)
    node("root", 3, 0, 1, [dict(name="wait", stop=False, outcomes=wait)])
    return dict(name="clock", root="root", beta=str(beta), nodes=nodes)

def clock_path_laws(beta=F(1, 2), risky_p=F(3, 4)):
    """Direct full-path distributions, independent of the node constructor."""
    laws = []
    for left in ("safe", "risky"):
        for right in ("safe", "risky"):
            leaves = []
            for choice in (left, right):
                outcomes = ((F(1), F(1, 2)),) if choice == "safe" else (
                    (1-risky_p, F(0)), (risky_p, F(1)))
                for p, psi in outcomes:
                    leaves.append({"probability": str(p/2), "value": str(beta**3*psi)})
            laws.append({"choices": [left, right], "leaves": leaves})
    return laws
