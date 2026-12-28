"""SOURCE ONLY. A declared rational research objective, not NDU substitution.

Supported monotone expressions are exact constants, value coordinates,
positive weighted sums, min and max. Their domain is all rational vectors.
No data-driven objective choice, normalization, clipping or new risk proxy.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import f32_coordinate_interval as ranks
from planner_contracts import need


class CountProxy(dict):
    """Preserve original helper counter names, charge each increment first."""
    def __init__(self, meter):
        super().__init__()
        self.meter = meter

    def __setitem__(self, key, value):
        previous = self.get(key,0)
        need(type(value) is int and value >= previous, "monotone helper counter")
        self.meter.take("rank_helper_"+key,value-previous)
        super().__setitem__(key,value)


@dataclass(frozen=True)
class Expr:
    kind: str
    payload: object

    def evaluate(self, vectors, meter):
        meter.take("objective_expression_evaluations")
        if self.kind == "constant":
            return self.payload
        if self.kind == "value":
            w,l,s = self.payload
            return meter.fraction(vectors[(w,l)][s])
        if self.kind == "sum":
            terms,bias = self.payload
            out = bias
            for weight,expr in terms:
                meter.take("objective_rational_products_and_sums")
                product = meter.fraction(weight*expr.evaluate(vectors,meter))
                out = meter.fraction(out+product)
            return out
        values = tuple(e.evaluate(vectors,meter) for e in self.payload)
        return min(values) if self.kind == "min" else max(values)


def parse_expression(spec, context, meter, depth=0):
    need(type(spec) is dict and depth <= 32, "bounded frozen monotone expression")
    meter.take("objective_expression_nodes_admitted")
    kind = spec["kind"]
    if kind == "constant":
        need(set(spec) == {"kind","value_exact"} and type(spec["value_exact"]) is str,
             "exact literal objective constant")
        return Expr(kind,meter.fraction(F(spec["value_exact"]))),set()
    if kind == "value":
        need(set(spec) == {"kind","world_id","law_id","state"}, "fixed complete value identity")
        key = spec["world_id"],spec["law_id"],spec["state"]
        extent = {(w.world_id,l.law_id):l.core["n"] for w in context.worlds for l in w.laws}
        need(key[:2] in extent and type(key[2]) is int and 0 <= key[2] < extent[key[:2]],
             "objective component belongs to frozen worlds/laws")
        return Expr(kind,key),{key}
    if kind == "sum":
        need(set(spec) == {"kind","terms","bias_exact"} and spec["terms"], "nonempty fixed weighted sum")
        terms, leaves = [], set()
        for row in spec["terms"]:
            need(set(row) == {"weight_exact","expression"} and type(row["weight_exact"]) is str,
                 "exact positive weight")
            weight = meter.fraction(F(row["weight_exact"]))
            need(weight > 0, "positive frozen weights; no hidden zero-weight objective axes")
            child, used = parse_expression(row["expression"],context,meter,depth+1)
            terms.append((weight,child)); leaves |= used
        need(type(spec["bias_exact"]) is str, "exact literal bias")
        return Expr(kind,(tuple(terms),meter.fraction(F(spec["bias_exact"])))),leaves
    need(kind in ("min","max") and set(spec) == {"kind","terms"} and spec["terms"],
         "only fixed min/max or positive sums supported")
    terms, leaves = [], set()
    for row in spec["terms"]:
        child, used = parse_expression(row,context,meter,depth+1)
        terms.append(child); leaves |= used
    return Expr(kind,tuple(terms)),leaves


def storage_word(family, rank):
    word = ranks.rank_word(rank)
    if rank == ranks.K and (family.original_word & ranks.MAG) == 0:
        word = family.original_word
    need(ranks.finite_word_rank(word) == rank, "merged-zero policy preserves numeric rank")
    return word


@dataclass(frozen=True)
class ResearchObjective:
    expression: Expr
    penalty: F
    secondary: str
    base_squared_distance: F
    reference: tuple
    parent: tuple
    mode: str
    external_threshold: object

    @classmethod
    def from_spec(cls, spec, context, meter):
        need(spec["kind"] == "research_exact_value_l2" and
             spec["reference_checkpoint_sha256"] == context.reference.checkpoint.sha256,
             "declared complete reference and research-only score")
        expr, leaves = parse_expression(spec["expression"],context,meter)
        required = {(w.world_id,l.law_id) for w in context.worlds for l in w.laws}
        need({x[:2] for x in leaves} == required, "both fixed laws of every declared world contribute")
        need(type(spec["lambda_exact"]) is str, "literal exact lambda")
        penalty = meter.fraction(F(spec["lambda_exact"]))
        need(penalty >= 0, "nonnegative edit penalty")
        secondary = spec["secondary"]
        need(secondary in ("full_l2_then_coordinate_rank_word","coordinate_rank_word"),
             "explicit tie order, including lambda zero")
        mode = spec["search_mode"]
        need(mode in ("domain_argmax","beat_external_threshold"), "explicit conclusion target")
        outside = spec.get("external_threshold_exact")
        need((outside is None and mode == "domain_argmax") or
             (type(outside) is str and mode == "beat_external_threshold"), "external threshold is not incumbent")
        if outside is not None: outside = meter.fraction(F(outside))
        need(len(context.parent.values) == len(context.reference.values) == 4324,
             "complete parameter displacement, no omitted fixed body/B contribution")
        total = F(0)
        for x,r in zip(context.parent.values,context.reference.values):
            meter.take("complete_parameter_distance_terms")
            d = meter.fraction(x-r)
            total = meter.fraction(total+meter.fraction(d*d))
        return cls(expr,penalty,secondary,total,context.reference.values,
                   context.parent.values,mode,outside)

    def distance(self, family, rank, meter):
        j = family.parameter_index
        meter.take("coordinate_distance_replacements")
        old = meter.fraction(self.parent[j]-self.reference[j])
        new = meter.fraction(ranks.rank_value(rank)-self.reference[j])
        old_square,new_square = meter.fraction(old*old),meter.fraction(new*new)
        result = meter.fraction(meter.fraction(self.base_squared_distance-old_square)+new_square)
        need(result >= 0, "complete exact squared displacement nonnegative")
        return result

    def nearest_ranks(self, family, lo, hi, meter):
        """All (at most two) closest finite numeric ranks. RN-even is only
        a seed; an independent adjacent-distance check implements our own tie.
        """
        counter = CountProxy(meter)
        target = self.reference[family.parameter_index]
        meter.take("nearest_rank_intents")
        chosen = ranks.nearest_rank(target,lo,hi,counter)
        best = meter.fraction((ranks.rank_value(chosen)-target)**2)
        possibilities = []
        for k in (chosen-1,chosen,chosen+1):
            if lo <= k <= hi:
                meter.take("nearest_rank_neighbor_square_checks")
                if meter.fraction((ranks.rank_value(k)-target)**2) == best:
                    possibilities.append(k)
        need(possibilities and len(possibilities) <= 2, "complete closest numeric ranks")
        meter.take("nearest_rank_returns")
        return tuple(possibilities)

    def minimum_distance(self, family, lo, hi, meter):
        k = self.nearest_ranks(family,lo,hi,meter)[0]
        return self.distance(family,k,meter)

    def cell_representative(self, family, lo, hi, meter):
        meter.take("constant_cell_parameter_hypotheses")
        if self.penalty == 0 and self.secondary == "coordinate_rank_word":
            return lo
        # Positive lambda or an explicitly declared L2 secondary objective.
        return min(self.nearest_ranks(family,lo,hi,meter))

    def upper_bound(self, family, lo, hi, bounds, meter):
        optimistic = {key:b.upper for key,b in bounds.items()}
        base = self.expression.evaluate(optimistic,meter)
        if self.penalty == 0: return base
        minimum = self.minimum_distance(family,lo,hi,meter)
        return meter.fraction(base-self.penalty*minimum)

    def score(self, family, rank, exact_values, meter):
        if self.penalty == 0: return self.expression.evaluate(exact_values,meter)
        return meter.fraction(self.expression.evaluate(exact_values,meter)-
                              self.penalty*self.distance(family,rank,meter))

    def tie_key(self, family, rank, meter):
        tail = (family.coordinate,rank,storage_word(family,rank))
        if self.secondary == "coordinate_rank_word": return tail
        return (self.distance(family,rank,meter),)+tail
