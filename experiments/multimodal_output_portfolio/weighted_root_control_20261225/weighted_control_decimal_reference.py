"""Independent 80-digit scalar assembly of the declared finite objective."""
from decimal import Decimal, localcontext
from weighted_control_dependencies import driver


def d(value):
    return Decimal.from_float(float(value))


def coefficients(features):
    raw = [sum(d(features[i])*d(driver.WEIGHT[i][j]) for i in range(8))
           +d(driver.BIAS[j]) for j in range(3)]
    return [d(driver.BASE[j])+d(driver.SCALE[j])/(1+(-raw[j]).exp()) for j in range(3)]


def implicit(children, p, features):
    q = 1-p
    rho, cubic, amplitude = coefficients(features)
    z = (p*q).sqrt()*(children[1]-children[0])
    exp2z = (2*z).exp()
    tanh = (exp2z-1)/(exp2z+1)
    rhs = q*children[0]+p*children[1]-amplitude*tanh*tanh
    endpoint = rhs/(1+rho)
    lo, hi = min(Decimal(0), endpoint), max(Decimal(0), endpoint)
    for _ in range(260):
        mid = (lo+hi)/2
        if (1+rho)*mid+cubic*mid**3 >= rhs:
            hi = mid
        else:
            lo = mid
    return (lo+hi)/2


def check(tree, objective):
    with localcontext() as context:
        context.prec = 80
        values, errors = {}, []
        for path in sorted(tree.nodes, key=len, reverse=True):
            node = tree.nodes[path]
            rows = []
            for row in range(len(tree.observed)):
                action = [d(objective.leaves[path].value[row])-Decimal(".0015")]
                if len(path) < 2:
                    for a in (1, 2):
                        child = [values[path+((a, sign),)][row] for sign in (-1, 1)]
                        p = d(node.signals[a].probability_plus[row])
                        action.append(implicit(child, p, node.readout[row])-Decimal(".009"))
                    moment = sum((d(node.log_policy[row, a])-4*action[a]).exp()
                                 for a in range(3))
                    value = -moment.ln()/4
                else:
                    value = action[0]
                rows.append(value)
                errors.append(abs(float(value)-float(objective.values[path][row])))
            values[path] = rows
        moment = sum((-4*(x-Decimal(".0005"))).exp() for x in values[()])/len(tree.observed)
        root = -moment.ln()/4
        error = abs(float(root)+objective.loss)
        if max([error, *errors]) > 2e-11:
            raise AssertionError("independent Decimal recursive assembly differs")
        return {"precision_digits": 80, "cubic_bisections": 260,
            "compared_node_values": len(errors), "maximum_node_error": max(errors),
            "root_reference": str(root), "root_error": error,
            "scope": "independent recursion and coefficient arithmetic on retained F64 physical states and original terminal CE; not an outward-rounded population proof"}
