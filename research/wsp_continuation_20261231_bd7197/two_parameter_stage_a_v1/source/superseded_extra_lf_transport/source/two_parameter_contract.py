"""Unexecuted exact halfspace proposal. No IO, solver, score or authority."""
from fractions import Fraction

MAX_F32_WORD = 0x7f7fffff
GAMMA_99 = Fraction(99, 2**53-99)
UNDERFLOW = Fraction(196, 2**1074)
FEATURE_LIMIT = Fraction(1) + Fraction(2, 10**12)


def need(ok, text):
    if not ok:
        raise ValueError(text)


def word_value(word):
    need(type(word) is int and 0 <= word < 2**32, "u32, not bool")
    sign = -1 if word >> 31 else 1
    exponent, fraction = (word >> 23) & 255, word & 0x7fffff
    need(exponent != 255, "nonfinite F32")
    mantissa = fraction if exponent == 0 else fraction + 2**23
    shift = -149 if exponent == 0 else exponent - 150
    return sign * (Fraction(mantissa * 2**shift) if shift >= 0
                   else Fraction(mantissa, 2**(-shift)))


def rows_from_bytes(raw):
    need(type(raw) is bytes and len(raw) == 384, "96 F32 payload bytes")
    words = tuple(int.from_bytes(raw[i:i+4], "little")
                  for i in range(0, 384, 4))
    values = tuple(word_value(x) for x in words)
    rows = values[:48], values[48:]
    need(all(x == -y for x,y in zip(*rows)), "centered decoded rows")
    return rows, words


def rational_tuple(value, length, *, positive=False):
    need(type(value) is tuple and len(value) == length, "fixed tuple")
    need(all(type(x) is Fraction for x in value), "exact Fractions only")
    need(not positive or all(x > 0 for x in value), "strictly positive")
    return value


def derive_halfspaces(current_raw, parent_raw, rms, protected_rows):
    """Rows: exact {row_id, sign, required, features}; provenance is external."""
    current, words = rows_from_bytes(current_raw)
    parent, _ = rows_from_bytes(parent_raw)
    rms = rational_tuple(rms,48,positive=True)
    need(all(x == 0 for row in parent for x in row[24:]), "zero-q parent")
    a = tuple(current[1][24+2*k]-current[0][24+2*k] for k in range(12))
    need(all(x >= 0 for x in a), "nonnegative primary only")
    need(all(current[1][25+2*k]-current[0][25+2*k] == -a[k]
             for k in range(12)), "paired primary difference")
    mean = sum(a,Fraction())/12
    u = tuple(x-mean for x in a)
    need(sum(u,Fraction()) == 0, "centered variation")
    old_delta = tuple(current[1][j]-current[0][j]-parent[1][j]+parent[0][j]
                      for j in range(24))
    old_cost = sum((rms[j]*abs(old_delta[j]) for j in range(24)),Fraction())
    cost = tuple(rms[24+2*k]+rms[25+2*k] for k in range(12))
    zero, one = Fraction(), Fraction(1)
    def hs(name, constant, alpha, gamma):
        return dict(name=name,constant=constant,alpha=alpha,gamma=gamma)
    inequalities = [hs("alpha_ge_zero",zero,one,zero),
                    hs("alpha_le_one",one,-one,zero),
                    hs("gamma_ge_zero",zero,zero,one)]
    inequalities += [hs("a_nonnegative_"+str(k),zero,u[k],one)
                     for k in range(12)]
    inequalities.append(hs("original_parent_budget",
        Fraction(4)-old_cost,-sum((c*x for c,x in zip(cost,u)),zero),
        -sum(cost,zero)))
    need(type(protected_rows) is tuple, "fixed protected tuple")
    ids = set()
    for row in protected_rows:
        need(type(row) is dict and set(row) == {
             "row_id","sign","required","features"}, "row schema")
        row_id,sign,required = row["row_id"],row["sign"],row["required"]
        need(type(row_id) is int and row_id not in ids, "unique row id")
        ids.add(row_id)
        need(type(sign) is int and sign in (-1,1), "binary sign, not bool")
        need(type(required) is Fraction and required >= 0, "required margin")
        h = rational_tuple(row["features"],48)
        need(all(abs(x) <= FEATURE_LIMIT for x in h), "feature bound")
        need(all(x >= 0 for x in h[24:]), "nonnegative q")
        b = sum((h[j]*(current[1][j]-current[0][j])
                 for j in range(24)),zero)
        mag = sum((abs(h[j])*(abs(current[0][j])+abs(current[1][j]))
                   for j in range(24)),zero)
        d = tuple(h[24+2*k]-h[25+2*k] for k in range(12))
        m = tuple(h[24+2*k]+h[25+2*k] for k in range(12))
        ca = sign*sum((x*y for x,y in zip(u,d)),zero) \
             - GAMMA_99*sum((x*y for x,y in zip(u,m)),zero)
        cg = sign*sum(d,zero)-GAMMA_99*sum(m,zero)
        c0 = sign*b-GAMMA_99*mag-UNDERFLOW-required
        inequalities.append(hs("protected_"+str(row_id),c0,ca,cg))
    anchor = tuple(x["constant"]+x["alpha"]+x["gamma"]*mean
                   for x in inequalities)
    return dict(schema="hepta.posterior-two-parameter.algebra.v1",
        exact_a=a,exact_mean=mean,exact_u=u,fixed_old_cost=old_cost,
        posterior_cost=cost,halfspaces=tuple(inequalities),
        original_parameter_excesses=anchor,
        original_parameter_pass=all(x >= 0 for x in anchor),
        protected_row_count=len(protected_rows),
        original_old24_words=tuple(words[48*r+j]
                                   for r in range(2) for j in range(24)),
        caller_provenance_authenticated=False,actual_readout_checked=False,
        new_candidate_materialized=False,scientific_execution_admitted=False)


def alpha_zero_interval(halfspaces):
    need(type(halfspaces) is tuple and len(halfspaces) > 0, "halfspaces")
    lower, upper, impossible = Fraction(0), None, []
    for item in halfspaces:
        need(type(item) is dict and set(item) == {
             "name","constant","alpha","gamma"}, "halfspace schema")
        need(type(item["name"]) is str, "name")
        for key in ("constant","alpha","gamma"):
            need(type(item[key]) is Fraction, "exact coefficient")
        c,g = item["constant"],item["gamma"]
        if g > 0:
            lower = max(lower,-c/g)
        elif g < 0:
            upper = -c/g if upper is None else min(upper,-c/g)
        elif c < 0:
            impossible.append(item["name"])
    need(upper is not None, "positive-cost budget must bound gamma")
    return dict(lower=lower,upper=upper,
                empty=bool(impossible) or lower > upper,
                constant_impossible=tuple(impossible),scope="ALPHA_ZERO_ONLY")


def alpha_zero_f32_words(interval):
    need(type(interval) is dict and set(interval) == {
         "lower","upper","empty","constant_impossible","scope"},
         "interval schema")
    lower,upper = interval["lower"],interval["upper"]
    need(type(lower) is Fraction and type(upper) is Fraction
         and lower >= 0 and type(interval["empty"]) is bool, "exact interval")
    need(interval["scope"] == "ALPHA_ZERO_ONLY", "scope")
    need(type(interval["constant_impossible"]) is tuple
         and all(type(x) is str for x in interval["constant_impossible"]),
         "constant constraint identities")
    expected_empty = bool(interval["constant_impossible"]) or lower > upper
    need(interval["empty"] == expected_empty, "consistent interval status")
    if expected_empty:
        return dict(first=None,last=None,count=0,scope="ALPHA_ZERO_ONLY")
    # Positive finite F32 order is monotone; gamma is twice the half-word.
    lo,hi = 0,MAX_F32_WORD+1
    while lo < hi:
        mid = (lo+hi)//2
        if mid <= MAX_F32_WORD and 2*word_value(mid) < lower:
            lo = mid+1
        else:
            hi = mid
    first = lo
    lo,hi = 0,MAX_F32_WORD+1
    while lo < hi:
        mid = (lo+hi)//2
        if mid <= MAX_F32_WORD and 2*word_value(mid) <= upper:
            lo = mid+1
        else:
            hi = mid
    last = lo-1
    if first > last or first > MAX_F32_WORD or last < 0:
        return dict(first=None,last=None,count=0,scope="ALPHA_ZERO_ONLY")
    return dict(first=first,last=last,count=last-first+1,
                scope="ALPHA_ZERO_ONLY",half_word_decode_scale=2,
                actual_guard_checked=False,candidate_materialized=False)

