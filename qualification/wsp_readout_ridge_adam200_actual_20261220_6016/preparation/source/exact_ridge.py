"""One fixed8 exact ridge solve and five objective evaluations; no calls at import.

Only integer arithmetic is used in the matrix solve and objective oracle.
Finite F64 original words are interpreted exactly, with fixed dyadic scaling.
"""
import math
import struct
import time

ROWS, COLS, BIT_CAP = 32, 8, 131072
ACTIVE = (0, 1, 2, 3, 4, 5, 6, 8)
ROW0 = (350, 351, 352, 353, 354, 355, 356, 357, 366)
ROW1 = (358, 359, 360, 361, 362, 363, 364, 365, 367)


def need(ok, why):
    if not ok:
        raise ArithmeticError(why)


def integer_record(x):
    need(type(x) is int and abs(x).bit_length() <= BIT_CAP, "bounded integer evidence")
    return {"negative": x < 0, "magnitude_hex": format(abs(x), "x")}


def matrix_record(rows):
    return [[integer_record(x) for x in row] for row in rows]


def point_record(point):
    n, d = point
    return {"numerators": [integer_record(x) for x in n], "denominator": integer_record(d),
            "coordinate_order": list(ACTIVE)}


class Arithmetic:
    def __init__(self, counts, budget):
        self.c, self.budget = counts, budget
        self.stage, self.active, self.cpu_total, self.cpu_start = "none", False, 0.0, 0.0
        self.max_bits, self.by_stage = 0, {}

    def begin(self, stage):
        need(not self.active, "non-nested exact phase")
        self.stage, self.active, self.cpu_start = stage, True, time.process_time()
        self.check()

    def end(self):
        if self.active:
            elapsed = time.process_time() - self.cpu_start
            self.cpu_total += elapsed
            by_cpu = self.c.setdefault("integer_CPU_by_phase", {})
            by_cpu[self.stage] = by_cpu.get(self.stage, 0.0) + elapsed
            self.active = False
        self.c["integer_CPU_total"] = self.cpu_total
        self.c["maximum_integer_bits_seen"] = self.max_bits

    def check(self):
        self.budget()
        elapsed = time.process_time() - self.cpu_start if self.active else 0.0
        need(self.cpu_total + elapsed <= 18.0, "cumulative exact integer CPU18")

    def count(self, name, amount=1):
        key = "integer_" + name
        self.c[key] = self.c.get(key, 0) + amount
        stage = self.by_stage.setdefault(self.stage, {})
        stage[name] = stage.get(name, 0) + amount

    def value(self, x):
        need(type(x) is int, "Python integer")
        bits = abs(x).bit_length()
        self.c["integer_bit_checks"] = self.c.get("integer_bit_checks", 0) + 1
        self.max_bits = max(self.max_bits, bits)
        need(bits <= BIT_CAP, "131072-bit intermediate cap")
        return x

    def add(self, x, y):
        self.count("adds"); return self.value(x + y)

    def sub(self, x, y):
        self.count("subtracts"); return self.value(x - y)

    def mul(self, x, y):
        self.count("multiplies"); return self.value(x * y)

    def neg(self, x):
        self.count("negates"); return self.value(-x)

    def shift(self, x, bits):
        need(type(bits) is int and 0 <= bits <= 8192, "bounded dyadic shift")
        self.count("left_shifts"); return self.value(x << bits)

    def div(self, x, d):
        need(d != 0, "nonzero exact divisor")
        self.count("exact_divmods")
        q, r = divmod(x, d)
        self.value(q); self.value(r)
        need(r == 0, "required exact integer division")
        return q

    def gcd(self, x, y):
        self.count("gcd_calls"); return self.value(math.gcd(x, y))

    def report(self):
        return {"integer_bit_cap": BIT_CAP, "maximum_bits": self.max_bits,
                "integer_CPU_total": self.cpu_total, "operations_by_stage": self.by_stage,
                "CPU_is_nested_inside_source_total": True}


def decode_f64(word, op):
    need(type(word) is int and 0 <= word < 1 << 64, "F64 word")
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(exponent != 2047, "finite F64")
    op.c["F64_words_integer_decoded"] = op.c.get("F64_words_integer_decoded", 0) + 1
    n, shift = (fraction, -1074) if exponent == 0 else ((1 << 52) | fraction, exponent - 1075)
    if n == 0:
        return 0, 0
    if shift >= 0:
        n, d = op.shift(n, shift), 0
    else:
        d = -shift
        trailing = min((n & -n).bit_length() - 1, d)
        n >>= trailing; d -= trailing
        op.c["dyadic_reductions"] = op.c.get("dyadic_reductions", 0) + 1
    return op.value(-n if word >> 63 else n), d


def dot(x, y, op, logical_name):
    need(len(x) == len(y), "integer dot shape")
    result = 0
    for a, b in zip(x, y):
        result = op.add(result, op.mul(a, b))
        op.c[logical_name] = op.c.get(logical_name, 0) + 1
    return result


def normalize_point(n, d, op):
    need(len(n) == COLS and d > 0, "eight coordinates and positive common denominator")
    common = op.value(d)
    for x in n:
        op.value(x); common = op.gcd(common, abs(x))
    result = tuple(op.div(x, common) for x in n), op.div(d, common)
    op.c["common_point_normalizations"] = op.c.get("common_point_normalizations", 0) + 1
    return result


def prepare(h2_raw, a_raw, y_raw, op):
    need(type(h2_raw) is bytes and len(h2_raw) == 2048, "one32x8 H2")
    need(type(a_raw) is bytes and len(a_raw) == 2944, "original368 A")
    need(type(y_raw) is bytes and len(y_raw) == 256, "original32 labels")
    h = [decode_f64(w, op) for w in struct.unpack("<256Q", h2_raw)]
    need(all(n >= 0 for n, d in h) and all(h[8*i+7][0] == 0 for i in range(ROWS)),
         "nonnegative H2 and unchanged dead column")
    L = max(3, max(d for i in range(ROWS) for n, d in h[8*i:8*i+7]))
    need(3 <= L <= 1074, "full finite H2 dyadic range")
    T = []
    for i in range(ROWS):
        row = [op.shift(n, L-d) for n, d in h[8*i:8*i+7]] + [op.shift(1, L)]
        need(all(abs(v).bit_length() <= 2098 for v in row), "T finite-F64 magnitude bound")
        T.append(row)
    awords = struct.unpack("<368Q", a_raw)
    a0 = [decode_f64(awords[j], op) for j in ROW0]
    a1 = [decode_f64(awords[j], op) for j in ROW1]
    need(a0[7][0] == a1[7][0] == 0, "original dead outputs")
    U = max(d for n, d in a0 + a1)
    Q = [op.sub(op.shift(a1[j][0], U-a1[j][1]), op.shift(a0[j][0], U-a0[j][1])) for j in ACTIVE]
    need(all(abs(v).bit_length() <= 2099 for v in Q), "Q exact difference bound")
    y = struct.unpack("<32q", y_raw)
    need(all(v in (0,1) for v in y) and y[21] == 0 and y[24] == 1, "fixed complete labels")
    signs = tuple(2*v-1 for v in y)
    E = []
    for i, row in enumerate(T):
        op.check()
        target = op.shift(1, L+U)
        if signs[i] < 0: target = op.neg(target)
        E.append(op.sub(target, dot(row, Q, op, "base_score_dot_terms")))
    G = [[0]*COLS for _ in range(COLS)]
    ridge = op.shift(1, 2*L-5)
    for j in range(COLS):
        op.check()
        for k in range(j, COLS):
            v = dot([T[i][j] for i in range(ROWS)], [T[i][k] for i in range(ROWS)], op, "gram_dot_terms")
            if j == k: v = op.add(v, ridge)
            G[j][k] = G[k][j] = v
    b = [dot([T[i][j] for i in range(ROWS)], E, op, "rhs_dot_terms") for j in range(COLS)]
    need(all(abs(x).bit_length() <= 4201 for x in E), "E bound")
    need(all(abs(x).bit_length() <= 4202 for row in G for x in row), "G bound")
    need(all(abs(x).bit_length() <= 6304 for x in b), "b bound")
    return {"T":T,"Q":Q,"E":E,"G":G,"b":b,"L":L,"U":U,"signs":signs,
            "labels":y,"a_words":awords,"a0":a0,"a1":a1,"a_raw":a_raw}


def solve_once(h2_raw, a_raw, y_raw, op, sink):
    op.c["exact_ridge_solve_intents"] = op.c.get("exact_ridge_solve_intents", 0) + 1
    need(op.c["exact_ridge_solve_intents"] == 1, "one exact system only")
    op.begin("exact_system_and_solution")
    try:
        p = prepare(h2_raw, a_raw, y_raw, op)
        G, b = p["G"], p["b"]
        sink("INTEGER_SYSTEM", {"T":matrix_record(p["T"]),"Q":[integer_record(x) for x in p["Q"]],
             "E":[integer_record(x) for x in p["E"]],"G":matrix_record(G),"b":[integer_record(x) for x in b],
             "L":p["L"],"U":p["U"],"lambda_numerator":1,"lambda_denominator":1024,
             "normal_equation":"G*delta=b/2^U","shape":[8,8]})
        m, previous, pivots = [G[i][:]+[b[i]] for i in range(COLS)], 1, []
        for k in range(COLS):
            op.check(); pivot = m[k][k]
            need(pivot > 0, "positive exact leading SPD minor")
            row, column = m[k][:], [m[i][k] for i in range(COLS)]
            for i in range(COLS):
                if i == k: continue
                for j in range(COLS+1):
                    if j == k: continue
                    m[i][j] = op.div(op.sub(op.mul(pivot, m[i][j]), op.mul(column[i], row[j])), previous)
                    op.c["jordan_element_updates"] = op.c.get("jordan_element_updates",0)+1
                m[i][k] = 0
            item={"step":k,"pivot":integer_record(pivot),"previous_divisor":integer_record(previous)}
            pivots.append(item); previous=pivot
            sink("JORDAN_PROGRESS", {"completed_steps":k+1,"last":item,
                                      "completed_element_updates":op.c["jordan_element_updates"]})
        need(op.c["jordan_element_updates"] == 448, "fixed8 Jordan update count")
        determinant = m[0][0]
        need(determinant > 0 and all(m[i][i] == determinant for i in range(COLS)) and
             all(m[i][j] == 0 for i in range(COLS) for j in range(COLS) if i != j), "determinant diagonal")
        n = tuple(m[i][-1] for i in range(COLS))
        need(determinant.bit_length() <= 33632 and all(abs(x).bit_length() <= 35735 for x in n), "Cramer bounds")
        equations=[]
        for i in range(COLS):
            op.check()
            left = dot(G[i], n, op, "independent_normal_equation_terms")
            right = op.mul(determinant,b[i])
            need(left == right, "independent complete G*n = det*b")
            equations.append({"row":i,"left":integer_record(left),"right":integer_record(right),"passed":True})
            op.c["independent_normal_equations_checked"] = op.c.get("independent_normal_equations_checked",0)+1
        raw_denominator = op.shift(determinant,p["U"])
        need(raw_denominator.bit_length() <= 34706, "exact solution denominator bound")
        point = normalize_point(n,raw_denominator,op)
        sink("EXACT_SOLUTION", {"point":point_record(point),"determinant":integer_record(determinant),
              "unreduced_Cramer_n":[integer_record(x) for x in n],"pivots":pivots,"equations":equations,
              "unique_real_global_minimum_for_frozen_F":True,"actual_classification_not_implied":True})
        op.c["exact_ridge_solve_returns"] = op.c.get("exact_ridge_solve_returns",0)+1
        return p,point
    finally:
        op.end()


def point_from_f64(raw, op, name):
    need(type(raw) is bytes and len(raw)==64, "fixed8 F64 endpoint")
    op.begin("point_from_f64_"+name)
    try:
        values=[decode_f64(w,op) for w in struct.unpack("<8Q",raw)]
        power=max(d for n,d in values)
        return normalize_point([op.shift(n,power-d) for n,d in values],op.shift(1,power),op)
    finally:op.end()


def check_numeric_q0(raw, p, op):
    """Numerical Adam's initial q must be exactly the original dyadic q."""
    need(type(raw) is bytes and len(raw)==64, "eight actual numerical q words")
    op.begin("numeric_q0_identity")
    try:
        for i,word in enumerate(struct.unpack("<8Q",raw)):
            n,d=decode_f64(word,op); power=max(d,p["U"])
            need(op.shift(n,power-d)==op.shift(p["Q"][i],power-p["U"]), "exact q0 numerical lift")
            op.c["numeric_q0_identity_checks"]=op.c.get("numeric_q0_identity_checks",0)+1
    finally:op.end()


def point_from_stored(candidate_raw, p, op, name):
    need(type(candidate_raw) is bytes and len(candidate_raw)==2944, "actual stored368 words")
    op.begin("stored_difference_"+name)
    try:
        words=struct.unpack("<368Q",candidate_raw)
        left=[decode_f64(words[ROW0[j]],op) for j in ACTIVE]
        right=[decode_f64(words[ROW1[j]],op) for j in ACTIVE]
        power=max(p["U"],max(d for n,d in left+right))
        numerators=[]
        for i,((n0,d0),(n1,d1)) in enumerate(zip(left,right)):
            diff=op.sub(op.shift(n1,power-d1),op.shift(n0,power-d0))
            numerators.append(op.sub(diff,op.shift(p["Q"][i],power-p["U"])))
        return normalize_point(numerators,op.shift(1,power),op)
    finally:op.end()


def objective(p, point, op, name):
    """Exact complete32 objective, residuals and real class signs, no forward."""
    op.c["exact_objective_intents"]=op.c.get("exact_objective_intents",0)+1
    need(op.c["exact_objective_intents"]<=5,"five fixed objective points")
    op.begin("objective_"+name)
    try:
        n,d=point; need(len(n)==COLS and d>0,"fixed exact point")
        residuals=[]; square_sum=0; real_rows=[]
        residual_den=op.shift(d,p["L"]+p["U"])
        for i,row in enumerate(p["T"]):
            op.check()
            r=op.sub(op.shift(dot(row,n,op,"objective_Tn_terms"),p["U"]),op.mul(p["E"][i],d))
            square_sum=op.add(square_sum,op.mul(r,r));residuals.append(r)
            target=residual_den if p["signs"][i]>0 else op.neg(residual_den)
            g=op.add(r,target)
            prediction=int(g>0)
            real_rows.append({"row":i,"label":p["labels"][i],"score_difference_numerator":integer_record(g),
                              "prediction":prediction,"correct":prediction==p["labels"][i]})
            op.c["exact_objective_rows"]=op.c.get("exact_objective_rows",0)+1
        norm=dot(n,n,op,"objective_norm_squares")
        numerator=op.add(square_sum,op.shift(norm,2*p["L"]+2*p["U"]-5))
        denominator=op.shift(op.mul(d,d),6+2*p["L"]+2*p["U"])
        need(numerator>=0 and denominator>0,"nonnegative exact objective")
        common=op.gcd(numerator,denominator)
        value=(op.div(numerator,common),op.div(denominator,common))
        record={"name":name,"point":point_record(point),"F_numerator":integer_record(value[0]),
                "F_denominator":integer_record(value[1]),"residual_denominator":integer_record(residual_den),
                "all32_residual_numerators":[integer_record(r) for r in residuals],"real_rows":real_rows,
                "real_correct":sum(int(r["correct"]) for r in real_rows),
                "quality_does_not_gate_development":True}
        op.c["exact_objective_returns"]=op.c.get("exact_objective_returns",0)+1
        return {"value":value,"record":record,"point":point,"raw_numerator":numerator}
    finally:op.end()


def verify_minimum(p, direct, other, op, name):
    """Check objective order AND the exact SPD quadratic-gap identity.

    The two F values were already evaluated.  Their unnormalised numerators
    have the common symbolic factor 64*2**(2L+2U) in their denominators.
    Using that factor avoids multiplying two general rational objectives.
    """
    op.c["exact_optimum_comparison_intents"]=op.c.get("exact_optimum_comparison_intents",0)+1
    need(op.c["exact_optimum_comparison_intents"]<=4,"four fixed optimum comparisons")
    op.begin("optimum_comparison_"+name)
    try:
        direct_value,other_value=direct["value"],other["value"]
        left=op.mul(direct_value[0],other_value[1]);right=op.mul(other_value[0],direct_value[1])
        need(left<=right,"exact unique-minimum objective ordering")
        nd,dd=direct["point"];n,d=other["point"]
        need(len(nd)==len(n)==COLS and d>0 and dd>0,"two complete exact points")
        # Other points are A or actual finite-F64 dyadic endpoints/differences.
        need(d.bit_length()<=1075 and all(abs(x).bit_length()<=2100 for x in n),
             "bounded finite-F64 comparison point")
        t=[op.sub(op.mul(n[j],dd),op.mul(nd[j],d)) for j in range(COLS)]
        gt=[dot(row,t,op,"gap_Gt_terms") for row in p["G"]]
        quadratic=dot(t,gt,op,"gap_quadratic_terms")
        need(quadratic>=0 and ((quadratic==0)==all(x==0 for x in t)),"SPD gap and unique-zero point")
        d2,dd2=op.mul(d,d),op.mul(dd,dd)
        difference=op.sub(op.mul(other["raw_numerator"],dd2),op.mul(direct["raw_numerator"],d2))
        scaled_quadratic=op.shift(quadratic,2*p["U"])
        need(difference==scaled_quadratic,"F(other)-F(direct) = one-half H quadratic, exact integer identity")
        common_den=op.mul(d,dd)
        gap_den=op.shift(op.mul(common_den,common_den),6+2*p["L"])
        need(all(abs(x).bit_length()<=82000 for x in (quadratic,difference,scaled_quadratic,gap_den)),
             "analytic gap frozen-expression bit bound")
        divisor=op.gcd(quadratic,gap_den)
        gap=(op.div(quadratic,divisor),op.div(gap_den,divisor))
        op.c["exact_optimum_comparison_returns"]=op.c.get("exact_optimum_comparison_returns",0)+1
        op.c["independent_quadratic_gap_identities"]=op.c.get("independent_quadratic_gap_identities",0)+1
        return {"other":name,"direct_cross":integer_record(left),"other_cross":integer_record(right),
                "passed":True,"equal":left==right,"gap_numerator":integer_record(gap[0]),
                "gap_denominator":integer_record(gap[1]),"difference_numerator":integer_record(difference),
                "scaled_quadratic_numerator":integer_record(scaled_quadratic),
                "analytic_gap":"one-half (delta-delta_star)^T H (delta-delta_star)",
                "independent_integer_identity":True,"new_F_evaluations":0}
    finally:op.end()


def adam_storage_effect(p, ideal, stored, op):
    """Signed storage change from two existing F records, no objective reevaluation."""
    op.c["Adam_signed_storage_effect_intents"]=op.c.get("Adam_signed_storage_effect_intents",0)+1
    need(op.c["Adam_signed_storage_effect_intents"]==1,"one fixed signed Adam storage comparison")
    op.begin("Adam_signed_storage_effect")
    try:
        ni,di=ideal["point"];ns,ds=stored["point"]
        need(di.bit_length()<=1075 and ds.bit_length()<=1075
             and all(abs(x).bit_length()<=2100 for x in ni+ns),"two finite-dyadic endpoint differences")
        di2,ds2=op.mul(di,di),op.mul(ds,ds)
        numerator=op.sub(op.mul(stored["raw_numerator"],di2),op.mul(ideal["raw_numerator"],ds2))
        denominator=op.shift(op.mul(di2,ds2),6+2*p["L"]+2*p["U"])
        common=op.gcd(numerator,denominator)
        numerator,denominator=op.div(numerator,common),op.div(denominator,common)
        op.c["Adam_signed_storage_effect_returns"]=1
        return {"meaning":"F(ADAM_STORED)-F(ADAM_IDEAL)","numerator":integer_record(numerator),
                "denominator":integer_record(denominator),"sign":(numerator>0)-(numerator<0),
                "nonnegative_not_assumed":True,"new_F_evaluations":0}
    finally:op.end()
