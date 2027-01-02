"""Unexecuted primary12 protected-domain builder. No IO/score/solver.
Provenance is supplied by an independently frozen owner, never a caller flag.
"""
from fractions import Fraction
from . import two_parameter_contract as T

DIM = 12
MAX_ROWS = 379
MAX_INPUT_BITS = 32768
MAX_WORK_BITS = 1 << 20

class BoundStop(ValueError):
    """Resource/size rejection is NOT a mathematical infeasibility result."""

def need(ok, label):
    if not ok:
        raise ValueError(label)

def bounded(x, work=False):
    need(type(x) is Fraction, "Exact Fraction required; bool/float rejected")
    cap = MAX_WORK_BITS if work else MAX_INPUT_BITS
    if abs(x.numerator).bit_length() > cap or x.denominator.bit_length() > cap:
        raise BoundStop("NOT_CHECKED_SIZE_LIMIT")
    return x

def add(x, y):
    return bounded(x+y, True)

def mul(x, y):
    return bounded(x*y, True)

def dot(x, y):
    need(len(x) == len(y), "Dot dimension")
    value = Fraction()
    for a, b in zip(x, y):
        value = add(value, mul(a, b))
    return value

def vector(x, positive=False):
    need(type(x) is tuple and len(x) == DIM, "Exact 12-tuple")
    for a in x:
        bounded(a)
        need(not positive or a > 0, "Positive diagonal/cost")
    return x

def validate_domain(domain):
    need(type(domain) is dict and domain.get("schema") == "hepta.primary12.domain.v1",
         "Domain schema")
    rows = domain.get("rows")
    need(type(rows) is tuple and 1 <= len(rows) <= MAX_ROWS, "Finite domain rows")
    vector(domain.get("a0"))
    vector(domain.get("cost"), True)
    vector(domain.get("hessian_diagonal"), True)
    names = set()
    for row in rows:
        need(type(row) is dict and set(row) == {
            "name", "constant", "coefficients", "origin"}, "Row schema")
        name = row["name"]
        need(type(name) is str and 0 < len(name) <= 128 and name not in names,
             "Unique bounded row name")
        names.add(name)
        bounded(row["constant"])
        vector(row["coefficients"])
        need(type(row["origin"]) is dict, "Origin metadata")
    return rows

def slacks(domain, point):
    vector(point)
    return tuple(add(row["constant"], dot(row["coefficients"], point))
                 for row in validate_domain(domain))

def derive_primary12(current_raw, parent_raw, rms, protected_rows):
    """Consumes only exact frozen TRAIN features; never exposed evaluation rows.

    protected_rows has 354 {row_id, original_index, role, sign, required, features}.
    The owner must bind these values to original 384 TRAIN and archived constraints.
    """
    current, words = T.rows_from_bytes(current_raw)
    parent, _ = T.rows_from_bytes(parent_raw)
    rms = T.rational_tuple(rms, 48, positive=True)
    for x in rms:
        bounded(x)
    need(all(x == 0 for row in parent for x in row[24:]), "Original zero-q parent")
    a0 = tuple(current[1][24+2*k]-current[0][24+2*k] for k in range(DIM))
    vector(a0)
    need(all(x >= 0 for x in a0), "Current primary nonnegative")
    need(all(current[1][25+2*k]-current[0][25+2*k] == -a0[k]
             for k in range(DIM)), "Current paired template")
    old_delta = tuple(current[1][j]-current[0][j]-parent[1][j]+parent[0][j]
                      for j in range(24))
    old_cost = sum((rms[j]*abs(old_delta[j]) for j in range(24)), Fraction())
    cost = tuple(rms[24+2*k]+rms[25+2*k] for k in range(DIM))
    hessian = tuple((rms[24+2*k]**2+rms[25+2*k]**2)/2 for k in range(DIM))
    vector(cost, True); vector(hessian, True)
    zero, one = Fraction(), Fraction(1)
    rows = []
    def row(name, constant, coefficients, origin):
        bounded(constant); vector(coefficients)
        rows.append(dict(name=name, constant=constant,
                         coefficients=coefficients, origin=origin))
    for k in range(DIM):
        row("a_nonnegative_"+str(k), zero,
            tuple(one if j == k else zero for j in range(DIM)),
            {"kind":"NONNEGATIVE_PRIMARY_TYPE", "coordinate":k})
    row("original_parent_budget", Fraction(4)-old_cost,
        tuple(-x for x in cost), {"kind":"ORIGINAL_PARENT_L1_BUDGET", "budget":4})
    need(type(protected_rows) is tuple and len(protected_rows) == 354,
         "Exactly original 354 protected rows")
    ids, indices = set(), set()
    for item in protected_rows:
        need(type(item) is dict and set(item) == {
            "row_id","original_index","role","sign","required","features"},
             "Exact original protected row schema")
        ident, index = item["row_id"], item["original_index"]
        need(type(ident) is int and 0 <= ident < 2**64 and ident not in ids,
             "Unique original row id")
        need(type(index) is int and 0 <= index < 384 and index not in indices,
             "Unique original TRAIN index")
        ids.add(ident); indices.add(index)
        role, sign, required = item["role"], item["sign"], item["required"]
        need(type(role) is str and 0 < len(role) <= 128, "Original role metadata")
        need(type(sign) is int and sign in (-1,1), "Original sign")
        bounded(required); need(required >= 0, "Original required")
        h = T.rational_tuple(item["features"], 48)
        for x in h:
            bounded(x)
        need(all(abs(x) <= T.FEATURE_LIMIT for x in h), "Original feature bound")
        need(all(x >= 0 for x in h[24:]), "Stored nonnegative q")
        b = sum((h[j]*(current[1][j]-current[0][j]) for j in range(24)), zero)
        magnitude = sum((abs(h[j])*(abs(current[0][j])+abs(current[1][j]))
                         for j in range(24)), zero)
        d = tuple(h[24+2*k]-h[25+2*k] for k in range(DIM))
        m = tuple(h[24+2*k]+h[25+2*k] for k in range(DIM))
        coefficients = tuple(sign*d[k]-T.GAMMA_99*m[k] for k in range(DIM))
        constant = sign*b-T.GAMMA_99*magnitude-T.UNDERFLOW-required
        row("protected_"+str(ident), constant, coefficients,
            {"kind":"ORIGINAL_PROTECTED_TRAIN_ROW", "row_id":ident,
             "original_index":index, "role":role, "sign":sign})
    need(len(rows) == 367, "Original contract row count")
    maximum_a = Fraction((2**24-1)*2**105)
    for k in range(DIM):
        row("finite_halfword_max_"+str(k), maximum_a,
            tuple(-one if j == k else zero for j in range(DIM)),
            {"kind":"FINITE_F32_HALFWORD_HULL", "coordinate":k})
    domain = dict(schema="hepta.primary12.domain.v1", rows=tuple(rows), a0=a0,
        cost=cost, hessian_diagonal=hessian, old_cost=old_cost,
        original_old24_words=tuple(words[48*r+j] for r in range(2) for j in range(24)),
        original_contract_rows=367, finite_word_hull_rows=12,
        original_protected_rows=354, caller_provenance_authenticated=False,
        actual_readout_checked=False, physical_candidate_materialized=False,
        scientific_execution_admitted=False)
    need(all(x >= 0 for x in slacks(domain, a0)),
         "SOURCE_OR_PROTECTION_MISMATCH: current same-source anchor failed")
    return domain

def objective(domain, kind):
    validate_domain(domain)
    need(kind in ("MIN_ORIGINAL_POSTERIOR_L1", "MIN_PARENT_POSTERIOR_WEIGHTED_L2"),
         "Only the two predeclared analysis objectives")
    if kind == "MIN_ORIGINAL_POSTERIOR_L1":
        return dict(kind=kind, linear=domain["cost"],
                    diagonal=tuple(Fraction() for _ in range(DIM)))
    return dict(kind=kind, linear=tuple(Fraction() for _ in range(DIM)),
                diagonal=domain["hessian_diagonal"])
