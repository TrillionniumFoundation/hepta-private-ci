"""Actual F64 marginal words -> fixed 16-atom real law and exact tangents.

No kernel is evaluated. Frozen coefficients are never trained. All words are
interpreted exactly; a derivative is of the real analytic extension, not RNE.
"""
from fractions import Fraction as F
import dg_interval as I
import dg_contract as C


def from_f64_words(words):
    C.need(type(words) in (tuple, list) and len(words) == 4, 'Four complete law-order marginal words')
    u = []
    for word in words:
        C.need(type(word) is str and len(word) == 16, 'F64LE hex word')
        raw = bytes.fromhex(word)
        C.need(raw.hex() == word, 'Canonical original word')
        bits = int.from_bytes(raw, 'little')
        C.need(0x3fb0000000000000 <= bits <= 0x3fee000000000000, 'Actual marginal probability domain')
        exponent = (bits >> 52) & 2047
        mantissa = (bits & ((1 << 52)-1)) | (1 << 52)
        C.need(1019 <= exponent <= 1022, 'Exact positive grid56 exponent')
        grid = mantissa << (exponent-1019)
        u.append(F(grid, 1 << 56))
    result = evaluate(tuple(u))
    result['input_f64le'] = tuple(words)
    return result


def evaluate(u):
    C.need(type(u) in (list, tuple) and len(u) == 4
           and all(type(x) is F and F(1,16) <= x <= F(15,16) for x in u), 'Four exact actual marginals')
    masses, columns, pair_columns = [], [[], [], [], []], [[] for _ in C.PAIR_INDICES]
    independent, interaction = [[], [], [], []], [[], [], [], []]
    for ordinal in range(16):
        bits = tuple((ordinal >> (3-j)) & 1 for j in range(4))
        z = tuple(F(bit)-x for bit,x in zip(bits,u))
        factors = tuple(x if bit else 1-x for bit,x in zip(bits,u))
        base = F(1)
        for factor in factors:
            base = I.bounded(base*factor)
        correction = 1 + sum((c*z[i]*z[j] for (i,j),c in zip(C.PAIR_INDICES,C.PAIR_COEFFICIENTS)),F(0))
        p = I.bounded(base*correction)
        C.need(p >= F(1171,268435456), 'Frozen positive law lower bound')
        masses.append(p)
        for j in range(4):
            first = I.bounded(p*z[j]/(u[j]*(1-u[j])))
            second = I.bounded(-base*sum((c*z[b if a==j else a]
                for (a,b),c in zip(C.PAIR_INDICES,C.PAIR_COEFFICIENTS) if j in (a,b)),F(0)))
            independent[j].append(first); interaction[j].append(second)
            columns[j].append(I.bounded(first+second))
        for j,(a,b) in enumerate(C.PAIR_INDICES):
            pair_columns[j].append(I.bounded(base*z[a]*z[b]))
    C.need(sum(masses,F(0)) == 1 and all(sum(col,F(0)) == 0 for col in columns+pair_columns),
           'Whole mass and tangent normalization')
    return {'u':tuple(u),'p':tuple(masses),'dp':tuple(tuple(x) for x in columns),
            'dp_independent':tuple(tuple(x) for x in independent),
            'dp_interaction':tuple(tuple(x) for x in interaction),
            'dp_dcoefficient_diagnostic':tuple(tuple(x) for x in pair_columns),
            'coefficients_trainable':False,'law_to_project':C.LAW_TO_PROJECT,
            'actual_kernel_calls':0,'derivative_of_RNE_claimed':False}


def jvp(law, du):
    C.need(len(du) == 4 and all(type(x) is F for x in du), 'All four marginal tangents')
    out = tuple(I.bounded(sum((law['dp'][j][i]*du[j] for j in range(4)),F(0))) for i in range(16))
    C.need(sum(out,F(0)) == 0, 'Simplex-tangent JVP')
    return out


def vjp(law, probability_bar):
    C.need(len(probability_bar) == 16, 'All sixteen atom cotangents')
    law_bar = tuple(I.total(I.scale(seed,c) for seed,c in zip(probability_bar,column))
                    for column in law['dp'])
    project_bar = [None]*4
    for j,mode in enumerate(C.LAW_TO_PROJECT):
        project_bar[mode] = law_bar[j]
    return {'marginal_law_order':law_bar,'marginal_project_order':tuple(project_bar),
            'coefficient_diagnostic':tuple(I.total(I.scale(s,c) for s,c in zip(probability_bar,col))
                                          for col in law['dp_dcoefficient_diagnostic']),
            'coefficient_update_allowed':False}
