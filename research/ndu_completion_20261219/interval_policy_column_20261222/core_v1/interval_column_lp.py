"""New wide-input profile for interval policy columns; original exact_budget is unchanged."""
from fractions import Fraction
import time

LIMITS = {"columns":8, "input_bits":4096, "fraction_bits":16384,
          "fraction_returns":50000, "work_seconds":20.0}


class Work:
    def __init__(self, deadline):
        self.deadline = deadline
        self.counts = {"fraction_returns":0, "maximum_fraction_bits":0,
                       "constructors":0, "add":0, "sub":0, "mul":0, "div":0,
                       "LP_calls":0, "single_tests":0, "pair_tests":0,
                       "dual_pair_tests":0, "dual_point_tests":0,
                       "dual_column_evaluations":0, "pure_tree_policies":0,
                       "tree_edges":0, "tree_action_values":0}
    def check(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("reference work deadline")
    def seal(self, value):
        self.counts["fraction_returns"] += 1
        bits = max(abs(value.numerator).bit_length(),value.denominator.bit_length())
        self.counts["maximum_fraction_bits"] = max(bits,self.counts["maximum_fraction_bits"])
        if bits > LIMITS["fraction_bits"] or self.counts["fraction_returns"] > LIMITS["fraction_returns"]:
            raise ValueError("reference Fraction return cap")
        self.check()
        return value
    def q(self, n, d=1):
        self.check()
        if type(n) is not int or type(d) is not int or d <= 0:
            raise ValueError("exact integer numerator and positive denominator")
        self.counts["constructors"] += 1
        return self.seal(Fraction(n,d))
    def op(self, name, a, b):
        self.check()
        self.counts[name] += 1
        if name == "add": value = a+b
        elif name == "sub": value = a-b
        elif name == "mul": value = a*b
        elif name == "div": value = a/b
        else: raise ValueError("unknown arithmetic")
        return self.seal(value)
    def total(self, values):
        result = self.q(0)
        for value in values:
            result = self.op("add",result,value)
        return result


def input_columns(columns, b):
    if type(columns) is not list or not 1 <= len(columns) <= LIMITS["columns"]:
        raise ValueError("finite column count")
    ids = []
    for name,m,c in columns:
        if type(name) is not str or not name or len(name) > 64 or name in ids:
            raise ValueError("unique bounded column IDs")
        ids.append(name)
        if type(m) is not Fraction or m <= 0:
            raise ValueError("positive rational moment required")
        if type(c) is not Fraction:
            raise ValueError("rational physical cost required")
    values = [b]+[v for _,m,c in columns for v in (m,c)]
    if any(type(v) is not Fraction or
           max(abs(v.numerator).bit_length(),v.denominator.bit_length()) > LIMITS["input_bits"]
           for v in values):
        raise ValueError("rational input bit cap")


def solve(columns, b, w):
    w.check()
    w.counts["LP_calls"] += 1
    input_columns(columns,b)
    n,zero,one = len(columns),w.q(0),w.q(1)
    primal, dual_pairs = [], []
    for i,(_,m,c) in enumerate(columns):
        w.check(); w.counts["single_tests"] += 1
        if c <= b:
            x = [zero]*n; x[i] = one
            primal.append({"support":[i],"x":x,"moment":m,"cost":c})
    lambdas = {zero}
    for i in range(n):
        for j in range(i+1,n):
            w.check(); w.counts["pair_tests"] += 1
            mi,ci = columns[i][1:]
            mj,cj = columns[j][1:]
            if (ci < b < cj) or (cj < b < ci):
                d = w.op("sub",cj,ci)
                xi = w.op("div",w.op("sub",cj,b),d)
                xj = w.op("div",w.op("sub",b,ci),d)
                x = [zero]*n; x[i],x[j] = xi,xj
                value = w.op("add",w.op("mul",xi,mi),w.op("mul",xj,mj))
                cost = w.op("add",w.op("mul",xi,ci),w.op("mul",xj,cj))
                primal.append({"support":[i,j],"x":x,"moment":value,"cost":cost})
            w.counts["dual_pair_tests"] += 1
            if ci != cj:
                lam = w.op("div",w.op("sub",mj,mi),w.op("sub",ci,cj))
                if lam >= zero:
                    lambdas.add(lam)
                    dual_pairs.append({"pair":[i,j],"lambda":lam})
    dual = []
    for lam in sorted(lambdas):
        w.check(); w.counts["dual_point_tests"] += 1
        lines = []
        for _,m,c in columns:
            w.counts["dual_column_evaluations"] += 1
            lines.append(w.op("add",m,w.op("mul",lam,c)))
        floor = min(lines)
        value = w.op("sub",floor,w.op("mul",lam,b))
        dual.append({"lambda":lam,"floor":floor,"value":value,
                     "minimizers":[i for i,v in enumerate(lines) if v == floor]})
    result = {"scope":"optimal only over supplied complete finite columns",
        "columns":columns,"budget":b,"primal_vertices":primal,"dual_candidates":dual,
        "nonnegative_intersections":dual_pairs,
        "enumeration":{"single_tests":n,"pair_tests":n*(n-1)//2,
                       "dual_pair_tests":n*(n-1)//2,"dual_points":len(dual)}}
    minimum_cost = min(c for _,_,c in columns)
    if not primal:
        if minimum_cost <= b:
            raise ValueError("inconsistent primal enumeration")
        result.update(status="infeasible",optimal=None,dual_optimal=None,
            dual_ray={"direction":one,"lower_intercept":min(m for _,m,_ in columns),
                      "lower_slope":w.op("sub",minimum_cost,b)})
    else:
        best = min(primal,key=lambda r:(r["moment"],len(r["support"]),tuple(r["support"])))
        price = dual[0]
        for row in dual[1:]:
            if row["value"] > price["value"] or (row["value"] == price["value"] and row["lambda"] < price["lambda"]):
                price = row
        if best["moment"] != price["value"]:
            raise ValueError("exact primal/dual mismatch")
        result.update(status="optimal",optimal=best,dual_optimal=price,dual_ray=None)
    w.check()
    return result


def verify(columns, b, result, w):
    """Independent feasibility/weak-dual certificate check; no vertex search."""
    w.check()
    input_columns(columns,b)
    zero,one = w.q(0),w.q(1)
    if result["columns"] != columns or result["budget"] != b:
        raise ValueError("certificate column/budget identity")
    if result["status"] == "infeasible":
        ray = result["dual_ray"]
        slope,intercept = ray["lower_slope"],ray["lower_intercept"]
        if result["optimal"] is not None or result["dual_optimal"] is not None:
            raise ValueError("infeasible cannot have a finite optimum")
        if any(type(v) is not Fraction for v in (ray["direction"],slope,intercept)) or ray["direction"] != one or slope <= zero:
            raise ValueError("positive infeasibility ray")
        for _,m,c in columns:
            if m < intercept or w.op("sub",c,b) < slope:
                raise ValueError("infeasibility lower ray")
        return {"verified":True,"kind":"infeasible; dual grows without bound"}
    if result["status"] != "optimal":
        raise ValueError("unknown certificate status")
    primal,dual = result["optimal"],result["dual_optimal"]
    x,lam = primal["x"],dual["lambda"]
    if type(lam) is not Fraction or len(x) != len(columns) or any(type(v) is not Fraction or v < zero for v in x):
        raise ValueError("mixture nonnegativity/shape")
    if w.total(x) != one or lam < zero:
        raise ValueError("mixture mass or nonnegative multiplier")
    moment = w.total([w.op("mul",v,m) for v,(_,m,c) in zip(x,columns)])
    cost = w.total([w.op("mul",v,c) for v,(_,m,c) in zip(x,columns)])
    if cost > b or moment != primal["moment"] or cost != primal["cost"]:
        raise ValueError("physical feasible mixture")
    lines = [w.op("add",m,w.op("mul",lam,c)) for _,m,c in columns]
    value = w.op("sub",min(lines),w.op("mul",lam,b))
    if min(lines) != dual["floor"] or value != dual["value"] or value != moment:
        raise ValueError("matching exact weak-dual bound")
    support = [i for i,v in enumerate(x) if v != zero]
    if support != primal["support"] or len(support) > 2:
        raise ValueError("selected optimal support at most two")
    if w.op("mul",lam,w.op("sub",cost,b)) != zero:
        raise ValueError("budget complementary slackness")
    if any(lines[i] != dual["floor"] for i in support):
        raise ValueError("positive weights minimize same priced moment")
    return {"verified":True,"kind":"feasible primal equals global weak-dual lower bound"}
