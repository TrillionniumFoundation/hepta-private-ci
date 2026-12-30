"""Independent Decimal100 fixed-path recurrence, evaluated only after raw audits seal."""
from decimal import Decimal, localcontext
import struct

from .audit_graph import PROFILE_WORDS

ITERATIONS = 80
RESIDUAL_TARGET = Decimal("1e-80")
COMPARISON_SLACK = Decimal("1e-70")


class Reference:
    def __init__(self, profile_words):
        if tuple(profile_words) != PROFILE_WORDS:
            raise ValueError("one predeclared actual binary64 reference profile")
        self.words = tuple(profile_words)
        self.parameters = tuple(Decimal.from_float(struct.unpack(">d",bytes.fromhex(word))[0])
                                for word in self.words)
        self.cache,self.roots,self.lookups = {},[],[]

    def root(self, rhs, label):
        key = (self.words,rhs)
        cached = key in self.cache
        if cached:
            value,index = self.cache[key]
        else:
            delta,rho,lam,_,bound,_ = self.parameters
            a = Decimal(1)+delta*rho
            if rhs > 0:
                raise ValueError("fixed declared negative domain required")
            lower,upper = rhs/(a-delta*lam),rhs/a
            x = (lower+upper)/2
            initial = [str(lower),str(upper)]
            residual = None
            for iteration in range(1,ITERATIONS+1):
                positive,negative = x.exp(),(-x).exp()
                cosh = (positive+negative)/2
                residual = a*x+delta*lam*cosh.ln()-rhs
                if abs(residual) <= RESIDUAL_TARGET:
                    break
                if residual > 0:
                    upper = x
                else:
                    lower = x
                derivative = a+delta*lam*(positive-negative)/(positive+negative)
                candidate = x-residual/derivative
                x = candidate if lower < candidate < upper else (lower+upper)/2
            else:
                raise ArithmeticError("fixed independent Decimal root iteration limit")
            if not -bound <= x <= 0:
                raise ArithmeticError("reference root outside invariant negative range")
            index,value = len(self.roots),x
            self.roots.append(dict(index=index,rhs=str(rhs),value=str(x),residual=str(residual),
                iteration_count=iteration,initial_bracket=initial,decimal_precision=100,
                diagnostic_float_hex=float(x).hex(),diagnostic_float_is_not_an_enclosure=True))
            self.cache[key] = value,index
        self.lookups.append(dict(index=len(self.lookups),label=label,rhs=str(rhs),root_index=index,cache_hit=cached))
        return value

    def evaluate(self, records):
        if len(records) != 27 or self.lookups or self.roots:
            raise ValueError("one complete predeclared evaluation, no reference rerun")
        answers = []
        with localcontext() as ctx:
            ctx.prec = 100
            scale = Decimal(10000000000)
            for row in records:
                value = -Decimal(row["terminal_loss_ticks"])/scale
                for slot in reversed(row["slots"]):
                    value = self.root(value-Decimal(slot["fee_ticks"])/scale,
                                      row["policy"]+":slot:"+str(slot["slot"]))
                generation = value
                complete = self.root(value-Decimal(row["setup_fee_ticks"])/scale,row["policy"]+":setup")
                answers.append(dict(policy=row["policy"],generation=str(generation),full_setup=str(complete)))
        if len(self.lookups) != 999:
            raise ValueError("exactly 27 times 37 independent scalar root requests")
        return dict(schema="hepta.four-baseline-decimal100-reference.v1",profile_words=self.words,
            method="bracketed Newton using Decimal exp/ln; at most80 iterations per unique RHS",
            cache_key="exact tuple(profile words, Decimal RHS value)",lookup_count=len(self.lookups),
            unique_root_count=len(self.roots),root_residual_target=str(RESIDUAL_TARGET),
            interval_comparison_slack=str(COMPARISON_SLACK),all_values=answers,
            lookups=self.lookups,roots=self.roots,
            float_conversion_rule="float(Decimal).hex only diagnostic; compare Decimal.from_float interval endpoints",
            formal_floating_point_enclosure_claim=False)


def check_intervals(reference, intervals):
    if len(intervals) != 27:
        raise ValueError("all sealed policy intervals must be compared")
    rows = []
    with localcontext() as ctx:
        ctx.prec = 100
        for actual,ref in zip(intervals,reference["all_values"]):
            if actual["policy"] != ref["policy"]:
                raise ValueError("fixed reference policy order")
            for kind in ("generation","full_setup"):
                low,high = [Decimal.from_float(x) for x in actual[kind]]
                value = Decimal(ref[kind])
                passed = low-COMPARISON_SLACK <= value <= high+COMPARISON_SLACK
                rows.append(dict(policy=actual["policy"],kind=kind,passed=passed,
                    native_low=str(low),native_high=str(high),reference=str(value)))
    return dict(rows=rows,passed=all(x["passed"] for x in rows),comparisons=len(rows))
