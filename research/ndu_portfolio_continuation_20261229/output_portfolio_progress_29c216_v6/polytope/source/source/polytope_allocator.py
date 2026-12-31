"""Registered exact general-K allocator. No owner, model, or native imports."""
from fractions import Fraction as Q
from itertools import combinations
from math import isqrt
import hashlib
import json
import re

INPUT_SHA256 = "5ea24d031dd713f819b24a3b19c1665e2ebc57684bda145aa9092ba90d59890c"
WORD_BITS, SCALE = 4096, 1 << 96
MAX_OPS, MAX_QP, MAX_BASES, MAX_ROOTS = 64000000, 269, 6112, 12
FILE_CAP, TOTAL_CAP, NAME_CAP = 1 << 20, 64 << 20, 288
DECIMAL = re.compile(r"0|-?[1-9][0-9]*\Z")


def need(ok, code):
    if ok is not True:
        raise ValueError(code)


def bounded(q):
    need(type(q) is Q and max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= WORD_BITS,
         "bounded Fraction")
    return q


def wire(x):
    if type(x) is Q:
        bounded(x)
        return [str(x.numerator), str(x.denominator)]
    if type(x) is dict:
        need(all(type(k) is str for k in x), "string keys")
        return {k: wire(v) for k, v in x.items()}
    if type(x) in (list, tuple):
        return [wire(v) for v in x]
    need(x is None or type(x) in (str, int, bool), "wire type")
    return x


def encode(x):
    return (json.dumps(wire(x), sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def rational(x, bits=16):
    need(type(x) is list and len(x) == 2 and all(type(s) is str and len(s) <= 2500
         and DECIMAL.fullmatch(s) is not None for s in x), "rational strings")
    n, d = int(x[0]), int(x[1])
    need(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= bits, "rational input cap")
    q = Q(n, d)
    need(wire(q) == x, "canonical reduced rational")
    return q


def load_fixed(raw):
    need(type(raw) is bytes and len(raw) <= 65536 and hashlib.sha256(raw).hexdigest() == INPUT_SHA256,
         "complete fixed input")
    def pairs(xs):
        d = {}
        for k, v in xs:
            need(k not in d, "duplicate key"); d[k] = v
        return d
    def reject(_):
        raise ValueError("float/nonfinite input")
    d = json.loads(raw, object_pairs_hook=pairs, parse_float=reject, parse_constant=reject)
    need(set(d) == {"schema","dimension","registered_cases","R_scope","bisection_steps","sqrt_scale_bits","gap_target","cases"}
         and d["schema"] == "ndu.polytope4.fixed-inputs.v1" and d["R_scope"] == "positive_diagonal"
         and type(d["dimension"]) is int and d["dimension"] == 4
         and type(d["registered_cases"]) is int and d["registered_cases"] == 5
         and type(d["bisection_steps"]) is int and d["bisection_steps"] == 64
         and type(d["sqrt_scale_bits"]) is int and d["sqrt_scale_bits"] == 96
         and len(d["cases"]) == 5, "registered domain")
    out = []
    for row in d["cases"]:
        need(set(row) == {"id","r","R_diagonal","L","z0","beta","E","e","A","b",
                         "feasible_reference","expected_weights","expected_value"}, "case keys")
        c = {"id": row["id"]}
        for name, key in (("r","r"),("R_diagonal","R"),("z0","z0"),("e","e"),("b","b"),("feasible_reference","reference")):
            c[key] = tuple(map(rational, row[name]))
        for name in ("L","E","A"):
            c[name] = tuple(tuple(map(rational, r)) for r in row[name])
        c["beta"] = rational(row["beta"])
        c["expected_weights"] = None if row["expected_weights"] is None else tuple(map(rational, row["expected_weights"]))
        c["expected_value"] = None if row["expected_value"] is None else rational(row["expected_value"])
        need(len(c["r"]) == len(c["R"]) == len(c["reference"]) == 4 and all(x > 0 for x in c["R"])
             and c["beta"] >= 0 and 1 <= len(c["L"]) <= 4 and len(c["z0"]) == len(c["L"])
             and 1 <= len(c["E"]) <= 8 and len(c["e"]) == len(c["E"])
             and 4 <= len(c["A"]) <= 6 and len(c["b"]) == len(c["A"])
             and all(len(r) == 4 for k in ("L","E","A") for r in c[k]), "dimensions")
        need(c["E"][0] == (Q(1),)*4 and c["e"][0] == 1
             and c["A"][:4] == tuple(tuple(Q(-int(i == j)) for j in range(4)) for i in range(4))
             and c["b"][:4] == (Q(0),)*4, "outer simplex")
        out.append(c)
    return out, rational(d["gap_target"], 48)


class Ops:
    def __init__(self, guard):
        self.guard = guard
        self.arithmetic = self.qp = self.bases = self.systems = self.roots = 0

    def calc(self, kind, a, b):
        bounded(a); bounded(b)
        need(self.arithmetic < MAX_OPS, "operation cap")
        if self.arithmetic % 128 == 0: self.guard()
        self.arithmetic += 1
        if kind == "+": v = a+b
        elif kind == "-": v = a-b
        elif kind == "*": v = a*b
        else:
            need(kind == "/" and b != 0, "nonzero division")
            v = a/b
        return bounded(v)

    def add(self,a,b): return self.calc("+",a,b)
    def sub(self,a,b): return self.calc("-",a,b)
    def mul(self,a,b): return self.calc("*",a,b)
    def div(self,a,b): return self.calc("/",a,b)

    def dot(self,a,b):
        need(len(a) == len(b), "dot shape")
        v = Q(0)
        for x,y in zip(a,b): v = self.add(v,self.mul(x,y))
        return v

    def counts(self):
        return {"fraction_operations":self.arithmetic,"qp_evaluations":self.qp,"basis_records":self.bases,
                "independent_KKT_solves":self.systems,"integer_isqrt_calls":self.roots}


def rref(matrix,o,context):
    m,n = len(matrix),len(matrix[0])
    a = [list(r) for r in matrix]
    t = [[Q(int(i == j)) for j in range(m)] for i in range(m)]
    pivots,rank = [],0
    context["rank_pending"] = {"rows":a,"transform":t}
    for col in range(n):
        p = next((i for i in range(rank,m) if a[i][col]),None)
        if p is None: continue
        a[rank],a[p] = a[p],a[rank]; t[rank],t[p] = t[p],t[rank]
        v = a[rank][col]
        a[rank] = [o.div(x,v) for x in a[rank]]
        t[rank] = [o.div(x,v) for x in t[rank]]
        for i in range(m):
            if i == rank or not a[i][col]: continue
            v = a[i][col]
            a[i] = [o.sub(x,o.mul(v,y)) for x,y in zip(a[i],a[rank])]
            t[i] = [o.sub(x,o.mul(v,y)) for x,y in zip(t[i],t[rank])]
        pivots.append(col); rank += 1
        if rank == m: break
    context.pop("rank_pending",None)
    return tuple(map(tuple,a)),tuple(map(tuple,t)),tuple(pivots)


def feasibility(c,a,o):
    eq = tuple(o.sub(o.dot(row,a),b) for row,b in zip(c["E"],c["e"]))
    slack = tuple(o.sub(b,o.dot(row,a)) for row,b in zip(c["A"],c["b"]))
    return {"weights":a,"equality_residuals":eq,"inequality_slacks":slack,
            "feasible":all(x == 0 for x in eq) and all(x >= 0 for x in slack)}


def registry(c,o,context):
    reduced,T,cols = rref(c["E"],o,context)
    r = len(cols); rhs = tuple(o.dot(row,c["e"]) for row in T)
    need(1 <= r <= 4 and all(v == 0 for v in rhs[r:]),"consistent equalities")
    E,e = reduced[:r],rhs[:r]
    back = tuple(tuple(row[j] for j in cols) for row in c["E"])
    W = tuple(tuple(Q(int(i == cols[j])) for j in range(r)) for i in range(4))
    reduction = {"rank":r,"E":E,"e":e,"forward":T[:r],"back":back,"right_inverse":W,"pivot_columns":cols}
    for i,row in enumerate(c["E"]):
        need(tuple(o.dot(back[i],tuple(E[k][j] for k in range(r))) for j in range(4)) == row
             and o.dot(back[i],e) == c["e"][i],"both equality implications")
    ref = feasibility(c,c["reference"],o); need(ref["feasible"],"feasible registered reference")
    bases = []
    for size in range(5-r):
        for J in combinations(range(len(c["A"])),size):
            C,d = E+tuple(c["A"][j] for j in J),e+tuple(c["b"][j] for j in J)
            _,U,pivots = rref(C,o,context)
            if len(pivots) < len(C):
                left = U[len(pivots)]
                need(any(v != 0 for v in left) and all(o.dot(left,tuple(row[i] for row in C)) == 0 for i in range(4)),
                     "left-null dependence")
                rank_data = {"kind":"DEPENDENT","left_null":left,"right_inverse":None}
            else:
                inverse = [[Q(0)]*len(C) for _ in range(4)]
                for i,col in enumerate(pivots): inverse[col] = list(U[i])
                inverse = tuple(map(tuple,inverse))
                need(all(o.dot(C[i],tuple(inverse[k][j] for k in range(4))) == int(i == j)
                         for i in range(len(C)) for j in range(len(C))),"right inverse")
                rank_data = {"kind":"INDEPENDENT","left_null":None,"right_inverse":inverse}
            bases.append({"index":len(bases),"active_inequalities":J,"C":C,"rhs":d,**rank_data})
    need(len(bases) <= 42,"registered basis count")
    return {"schema":"ndu.polytope4.constraint-registry.v1","case_id":c["id"],
            "reduction":reduction,"reference":ref,"bases":bases}


def solve(matrix,rhs,o,context):
    n = len(rhs)
    need(5 <= n <= 8 and len(matrix) == n and all(len(r) == n for r in matrix),"bordered order")
    need(o.systems < MAX_BASES,"system count"); o.systems += 1
    a = [list(row)+[rhs[i]] for i,row in enumerate(matrix)]
    context["elimination_pending"] = a
    for col in range(n):
        p = next((i for i in range(col,n) if a[i][col]),None)
        need(p is not None,"independent KKT must be nonsingular")
        a[col],a[p] = a[p],a[col]; v = a[col][col]
        a[col] = [o.div(x,v) for x in a[col]]
        for i in range(n):
            if i == col or not a[i][col]: continue
            v = a[i][col]
            a[i] = [o.sub(x,o.mul(v,y)) for x,y in zip(a[i],a[col])]
    context.pop("elimination_pending",None)
    return tuple(r[-1] for r in a)


def setup(c,o):
    columns = tuple(tuple(row[j] for row in c["L"]) for j in range(4))
    M = tuple(tuple(o.dot(x,y) for y in columns) for x in columns)
    m = tuple(o.dot(x,c["z0"]) for x in columns)
    vertices = tuple(o.dot(z,z) for z in
        (tuple(o.add(x,y) for x,y in zip(c["z0"],col)) for col in columns))
    return M,m,vertices


def joint(c,a,o):
    z = tuple(o.add(v,o.dot(row,a)) for v,row in zip(c["z0"],c["L"]))
    return z,o.dot(z,z)

def evaluate(c,reg,M,m,tau,index,phase,o,context):
    o.guard(); start = o.arithmetic
    need(o.qp < MAX_QP and tau >= 0,"tau count/domain"); o.qp += 1
    H = tuple(tuple(o.add(c["R"][i] if i == j else Q(0),o.mul(tau,M[i][j]))
                    for j in range(4)) for i in range(4))
    g = tuple(o.sub(c["r"][i],o.mul(tau,m[i])) for i in range(4))
    candidates = []
    context.update(case_id=c["id"],tau=tau,phase=phase,candidates=candidates)
    for basis in reg["bases"]:
        need(o.bases < MAX_BASES,"basis count"); o.bases += 1
        record = {"basis_index":basis["index"],"kind":basis["kind"],"result":None}
        if basis["kind"] == "INDEPENDENT":
            C,d,J = basis["C"],basis["rhs"],basis["active_inequalities"]
            A = tuple(H[i]+tuple(row[i] for row in C) for i in range(4))
            A += tuple(row+(Q(0),)*len(C) for row in C)
            rhs = g+d; context["current_basis"] = basis["index"]
            x = solve(A,rhs,o,context); a,lam = x[:4],x[4:]
            residual = tuple(o.sub(o.dot(row,x),rhs[i]) for i,row in enumerate(A))
            need(all(v == 0 for v in residual),"exact KKT original equations")
            feas = feasibility(c,a,o)
            need(all(v == 0 for v in feas["equality_residuals"]),"all original equalities")
            rank = reg["reduction"]["rank"]; mu = [Q(0)]*len(c["A"])
            for j,v in zip(J,lam[rank:]): mu[j] = v
            mu = tuple(mu)
            comp = tuple(o.mul(x,y) for x,y in zip(mu,feas["inequality_slacks"]))
            need(all(v == 0 for v in comp),"complete complementarity")
            reject = ["PRIMAL_SLACK_NEGATIVE:%d"%j for j,v in enumerate(feas["inequality_slacks"]) if v < 0]
            reject += ["DUAL_MULTIPLIER_NEGATIVE:%d"%j for j,v in enumerate(mu) if v < 0]
            z,var = joint(c,a,o)
            f = o.sub(o.mul(o.mul(tau,tau),o.add(Q(1),var)),o.mul(c["beta"],c["beta"]))
            record["result"] = {"weights":a,"equality_multipliers":lam[:rank],"inequality_multipliers":mu,
                "linear_residuals":residual,"feasibility":feas,"complementarity":comp,
                "tight_inequalities":tuple(j for j,v in enumerate(feas["inequality_slacks"]) if v == 0),
                "z":z,"variance":var,"equation_value":f,"equation_sign":(f > 0)-(f < 0),
                "rejection_codes":reject,"kkt_passed":not reject}
        context["candidate_pending"] = record
        need(len(encode(record)) <= 64 << 10,"basis result byte cap")
        candidates.append(record)
        context.pop("candidate_pending",None)
    valid = [x for x in candidates if x["result"] is not None and x["result"]["kkt_passed"]]
    need(bool(valid) and all(x["result"]["weights"] == valid[0]["result"]["weights"] for x in valid),
         "unique complete admissible QP weights")
    chosen = valid[0]
    need(o.arithmetic-start <= 196608,"per-tau arithmetic cap")
    return {"schema":"ndu.polytope4.tau.v1","case_id":c["id"],"index":index,"phase":phase,"tau":tau,
            "H":H,"g":g,"candidates":candidates,"valid_basis_indices":tuple(x["basis_index"] for x in valid),
            "chosen_basis_index":chosen["basis_index"],"weights":chosen["result"]["weights"],
            "equation_value":chosen["result"]["equation_value"],"equation_sign":chosen["result"]["equation_sign"],
            "fraction_operations":o.arithmetic-start}


def square_root(rad,o):
    need(rad >= 1 and o.roots < MAX_ROOTS,"final root domain/count"); o.roots += 1
    scaled = rad.numerator*SCALE*SCALE
    k = isqrt(scaled//rad.denominator)
    lower,upper = k*k*rad.denominator,(k+1)*(k+1)*rad.denominator
    need(lower <= scaled < upper,"outward Q96 squares")
    equal = lower == scaled
    return {"radicand":rad,"scale_bits":96,"floor":str(k),"scaled_numerator":str(scaled),
            "denominator":str(rad.denominator),"floor_square_times_denominator":str(lower),
            "next_square_times_denominator":str(upper),"exact":equal,
            "interval":{"lo":Q(k,SCALE),"hi":Q(k if equal else k+1,SCALE)}}


def objective(c,a,o):
    feas = feasibility(c,a,o)
    if not feas["feasible"]:
        return {"status":"INFEASIBLE","feasibility":feas,"objective":None}
    z,var = joint(c,a,o)
    linear = o.dot(c["r"],a); quad = o.dot(c["R"],tuple(o.mul(x,x) for x in a))
    base = o.sub(linear,o.div(quad,Q(2))); beta = c["beta"]
    root = None if beta == 0 else square_root(o.add(Q(1),var),o)
    lo,hi = (Q(1),Q(1)) if root is None else (root["interval"]["lo"],root["interval"]["hi"])
    lam = (Q(0),Q(0)) if beta == 0 else (o.div(beta,hi),o.div(beta,lo))
    value = {"lo":o.sub(base,o.mul(beta,o.sub(hi,Q(1)))),
             "hi":o.sub(base,o.mul(beta,o.sub(lo,Q(1))))}
    Ltz = tuple(o.dot(tuple(row[i] for row in c["L"]),z) for i in range(4))
    gradient = []
    for i in range(4):
        terms = tuple(o.mul(v,Ltz[i]) for v in lam)
        center = o.sub(c["r"][i],o.mul(c["R"][i],a[i]))
        gradient.append({"lo":o.sub(center,max(terms)),"hi":o.sub(center,min(terms))})
    return {"status":"FEASIBLE","feasibility":feas,"objective":{"z":z,"variance":var,"linear_reward":linear,
            "quadratic_form":quad,"nonrisk_value":base,"root":root,"risk_multiplier_interval":{"lo":lam[0],"hi":lam[1]},
            "value_interval":value,"L_transpose_z":Ltz,"gradient_intervals":gradient}}


class AllocationFailure(RuntimeError):
    def __init__(self,message,prefix,pending_name,pending_bytes):
        super().__init__(message)
        self.prefix,self.pending_name,self.pending_bytes = prefix,pending_name,pending_bytes


def produce_registered(input_bytes,put,guard):
    """Pure library. An external owner supplies durable bounded writes and absolute deadlines."""
    o = Ops(guard); reservation = (0,frozenset())
    outputs,completed,context = [],[],{}
    pending_name = pending_bytes = None
    def emit(name,value=None,raw=None,cap=FILE_CAP):
        nonlocal reservation,pending_name,pending_bytes
        guard(); b = encode(value) if raw is None else raw
        need(type(b) is bytes and len(b) <= cap and name not in reservation[1],"whole unique output")
        need(reservation[0]+len(b) <= TOTAL_CAP and len(reservation[1]) < NAME_CAP,"nonrefundable output cap")
        reservation = (reservation[0]+len(b),reservation[1]|{name})
        pending_name,pending_bytes = name,b
        row = {"path":name,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
        outputs.append(row); put(name,b)
        pending_name = pending_bytes = None
        return row
    try:
        emit("INPUT.original.json",raw=input_bytes,cap=65536)
        cases,target = load_fixed(input_bytes)
        for ci,c in enumerate(cases):
            context = {"case_id":c["id"]}
            reg = registry(c,o,context)
            regpin = emit("cases/c%02d_REGISTRY.json"%ci,reg,cap=256<<10)
            M,m,vertices = setup(c,o); vmax = max(vertices)
            trace,steps = [],[]
            def assess(tau,phase):
                row = evaluate(c,reg,M,m,tau,len(trace),phase,o,context)
                p = emit("cases/c%02d_qp_%03d.json"%(ci,len(trace)),row)
                trace.append({"index":row["index"],"phase":phase,"tau":tau,"sign":row["equation_sign"],"file":p})
                return row
            beta = c["beta"]
            if beta == 0:
                low = high = Q(0); initial = {"lo":low,"hi":high}
                chosen,reason = assess(Q(0),"beta_zero"),"BETA_ZERO"
            else:
                low,high = o.div(beta,o.add(Q(1),vmax)),beta
                initial = {"lo":low,"hi":high}; left = assess(low,"lower")
                need(left["equation_sign"] <= 0,"lower sign")
                if low == high or left["equation_sign"] == 0:
                    need(left["equation_sign"] == 0,"exact lower")
                    high = low; chosen,reason = left,"EXACT_LOWER"
                else:
                    right = assess(high,"upper"); need(right["equation_sign"] >= 0,"upper sign")
                    if right["equation_sign"] == 0:
                        low = high; chosen,reason = right,"EXACT_UPPER"
                    else:
                        chosen = None
                        for it in range(64):
                            old = {"lo":low,"hi":high}; mid = o.div(o.add(low,high),Q(2))
                            row = assess(mid,"midpoint"); sign = row["equation_sign"]
                            if sign == 0: low = high = mid; chosen = row
                            elif sign < 0: low = mid
                            else: high = mid
                            steps.append({"iteration":it,"before":old,"qp_index":row["index"],"sign":sign,
                                          "after":{"lo":low,"hi":high}})
                            if chosen is not None: break
                        if chosen is None:
                            chosen = assess(o.div(o.add(low,high),Q(2)),"final_midpoint"); reason = "ITERATION_CAP"
                        else: reason = "EXACT_MIDPOINT"
            candidate = objective(c,chosen["weights"],o)
            reference = objective(c,c["reference"],o)
            uniform = objective(c,(Q(1,4),)*4,o)
            need(candidate["status"] == reference["status"] == "FEASIBLE","feasible comparison")
            cv = candidate["objective"]; lm = cv["risk_multiplier_interval"]
            delta = max(abs(o.sub(chosen["tau"],lm["lo"])),abs(o.sub(chosen["tau"],lm["hi"])))
            norm2 = o.dot(cv["L_transpose_z"],cv["L_transpose_z"]); eta = min(c["R"])
            gap = o.div(o.mul(o.mul(delta,delta),norm2),o.mul(Q(2),eta))
            distance = o.div(o.mul(Q(2),gap),eta)
            comparisons = {}
            for label,b in (("reference",reference),("uniform",uniform)):
                bv = None if b["objective"] is None else b["objective"]["value_interval"]
                comparisons[label] = None if bv is None else {
                    "lo":o.sub(cv["value_interval"]["lo"],bv["hi"]),"hi":o.sub(cv["value_interval"]["hi"],bv["lo"])}
            if c["expected_weights"] is not None:
                need(chosen["weights"] == c["expected_weights"],"registered analytic weights")
            if c["expected_value"] is not None:
                need(cv["value_interval"] == {"lo":c["expected_value"],"hi":c["expected_value"]},"analytic value")
            result = {"schema":"ndu.polytope4.case.v1","case_id":c["id"],"registry":regpin,
                "M":M,"m":m,"vertex_variances":vertices,"Vmax":vmax,"eta":eta,
                "initial_bracket":initial,"final_bracket":{"lo":low,"hi":high},"tau_trace":trace,
                "bisection_steps":steps,"selected_qp_index":chosen["index"],"termination":reason,
                "candidate":candidate,"reference":reference,"uniform":uniform,"comparisons":comparisons,
                "tau_multiplier_error_upper":delta,"L_transpose_z_norm_squared":norm2,
                "gap_upper":gap,"distance_squared_upper":distance,"target":target,
                "optimal_value_interval":{"lo":cv["value_interval"]["lo"],"hi":o.add(cv["value_interval"]["hi"],gap)},
                "status":"GAP_TARGET_MET" if gap <= target else "BUDGET_HOLD"}
            p = emit("cases/c%02d_RESULT.json"%ci,result,cap=512<<10)
            completed.append({"case_id":c["id"],"file":p,"status":result["status"],"weights":chosen["weights"],
                "gap_upper":gap,"distance_squared_upper":distance,"optimal_value_interval":result["optimal_value_interval"],
                "comparisons":comparisons,"qp_count":len(trace),"bases_per_qp":len(reg["bases"])})
        result = {"schema":"ndu.polytope4.result.v1","input_sha256":INPUT_SHA256,"cases":completed,"counts":o.counts(),
            "status":"ALL_GAP_TARGETS_MET" if all(x["status"] == "GAP_TARGET_MET" for x in completed) else "BUDGET_HOLD",
            "retained_before_result":{"files":len(outputs),"charged_bytes":reservation[0],"reservation_refunds":0},
            "new_model_native_codec_calls":0,"external_lifecycle":None}
        emit("RESULT.json",result,cap=512<<10)
        return {"result":result,"files":outputs,"retained_after_result":{
            "files":len(outputs),"charged_bytes":reservation[0],"reservation_refunds":0}}
    except BaseException as exc:
        prefix = {"schema":"ndu.polytope4.failure-prefix.v1","error_type":type(exc).__name__,"message":str(exc)[:4000],
                  "context":context,"completed":completed,"reserved_bytes":reservation[0],"outputs":outputs,
                  "counts":o.counts(),"mathematical_success":False,"external_lifecycle":None}
        raise AllocationFailure(str(exc),prefix,pending_name,pending_bytes) from exc


