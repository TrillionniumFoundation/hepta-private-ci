"""Static exact adapter for the proposed560 root-subset TV rows.
No launcher. No solver. Not executed or imported during preparation.
A future separately frozen producer must authenticate the original byte inputs,
resource contract, inherited variance proof, numerical run and exact dual.
"""
from fractions import Fraction
from itertools import combinations
from copy import deepcopy

F = Fraction
ROOT_PAIRS = tuple(combinations(range(8), 2))
ACTION_PAIRS = tuple(combinations(range(5), 2))

def require(ok, message):
    if not ok:
        raise ValueError(message)

def fraction(pair):
    require(type(pair) is list and len(pair) == 2 and all(type(s) is str for s in pair),
            "canonical rational pair")
    n, d = map(int, pair)
    q = F(n, d)
    require(d > 0 and [str(q.numerator), str(q.denominator)] == pair,
            "reduced positive denominator")
    return q

def save(q):
    return [str(q.numerator), str(q.denominator)]

def f32_real_word(raw):
    """Integer-only exact interpretation; independent of hardwarefloat."""
    require(type(raw) is bytes and len(raw) == 4, "one exact F32 word")
    bits = int.from_bytes(raw, "little")
    sign = -1 if bits >> 31 else 1
    exponent = (bits >> 23) & 255
    mantissa = bits & ((1 << 23) - 1)
    require(exponent != 255, "finite original feature word")
    if exponent == 0:
        return F(sign*mantissa, 1 << 149)
    significand = (1 << 23) + mantissa
    power = exponent - 150
    return F(sign*significand*(1 << power)) if power >= 0 else F(sign*significand, 1 << (-power))

def sparse(raw, columns=424):
    coefficients = {}
    for term in raw["terms"]:
        require(type(term) is list and len(term) == 3, "sparse triple")
        j, n, d = term
        require(type(j) is int and 0 <= j < columns and j not in coefficients,
                "unique valid column")
        value = fraction([n, d])
        require(value != 0, "nonzero coefficient")
        coefficients[j] = value
    return tuple(sorted(coefficients.items())), fraction(raw["rhs"])

def exact_row(coefficients, rhs):
    return {"terms": [[j, *save(v)] for j,v in sorted(coefficients.items()) if v],
            "rhs": save(rhs)}

def build_root_subset_extension(root_state_hex, root_feature_hex, matrix, audit_pairs, old_system):
    """Return a new exact system and all560 witnesses; mutate no supplied object."""
    require(len(root_state_hex) == len(root_feature_hex) == 8, "all8 roots")
    require(len(matrix["variables"]) == 360 and len(matrix["E"]) == 232 and
            len(matrix["F"]) == 2112, "original complete physical system")
    require(old_system["variables"] == 424 and old_system["E_rows"] == 232 and
            old_system["F_rows"] == 3624 and old_system["nonnegative_variables"] is True and
            len(old_system["all_exact_E"]) == 232 and len(old_system["all_exact_new_F"]) == 3624,
            "accepted variance LP dimensions")
    require(old_system["no_delta_gamma_P15_added"] is True, "original upper class")
    for i, original in enumerate(matrix["E"]):
        require(sparse(original) == sparse(old_system["all_exact_E"][i]), "all original E retained")
    for i, original in enumerate(matrix["F"]):
        require(sparse(original) == sparse(old_system["all_exact_new_F"][i]), "all original F retained")
    require(old_system["objective_terms"] == [[j, "1", "8"] for j in range(416, 424)],
            "original implicit-only objective")
    one, zero = bytes.fromhex("0000803f"), bytes(4)
    states = []
    for state_hex, feature_hex in zip(root_state_hex, root_feature_hex):
        require(type(state_hex) is str and type(feature_hex) is str, "root bytes hex")
        state = bytes.fromhex(state_hex)
        require(len(state) == 64 and state.hex() == state_hex and
                feature_hex == (state+one+zero+one*4).hex(), "exact same root budget and masks")
        states.append([f32_real_word(state[4*i:4*i+4]) for i in range(16)])
    coupling = matrix["root_coupling"]
    require(fraction(coupling["coefficient"]) == F(33, 16) and
            coupling["new_rows"] == 280 and len(coupling["pairs"]) == len(audit_pairs) == 28,
            "original audited root constants")
    rows, witnesses, distances = [], [], []
    for pair_index, (c, d) in enumerate(ROOT_PAIRS):
        distance = sum((abs(a-b) for a,b in zip(states[c],states[d])), F())
        limit = F(33,16)*distance
        expected_pair = {"contexts": [c,d], "h16_l1": save(distance), "q_coordinate_bound": save(limit)}
        require(coupling["pairs"][pair_index] == expected_pair and audit_pairs[pair_index] == expected_pair,
                "original and independently audited exact pair distance")
        distances.append(expected_pair)
        for action in range(5):
            for sign_index, sign in enumerate((1,-1)):
                index = 1832+10*pair_index+2*action+sign_index
                raw = matrix["F"][index]
                require(raw["kind"] == "shared_root_lipschitz" and raw["contexts"] == [c,d] and
                        raw["action"] == action and raw["sign"] == sign and
                        sparse(raw) == sparse(exact_row({45*c+action:F(sign),45*d+action:F(-sign)},-limit)),
                        "all280 original singleton rows preserved with same RHS")
        for a, b in ACTION_PAIRS:
            for sign in (1,-1):
                coeff = {45*c+a:F(sign),45*c+b:F(sign),45*d+a:F(-sign),45*d+b:F(-sign)}
                raw = exact_row(coeff, -limit)
                rows.append(raw)
                witnesses.append({"new_F_index": 3624+len(rows)-1, "contexts": [c,d],
                                  "action_subset": [a,b], "sign": sign, "distance": save(distance),
                                  "limit": save(limit), "root_reaches": [["1","1"],["1","1"]],
                                  "proof": "shared subset-softmax gradient L1<=1/2; weightbox4",
                                  "row": deepcopy(raw)})
    require(len(rows) == len(witnesses) == 560, "complete560 fixed subset directions")
    E = deepcopy(old_system["all_exact_E"])
    old_F = deepcopy(old_system["all_exact_new_F"])
    G = old_F+rows
    for j in range(424):
        require(sparse(G[3200+j]) == (((j,F(-1)),),F(-1)), "same424 unit-upper repair rows")
    require(G[:3624] == old_system["all_exact_new_F"] and len(G) == 4184,
            "all old exact row objects retained without modifications")
    return {"variables":424, "E_rows":232, "F_rows":4184, "all_exact_E":E, "all_exact_F":G,
            "objective_terms":deepcopy(old_system["objective_terms"]),
            "nonnegative_variables":True, "appended_subset_rows":rows,
            "all560_witnesses":witnesses, "all28_original_pair_constants":distances,
            "existing280_singleton_rows_not_counted_as_new":True,
            "all160_alias_equalities_preserved":True, "no_delta_gamma_P15_added":True,
            "new_columns":0, "new_equalities":0, "new_inequalities":560,
            "solver_R_or_model_calls_performed_by_this_adapter":0,
            "strict_current_catalog_nonimplication_proved":False,
            "new_upper_improvement_proved":False}
