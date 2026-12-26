"""Complete induced finite query grids and exact original winner identities."""
from fractions import Fraction as F
from itertools import product
import math
from reuse_dependencies import reference
from reuse_index import best

ref = reference()


def run(root, owners):
    counts = {}
    for name, (_, owner) in owners.items():
        trace = ref.recording.Trace(root / (name + ".jsonl"))
        inner, queries = owner._complete, 0
        for node, rows in owner.frontiers.items():
            by_id = {r.ordinal: r for r in rows}
            retained = {r.ordinal for r in owner.index[node]}
            if len(retained) + len(owner.index_certificates[node]) != len(rows):
                raise AssertionError("The completed index does not account for every logical record")
            for omitted, representative in owner.index_certificates[node].items():
                r, s = by_id[omitted], by_id[representative]
                if (representative not in retained or s.law_ids != r.law_ids
                        or s.max_work > r.max_work or any(a > b for a, b in zip(s.moments, r.moments))
                        or not (s.utility > r.utility or (s.utility == r.utility and s.ordinal < r.ordinal))):
                    raise AssertionError("A query-index dominance certificate is invalid")
            if not rows:
                continue
            axes = tuple(sorted({F(1, 100), *(r.moments[j] for r in rows),
                                 max(r.moments[j] for r in rows) + 1}) for j in range(len(rows[0].law_ids)))
            thresholds = (None, *sorted({r.utility for r in rows}),
                          math.nextafter(max(r.utility for r in rows), math.inf))
            for bounds, cap, minimum in product(product(*axes),
                    range(1, inner.capacities[node] + 1), thresholds):
                queries += 1
                if queries > 20000:
                    raise RuntimeError("The fixed per-fixture query-originals limit was exceeded")
                original = ref.promises._best(inner, node, rows[0].law_ids, bounds, cap, minimum)
                indexed = best(owner.index, node, rows[0].law_ids, bounds, cap, minimum)
                trace.emit("query_before_assertion", node=node, bounds=bounds, cap=cap, minimum=minimum,
                           original=None if original is None else original.ordinal,
                           indexed=None if indexed is None else indexed.ordinal)
                if indexed is not original:
                    raise AssertionError("The index changed the exact complete-owner winner object")
        counts[name] = queries
    return counts
