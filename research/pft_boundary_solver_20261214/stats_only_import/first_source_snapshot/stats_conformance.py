"""Frozen statistics-only preparation and native-output qualification.

Only original common/statistics/oracle/native-output files are used. No row
witness, generator seed, row generator, or old preparation module is loaded.
"""

import argparse
import copy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import subprocess
import time
import traceback

Q = 1 << 24
PROFILE = "hepta.head-sdd.import.research.v1"
DOMAIN = b"hepta.head-moments.sdd-declared.q48.v1\0"
OLD_DOMAIN = b"hepta.head-learning.statistics.q48.v1\0"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return sha(canonical(value))


def write_new(path, value):
    with path.open("xb") as handle:
        handle.write(canonical(value) + b"\n")


def u(value, size=8):
    return value.to_bytes(size, "big", signed=False)


def s(value, size=8):
    return value.to_bytes(size, "big", signed=True)


def framed(value):
    raw = value.encode()
    return u(len(raw)) + raw


def vector(values):
    return u(len(values)) + b"".join(s(x) for x in values)


def head_digest(head):
    return sha(b"hepta.neuron.cell-head.v1" + framed(head["cell_id"])
               + u(head["generation"]) + bytes.fromhex(head["encoder_digest"])
               + u(head["input_width"]) + u(head["action_width"])
               + s(head["abstain_threshold_q24"]) + vector(head["weights_q24"])
               + vector(head["bias_q24"]))


def prior_digest(head, actions):
    raw = (b"hepta.head-ridge.prior.q24.v1\0" + framed(head["cell_id"])
           + bytes.fromhex(head["encoder_digest"]) + u(head["generation"])
           + u(head["input_width"]) + u(len(actions)))
    for a in sorted(range(len(actions)), key=lambda i: actions[i]):
        raw += framed(actions[a])
        raw += b"".join(s(x) for x in head["weights_q24"][a*8:(a+1)*8])
        raw += s(head["bias_q24"][a])
    raw += b"".join(s(x) for x in head["weights_q24"][24:] + head["bias_q24"][3:])
    return sha(raw + s(head["abstain_threshold_q24"]))


def contract_digest(contract, objective, prior):
    pins = [contract[k] for k in ["encoder_digest", "feature_schema_digest", "normalization_digest", "target_units_digest"]] + [objective, prior]
    raw = b"hepta.head-learning.q24.unit-weight.bias-one.v1\0"
    raw += b"".join(bytes.fromhex(x) for x in pins)
    raw += u(contract["generation"]) + u(contract["feature_width"]) + u(len(contract["action_ids"]))
    return sha(raw + b"".join(framed(x) for x in contract["action_ids"]))


def moments_digest(contract_hash, ids, gram, rhs, domain=DOMAIN):
    return sha(domain + bytes.fromhex(contract_hash) + u(len(ids))
               + b"".join(bytes.fromhex(x) for x in sorted(ids))
               + b"".join(s(int(x), 16) for x in gram + rhs))


def matrix(value):
    return [[F(x) for x in row] for row in value]


def encoded(value):
    return [[f"{x.numerator}/{x.denominator}" for x in row] for row in value]


def trans(a):
    return list(map(list, zip(*a)))


def mm(a, b):
    return [[sum((a[i][k]*b[k][j] for k in range(len(b))), F(0))
             for j in range(len(b[0]))] for i in range(len(a))]


def solve(a, b):
    n = len(a)
    work = [list(row)+list(rhs) for row, rhs in zip(a, b)]
    for j in range(n):
        found = next(i for i in range(j, n) if work[i][j])
        work[j], work[found] = work[found], work[j]
        pivot = work[j][j]
        work[j] = [x/pivot for x in work[j]]
        for i in range(n):
            if i != j:
                multiplier = work[i][j]
                work[i] = [x-multiplier*y for x, y in zip(work[i], work[j])]
    return [row[n:] for row in work]


def word_matrix(a, scale):
    values = [[x*scale for x in row] for row in a]
    if any(x.denominator != 1 for row in values for x in row):
        raise ArithmeticError("declared Q scale is not exactly representable")
    return [[x.numerator for x in row] for row in values]


def margin(gram, width=9):
    return [gram[i*width+i]-sum(abs(gram[i*width+j]) for j in range(width) if j != i)
            for i in range(width)]


def require_numeric(gram, rhs, n):
    limits = [8*Q]*8 + [Q]
    if (n not in range(1, 65537) or len(gram) != 81 or len(rhs) != 27
            or any(gram[i*9+j] != gram[j*9+i] for i in range(9) for j in range(9))
            or gram[-1] != n*Q*Q or min(margin(gram)) < 0
            or any(abs(gram[i*9+j]) > n*limits[i]*limits[j] for i in range(9) for j in range(9))
            or any(abs(rhs[a*9+i]) > n*limits[i]*8*Q for a in range(3) for i in range(9))
            or any(gram[i*9+8] % Q for i in range(9))
            or any(rhs[a*9+8] % Q for a in range(3))):
        raise ValueError("canonical numeric gate")


def prohibited_fields(value):
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"canonical_rows", "rows", "targets", "seed", "synthetic_identity_probes"}:
                found.append(key)
            found.extend(prohibited_fields(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(prohibited_fields(item))
    return found


def prepare(directory, output):
    output.mkdir(exist_ok=False)
    manifest = json.loads((directory/"INPUT_MANIFEST.json").read_bytes())
    loaded = {}
    for name, item in manifest["files"].items():
        raw = (directory/"inputs"/name).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("actual source byte mismatch: "+name)
        loaded[name] = json.loads(raw)
    common, oracle, old = loaded["common.json"], loaded["actual_oracle.json"], loaded["old_native_baseline.json"]
    candidate = oracle["candidate"]
    if (not oracle["passed"] or not oracle["actual_packets_used"] or not all(oracle["checks"].values())
            or oracle["common_sha256"] != digest(common) or candidate["common_sha256"] != digest(common)
            or oracle["candidate_sha256"] != digest(candidate)
            or oracle["source_sha256"] != common["source_sha256"]
            or candidate["generation"] != common["generation"] or common["generation"] != 17
            or common["feature_width"] != 8 or common["actions"] != ["call", "put", "continue"]
            or common["lambda"] != "1/16" or candidate["n"] != 768):
        raise ValueError("actual common/oracle identity")
    shards, all_ids, role_checks, packet_hashes = [], [], {}, []
    for role in ["rog", "colab"]:
        packet, allocation = loaded[role+"_packet.json"], common["roles"][role]
        body = packet["body"]
        ids = [digest({"epoch": common["epoch"], "index": allocation["offset"]+i})
               for i in range(allocation["count"])]
        if (digest(packet) != oracle["packet_sha256"][role] or digest(body) != packet["body_sha256"]
                or body["common_sha256"] != digest(common) or body["source_sha256"] != common["source_sha256"]
                or body["epoch"] != common["epoch"] or body["generation"] != common["generation"]
                or body["role"] != role or body["config_sha256"] != allocation["config_sha256"]
                or body["local_from_canonical"] != allocation["local_from_canonical"]
                or body["sample_ids"] != ids or len(ids) != 384):
            raise ValueError("actual peer packet binding: "+role)
        transform = matrix(body["local_from_canonical"])
        identity = [[F(i == j) for j in range(9)] for i in range(9)]
        inverse = solve(transform, identity)
        if mm(inverse, transform) != identity:
            raise ValueError("affine inverse")
        g = mm(mm(inverse, matrix(body["gram"])), trans(inverse))
        b = mm(inverse, matrix(body["rhs"]))
        local_margin = min(margin([x for row in matrix(body["gram"]) for x in row]))
        gram = [x for row in word_matrix(g, Q*Q) for x in row]
        rhs = [x for row in trans(word_matrix(b, Q*Q)) for x in row]
        require_numeric(gram, rhs, len(ids))
        shards.append({"sample_ids": ids, "gram_q48_decimal": list(map(str, gram)), "rhs_q48_decimal": list(map(str, rhs))})
        all_ids.extend(ids)
        packet_hashes.append(digest(packet))
        role_checks[role] = {"sample_count":len(ids), "exact_affine_inverse":True,
                             "local_minimum_margin_normalized":str(local_margin),
                             "local_is_sdd":local_margin >= 0,
                             "minimum_diagonal_margin_q48":str(min(margin(gram))),
                             "packet_sha256":digest(packet)}
    gram = [sum(int(shard["gram_q48_decimal"][i]) for shard in shards) for i in range(81)]
    rhs = [sum(int(shard["rhs_q48_decimal"][i]) for shard in shards) for i in range(27)]
    require_numeric(gram, rhs, len(all_ids))
    if (len(set(all_ids)) != 768 or digest(sorted(all_ids)) != candidate["sample_ids_sha256"]
            or gram != [x for row in word_matrix(matrix(candidate["canonical_gram"]), Q*Q) for x in row]
            or rhs != [x for row in trans(word_matrix(matrix(candidate["canonical_rhs"]), Q*Q)) for x in row]
            or old["gram_q48_decimal"] != list(map(str, gram))
            or old["rhs_q48_decimal"] != list(map(str, rhs)) or old["sample_count"] != 768):
        raise ValueError("merged moments do not equal actual peer/native outputs")
    contract = {
        "encoder_digest":sha(b"hepta.research.synthetic.identity-encoder.v1\0"+bytes.fromhex(digest(common))),
        "feature_schema_digest":sha(b"hepta.research.canonical-q24.v1\0"+common["features"].encode()),
        "normalization_digest":sha(b"hepta.research.exact-q24.no-normalization.v1\0"),
        "target_units_digest":sha(b"hepta.research.target-units.v1\0"+common["target_units"].encode()),
        "generation":17, "feature_width":8, "action_ids":common["actions"],
    }
    p0 = word_matrix(matrix(common["prior"]), Q)
    head = {"cell_id":"cell:peer-native-conformance", "generation":17,
            "encoder_digest":contract["encoder_digest"], "input_width":8, "action_width":3,
            "weights_q24":[p0[j][a] for a in range(3) for j in range(8)]+[0]*16,
            "bias_q24":p0[8]+[Q//8,Q//4], "abstain_threshold_q24":Q//2}
    head["head_digest"] = head_digest(head)
    prior_id = prior_digest(head, common["actions"])
    objective_id = sha(b"hepta.head-ridge.mean-square.proximal.bias-regularized.v1\0"+u(Q//16,4))
    contract_id = contract_digest(contract, objective_id, prior_id)
    old_stats_id = moments_digest(contract_id, all_ids, gram, rhs, OLD_DOMAIN)
    provenance = {"common_sha256":digest(common), "packet_sha256":packet_hashes, "canonical_candidate_sha256":digest(candidate)}
    if (old["provenance"] != provenance or old["contract_digest"] != contract_id
            or old["objective_digest"] != objective_id or old["prior_digest"] != prior_id
            or old["source_head_digest"] != head["head_digest"] or old["statistics_digest"] != old_stats_id
            or old["candidate"]["head_digest"] != head_digest(old["candidate"])):
        raise ValueError("prior/contract/old candidate identity")
    g_real = [[F(gram[i*9+j],Q*Q) for j in range(9)] for i in range(9)]
    b_real = [[F(rhs[a*9+i],Q*Q) for a in range(3)] for i in range(9)]
    prior_real = matrix(common["prior"])
    h = [[g_real[i][j]+F(48 if i == j else 0) for j in range(9)] for i in range(9)]
    target = [[b_real[i][a]+48*prior_real[i][a] for a in range(3)] for i in range(9)]
    exact = solve(h, target)
    if encoded(exact) != candidate["weights"] or candidate["precision"] != encoded([[F(48 if i == j else 0) for j in range(9)] for i in range(9)]):
        raise ValueError("exact declared quadratic optimum differs from actual peer candidate")
    request = {"profile":PROFILE, "provenance":provenance, "contract":contract,
               "prior":{key:head[key] for key in ["cell_id","head_digest","weights_q24","bias_q24","abstain_threshold_q24"]},
               "config":{"regularization_q24":Q//16, "maximum_delta_squared_q48_decimal":str(4*Q*Q), "maximum_per_action_error_q24":256},
               "shards":shards}
    if prohibited_fields(request):
        raise ValueError("row/seed/probe field in native request")
    write_new(output/"native_input.json",request)
    asymmetric = copy.deepcopy(request)
    asymmetric["shards"][0]["gram_q48_decimal"][1] = str(int(shards[0]["gram_q48_decimal"][1])+1)
    write_new(output/"bad_asymmetric_input.json",asymmetric)
    not_sdd = copy.deepcopy(request)
    not_sdd["shards"][0]["gram_q48_decimal"][0] = "0"
    write_new(output/"bad_sdd_input.json",not_sdd)
    shard_outputs = [{"sample_count":len(shard["sample_ids"]),
                      "moments_digest":moments_digest(contract_id,shard["sample_ids"],shard["gram_q48_decimal"],shard["rhs_q48_decimal"]),
                      "minimum_diagonal_margin_q48_decimal":str(min(margin(list(map(int,shard["gram_q48_decimal"])))))}
                     for shard in shards]
    expected = {"schema":"hepta.stats-only.expected.v1", "request_sha256":sha((output/"native_input.json").read_bytes()),
                "head_prior":head, "exact_weights":encoded(exact), "expected_candidate":old["candidate"],
                "prior_digest":prior_id, "objective_digest":objective_id, "contract_digest":contract_id,
                "statistics_digest":moments_digest(contract_id,all_ids,gram,rhs),
                "old_row_witness_statistics_digest":old_stats_id,
                "gram_q48_decimal":list(map(str,gram)), "rhs_q48_decimal":list(map(str,rhs)),
                "minimum_diagonal_margin_q48_decimal":str(min(margin(gram))), "shards":shard_outputs,
                "actual_sources":manifest, "role_checks":role_checks,
                "old_native_consumer_counts":{"evaluated":sum(p["output"]["status"]=="evaluated" for p in old["synthetic_identity_probes"]),
                                              "rejected":sum(p["output"]["status"]=="rejected" for p in old["synthetic_identity_probes"])},
                "scope":"Statistics-only new native input; original actual outputs compared; no new consumer execution"}
    write_new(output/"expected.json",expected)
    prepared = {"passed":True, "sample_count":768, "shard_count":2, "role_checks":role_checks,
                "source_sha256":sha(Path(__file__).read_bytes()), "input_sha256":expected["request_sha256"],
                "raw_rows_loaded":False,"generator_seeds_loaded":False,"native_executed":False,
                "canonical_candidate_sha256":digest(candidate)}
    write_new(output/"preparation.json",prepared)
    return prepared


def check_output(request, expected, actual):
    head, prior = actual["candidate"], expected["head_prior"]
    g = [[int(expected["gram_q48_decimal"][i*9+j]) for j in range(9)] for i in range(9)]
    b = [[int(expected["rhs_q48_decimal"][a*9+i]) for i in range(9)] for a in range(3)]
    d = 768*request["config"]["regularization_q24"]*Q
    exact = matrix(expected["exact_weights"])
    maximum_residual = maximum_error = delta = 0
    errors = []
    for a, action in enumerate(request["contract"]["action_ids"]):
        p = head["weights_q24"][a*8:(a+1)*8]+[head["bias_q24"][a]]
        p0 = prior["weights_q24"][a*8:(a+1)*8]+[prior["bias_q24"][a]]
        residuals = [sum(g[i][j]*p[j] for j in range(9))+d*(p[i]-p0[i])-Q*b[a][i] for i in range(9)]
        exact_normal = [sum(g[i][j]*Q*exact[j][a] for j in range(9))+d*(Q*exact[i][a]-p0[i])-Q*b[a][i] for i in range(9)]
        residual = max(map(abs,residuals))
        bound = (9*residual+d-1)//d
        error_sq = sum((F(p[i])-Q*exact[i][a])**2 for i in range(9))
        maximum_residual = max(maximum_residual,residual)
        maximum_error = max(maximum_error,bound)
        delta += sum((x-y)**2 for x,y in zip(p,p0))
        errors.append({"action":action, "normal_residual_q72":str(residual), "integer_error_upper_q24":bound,
                       "exact_word_error_squared":str(error_sq), "within_bound":error_sq<=bound*bound,
                       "exact_normal_equations_zero":all(x==0 for x in exact_normal)})
    checks = {
        "result_profile":actual["profile"]=="hepta.head-sdd.import-result.research.v1",
        "request_bytes_identity":actual["request_sha256"]==expected["request_sha256"],
        "actual_provenance_declaration":actual["provenance"]==request["provenance"],
        "no_rows_seeds_probes_in_request":not prohibited_fields(request),
        "contract_objective_prior_digests":all(actual[key]==expected[key] for key in ["contract_digest","objective_digest","prior_digest"]),
        "new_statistics_domain_exact":actual["statistics_digest"]==expected["statistics_digest"]!=expected["old_row_witness_statistics_digest"],
        "two_shard_digest_margin_counts":actual["shards"]==expected["shards"] and len(actual["shards"])==2,
        "merged_margin_exact":actual["minimum_diagonal_margin_q48_decimal"]==expected["minimum_diagonal_margin_q48_decimal"],
        "sample_count":actual["sample_count"]==768,
        "actual_canonical_gram_rhs":all(actual[key]==expected[key] for key in ["gram_q48_decimal","rhs_q48_decimal"]),
        "candidate_equals_previous_actual_native":head==expected["expected_candidate"],
        "candidate_digest":head["head_digest"]==head_digest(head),
        "source_head_digest":actual["source_head_digest"]==prior["head_digest"],
        "identity_preserved":all(head[key]==prior[key] for key in ["cell_id","generation","encoder_digest","input_width","action_width","abstain_threshold_q24"]),
        "non_action_rows_preserved":head["weights_q24"][24:]==prior["weights_q24"][24:] and head["bias_q24"][3:]==prior["bias_q24"][3:],
        "parameter_range_shape":len(head["weights_q24"])==40 and len(head["bias_q24"])==5 and all(abs(x)<=8*Q for x in head["weights_q24"]+head["bias_q24"]),
        "normal_residual_integer_exact":actual["maximum_normal_residual_q72_decimal"]==str(maximum_residual),
        "outward_error_integer_exact":actual["per_action_error_upper_q24_decimal"]==str(maximum_error),
        "exact_fraction_parameter_error":all(x["within_bound"] for x in errors),
        "exact_optimum_normal_equations":all(x["exact_normal_equations_zero"] for x in errors),
        "fixed_error_budget":maximum_error<=request["config"]["maximum_per_action_error_q24"]==256,
        "delta_integer_exact":actual["delta_squared_q48_decimal"]==str(delta),
        "fixed_delta_budget":delta<=int(request["config"]["maximum_delta_squared_q48_decimal"])==4*Q*Q,
        "no_installation_execution":actual["head_installed"] is False and actual["action_execution_allowed"] is False,
    }
    return {"passed":all(checks.values()),"checks":checks,"action_errors":errors,
            "maximum_normal_residual_q72":str(maximum_residual),"per_action_error_upper_q24":str(maximum_error),
            "delta_squared_q48":str(delta),"candidate_head_digest":head["head_digest"],
            "consumer_executed_in_this_run":False,"old_native_consumer_counts":expected["old_native_consumer_counts"]}


def run_native(binary, fixture, output):
    output.mkdir(exist_ok=False)
    started = time.perf_counter()
    request = json.loads((fixture/"native_input.json").read_bytes())
    expected = json.loads((fixture/"expected.json").read_bytes())
    if sha((fixture/"native_input.json").read_bytes()) != expected["request_sha256"]:
        raise ValueError("frozen request identity")
    runs, report, failure = {}, None, None
    try:
        for name, filename in [("baseline","native_input.json"),("bad_asymmetric","bad_asymmetric_input.json"),("bad_sdd","bad_sdd_input.json")]:
            raw = (fixture/filename).read_bytes()
            completed = subprocess.run([str(binary)],input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120,check=False)
            with (output/(name+".stdout.json")).open("xb") as handle:
                handle.write(completed.stdout)
            with (output/(name+".stderr.txt")).open("xb") as handle:
                handle.write(completed.stderr)
            runs[name] = {"input_sha256":sha(raw),"returncode":completed.returncode,
                          "stdout_sha256":sha(completed.stdout),"stderr_sha256":sha(completed.stderr)}
        actual = json.loads((output/"baseline.stdout.json").read_bytes())
        report = check_output(request,expected,actual)
        report["checks"].update({
            "baseline_native_exit_zero":runs["baseline"]["returncode"]==0,
            "asymmetric_native_rejection":runs["bad_asymmetric"]["returncode"]!=0 and b"AsymmetricGram" in (output/"bad_asymmetric.stderr.txt").read_bytes(),
            "sdd_native_rejection":runs["bad_sdd"]["returncode"]!=0 and b"NotDiagonallyDominant" in (output/"bad_sdd.stderr.txt").read_bytes(),
        })
        report["passed"] = all(report["checks"].values())
    except Exception:
        failure = traceback.format_exc()
    result = {"schema":"hepta.stats-only.native-conformance.v1",
              "passed":failure is None and report is not None and report["passed"],
              "validation":report,"runs":runs,"failure":failure,
              "source_sha256":sha(Path(__file__).read_bytes()),"binary_sha256":sha(binary.read_bytes()),
              "elapsed_s":time.perf_counter()-started,
              "scope":"Native receives canonical statistics/IDs/prior only. Numerical declaration validity; no row authenticity, privacy, deployment, or new consumer claim."}
    write_new(output/"results.json",result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=["prepare","run"])
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--fixture",type=Path)
    parser.add_argument("--binary",type=Path)
    args = parser.parse_args()
    if args.mode=="prepare":
        result = prepare(Path(__file__).resolve().parent,args.output.resolve())
    else:
        if args.fixture is None or args.binary is None:
            parser.error("run requires --fixture and --binary")
        result = run_native(args.binary.resolve(),args.fixture.resolve(),args.output.resolve())
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
