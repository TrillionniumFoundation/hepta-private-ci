"""Independent retained G+ row verification, with no root construction.

Only the parent's separately authored reader arithmetic is imported.
All original operands are required as explicit arguments; a result cannot
authorize its own input, source identity, or future execution lifecycle.
"""
from fractions import Fraction
import re

import asr_exact as E
import asr_support as S

SCHEMA = "ndu.gplus.finite-control.row.v1"
PARENT_PRODUCER_MF = "8c4330d478ee12b92df96cbb09ea15d7a66b6106b2ac7c6bfaf6e17c3538d418"
ROW_FIELDS = (
    "schema", "row_id", "parent_producer_manifest", "input",
    "positive_indices", "zero_indices", "reduced", "branch",
    "certificate", "value_root", "value",
)
CERTIFICATE_FIELDS = (
    "value_groups", "prefixes", "selected_prefix_index", "active_indices",
    "raw_moments", "constants", "centered", "support_checks",
)


def operands(p, values, h, beta, row_id):
    path = "$." + str(row_id)
    E.need(type(row_id) is str and
           re.fullmatch(r"[A-Za-z0-9_.:/-]{1,160}", row_id) is not None,
           "ROW_ID", path, "Complete bounded external row identity")
    E.need(type(p) in (tuple, list) and type(values) in (tuple, list) and
           1 <= len(p) == len(values) <= 16,
           "DIMENSION", path, "All original coordinates")
    p, values = tuple(p), tuple(values)
    E.need(all(type(x) is Fraction for x in p + values + (h, beta)),
           "OPERAND_TYPE", path, "Exact external Fraction operands")
    for x in p + values + (h, beta):
        E.bounded(x, path)
    E.need(all(x >= 0 for x in p) and E.total(p, path) == 1 and h > 0 and beta >= 0,
           "OPERAND_DOMAIN", path, "Normalized nonnegative p, h positive and beta nonnegative")
    return p, values, path


def verify_point(record, p, values, h, beta, *, row_id):
    p, values, path = operands(p, values, h, beta, row_id)
    E.fields(record, ROW_FIELDS, path)
    E.need(record["schema"] == SCHEMA and record["row_id"] == row_id and
           record["parent_producer_manifest"] == PARENT_PRODUCER_MF,
           "ROW_IDENTITY", path, "Exact new row schema and fixed parent kernel identity")
    original = {"p": [E.wire(x, path) for x in p],
                "v": [E.wire(x, path) for x in values],
                "h": E.wire(h, path), "beta": E.wire(beta, path)}
    E.need(E.same(record["input"], original), "ORIGINAL_OPERANDS", path,
           "The retained input agrees with all separately supplied operands")
    positive = [i for i, x in enumerate(p) if x > 0]
    zeros = [i for i, x in enumerate(p) if x == 0]
    E.need(E.same(record["positive_indices"], positive) and
           E.same(record["zero_indices"], zeros),
           "ZERO_MAPPING", path, "Complete disjoint nominal positive and zero coordinates")
    pp, vv = [p[i] for i in positive], [values[i] for i in positive]
    reduced = {"p": [E.wire(x, path) for x in pp],
               "v": [E.wire(x, path) for x in vv]}
    E.need(E.same(record["reduced"], reduced), "REDUCED_OPERANDS", path,
           "Positive coordinates kept in original order, without renormalization")
    groups = []
    for i in sorted(range(len(pp)), key=lambda j: (vv[j], j)):
        if not groups or vv[groups[-1][0]] != vv[i]:
            groups.append([])
        groups[-1].append(i)
    group_wire = [{"value": E.wire(vv[g[0]], path), "indices": list(g)} for g in groups]
    certificate = record["certificate"]
    E.fields(certificate, CERTIFICATE_FIELDS, path + ".certificate")
    E.need(E.same(certificate["value_groups"], group_wire),
           "ALL_VALUE_TIES", path, "All complete exact value-tie groups from original values")
    chosen, prefixes, coordinates = S.verify_saved_prefixes(
        certificate["prefixes"], certificate["selected_prefix_index"],
        groups, pp, vv, h, beta, path + ".certificate.prefixes")
    for name in ("active_indices", "raw_moments", "constants", "centered", "support_checks"):
        E.need(E.same(certificate[name], chosen["wire"][name]),
               "SELECTED_JOIN", path + "." + name,
               "Selected summary is exactly the independently verified complete prefix")
    c = chosen["constants"]
    if beta == 0:
        E.need(record["branch"] == "BETA_ZERO" and record["value_root"] is None,
               "BETA_ZERO_BRANCH", path, "Exact mean, with no artificial tau division or root")
        lo = hi = c["m"]
        roots = 0
    else:
        E.need(record["branch"] == "POSITIVE_BETA" and c["M"] > 0 and c["H"] > 0,
               "POSITIVE_BRANCH", path, "Strict positive selected tau squared")
        zlo, zhi = E.square_witness(record["value_root"], c["Z"], path + ".value_root")
        shift = E.add(c["m"], E.mul(h, beta, path), path)
        lo, hi = E.sub(shift, zhi, path), E.sub(shift, zlo, path)
        roots = 1
    E.need(E.same(record["value"], E.interval(lo, hi, path)),
           "OPTIMUM_VALUE", path, "Direct support-optimum value from verified square endpoints")
    E.need(0 <= E.sub(hi, lo, path) <= Fraction(1, 1 << 96),
           "VALUE_WIDTH", path, "No wider than one Q96 tick")
    return {"lower": lo, "upper": hi, "rows": 1, "prefixes": prefixes,
            "coordinate_relations": coordinates, "root_pairs": roots}


def verify_interval(record, p, boxes, h, beta, *, row_id):
    path = "$." + str(row_id)
    E.fields(record, ("schema", "row_id", "p", "h", "beta", "boxes",
                      "lower_point", "upper_point", "value"), path)
    E.need(type(row_id) is str and len(row_id) <= 154 and
           type(boxes) in (tuple, list) and 1 <= len(boxes) <= 16,
           "INTERVAL_ROW", path, "Bounded original endpoint row")
    lows, highs = [], []
    for cell in boxes:
        E.need(type(cell) in (tuple, list) and len(cell) == 2 and
               all(type(x) is Fraction for x in cell) and cell[0] <= cell[1],
               "ORIGINAL_BOX", path, "Nonempty exact original coordinate interval")
        lows.append(E.bounded(cell[0], path))
        highs.append(E.bounded(cell[1], path))
    p, _, _ = operands(p, lows, h, beta, row_id + "/lower")
    expected = {"schema": "ndu.gplus.finite-control.interval.v1", "row_id": row_id,
                "p": [E.wire(x, path) for x in p],
                "h": E.wire(h, path), "beta": E.wire(beta, path),
                "boxes": [E.interval(a, b, path) for a, b in zip(lows, highs)]}
    for key, value in expected.items():
        E.need(E.same(record[key], value), "INTERVAL_INPUT_JOIN", path + "." + key,
               "Exact original outer interval request")
    left = verify_point(record["lower_point"], p, lows, h, beta, row_id=row_id + "/lower")
    right = verify_point(record["upper_point"], p, highs, h, beta, row_id=row_id + "/upper")
    lo, hi = left["lower"], right["upper"]
    E.need(lo <= hi and E.same(record["value"], E.interval(lo, hi, path)),
           "MONOTONE_ENDPOINT_JOIN", path, "Global G+ monotonicity applied to both full endpoint witnesses")
    return {"lower": lo, "upper": hi,
            **{key: left[key] + right[key] for key in
               ("rows", "prefixes", "coordinate_relations", "root_pairs")}}
