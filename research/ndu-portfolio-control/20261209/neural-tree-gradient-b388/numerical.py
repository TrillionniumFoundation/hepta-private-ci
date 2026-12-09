"""Outward value-only recursion; never a finite-tree statistical certificate."""

from fractions import Fraction as F

from admission import require


def root_interval(tree, protocol):
    def visit(node, depth):
        if depth == len(protocol["branching"]):
            lower, upper = map(F, node["inverse_interval"])
            require(F(1, 2) <= lower <= upper <= 1, "Terminal inverse-payoff interval changed")
            return lower, upper
        children = [visit(child, depth + 1) for child in node["children"]]
        require(len(children) == protocol["branching"][depth], "Incomplete registered branching")
        income, beta = F(protocol["preference"]["income"][depth]), F(protocol["preference"]["beta"][depth])
        return tuple((lambda z: z / (income * z + beta))(sum(row[k] for row in children) / len(children))
                     for k in (0, 1))
    return visit(tree, 0)
