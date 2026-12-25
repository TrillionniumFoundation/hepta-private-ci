"""Eight fixed finite profiles, declared before any scientific execution."""
from dataclasses import dataclass
from fractions import Fraction as F
from robust_contracts import Continue, MomentInterval, Node, ProbabilityBand, Stop, Tree

EXTENSION = "declared_bookkeeping_at_nominally_impossible_histories"


@dataclass(frozen=True)
class Case:
    name: str
    nominal: F
    lower: F
    upper: F
    point_terminals: bool = False
    factors: tuple = (F(1), F(1))
    tv_radius: object = None


CASES = (
    Case("point_law", F(1, 2), F(1, 2), F(1, 2), True),
    Case("symmetric_tv", F(1, 2), F(1, 4), F(3, 4), tv_radius=F(1, 4)),
    Case("clipped_tv", F(9, 10), F(7, 10), F(1), tv_radius=F(1, 5)),
    Case("nominal_zero_plus", F(0), F(0), F(1, 4)),
    Case("nominal_zero_minus", F(1), F(3, 4), F(1)),
    Case("risk_only_rare_plus", F(0), F(0), F(1, 2**1200)),
    Case("universally_absent_plus", F(0), F(0), F(0)),
    Case("ordered_branch_fees", F(2, 5), F(1, 5), F(4, 5), factors=(F(1), F(4))),
)


def specification(case):
    nodes = {}

    def visit(history):
        depth = len(history)
        name = "root"+"".join(str(bit) for bit in history)
        code = 2**depth+sum(bit*2**i for i, bit in enumerate(history))
        actions = []
        for output in (0, 1):
            lower = F(1+(code+3*output) % 5, 16)
            upper = lower if case.point_terminals else lower+F(1, 8)
            actions.append({"kind": "stop", "id": "stop"+str(output), "lower": lower,
                            "upper": upper, "utility": 1-float((lower+upper)/2), "work": 1})
        if depth < 2:
            children = tuple(visit(history+(bit,)) if possible else None
                             for bit, possible in enumerate((case.lower < 1, case.upper > 0)))
            factors = case.factors if depth % 2 == 0 else case.factors[::-1]
            features = (float(2*case.nominal-1), 0. if not history else float(2*history[-1]-1),
                        depth/2, (3-depth)/3, 0., 0., 0., 0.)
            actions.append({"kind": "continue", "id": "query", "children": children,
                "nominal": case.nominal, "lower": case.lower, "upper": case.upper,
                "tv_radius": case.tv_radius, "factors": factors, "features": features,
                "fee": .02, "work": 1})
        nodes[name] = actions
        return name
    root = visit(())
    return {"name": case.name, "root": root, "nodes": nodes}


def build(spec):
    nodes = []
    for name, rows in spec["nodes"].items():
        actions = []
        for row in rows:
            if row["kind"] == "stop":
                actions.append(Stop(row["id"], MomentInterval(row["lower"], row["upper"]),
                                    row["utility"], row["work"]))
            else:
                band = (ProbabilityBand.from_tv(row["nominal"], row["tv_radius"])
                        if row["tv_radius"] is not None else
                        ProbabilityBand(row["nominal"], row["lower"], row["upper"]))
                assert (band.lower, band.upper) == (row["lower"], row["upper"])
                actions.append(Continue(row["id"], row["children"], band, row["factors"],
                                        row["features"], row["fee"], row["work"]))
        nodes.append(Node(name, tuple(actions)))
    return Tree(tuple(nodes), spec["root"], "declared-rectangle:"+spec["name"], EXTENSION)


def public(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {k: public(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [public(v) for v in value]
    return value
