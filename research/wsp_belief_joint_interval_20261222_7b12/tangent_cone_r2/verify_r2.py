#!/usr/bin/env python3
"""Independent r2 verifier, derived from the already reviewed stdlib method.
The LP proposal archive is not read. Required CLI hashes bind the frozen
inputs/source closure and the NEW complete proof bytes. No model or solver.
"""
from __future__ import annotations
import argparse
from fractions import Fraction as F
import gzip, hashlib, json, math
from pathlib import Path
import platform, resource, struct, sys, time
ROWS_SHA="9ab31699a202b957494464e0e2d949462c8c2134d6f32fc0e80e15c5a0c66773"
PARENT_SHA="f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033"
MUTABLE=tuple(range(144,192))+(195,)
N_ROWS,N_COLS,TAYLOR_TERMS,PRIME=466,49,48,65521

def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pinned_bytes(path, expected):
    data = path.read_bytes()
    require(sha(data) == expected, "INPUT_PIN_MISMATCH: " + path.name)
    return data


def number(value):
    require(type(value) in (int, float), "JSON_NUMERIC_TYPE")
    v = float(value)
    require(math.isfinite(v), "NONFINITE_INPUT")
    if type(value) is int:
        require(v == value, "INTEGER_NOT_EXACT_F64")
    return F.from_float(v)


def sigmoid_interval(z):
    """Rational enclosure only; no float evaluation of exp or sigmoid.

    S_N=sum_{k=0}^N x^k/k!, x=abs(z). For every omitted term after
    a_(N+1), successive ratios are <= x/(N+2)<1. Thus the full tail
    lies in [0,a_(N+1)/(1-x/(N+2))]. Map bounds using monotonicity.
    This review uses 48 terms and maps negative z directly via 1/(1+exp(x)).
    """
    x = abs(z)
    require(x < TAYLOR_TERMS + 2, "TAYLOR_RATIO_NOT_LESS_THAN_ONE")
    term = F(1)
    partial = term
    for k in range(1, TAYLOR_TERMS + 1):
        term = term * x / k
        partial += term
    omitted = term * x / (TAYLOR_TERMS + 1)
    ratio = x / (TAYLOR_TERMS + 2)
    exp_lower = partial
    exp_upper = partial + omitted / (1 - ratio)
    require(0 < exp_lower <= exp_upper, "EXP_ENCLOSURE_ORDER")
    if z >= 0:
        return 1 - 1 / (1 + exp_lower), 1 - 1 / (1 + exp_upper)
    return 1 / (1 + exp_upper), 1 / (1 + exp_lower)


def prime_by_trial_division(p):
    return p >= 2 and all(p % d for d in range(2, math.isqrt(p) + 1))


def independent_rows_mod_prime(matrix, p):
    a = [[v % p for v in row] for row in matrix]
    identities = list(range(len(a)))
    rank = 0
    for column in range(len(a[0])):
        pivot = next((i for i in range(rank, len(a)) if a[i][column]), None)
        if pivot is None:
            continue
        a[rank], a[pivot] = a[pivot], a[rank]
        identities[rank], identities[pivot] = identities[pivot], identities[rank]
        inverse = pow(a[rank][column], -1, p)
        a[rank] = [(x * inverse) % p for x in a[rank]]
        for i in range(rank + 1, len(a)):
            factor = a[i][column]
            if factor:
                for j in range(column, len(a[0])):
                    a[i][j] = (a[i][j] - factor * a[rank][j]) % p
        rank += 1
    return rank, identities[:rank]


def determinant_mod_prime(square, p):
    a = [[v % p for v in row] for row in square]
    n = len(a)
    require(all(len(row) == n for row in a), "MINOR_NOT_SQUARE")
    result = 1
    for k in range(n):
        pivot = next((i for i in range(k, n) if a[i][k]), None)
        if pivot is None:
            return 0
        if pivot != k:
            a[pivot], a[k] = a[k], a[pivot]
            result = -result
        value = a[k][k]
        result = result * value % p
        inverse = pow(value, -1, p)
        for i in range(k + 1, n):
            factor = a[i][k] * inverse % p
            for j in range(k + 1, n):
                a[i][j] = (a[i][j] - factor * a[k][j]) % p
    return result % p



def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--proof-sha256",required=True)
    parser.add_argument("--output",type=Path,default=Path("INDEPENDENT_RESULT.json"))
    args=parser.parse_args()
    output=args.output if args.output.is_absolute() else args.root/args.output
    require(not output.exists(),"CREATE_ONLY_RESULT_EXISTS")
    wall,cpu=time.perf_counter(),time.process_time()
    frozen_bytes=pinned_bytes(args.root/"SOURCE_FREEZE.json",args.freeze_sha256)
    frozen=json.loads(frozen_bytes)
    for name,pin in frozen["files"].items():
        pinned_bytes(args.root/name,pin["sha256"])
    raw=pinned_bytes(args.root/"inputs/contract_rows.json.gz",ROWS_SHA)
    body=pinned_bytes(args.root/"inputs/parent.f64le",PARENT_SHA)
    encoded=pinned_bytes(args.root/"EXACT_PROOF.json",args.proof_sha256)
    packed=(args.root/"EXACT_PROOF.json.gz").read_bytes()
    require(gzip.decompress(packed)==encoded,"COMPRESSED_PROOF_DIFFERS")
    proof=json.loads(encoded);rows=json.loads(gzip.decompress(raw))
    require(proof["schema"]=="hepta.wsp.exact-real-brier-proof.r2","WRONG_REVISION")
    require(proof["source_freeze_sha256"]==args.freeze_sha256,"PROOF_FREEZE")
    require(proof["generator_source_sha256"]==frozen["files"]["generate_r2.py"]["sha256"],"PROOF_GENERATOR")
    require(proof["input_sha256"]==ROWS_SHA and proof["parent_body_sha256"]==PARENT_SHA,"PROOF_INPUTS")
    require(proof["mutable_body_indices"]==list(MUTABLE),"PARAMETER_LAYOUT")
    require((proof["rows"],proof["dimensions"])==(N_ROWS,N_COLS),"PROOF_DIMENSIONS")
    require(len(rows)==N_ROWS and len(body)==196*8,"INPUT_DIMENSIONS")
    weights=struct.unpack("<196d",body)
    require(all(math.isfinite(x) for x in weights),"NONFINITE_BODY")
    theta=[F.from_float(weights[j]) for j in MUTABLE]
    signs=[];phi=[];gaps=[];widths=[];logits=[]
    for i,row in enumerate(rows):
        require(len(row["phi"])==N_COLS,"PHI_DIMENSION")
        values=[number(v) for v in row["phi"]]
        require(values[-1]==1,"BIAS_COORDINATE")
        qlo,qhi=number(row["q_lower"]),number(row["q_upper"])
        require(0<=qlo<=qhi<=1,"Q_INTERVAL")
        z=sum((a*b for a,b in zip(values,theta)),F(0))
        lo,hi=sigmoid_interval(z)
        require(0<=lo<=hi<=1,"SIGMOID_INTERVAL")
        if hi<qlo:s,gap=-1,qlo-hi
        elif lo>qhi:s,gap=1,lo-qhi
        else:raise ValueError("UNCERTIFIED_DIRECTION_"+str(i))
        phi.append(values);signs.append(s);gaps.append(gap);widths.append(hi-lo);logits.append(abs(z))
    saved=proof["signs"]
    require(len(saved)==N_ROWS and all(type(s) is int and s in (-1,1) for s in saved),"SIGN_TYPE")
    require(saved==signs,"SIGN_MISMATCH")
    require(len(proof["lambda"])==N_ROWS and all(type(v) is str for v in proof["lambda"]),"LAMBDA_FORMAT")
    lam=[F(v) for v in proof["lambda"]]
    require(min(lam)>0,"LAMBDA_POSITIVITY")
    denominators=[v.denominator for row in phi for v in row]
    require(all(d>0 and d&(d-1)==0 for d in denominators),"DYADIC_FEATURES")
    feature_den=max(denominators)
    ci=[[s*v.numerator*(feature_den//v.denominator) for v in row] for s,row in zip(signs,phi)]
    lambda_den=math.lcm(*(v.denominator for v in lam))
    li=[v.numerator*(lambda_den//v.denominator) for v in lam]
    require(sum(li)==lambda_den,"EXACT_NORMALIZATION")
    residuals=[sum(ci[i][j]*li[i] for i in range(N_ROWS)) for j in range(N_COLS)]
    require(all(v==0 for v in residuals),"EXACT_ZERO_DEPENDENCE")
    require(str(min(lam))==proof["minimum_lambda"],"MINIMUM_LAMBDA_METADATA")
    require(F(proof["minimum_real_parent_q_gap"])>0,"GENERATOR_GAP_POSITIVE")
    require(F(proof["minimum_real_parent_q_gap"])<=min(gaps),"GENERATOR_GAP_CONSISTENCY")
    require(prime_by_trial_division(PRIME),"PRIME_NOT_VERIFIED")
    require(feature_den%PRIME!=0,"DENOMINATOR_NOT_UNIT")
    rank,ids=independent_rows_mod_prime(ci,PRIME)
    require(rank==49 and len(set(ids))==49,"EXACT_RANK")
    determinant=determinant_mod_prime([ci[i] for i in ids],PRIME)
    require(determinant!=0,"EXACT_MINOR")
    require(proof["exact_rank_C"]==49,"RANK_METADATA")
    result={
        "schema":"hepta.wsp.independent-exact-real-brier-review.r2","status":"passed",
        "origin":"independent verification of new r2 proof; not recovery of original v1 proof bytes",
        "verifier_source_sha256":sha(Path(__file__).read_bytes()),
        "source_freeze_sha256":args.freeze_sha256,"proof_json_sha256":args.proof_sha256,
        "proof_gzip_sha256":sha(packed),"input_sha256":ROWS_SHA,"parent_body_sha256":PARENT_SHA,
        "rows":466,"dimensions":49,"mutable_body_indices":list(MUTABLE),
        "numeric_solution_npz_read":False,"cached_F64_parent_probability_used":False,
        "signs_independently_derived":True,"all_signs_match":True,
        "sign_counts":{"below_q":signs.count(-1),"above_q":signs.count(1)},
        "sign_vector_sha256":sha(struct.pack("<466b",*signs)),
        "all_lambda_strictly_positive":True,"minimum_lambda_exact":str(min(lam)),
        "minimum_lambda_float":float(min(lam)),"sum_lambda_exact":"1",
        "all_49_integer_residuals_exactly_zero":True,
        "rank_over_Q":49,"rank_modulus":PRIME,"rank_minor_row_indices":ids,
        "rank_minor_determinant_mod_prime":determinant,
        "rank_argument":"nonzero integer minor modulo exactly trial-division-verified prime",
        "sigmoid_bound_terms":48,"maximum_abs_logit_float":float(max(logits)),
        "minimum_real_q_gap_exact":str(min(gaps)),"minimum_real_q_gap_float":float(min(gaps)),
        "maximum_sigmoid_enclosure_width_exact":str(max(widths)),
        "maximum_sigmoid_enclosure_width_float":float(max(widths)),
        "scope":"For every finite real delta in the fixed 49-dimensional readout, statewise robust Brier non-degradation relative to its same ideal real-sigmoid parent forces delta=0.",
        "global_in_delta_not_only_infinitesimal":True,
        "excludes":["hardware F64 uniqueness","complete Actor equivalence","all parameter domains",
                    "unseen-state quality","NDU/CVaR global optimality","impossibility of local tradeoffs"],
        "new_LP_calls":0,"r2_generation_LP_calls_separate":1,
        "model_forwards":0,"confirmation_reads":0,"gradient_steps":0,"production_writes":0,
        "cpu_seconds":time.process_time()-cpu,"wall_seconds":time.perf_counter()-wall,
        "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "python":sys.version,"platform":platform.platform(),"arithmetic":"stdlib Fraction/int only"}
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("x") as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")
    print(json.dumps({k:result[k] for k in ("status","proof_json_sha256","rank_over_Q","rank_minor_determinant_mod_prime",
        "minimum_lambda_float","minimum_real_q_gap_float","maximum_sigmoid_enclosure_width_float",
        "cpu_seconds","wall_seconds","verifier_source_sha256")},sort_keys=True))
    print(json.dumps({"result_sha256":sha(output.read_bytes())},sort_keys=True))
if __name__=="__main__":main()
