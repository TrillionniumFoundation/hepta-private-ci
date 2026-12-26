"""Prepare actual-packet row witnesses and independently check native results.

Standard-library exact integer/Fraction checks; no native execution occurs in
prepare mode. Run mode requires an already-built example supplied explicitly.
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
PROFILE = "hepta.head-ridge.canonical-row-witness.research.v1"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return sha(canonical(value))


def write_new(path, value):
    with path.open("xb") as handle:
        handle.write(canonical(value) + b"\n")


def encoded(a):
    return [[f"{x.numerator}/{x.denominator}" for x in row] for row in a]


def decoded(a):
    return [[F(x) for x in row] for row in a]


def transpose(a):
    return [list(row) for row in zip(*a)]


def multiply(a, b):
    return [[sum((x*y for x, y in zip(row, col)), F(0)) for col in zip(*b)] for row in a]


def add(a, b):
    return [[x+y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def solve(a, b):
    aug = [list(row)+list(rhs) for row, rhs in zip(a, b)]
    n = len(a)
    for j in range(n):
        found = next(i for i in range(j, n) if aug[i][j])
        aug[j], aug[found] = aug[found], aug[j]
        divisor = aug[j][j]
        aug[j] = [x/divisor for x in aug[j]]
        for i in range(n):
            if i != j:
                multiplier = aug[i][j]
                aug[i] = [x-multiplier*y for x, y in zip(aug[i], aug[j])]
    return [row[n:] for row in aug]


def eye(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def words(a, scale):
    result = []
    for row in a:
        target = []
        for x in row:
            exact = x*scale
            if exact.denominator != 1:
                raise ArithmeticError("input is not exactly representable at declared scale")
            target.append(exact.numerator)
        result.append(target)
    return result


def unsigned(x, size=8):
    return x.to_bytes(size, "big", signed=False)


def signed(x, size=8):
    return x.to_bytes(size, "big", signed=True)


def framed(text):
    raw = text.encode()
    return unsigned(len(raw))+raw


def vector_bytes(values):
    return unsigned(len(values))+b"".join(signed(x) for x in values)


def head_digest(head):
    return sha(b"hepta.neuron.cell-head.v1"+framed(head["cell_id"])
               +unsigned(head["generation"])+bytes.fromhex(head["encoder_digest"])
               +unsigned(head["input_width"])+unsigned(head["action_width"])
               +signed(head["abstain_threshold_q24"])+vector_bytes(head["weights_q24"])
               +vector_bytes(head["bias_q24"]))


def prior_digest(head, actions):
    raw = (b"hepta.head-ridge.prior.q24.v1\0"+framed(head["cell_id"])
           +bytes.fromhex(head["encoder_digest"])+unsigned(head["generation"])
           +unsigned(head["input_width"])+unsigned(len(actions)))
    width = head["input_width"]
    for i in sorted(range(len(actions)), key=lambda j: actions[j]):
        raw += framed(actions[i])
        raw += b"".join(signed(x) for x in head["weights_q24"][i*width:(i+1)*width])
        raw += signed(head["bias_q24"][i])
    raw += b"".join(signed(x) for x in head["weights_q24"][len(actions)*width:])
    raw += b"".join(signed(x) for x in head["bias_q24"][len(actions):])
    return sha(raw+signed(head["abstain_threshold_q24"]))


def contract_digest(contract, objective, prior):
    fields = [contract[k] for k in ["encoder_digest", "feature_schema_digest", "normalization_digest", "target_units_digest"]]+[objective, prior]
    raw = b"hepta.head-learning.q24.unit-weight.bias-one.v1\0"
    raw += b"".join(bytes.fromhex(x) for x in fields)
    raw += unsigned(contract["generation"])+unsigned(contract["feature_width"])+unsigned(len(contract["action_ids"]))
    return sha(raw+b"".join(framed(x) for x in contract["action_ids"]))


def statistics_digest(contract_hash, ids, gram, rhs):
    raw = b"hepta.head-learning.statistics.q48.v1\0"+bytes.fromhex(contract_hash)+unsigned(len(ids))
    raw += b"".join(bytes.fromhex(x) for x in sorted(ids))
    return sha(raw+b"".join(signed(int(x), 16) for x in gram+rhs))


def generated(common, config):
    xs, ys = [], []
    for i in range(common["roles"][config["role"]]["count"]):
        data = hashlib.sha256(f'{config["seed"]}:{i}'.encode()).digest()
        x = [F(data[j] % 9 - 4, 4) for j in range(8)]+[F(1)]
        y = [sum((F(((a+2)*(j+1)) % 7 - 3, 8)*x[j] for j in range(8)), F(0))
             + F(a-1, 8)+x[0]*x[1]/8+F(data[8+a] % 5 - 2, 32) for a in range(3)]
        xs.append(x); ys.append(y)
    return xs, ys


def prepare(directory, output):
    output.mkdir(exist_ok=False)
    manifest = json.loads((directory/"INPUT_MANIFEST.json").read_text())
    loaded = {}
    for name, item in manifest["files"].items():
        raw = (directory/"inputs"/name).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("actual source byte identity mismatch: "+name)
        loaded[name] = json.loads(raw)
    common, oracle = loaded["common.json"], loaded["actual_oracle.json"]
    candidate = oracle["candidate"]
    if (not oracle["passed"] or not oracle["actual_packets_used"] or not all(oracle["checks"].values())
            or candidate != loaded["colab_result.json"]["replica"]["candidate"]
            or digest(candidate) != oracle["candidate_sha256"]
            or digest(candidate) != loaded["colab_result.json"]["replica"]["candidate_sha256"]
            or digest(common) != oracle["common_sha256"]
            or candidate["common_sha256"] != digest(common)
            or candidate["generation"] != common["generation"]
            or oracle["source_sha256"] != common["source_sha256"]
            or common["lambda"] != "1/16" or candidate["n"] != 768
            or common["actions"] != ["call", "put", "continue"]
            or common["feature_width"] != 8 or common["generation"] != 17):
        raise ValueError("actual oracle/common/candidate identity")
    all_x, all_y, all_ids, packet_hashes = [], [], [], []
    role_checks = {}
    for role in ["rog", "colab"]:
        config, packet = loaded[role+"_config.json"], loaded[role+"_packet.json"]
        body = packet["body"]
        record = common["roles"][role]
        ids = [digest({"epoch":common["epoch"], "index":record["offset"]+i}) for i in range(record["count"])]
        if (digest(packet) != oracle["packet_sha256"][role] or digest(body) != packet["body_sha256"]
                or body["common_sha256"] != digest(common) or body["role"] != role
                or digest(config) != record["config_sha256"] or body["config_sha256"] != digest(config)
                or body["sample_ids"] != ids or body["generation"] != common["generation"]
                or body["epoch"] != common["epoch"] or body["source_sha256"] != common["source_sha256"]
                or body["local_from_canonical"] != record["local_from_canonical"]):
            raise ValueError("actual peer binding: "+role)
        x, y = generated(common, config)
        row_bytes = canonical({"rows":encoded(x), "targets":encoded(y)})
        raw_hash = loaded[role+"_result.json"]["local"]["raw_canonical_rows_sha256"]
        if sha(row_bytes) != raw_hash:
            raise ValueError("row witness differs from actual host row digest: "+role)
        inverse = solve(decoded(body["local_from_canonical"]), eye(9))
        g = multiply(multiply(inverse, decoded(body["gram"])), transpose(inverse))
        t = multiply(inverse, decoded(body["rhs"]))
        if g != multiply(transpose(x), x) or t != multiply(transpose(x), y):
            raise ValueError("actual affine packet differs from canonical row witness: "+role)
        all_x.extend(x); all_y.extend(y); all_ids.extend(ids); packet_hashes.append(digest(packet))
        role_checks[role] = {"raw_canonical_rows_sha256":raw_hash, "rows":len(x), "exact_packet_moments":True}
    g, t = multiply(transpose(all_x), all_x), multiply(transpose(all_x), all_y)
    prior = decoded(common["prior"])
    regularizer = [[F(48 if i == j else 0) for j in range(9)] for i in range(9)]
    exact = solve(add(g, regularizer), add(t, multiply(regularizer, prior)))
    if (len(set(all_ids)) != 768 or candidate["canonical_gram"] != encoded(g)
            or candidate["canonical_rhs"] != encoded(t) or candidate["weights"] != encoded(exact)
            or candidate["precision"] != encoded(regularizer)
            or candidate["sample_ids_sha256"] != digest(sorted(all_ids))):
        raise ValueError("actual global moments/exact optimum mismatch")
    xq, yq, pq = words(all_x, Q), words(all_y, Q), words(prior, Q)
    gq = [str(x) for row in words(g, Q*Q) for x in row]
    tq = [str(x) for row in transpose(words(t, Q*Q)) for x in row]
    contract = {
        "encoder_digest":sha(b"hepta.research.synthetic.identity-encoder.v1\0"+bytes.fromhex(digest(common))),
        "feature_schema_digest":sha(b"hepta.research.canonical-q24.v1\0"+common["features"].encode()),
        "normalization_digest":sha(b"hepta.research.exact-q24.no-normalization.v1\0"),
        "target_units_digest":sha(b"hepta.research.target-units.v1\0"+common["target_units"].encode()),
        "generation":common["generation"], "feature_width":8, "action_ids":common["actions"],
    }
    head = {"cell_id":"cell:peer-native-conformance", "generation":17,
            "encoder_digest":contract["encoder_digest"], "input_width":8, "action_width":3,
            "weights_q24":[pq[j][a] for a in range(3) for j in range(8)]+[0]*16,
            "bias_q24":pq[8]+[Q//8, Q//4], "abstain_threshold_q24":Q//2}
    head["head_digest"] = head_digest(head)
    prior_hash = prior_digest(head, common["actions"])
    objective_hash = sha(b"hepta.head-ridge.mean-square.proximal.bias-regularized.v1\0"+unsigned(Q//16, 4))
    contract_hash = contract_digest(contract, objective_hash, prior_hash)
    stats_hash = statistics_digest(contract_hash, all_ids, gq, tq)
    probes = [{"request_id":f"peer-native:row:{i}", "features_q24":xq[i][:-1]} for i in [0,383,384,767]]
    probes.extend([{"request_id":"peer-native:zero", "features_q24":[0]*8},
                   {"request_id":"peer-native:ones", "features_q24":[Q]*8},
                   {"request_id":"peer-native:broad-domain", "features_q24":[8*Q*(1 if exact[j][0] >= 0 else -1) for j in range(8)]}])
    request = {
        "profile":PROFILE,
        "provenance":{"common_sha256":digest(common), "packet_sha256":packet_hashes,
                      "canonical_candidate_sha256":digest(candidate)},
        "contract":contract,
        "prior":{k:head[k] for k in ["cell_id", "head_digest", "weights_q24", "bias_q24", "abstain_threshold_q24"]},
        "config":{"regularization_q24":Q//16, "maximum_delta_squared_q48_decimal":str(4*Q*Q), "maximum_per_action_error_q24":256},
        "expected_statistics":{"sample_count":768,"statistics_digest":stats_hash,"gram_q48_decimal":gq,"rhs_q48_decimal":tq},
        "canonical_rows":[{"sample_id":sample,"features_q24":x[:-1],"targets_q24":y} for sample,x,y in zip(all_ids,xq,yq)],
        "synthetic_identity_probes":probes,
    }
    write_new(output/"native_input.json", request)
    bad_gram = copy.deepcopy(request)
    bad_gram["expected_statistics"]["gram_q48_decimal"][0] = str(int(gq[0])+1)
    write_new(output/"bad_gram_input.json", bad_gram)
    zero_budget = copy.deepcopy(request)
    zero_budget["config"]["maximum_delta_squared_q48_decimal"] = "0"
    write_new(output/"zero_budget_input.json", zero_budget)
    expected = {"profile":"hepta.peer-native.expected.v1", "request_sha256":sha((output/"native_input.json").read_bytes()),
                "exact_weights":encoded(exact), "head_prior":head,
                "objective_digest":objective_hash, "prior_digest":prior_hash,
                "contract_digest":contract_hash, "statistics_digest":stats_hash,
                "actual_sources":manifest, "role_checks":role_checks,
                "scope":"Full synthetic row witnesses on the validation host; not a statistics-only native import"}
    write_new(output/"expected.json", expected)
    write_new(output/"preparation.json", {"passed":True,"rows":768,"role_checks":role_checks,
              "input_sha256":expected["request_sha256"],"source_sha256":sha(Path(__file__).read_bytes()),
              "native_executed":False, "canonical_candidate_sha256":digest(candidate)})
    return {"passed":True,"output":str(output),"native_executed":False,"rows":768}


def truncate_division(value, denominator):
    return (abs(value)//denominator)*(1 if value >= 0 else -1)


def expected_probe(head, probe):
    features = probe["features_q24"]
    width, actions = head["input_width"], head["action_width"]
    scores = [truncate_division(head["bias_q24"][r]*Q+sum(x*w for x,w in zip(features, head["weights_q24"][r*width:(r+1)*width])), Q) for r in range(actions+2)]
    if any(abs(x)>8*Q for x in scores) or scores[-1]<0:
        return {"status":"rejected","error":"OutputRangeViolation"}
    abstain = scores[-1] > head["abstain_threshold_q24"]
    raw = b"hepta.neuron.cell-head.action.v1"+framed(head["cell_id"])+unsigned(head["generation"])
    raw += bytes.fromhex(head["encoder_digest"])+bytes.fromhex(head["head_digest"])
    for domain in [b"hepta.neuron.shared-encoder.input.q24.v1",b"hepta.neuron.shared-encoder.feature.q24.v1"]:
        raw += bytes.fromhex(sha(domain+vector_bytes(features)))
    raw += vector_bytes(scores[:actions])+signed(scores[-2])+signed(scores[-1])+bytes([abstain])
    return {"status":"evaluated","action_digest":sha(raw),"action_logits_q24":scores[:actions],
            "value_q24":scores[-2],"uncertainty_q24":scores[-1],"abstain":abstain}


def check_output(request, expected, actual):
    head = actual["candidate"]
    prior = expected["head_prior"]
    stats = request["expected_statistics"]
    g = [list(map(int, stats["gram_q48_decimal"][i*9:(i+1)*9])) for i in range(9)]
    t = [list(map(int, stats["rhs_q48_decimal"][a*9:(a+1)*9])) for a in range(3)]
    exact = decoded(expected["exact_weights"])
    diagonal = 768*request["config"]["regularization_q24"]*Q
    maximum_residual = maximum_error = delta = 0
    action_errors = []
    for a in range(3):
        p = head["weights_q24"][a*8:(a+1)*8]+[head["bias_q24"][a]]
        p0 = prior["weights_q24"][a*8:(a+1)*8]+[prior["bias_q24"][a]]
        residuals = [sum(g[i][j]*p[j] for j in range(9))+diagonal*p[i]-Q*t[a][i]-diagonal*p0[i] for i in range(9)]
        residual = max(abs(x) for x in residuals)
        error = (9*residual+diagonal-1)//diagonal
        maximum_residual, maximum_error = max(maximum_residual,residual), max(maximum_error,error)
        delta += sum((x-y)**2 for x,y in zip(p,p0))
        exact_error_squared = sum((F(p[j])-Q*exact[j][a])**2 for j in range(9))
        action_errors.append({"action":request["contract"]["action_ids"][a],
                              "exact_word_error_squared":str(exact_error_squared),
                              "integer_error_upper_q24":error,"within_bound":exact_error_squared<=error*error})
    probe_expected = [{"request_id":p["request_id"],"output":expected_probe(head,p)} for p in request["synthetic_identity_probes"]]
    checks = {
        "result_profile":actual["profile"] == "hepta.head-ridge.row-witness-native-result.v1",
        "request_bytes_identity":actual["request_sha256"] == expected["request_sha256"],
        "actual_packet_common_provenance":actual["provenance"] == request["provenance"],
        "contract_objective_prior_statistics_digests":all(actual[k]==expected[k] for k in ["contract_digest","objective_digest","prior_digest","statistics_digest"]),
        "source_head_digest":actual["source_head_digest"] == prior["head_digest"],
        "sample_count":actual["sample_count"] == 768,
        "actual_canonical_gram":actual["gram_q48_decimal"] == stats["gram_q48_decimal"],
        "actual_canonical_rhs":actual["rhs_q48_decimal"] == stats["rhs_q48_decimal"],
        "candidate_parameter_digest":head["head_digest"] == head_digest(head),
        "unchanged_head_identity":all(head[k]==prior[k] for k in ["cell_id","generation","encoder_digest","input_width","action_width","abstain_threshold_q24"]),
        "non_action_rows_unchanged":head["weights_q24"][24:]==prior["weights_q24"][24:] and head["bias_q24"][3:]==prior["bias_q24"][3:],
        "native_shape_exact":len(head["weights_q24"])==40 and len(head["bias_q24"])==5,
        "parameter_range":all(abs(x)<=8*Q for x in head["weights_q24"]+head["bias_q24"]),
        "normal_residual_integer_exact":actual["maximum_normal_residual_q72_decimal"] == str(maximum_residual),
        "outward_error_integer_exact":actual["per_action_error_upper_q24_decimal"] == str(maximum_error),
        "exact_fraction_parameter_error_bound":all(x["within_bound"] for x in action_errors),
        "fixed_error_budget":maximum_error <= request["config"]["maximum_per_action_error_q24"] == 256,
        "delta_integer_exact":actual["delta_squared_q48_decimal"] == str(delta),
        "fixed_delta_budget":delta <= int(request["config"]["maximum_delta_squared_q48_decimal"]) == 4*Q*Q,
        "consumer_exact_outputs_and_digests":actual["synthetic_identity_probes"] == probe_expected,
        "broad_domain_existing_consumer_rejects":probe_expected[-1]["output"] == {"status":"rejected","error":"OutputRangeViolation"},
        "no_installation_or_execution":actual["head_installed"] is False and actual["action_execution_allowed"] is False,
    }
    return {"passed":all(checks.values()),"checks":checks,"action_errors":action_errors,
            "maximum_normal_residual_q72":str(maximum_residual),"per_action_error_upper_q24":str(maximum_error),
            "delta_squared_q48":str(delta),"candidate_head_digest":head["head_digest"],
            "probe_evaluated":sum(x["output"]["status"]=="evaluated" for x in probe_expected),
            "probe_rejected":sum(x["output"]["status"]=="rejected" for x in probe_expected)}


def run_native(binary, fixture, output):
    output.mkdir(exist_ok=False)
    started = time.perf_counter()
    request = json.loads((fixture/"native_input.json").read_text())
    expected = json.loads((fixture/"expected.json").read_text())
    if sha((fixture/"native_input.json").read_bytes()) != expected["request_sha256"]:
        raise ValueError("prepared request identity changed")
    runs, report, failure = {}, None, None
    try:
        for name, filename in [("baseline","native_input.json"),("bad_gram","bad_gram_input.json"),("zero_budget","zero_budget_input.json")]:
            source = (fixture/filename).read_bytes()
            result = subprocess.run([str(binary)],input=source,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120,check=False)
            (output/(name+".stdout.json")).write_bytes(result.stdout)
            (output/(name+".stderr.txt")).write_bytes(result.stderr)
            runs[name] = {"returncode":result.returncode,"input_sha256":sha(source),"stdout_sha256":sha(result.stdout),"stderr_sha256":sha(result.stderr)}
        actual = json.loads((output/"baseline.stdout.json").read_bytes())
        report = check_output(request, expected, actual)
        report["checks"].update({
            "baseline_native_exit_zero":runs["baseline"]["returncode"] == 0,
            "bound_gram_corruption_rejected":runs["bad_gram"]["returncode"] != 0 and b"row witness does not equal" in (output/"bad_gram.stderr.txt").read_bytes(),
            "zero_delta_budget_rejected":runs["zero_budget"]["returncode"] != 0 and b"TrustRegion" in (output/"zero_budget.stderr.txt").read_bytes(),
        })
        report["passed"] = all(report["checks"].values())
    except Exception:
        failure = traceback.format_exc()
    result = {"schema":"hepta.peer-native.conformance.v1","passed":failure is None and report is not None and report["passed"],
              "validation":report,"failure":failure,"runs":runs,"binary_sha256":sha(binary.read_bytes()),
              "source_sha256":sha(Path(__file__).read_bytes()),"elapsed_s":time.perf_counter()-started,
              "scope":"Actual peer moments matched by full synthetic row witnesses on validation host; no stats-only import, model adoption, or task-quality result"}
    write_new(output/"results.json",result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=["prepare","run"])
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--fixture",type=Path)
    parser.add_argument("--binary",type=Path)
    args = parser.parse_args()
    if args.mode == "prepare":
        result = prepare(Path(__file__).resolve().parent,args.output.resolve())
    else:
        if args.fixture is None or args.binary is None:
            parser.error("run requires --fixture and --binary")
        result = run_native(args.binary.resolve(),args.fixture.resolve(),args.output.resolve())
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
