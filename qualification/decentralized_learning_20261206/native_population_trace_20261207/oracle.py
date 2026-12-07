"""Independent exact-rational replay of actual native FP32 population traces.

Every comparison uses Fraction and integer round-to-nearest/ties-to-even.
The continuous Bernoulli/tanh law is not modeled here: supplied native rate
bit patterns define the exact real reference matrix. No NumPy dependency.
"""
from fractions import Fraction as F
from functools import lru_cache
from itertools import zip_longest
import copy, hashlib, json, pathlib, struct, sys, time

PROFILE = "hepta.hcsn.population-step26-age2.native-f32.v1"
RESET = [F(0)] * 26
RESET[2], RESET[7], RESET[12] = F(1,4), F(1,2), F(1,4)
DT_BITS = 0x3ccccccd
COUNT = {"rounded_operations":0,"recorded_values_checked":0}

@lru_cache(maxsize=65536)
def real(bits):
    assert isinstance(bits,int) and 0 <= bits < 2**32
    sign, exponent, mantissa = bits >> 31, (bits >> 23) & 255, bits & 0x7fffff
    assert exponent != 255, "nonfinite binary32"
    power = -149 if exponent == 0 else exponent - 150
    if exponent: mantissa += 2**23
    numerator = -mantissa if sign else mantissa
    return F(numerator << power) if power >= 0 else F(numerator,1 << -power)

def nearest_integer(numerator,denominator):
    q,r = divmod(numerator,denominator)
    return q + (2*r > denominator or (2*r == denominator and q & 1))

def rn_bits(value):
    value = F(value)
    if not value: return 0
    sign = 0x80000000 if value < 0 else 0
    n,d = abs(value.numerator),value.denominator
    e = n.bit_length()-d.bit_length()
    if (n < d << e) if e >= 0 else (n << -e < d):
        e -= 1
    if e < -126:
        mantissa = nearest_integer(n << 149,d)
        assert mantissa <= 2**23
        return sign | mantissa
    shift = 23-e
    mantissa = nearest_integer(n << shift,d) if shift >= 0 else nearest_integer(n,d << -shift)
    if mantissa == 2**24:
        mantissa >>= 1
        e += 1
    assert -126 <= e <= 127, "reference overflow"
    assert 2**23 <= mantissa < 2**24
    return sign | ((e+127) << 23) | (mantissa-2**23)

def rounded(value):
    COUNT["rounded_operations"] += 1
    return real(rn_bits(value))

def checked(actual,expected,label):
    COUNT["recorded_values_checked"] += 1
    assert actual == expected, label

def array(record,key,n):
    assert isinstance(record[key],list) and len(record[key]) == n
    return [real(x) for x in record[key]]

def primitive_check(record):
    assert record["profile"] == PROFILE and record["authority_granted"] is False
    assert record["dt"] == DT_BITS
    dt = real(record["dt"])
    before,after = array(record,"before",28),array(record,"after",28)
    up,down = array(record,"up",26),array(record,"down",26)
    assert all(0 <= x <= 4096 for x in up+down) and up[-1] == 0
    assert all(x >= 0 for x in before+after) and sum(before) <= 2 and sum(after) <= 2
    diagonal = array(record,"diagonal",26)
    lower,upper = array(record,"lower",25),array(record,"upper",25)
    factors = array(record,"factors",25)
    eliminated_d,eliminated_p = array(record,"eliminated_diagonal",26),array(record,"eliminated_rhs",26)
    solved,reset = array(record,"solved",26),array(record,"reset_products",26)
    for i in range(26):
        checked(diagonal[i],rounded(1+rounded(dt*rounded(up[i]+down[i]))),("diagonal",i))
    for i in range(25):
        checked(lower[i],rounded(-dt*up[i]),("lower",i))
        checked(upper[i],rounded(-dt*down[i+1]),("upper",i))
    checked(eliminated_d[0],diagonal[0],"initial-pivot")
    checked(eliminated_p[0],before[0],"initial-rhs")
    d,p = diagonal[:],before[:26]
    for i in range(1,26):
        assert d[i-1] > 0
        checked(factors[i-1],rounded(lower[i-1]/d[i-1]),("factor",i))
        checked(eliminated_d[i],rounded(d[i]-rounded(factors[i-1]*upper[i-1])),("eliminated-d",i))
        checked(eliminated_p[i],rounded(p[i]-rounded(factors[i-1]*p[i-1])),("eliminated-rhs",i))
        d[i],p[i] = eliminated_d[i],eliminated_p[i]
    assert all(x > 0 for x in d)
    checked(solved[25],rounded(p[25]/d[25]),"back-last")
    for i in range(24,-1,-1):
        checked(solved[i],rounded(rounded(p[i]-rounded(upper[i]*solved[i+1]))/d[i]),("back",i))
    for i in range(26):
        checked(reset[i],rounded(RESET[i]*before[26]),("reset-product",i))
        checked(after[i],rounded(solved[i]+reset[i]),("reset-add",i))
    checked(real(record["event_rate"]),rounded(dt*down[0]),"event-rate")
    checked(after[27],rounded(real(record["event_rate"])*solved[0]),"event")
    checked(after[26],before[27],"age-copy")
    assert record["after"][26] == record["before"][27], "age-bit-copy"
    return before,after,up,down,solved,dt

def exact_local(record,decoded=None):
    before,after,up,down,v,dt = decoded or (
        array(record,"before",28),array(record,"after",28),
        array(record,"up",26),array(record,"down",26),
        array(record,"solved",26),real(record["dt"]))
    diagonal = [1+dt*(up[i]+down[i]) for i in range(26)]
    lower = [-dt*up[i] for i in range(25)]
    upper = [-dt*down[i+1] for i in range(25)]
    rho = [before[i] - diagonal[i]*v[i]
           - (lower[i-1]*v[i-1] if i else 0)
           - (upper[i]*v[i+1] if i < 25 else 0) for i in range(26)]
    qp = [after[i]-v[i]-RESET[i]*before[26] for i in range(26)]
    q0 = after[26]-before[27]
    q1 = after[27]-dt*down[0]*v[0]
    solve_bound = sum(map(abs,rho))/2
    eta = solve_bound+(sum(map(abs,qp))+abs(q0)+abs(q1))/2
    # Independent exact Thomas solve of unrounded K. This uses no native pivots.
    d,b = diagonal[:],before[:26]
    for i in range(1,26):
        assert d[i-1] > 0
        factor = lower[i-1]/d[i-1]
        d[i] -= factor*upper[i-1]
        b[i] -= factor*b[i-1]
    assert all(x > 0 for x in d)
    exact_v = [F(0)]*26
    exact_v[-1] = b[-1]/d[-1]
    for i in range(24,-1,-1):
        exact_v[i] = (b[i]-upper[i]*exact_v[i+1])/d[i]
    assert all(x >= 0 for x in exact_v)
    exact_next = [exact_v[i]+RESET[i]*before[26] for i in range(26)]
    exact_next.extend([before[27],dt*down[0]*exact_v[0]])
    assert sum(exact_next) == sum(before), "exact stochastic mass"
    difference = [a-b for a,b in zip(after,exact_next)]
    distance = sum(map(abs,difference))/2
    assert distance <= eta, "full local posterior bound"
    signed_mass = sum(after)-sum(before)
    assert signed_mass == -sum(rho)+sum(qp)+q0+q1, "mass residual identity"
    return {"eta":eta,"solve_only_bound":solve_bound,"actual_local_half_l1":distance,
            "step_mass_drift":signed_mass,"rho_l1":2*solve_bound,
            "postsolve_l1":sum(map(abs,qp))+abs(q0)+abs(q1)},difference

def exact_json(value):
    return {"numerator":str(value.numerator),"denominator":str(value.denominator),"approx":float(value)}

def item_id(record):
    return [record[x] for x in ("seed","episode","cell","tick")]

def table_features(path):
    table = json.loads(path.read_text())
    a = table["features32"]
    assert a["dtype"] == "ieee754-binary32-le" and a["shape"] == [28,3]
    data = bytes.fromhex(a["hex"])
    return [[real(struct.unpack_from("<I",data,4*(3*i+j))[0]) for i in range(28)] for j in range(3)]

def self_check():
    for b in [0,1,2,0x7fffff,0x800000,0x800001,0x3f000000,0x3f800000,
              0x3f800001,0x3f800002,0x3ccccccd,0x7f7fffff,0x80000001,0xbf800001]:
        assert rn_bits(real(b)) == b
    q = F(1,2**149)
    assert rn_bits(q/2)==0 and rn_bits(3*q/2)==2
    assert rn_bits(-q/2)==0x80000000 and rn_bits(-3*q/2)==0x80000002
    for b,expected in [(0x3f800000,0x3f800000),(0x3f800001,0x3f800002),
                       (0x7fffff,0x800000)]:
        assert rn_bits((real(b)+real(b+1))/2)==expected
    return 21

def main():
    assert len(sys.argv) == 5, "native.jsonl original.jsonl TABLES.json result_directory"
    native,original,tables,out = map(pathlib.Path,sys.argv[1:])
    out.mkdir(exist_ok=False)
    started = time.perf_counter_ns()
    self_checks = self_check()
    features = table_features(tables)
    chains,cumulative,witnesses = {},{},{}
    count = solve_only_failures = mass_step_count = mass_state_count = feature_checks = 0
    maxima = {name:F(0) for name in ("eta","actual_local_half_l1","abs_step_mass_drift",
        "abs_state_mass_drift","chain_cumulative_eta","postsolve_l1","rho_l1")}
    first = None
    with native.open() as ns,original.open() as ps,(out/"step_bounds.jsonl").open("x") as evidence:
        for nline,pline in zip_longest(ns,ps):
            assert nline is not None and pline is not None, "trace lengths"
            n,p = json.loads(nline),json.loads(pline)
            assert n["original_source_bits_equal"] is True
            for key in ("seed","episode","cell","tick","drive","before","up","down","solved","after"):
                assert n[key] == p[key], ("source-parity",key,item_id(n))
            key = (n["seed"],n["episode"],n["cell"])
            assert key[0] in (65201,65203,65209) and 0 <= key[1] < 4 and 0 <= key[2] < 8
            if key not in chains:
                assert n["tick"] == 0
                assert array(n,"before",28) == RESET+[F(0),F(0)]
                cumulative[key] = F(0)
            else:
                tick,previous = chains[key]
                assert n["tick"] == tick+1 and n["before"] == previous
            decoded = primitive_check(n)
            bounds,difference = exact_local(n,decoded)
            cumulative[key] += bounds["eta"]
            state_mass = sum(decoded[1])-1
            assert abs(state_mass) <= 2*cumulative[key], "cumulative mass envelope"
            if bounds["actual_local_half_l1"] > bounds["solve_only_bound"]:
                solve_only_failures += 1
                witnesses.setdefault("solve_only_omission",{"id":item_id(n),"bounds":{k:exact_json(v) for k,v in bounds.items()}})
            if bounds["step_mass_drift"] != 0:
                mass_step_count += 1
                witnesses.setdefault("zero_sum_mass_assumption",{"id":item_id(n),"constant_observable":1,
                    "incorrect_oscillation_only_bound":0,"actual_observable_error":exact_json(abs(bounds["step_mass_drift"]))})
            if state_mass != 0: mass_state_count += 1
            for c in features:
                error = abs(sum(a*b for a,b in zip(c,difference)))
                bound = (max(c)-min(c))*bounds["eta"] + abs((max(c)+min(c))/2)*abs(bounds["step_mass_drift"])
                assert error <= bound, "mass-aware message bound"
                feature_checks += 1
            for name in ("eta","actual_local_half_l1","postsolve_l1","rho_l1"):
                maxima[name] = max(maxima[name],bounds[name])
            maxima["abs_step_mass_drift"] = max(maxima["abs_step_mass_drift"],abs(bounds["step_mass_drift"]))
            maxima["abs_state_mass_drift"] = max(maxima["abs_state_mass_drift"],abs(state_mass))
            maxima["chain_cumulative_eta"] = max(maxima["chain_cumulative_eta"],cumulative[key])
            evidence.write(json.dumps({"id":item_id(n),"bounds":{k:exact_json(v) for k,v in bounds.items()},
                "state_mass_drift":exact_json(state_mass),"cumulative_eta":exact_json(cumulative[key])},separators=(",",":"))+"\n")
            chains[key] = (n["tick"],n["after"])
            count += 1
            if first is None: first = copy.deepcopy(n)
            if count % 640 == 0:
                print(json.dumps({"verified_steps":count,"elapsed_ns":time.perf_counter_ns()-started}),flush=True)
    assert count == 3840 and len(chains) == 96 and all(v[0] == 39 for v in chains.values())
    corrupted = copy.deepcopy(first)
    corrupted["after"][0] = rn_bits(real(corrupted["after"][0])+F(1,4))
    caught = False
    try: primitive_check(corrupted)
    except AssertionError: caught = True
    assert caught, "corrupted output escaped primitive replay"
    bad_bounds,_ = exact_local(corrupted)
    assert bad_bounds["actual_local_half_l1"] > bad_bounds["solve_only_bound"]
    witnesses["counterfactual_postsolve_fault"] = {"id":item_id(first),"change":"add binary32-rounded 1/4 to after[0] only",
        "native_execution":False,"primitive_checker_rejected":True,
        "full_residual_contract_passed":True,"solve_only_contract_failed":True,
        "bounds":{k:exact_json(v) for k,v in bad_bounds.items()}}
    (out/"NEGATIVE_CONTROLS.json").write_text(json.dumps(witnesses,indent=2)+"\n")
    def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    result={"schema":"hepta.research.native-population-fraction-oracle.v1","status":"complete",
        "oracle_sha256":sha(pathlib.Path(__file__)),"python":sys.version,
        "native_frames_sha256":sha(native),"original_frames_sha256":sha(original),"tables_sha256":sha(tables),
        "cell_steps":count,"chains":len(chains),"steps_per_chain":40,
        "native_original_bit_mismatches":0,"primitive_replay_failures":0,"full_residual_bound_failures":0,
        "primitive_counts_including_counterfactual":COUNT,"rounding_self_checks":self_checks,
        "message_bounds_checked":feature_checks,"message_bound_failures":0,
        "natural_solve_only_omission_failures":solve_only_failures,
        "nonzero_step_mass_drift":mass_step_count,"nonzero_state_mass_drift":mass_state_count,
        "counterfactual_fault_rejected":True,"maxima":{k:exact_json(v) for k,v in maxima.items()},
        "step_bounds_sha256":sha(out/"step_bounds.jsonl"),
        "step_bounds_bytes":(out/"step_bounds.jsonl").stat().st_size,
        "elapsed_ns":time.perf_counter_ns()-started,
        "scope":"Exact real reference uses supplied actual rate bits; global same-rate half-L1 bound is sum eta by the stated stochastic-kernel theorem, not an independently solved global reference trajectory.",
        "nonlinear_nu_certified":False,"fresh_quality_evaluated":False,"authority_granted":False}
    (out/"ORACLE_RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result),flush=True)

if __name__ == "__main__":
    main()
