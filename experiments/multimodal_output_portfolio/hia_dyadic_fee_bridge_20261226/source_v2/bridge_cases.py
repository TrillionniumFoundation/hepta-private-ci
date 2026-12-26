"""Fixed bounded fixtures. Definitions only; no module-level scientific calls."""
from fractions import Fraction as Q

def positives():
    costs = (Q(0), Q(1,2000), Q(15,2000), Q(16,2000),
             Q(34,2000), Q(52,2000), Q(1))
    shapes = (
        ("certain_zero", 0, 1, Q(1), Q(256), Q(64)),
        ("certain_one", 1, 1, Q(0), Q(1), Q(0)),
        ("half_rational", 1, 2, Q(1,3), Q(2,3), Q(128)),
        ("upper_range", 255, 256, Q(256), Q(1786,7), Q(256)),
    )
    return tuple(("P%02d_%s" % (i, label),
        {"cost": cost, "n": n, "d": d, "child0": a, "child1": b, "parent": p})
        for i, cost in enumerate(costs) for label,n,d,a,b,p in shapes)

def input_refusals():
    base = {"cost": Q(0), "n": 1, "d": 2,
            "child0": Q(1), "child1": Q(1), "parent": Q(2)}
    edits = (
        ("cost_float", "cost", 0.0),
        ("cost_negative", "cost", Q(-1)),
        ("cost_above_one", "cost", Q(1001,1000)),
        ("cost_input_width", "cost", Q(1,1<<129)),
        ("probability_bool", "n", True),
        ("zero_denominator", "d", 0),
        ("large_denominator", "d", 257),
        ("numerator_exceeds_denominator", "n", 3),
        ("negative_child", "child0", Q(-1)),
        ("float_child", "child1", 1.0),
        ("large_parent", "parent", Q(257)),
        ("child_input_width", "child0", Q(1,1<<129)),
    )
    return tuple((name, dict(base, **{key:value})) for name,key,value in edits)

def fee_literals():
    scale = 1<<128
    return (("Q_exact", scale, 1024),
            ("Q_one_bit", scale+1, 1025),
            ("Q_top_interval", 55*scale-1, 56320),
            ("Q_outside_bound", 55*scale, None))

def wire_refusals():
    return (
        ("W_unreduced", {"type":"fraction","numerator":"2","denominator":"4"}),
        ("W_zero_denominator", {"type":"fraction","numerator":"1","denominator":"0"}),
        ("W_leading_zero", {"type":"integer","decimal":"01"}),
        ("W_oversized_integer", {"type":"integer","decimal":str(1<<513)}),
    )
