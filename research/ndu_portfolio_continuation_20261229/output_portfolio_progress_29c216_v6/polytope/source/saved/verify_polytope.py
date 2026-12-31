"""Independent saved general-K arithmetic. No producer, solver, or isqrt imports."""
from fractions import Fraction as Q
from itertools import combinations
import hashlib
import json
import re

INPUT_SHA256 = "5ea24d031dd713f819b24a3b19c1665e2ebc57684bda145aa9092ba90d59890c"
SCALE, WORD_BITS = 1 << 96, 4096
FILE_CAP, TOTAL_CAP = 1 << 20, 64 << 20
DECIMAL = re.compile(r"0|-?[1-9][0-9]*\Z")


def check(v,message):
    if v is not True:
        raise ValueError(message)


def same(a,b):
    if type(a) is not type(b): return False
    if type(a) is dict: return set(a) == set(b) and all(same(a[k],b[k]) for k in a)
    if type(a) is list: return len(a) == len(b) and all(same(x,y) for x,y in zip(a,b))
    return type(a) in (str,int,bool,type(None)) and a == b


def wire(x):
    if type(x) is Q: return [str(x.numerator),str(x.denominator)]
    if type(x) is dict: return {k:wire(v) for k,v in x.items()}
    if type(x) in (tuple,list): return [wire(v) for v in x]
    check(x is None or type(x) in (str,int,bool),"saved wire type")
    return x


def encode(x):
    return (json.dumps(wire(x),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def parse(raw,canonical=True,cap=FILE_CAP):
    check(type(raw) is bytes and len(raw) <= cap,"whole bounded original")
    def pairs(xs):
        d = {}
        for k,v in xs:
            check(k not in d,"duplicate key"); d[k] = v
        return d
    def integer(s):
        check(len(s) <= 10,"metadata integer bound")
        return int(s)
    def reject(_): raise ValueError("floating/nonfinite original")
    d = json.loads(raw,object_pairs_hook=pairs,parse_int=integer,parse_float=reject,parse_constant=reject)
    if canonical: check(encode(d) == raw,"canonical complete mathematical record")
    return d


def q(x,bits=WORD_BITS):
    check(type(x) is list and len(x) == 2 and all(type(s) is str and len(s) <= 2500
          and DECIMAL.fullmatch(s) is not None for s in x),"canonical rational strings")
    n,d = int(x[0]),int(x[1])
    check(d > 0 and max(abs(n).bit_length(),d.bit_length()) <= bits,"saved rational word cap")
    v = Q(n,d); check(wire(v) == x,"reduced rational")
    return v


def vec(x,n):
    check(type(x) is list and len(x) == n,"vector shape")
    return tuple(q(v) for v in x)


def mat(x,n,m):
    check(type(x) is list and len(x) == n,"matrix rows")
    return tuple(vec(r,m) for r in x)


def lim(v):
    check(type(v) is Q and max(abs(v.numerator).bit_length(),v.denominator.bit_length()) <= 65536,
          "bounded saved intermediate")
    return v


def dot(a,b):
    check(len(a) == len(b),"dot shape")
    v = Q(0)
    for x,y in zip(a,b): v = lim(v+lim(x*y))
    return v


def inputs(raw):
    check(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == INPUT_SHA256,"fixed input original SHA")
    d = parse(raw,canonical=False,cap=65536); out = []
    for row in d["cases"]:
        c = {"id":row["id"],"r":vec(row["r"],4),"R":vec(row["R_diagonal"],4),
             "beta":q(row["beta"],16),"reference":vec(row["feasible_reference"],4)}
        for k in ("L","E","A"):
            check(type(row[k]) is list,"input matrix type")
            c[k] = mat(row[k],len(row[k]),4)
        c["z0"],c["e"],c["b"] = vec(row["z0"],len(c["L"])),vec(row["e"],len(c["E"])),vec(row["b"],len(c["A"]))
        c["expected_weights"] = None if row["expected_weights"] is None else vec(row["expected_weights"],4)
        c["expected_value"] = None if row["expected_value"] is None else q(row["expected_value"])
        check(all(x > 0 for x in c["R"]) and c["beta"] >= 0,"positive diagonal and risk")
        out.append(c)
    check(len(out) == 5,"all five registered cases")
    return out,q(d["gap_target"],48)


def feasible(c,a):
    eq = tuple(dot(row,a)-b for row,b in zip(c["E"],c["e"]))
    slack = tuple(b-dot(row,a) for row,b in zip(c["A"],c["b"]))
    return {"weights":a,"equality_residuals":eq,"inequality_slacks":slack,
            "feasible":all(v == 0 for v in eq) and all(v >= 0 for v in slack)}


def audit_registry(saved,c):
    check(type(saved) is dict and set(saved) == {"schema","case_id","reduction","reference","bases"},"registry keys")
    d = saved["reduction"]; r = d["rank"]; m = len(c["E"])
    check(type(r) is int and 1 <= r <= 4 and set(d) == {"rank","E","e","forward","back","right_inverse","pivot_columns"},
          "rank fields")
    E,e,F,U,W = mat(d["E"],r,4),vec(d["e"],r),mat(d["forward"],r,m),mat(d["back"],m,r),mat(d["right_inverse"],4,r)
    cols = d["pivot_columns"]
    check(type(cols) is list and len(cols) == r and all(type(j) is int and 0 <= j < 4 for j in cols)
          and cols == sorted(set(cols)),"pivot columns")
    check(all(dot(F[i],tuple(row[j] for row in c["E"])) == E[i][j] for i in range(r) for j in range(4))
          and all(dot(F[i],c["e"]) == e[i] for i in range(r)),"forward equality rows and rhs")
    check(all(dot(U[i],tuple(row[j] for row in E)) == c["E"][i][j] for i in range(m) for j in range(4))
          and all(dot(U[i],e) == c["e"][i] for i in range(m)),"backward original rows and rhs")
    check(all(dot(E[i],tuple(W[k][j] for k in range(4))) == int(i == j) for i in range(r) for j in range(r))
          and all(E[i][cols[j]] == int(i == j) for i in range(r) for j in range(r)),"equality rank right inverse")
    check(U == tuple(tuple(row[j] for j in cols) for row in c["E"]),"backward operand identity")
    reference = feasible(c,c["reference"]); check(reference["feasible"],"feasible reference")
    check(same(saved["reference"],wire(reference)),"complete reference constraints")
    order = [J for size in range(5-r) for J in combinations(range(len(c["A"])),size)]
    check(type(saved["bases"]) is list and len(saved["bases"]) == len(order) <= 42,"complete active-basis registry")
    out = []
    for index,(J,row) in enumerate(zip(order,saved["bases"])):
        check(set(row) == {"index","active_inequalities","C","rhs","kind","left_null","right_inverse"},"basis keys")
        C,d0 = E+tuple(c["A"][j] for j in J),e+tuple(c["b"][j] for j in J)
        check(same(row["index"],index) and same(row["active_inequalities"],list(J))
              and same(row["C"],wire(C)) and same(row["rhs"],wire(d0)),"all ordered original basis operands")
        if row["kind"] == "DEPENDENT":
            left = vec(row["left_null"],len(C))
            check(row["right_inverse"] is None and any(v != 0 for v in left)
                  and all(dot(left,tuple(x[j] for x in C)) == 0 for j in range(4)),"nonzero left-null rank proof")
        else:
            check(row["kind"] == "INDEPENDENT" and row["left_null"] is None,"independent rank tag")
            inverse = mat(row["right_inverse"],4,len(C))
            check(all(dot(C[i],tuple(inverse[k][j] for k in range(4))) == int(i == j)
                      for i in range(len(C)) for j in range(len(C))),"full right-inverse rank proof")
        out.append({"J":J,"C":C,"d":d0,"kind":row["kind"]})
    check(saved["schema"] == "ndu.polytope4.constraint-registry.v1" and saved["case_id"] == c["id"],"registry identity")
    return r,out


def setup(c):
    M = tuple(tuple(sum((row[i]*row[j] for row in c["L"]),Q(0)) for j in range(4)) for i in range(4))
    m = tuple(sum((row[i]*v for row,v in zip(c["L"],c["z0"])),Q(0)) for i in range(4))
    vertices = tuple(sum(((v+row[i])**2 for v,row in zip(c["z0"],c["L"])),Q(0)) for i in range(4))
    return M,m,vertices


def joint(c,a,M,m):
    z = tuple(v+dot(row,a) for v,row in zip(c["z0"],c["L"]))
    variance = dot(z,z)
    expanded = dot(c["z0"],c["z0"])+2*dot(m,a)+dot(a,tuple(dot(row,a) for row in M))
    check(variance == expanded and variance >= 0,"independent Gram expansion with all cross terms")
    return z,variance


def audit_tau(data,c,r,bases,M,m,index):
    check(type(data) is dict and set(data) == {"schema","case_id","index","phase","tau","H","g","candidates",
          "valid_basis_indices","chosen_basis_index","weights","equation_value","equation_sign","fraction_operations"},"tau keys")
    tau = q(data["tau"]); check(tau >= 0,"tau nonnegative")
    H = tuple(tuple((c["R"][i] if i == j else Q(0))+tau*M[i][j] for j in range(4)) for i in range(4))
    g = tuple(c["r"][i]-tau*m[i] for i in range(4))
    check(type(data["candidates"]) is list and len(data["candidates"]) == len(bases),"every basis at this tau")
    expected,valid = [],[]
    for bi,(basis,row) in enumerate(zip(bases,data["candidates"])):
        value = None
        if basis["kind"] == "INDEPENDENT":
            s = row["result"]; a = vec(s["weights"],4)
            eqmu,mu = vec(s["equality_multipliers"],r),vec(s["inequality_multipliers"],len(c["A"]))
            check(all(mu[j] == 0 for j in range(len(mu)) if j not in basis["J"]),"unused multipliers zero")
            multipliers = eqmu+tuple(mu[j] for j in basis["J"]); C,d = basis["C"],basis["d"]
            residual = tuple(dot(H[i],a)+dot(tuple(row[i] for row in C),multipliers)-g[i] for i in range(4))
            residual += tuple(dot(row,a)-b for row,b in zip(C,d))
            check(all(v == 0 for v in residual),"original KKT equations, no linear solve")
            f = feasible(c,a); comp = tuple(x*y for x,y in zip(mu,f["inequality_slacks"]))
            check(all(v == 0 for v in f["equality_residuals"]) and all(v == 0 for v in comp),
                  "all original equalities and complementarity")
            reject = ["PRIMAL_SLACK_NEGATIVE:%d"%j for j,v in enumerate(f["inequality_slacks"]) if v < 0]
            reject += ["DUAL_MULTIPLIER_NEGATIVE:%d"%j for j,v in enumerate(mu) if v < 0]
            z,var = joint(c,a,M,m); equation = tau*tau*(1+var)-c["beta"]*c["beta"]
            value = {"weights":a,"equality_multipliers":eqmu,"inequality_multipliers":mu,"linear_residuals":residual,
              "feasibility":f,"complementarity":comp,"tight_inequalities":tuple(j for j,v in enumerate(f["inequality_slacks"]) if v == 0),
              "z":z,"variance":var,"equation_value":equation,"equation_sign":(equation > 0)-(equation < 0),
              "rejection_codes":reject,"kkt_passed":not reject}
            if not reject: valid.append((bi,value))
        exp = {"basis_index":bi,"kind":basis["kind"],"result":value}
        check(same(row,wire(exp)) and len(encode(row)) <= 64<<10,"complete basis saved result")
        expected.append(exp)
    check(bool(valid) and all(x[1]["weights"] == valid[0][1]["weights"] for x in valid),"unique QP weights from all valid bases")
    bi,chosen = valid[0]; count = data["fraction_operations"]
    check(type(count) is int and 0 < count <= 196608,"reported bounded Fraction count")
    exp = {"schema":"ndu.polytope4.tau.v1","case_id":c["id"],"index":index,"phase":data["phase"],"tau":tau,
       "H":H,"g":g,"candidates":expected,"valid_basis_indices":tuple(x[0] for x in valid),"chosen_basis_index":bi,
       "weights":chosen["weights"],"equation_value":chosen["equation_value"],"equation_sign":chosen["equation_sign"],
       "fraction_operations":count}
    check(same(data,wire(exp)),"complete tau result identity")
    return {"index":index,"phase":data["phase"],"tau":tau,"weights":chosen["weights"],
            "sign":chosen["equation_sign"],"operations":count}

def audit_search(c,vmax,saved,rows):
    at,steps = 0,[]
    def take(tau,phase):
        nonlocal at
        check(at < len(rows),"required tau missing")
        x = rows[at]; at += 1
        check(x["tau"] == tau and x["phase"] == phase,"exact ordered tau and phase")
        return x
    beta = c["beta"]
    if beta == 0:
        low = high = Q(0); initial = {"lo":low,"hi":high}
        chosen,reason = take(Q(0),"beta_zero"),"BETA_ZERO"
        check(chosen["sign"] == 0,"zero-beta exact equation")
    else:
        low,high = beta/(1+vmax),beta; initial = {"lo":low,"hi":high}
        left = take(low,"lower"); check(left["sign"] <= 0,"lower sign")
        if low == high or left["sign"] == 0:
            check(left["sign"] == 0,"collapsed lower is exact")
            high = low; chosen,reason = left,"EXACT_LOWER"
        else:
            right = take(high,"upper"); check(right["sign"] >= 0,"upper sign")
            if right["sign"] == 0:
                low = high; chosen,reason = right,"EXACT_UPPER"
            else:
                chosen = None
                for it in range(64):
                    old = {"lo":low,"hi":high}; middle = (low+high)/2
                    row = take(middle,"midpoint")
                    if row["sign"] == 0: low = high = middle; chosen = row
                    elif row["sign"] < 0: low = middle
                    else: high = middle
                    steps.append({"iteration":it,"before":old,"qp_index":row["index"],"sign":row["sign"],
                                  "after":{"lo":low,"hi":high}})
                    if chosen is not None: break
                if chosen is None:
                    chosen,reason = take((low+high)/2,"final_midpoint"),"ITERATION_CAP"
                else: reason = "EXACT_MIDPOINT"
    check(at == len(rows),"no skipped or extra tau records")
    for k,v in (("initial_bracket",initial),("final_bracket",{"lo":low,"hi":high}),
                ("bisection_steps",steps),("selected_qp_index",chosen["index"]),("termination",reason)):
        check(same(saved[k],wire(v)),"search relation "+k)
    check(high-low <= (initial["hi"]-initial["lo"])/(1 << len(steps)),"finite bracket width")
    return chosen


def audit_square(root,rad):
    check(type(root) is dict and set(root) == {"radicand","scale_bits","floor","scaled_numerator","denominator",
        "floor_square_times_denominator","next_square_times_denominator","exact","interval"},"root fields")
    text = root["floor"]
    check(type(text) is str and len(text) <= 2500 and DECIMAL.fullmatch(text) is not None,"root integer")
    k = int(text); check(rad >= 1 and k >= 0,"root domain")
    scaled,den = rad.numerator*SCALE*SCALE,rad.denominator
    a,b = k*k*den,(k+1)*(k+1)*den
    check(a <= scaled < b,"canonical outward endpoint squares, no new root")
    exact = a == scaled; low,high = Q(k,SCALE),Q(k if exact else k+1,SCALE)
    exp = {"radicand":rad,"scale_bits":96,"floor":str(k),"scaled_numerator":str(scaled),
           "denominator":str(den),"floor_square_times_denominator":str(a),
           "next_square_times_denominator":str(b),"exact":exact,"interval":{"lo":low,"hi":high}}
    check(same(root,wire(exp)),"all root operands and endpoints")
    return low,high


def audit_objective(saved,c,a,M,m):
    f = feasible(c,a)
    if not f["feasible"]:
        exp = {"status":"INFEASIBLE","feasibility":f,"objective":None}
        check(same(saved,wire(exp)),"infeasible uniform is not evaluated or deployed")
        return exp,0
    s = saved["objective"]; z,var = joint(c,a,M,m)
    reward = dot(c["r"],a); quad = sum((c["R"][i]*a[i]*a[i] for i in range(4)),Q(0))
    base = reward-quad/2; beta = c["beta"]
    if beta == 0:
        check(s["root"] is None,"no beta-zero root")
        lo = hi = Q(1); lm = (Q(0),Q(0)); roots = 0
    else:
        lo,hi = audit_square(s["root"],1+var); lm = (beta/hi,beta/lo); roots = 1
    value = {"lo":base-beta*(hi-1),"hi":base-beta*(lo-1)}
    Ltz = tuple(sum((row[i]*v for row,v in zip(c["L"],z)),Q(0)) for i in range(4))
    grad = []
    for i in range(4):
        center = c["r"][i]-c["R"][i]*a[i]; ends = (lm[0]*Ltz[i],lm[1]*Ltz[i])
        grad.append({"lo":center-max(ends),"hi":center-min(ends)})
    exp = {"status":"FEASIBLE","feasibility":f,"objective":{"z":z,"variance":var,"linear_reward":reward,
           "quadratic_form":quad,"nonrisk_value":base,"root":s["root"],
           "risk_multiplier_interval":{"lo":lm[0],"hi":lm[1]},"value_interval":value,
           "L_transpose_z":Ltz,"gradient_intervals":grad}}
    check(same(saved,wire(exp)),"complete original objective and common-multiplier gradients")
    return exp,roots


def verify_registered(input_bytes,read,file_names,guard):
    """Independent original relations. No QP/root solve; source/owner approval remains external."""
    cases,target = inputs(input_bytes)
    check(type(file_names) is list and len(file_names) == len(set(file_names)) <= 288
          and all(type(n) is str for n in file_names),"complete bounded file-name set")
    consumed,total,summaries = [],0,[]
    counts = {"qp_evaluations":0,"basis_records":0,"independent_KKT_solves":0,"integer_isqrt_calls":0}
    reported_ops = 0
    def whole(name,canonical=True,cap=FILE_CAP):
        nonlocal total
        guard(); check(name not in consumed,"read each whole original once")
        raw = read(name); data = parse(raw,canonical=canonical,cap=cap)
        total += len(raw); check(total <= TOTAL_CAP,"whole input byte cap")
        consumed.append(name)
        return data,{"path":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},raw
    _,_,original = whole("INPUT.original.json",canonical=False,cap=65536)
    check(original == input_bytes,"exact original input copy")
    for ci,c in enumerate(cases):
        reg,rp,_ = whole("cases/c%02d_REGISTRY.json"%ci,cap=256<<10)
        rank,bases = audit_registry(reg,c)
        saved,cp,_ = whole("cases/c%02d_RESULT.json"%ci,cap=512<<10)
        check(type(saved) is dict and set(saved) == {"schema","case_id","registry","M","m","vertex_variances",
             "Vmax","eta","initial_bracket","final_bracket","tau_trace","bisection_steps","selected_qp_index",
             "termination","candidate","reference","uniform","comparisons","tau_multiplier_error_upper",
             "L_transpose_z_norm_squared","gap_upper","distance_squared_upper","target","optimal_value_interval","status"},
             "all case fields")
        M,m,vertices = setup(c); vmax,eta = max(vertices),min(c["R"])
        for key,value in (("schema","ndu.polytope4.case.v1"),("case_id",c["id"]),("registry",rp),
                          ("M",M),("m",m),("vertex_variances",vertices),("Vmax",vmax),("eta",eta),("target",target)):
            check(same(saved[key],wire(value)),"case input and registry identity "+key)
        trace = saved["tau_trace"]; check(type(trace) is list and 1 <= len(trace) <= 67,"finite tau count")
        evaluated,expected_trace = [],[]
        for i,item in enumerate(trace):
            guard()
            data,p,_ = whole("cases/c%02d_qp_%03d.json"%(ci,i))
            row = audit_tau(data,c,rank,bases,M,m,i)
            expected_trace.append({"index":i,"phase":row["phase"],"tau":row["tau"],"sign":row["sign"],"file":p})
            evaluated.append(row); counts["qp_evaluations"] += 1; counts["basis_records"] += len(bases)
            counts["independent_KKT_solves"] += sum(b["kind"] == "INDEPENDENT" for b in bases)
            reported_ops += row["operations"]
        check(same(trace,wire(expected_trace)),"complete ordered tau file pins")
        chosen = audit_search(c,vmax,saved,evaluated)
        candidate,n0 = audit_objective(saved["candidate"],c,chosen["weights"],M,m)
        reference,n1 = audit_objective(saved["reference"],c,c["reference"],M,m)
        uniform,n2 = audit_objective(saved["uniform"],c,(Q(1,4),)*4,M,m)
        counts["integer_isqrt_calls"] += n0+n1+n2
        check(candidate["status"] == reference["status"] == "FEASIBLE","candidate/reference feasibility")
        cv = candidate["objective"]; lm = cv["risk_multiplier_interval"]
        delta = max(abs(chosen["tau"]-lm["lo"]),abs(chosen["tau"]-lm["hi"]))
        norm2 = dot(cv["L_transpose_z"],cv["L_transpose_z"])
        gap,distance = delta*delta*norm2/(2*eta),delta*delta*norm2/(eta*eta)
        comparisons = {}
        for name,v in (("reference",reference),("uniform",uniform)):
            bv = None if v["objective"] is None else v["objective"]["value_interval"]
            comparisons[name] = None if bv is None else {
                "lo":cv["value_interval"]["lo"]-bv["hi"],"hi":cv["value_interval"]["hi"]-bv["lo"]}
        optimum = {"lo":cv["value_interval"]["lo"],"hi":cv["value_interval"]["hi"]+gap}
        status = "GAP_TARGET_MET" if gap <= target else "BUDGET_HOLD"
        for key,value in (("comparisons",comparisons),("tau_multiplier_error_upper",delta),
                          ("L_transpose_z_norm_squared",norm2),("gap_upper",gap),
                          ("distance_squared_upper",distance),("optimal_value_interval",optimum),("status",status)):
            check(same(saved[key],wire(value)),"original-F bound relation "+key)
        if c["expected_weights"] is not None:
            check(chosen["weights"] == c["expected_weights"],"registered analytic weights")
        if c["expected_value"] is not None:
            check(cv["value_interval"] == {"lo":c["expected_value"],"hi":c["expected_value"]},"exact analytic value")
        summaries.append({"case_id":c["id"],"file":cp,"status":status,"weights":chosen["weights"],
            "gap_upper":gap,"distance_squared_upper":distance,"optimal_value_interval":optimum,
            "comparisons":comparisons,"qp_count":len(trace),"bases_per_qp":len(bases)})
    before_bytes,before_files = total,len(consumed)
    result,result_pin,_ = whole("RESULT.json",cap=512<<10)
    saved_count = result["counts"]
    check(type(saved_count) is dict and set(saved_count) == set(counts)|{"fraction_operations"},"complete typed counts")
    reported = saved_count["fraction_operations"]
    check(type(reported) is int and reported_ops <= reported <= min(64000000,reported_ops+1000000),
          "reported operation cap; not independent operation replay")
    check(counts["qp_evaluations"] <= 269 and counts["basis_records"] <= 6112
          and counts["integer_isqrt_calls"] <= 12,"complete registered count caps")
    exp = {"schema":"ndu.polytope4.result.v1","input_sha256":INPUT_SHA256,"cases":summaries,
       "counts":{"fraction_operations":reported,**counts},
       "status":"ALL_GAP_TARGETS_MET" if all(x["status"] == "GAP_TARGET_MET" for x in summaries) else "BUDGET_HOLD",
       "retained_before_result":{"files":before_files,"charged_bytes":before_bytes,"reservation_refunds":0},
       "new_model_native_codec_calls":0,"external_lifecycle":None}
    check(same(result,wire(exp)),"complete root result and strict typed counts")
    check(set(consumed) == set(file_names),"no extra or missing originals")
    return {"schema":"ndu.polytope4.saved-verification.v1","status":"VERIFIED_SAVED_ARITHMETIC",
       "optimization_status":result["status"],"all_registered_gaps_meet_target":result["status"] == "ALL_GAP_TARGETS_MET",
       "input_sha256":INPUT_SHA256,"result_pin":result_pin,"output_files":len(consumed),"output_bytes":total,
       "case_summaries":wire(summaries),"all_original_constraints_and_rank_relations_checked":True,
       "all_ordered_bases_KKT_and_rejections_checked":True,"all_bisection_and_square_relations_checked":True,
       "original_F_gap_distance_and_feasible_comparisons_checked":True,
       "reported_fraction_operation_count_recomputed":False,"new_QP_solves":0,"new_root_solves":0,
       "producer_imported":False,"source_or_runtime_admission":False}


