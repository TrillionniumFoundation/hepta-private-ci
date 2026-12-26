"""Eight small menus with independent hand-written rational witnesses."""
from fractions import Fraction as F
from exact_portfolio import Route


def cases():
    def row(name, routes, ceiling, weights, loss, moment, price, intercept):
        return {"name": name, "routes": tuple(Route(n, F(a), F(z)) for n, a, z in routes),
                "ceiling": F(ceiling), "expected": {
                    "feasible": True, "weights": tuple(F(w) for w in weights),
                    "loss": F(loss), "moment": F(moment),
                    "price": F(price), "intercept": F(intercept)}}
    return (
        row("single_slack", (("one", 3, 2),), 3, (1,), 3, 2, 0, 3),
        row("single_boundary", (("one", 3, 2),), 2, (1,), 3, 2, 0, 3),
        {"name": "infeasible", "routes": (Route("a", F(1), F(2)),
                                              Route("b", F(2), F(3))),
         "ceiling": F(1), "expected": {"feasible": False, "minimum": F(2)}},
        row("unique_active_pair", (("safe", 5, 1), ("risky", 1, 5),
                                    ("dominated", 4, 4)),
            3, (F(1, 2), F(1, 2), 0), 3, 3, 1, 6),
        row("same_external_moment", (("a", 4, 2), ("b", 1, 2), ("c", 3, 2)),
            2, (0, 1, 0), 1, 2, 0, 1),
        row("tie_selects_first_vertex", (("a", 2, 1), ("b", 2, 3)),
            2, (1, 0), 2, 1, 0, 2),
        row("boundary_dual_interval", (("boundary", 2, 2), ("unsafe", 1, 3),
                                       ("safe", 4, 1)),
            2, (1, 0, 0), 2, 2, 1, 4),
        row("four_route_lower_envelope", (("a", 7, 1), ("b", 3, 2),
                                           ("c", 2, 4), ("d", 1, 8)),
            3, (0, F(1, 2), F(1, 2), 0), F(5, 2), 3, F(1, 2), 4),
    )
