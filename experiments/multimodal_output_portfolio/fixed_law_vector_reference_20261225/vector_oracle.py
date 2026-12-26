"""Independent complete-atom oracle and Decimal implicit recursion for qualification."""
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import product
from vector_atoms import matching
from vector_contracts import Stop

# Original frozen preference formula, independently transcribed for the oracle.
WEIGHT = ((.18, -.11, .09), (-.08, .14, .12), (.13, .06, -.10),
          (.07, -.12, .16), (-.16, .09, .11), (.12, .15, -.07),
          (.10, -.06, .13), (-.09, .08, .17))
BIAS, BASE, SCALE = (.10, -.15, .05), (.05, .02, .10), (.075, .0425, .15)


def decimal(value):
    if type(value) is Fraction:
        return Decimal(value.numerator)/Decimal(value.denominator)
    return Decimal.from_float(value) if type(value) is float else Decimal(value)


def implicit(values, p_exact, features, fee):
    """180 bisections in100 decimal digits; no original weighted-kernel call."""
    p, q = decimal(p_exact), decimal(1-p_exact)
    mean = sum((weight*value for weight, value in zip((q, p), values) if value is not None), Decimal(0))
    delta = Decimal(0) if p_exact in (0, 1) else values[1]-values[0]
    z = p.sqrt()*q.sqrt()*delta
    exponential = (2*z).exp()
    t = (exponential-1)/(exponential+1)
    coefficients = []
    for j in range(3):
        raw = sum((decimal(features[i])*decimal(WEIGHT[i][j]) for i in range(8)), decimal(BIAS[j]))
        coefficients.append(decimal(BASE[j])+decimal(SCALE[j])/(1+(-raw).exp()))
    rho, cubic, amplitude = coefficients
    rhs = mean-amplitude*t*t
    endpoint = rhs/(1+rho)
    low, high = min(Decimal(0), endpoint), max(Decimal(0), endpoint)
    for _ in range(180):
        middle = (low+high)/2
        if (1+rho)*middle+cubic*middle**3 >= rhs:
            high = middle
        else:
            low = middle
    return (low+high)/2-decimal(fee)


def all_public_plans(model, cap):
    """Enumerate witnesses from declared menus independently of solver records."""
    nodes = {n.node_id: n for n in model.nodes}

    def visit(node_id, remaining):
        result = []
        for action in nodes[node_id].actions:
            if action.work > remaining:
                continue
            if type(action) is Stop:
                result.append((action.action_id, ()))
            else:
                branches = [(None,) if child is None else visit(child, remaining-action.work)
                            for child in action.children]
                result.extend((action.action_id, tuple(children)) for children in product(*branches))
        return tuple(result)

    return visit(model.root, cap)


def mixed_atoms(model, laws, history):
    """Condition the original joint table, not the admitted local probability rows."""
    initial = dict(model.family.initial_weights)
    surviving = {law.law_id: matching(law, history) for law in laws}
    active = [law for law in laws if surviving[law.law_id]]
    joint = [(initial[law.law_id]*atom.mass, atom)
             for law in active for atom in surviving[law.law_id]]
    total = sum((mass for mass, _ in joint), Fraction(0))
    if total:
        return tuple((mass/total, atom) for mass, atom in joint if mass)
    # Explicitly not a posterior: fixed uniform-active null-history extension.
    rows = []
    for law in active:
        law_mass = sum((a.mass for a in surviving[law.law_id]), Fraction(0))
        rows.extend((atom.mass/(len(active)*law_mass), atom) for atom in surviving[law.law_id])
    return tuple(rows)


def nominal_utility(model, plan, laws):
    nodes = {n.node_id: n for n in model.nodes}

    def visit(node_id, choice, history):
        rows = mixed_atoms(model, laws, history)
        action = next(a for a in nodes[node_id].actions if a.action_id == choice[0])
        if type(action) is Stop:
            output = int(action.action_id[-1])
            moment = sum((mass*atom.terminal_factors[output] for mass, atom in rows), Fraction(0))
            return -decimal(moment).ln()/4
        p = sum((mass for mass, atom in rows if atom.observations[len(history)] == 1), Fraction(0))
        values = tuple(None if probability == 0 else visit(action.children[event], choice[1][event],
                        history+(event,)) for event, probability in enumerate((1-p, p)))
        return implicit(values, p, action.features, action.current_ndu_fee)

    with localcontext() as context:
        context.prec = 100
        return visit(model.root, plan, ())
