"""Exact algebra and original-profile binding only; no numerical root solves."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import traceback

C = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
Q = C/"rust_progress_tail_ndu_candidate_v1/science_gates_v1/qualification_v1"
O = C/"execution/holding_deployment_actual_rog_v1/public_review/results"
OUT = Path(__file__).resolve().parent
checks = 0
identities = {}


def check(value, message):
    global checks
    checks += 1
    if not value:
        raise AssertionError(message)


def read(path, expected=None):
    raw = path.read_bytes()
    identity = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    if expected is not None:
        check(identity == expected if isinstance(expected, dict) else identity["sha256"] == expected, str(path))
    identities[str(path)] = identity
    return raw


def obj(path, expected=None):
    return json.loads(read(path, expected))


def fraction_record(value):
    scale = 10**15
    return dict(numerator=str(value.numerator), denominator=str(value.denominator),
        lower_integer=(value*scale).__floor__(), upper_integer=(value*scale).__ceil__(), decimal_scale=scale)


def main():
    review = obj(C/"rust_progress_tail_ndu_candidate_v1/root_actual_review_v1/REVIEW.json",
        "9f0320ea6ba3a635bbbeead3f6fd7dc1bd36cacfdfc9f0c0e44d197eca5a9b47")
    read(C/"rust_progress_tail_ndu_candidate_v1/root_actual_review_v1/audit_original.py",
         "6386960942a2773f958607c0a6880283ad07f3a77bef4177345842b263e8de83")
    old = obj(C/"holding_planning_threshold_review_v1/holding_planning_threshold_v2/SEALED_INPUTS.json",
        "771a51f931bd1ded4ea423135bfaf1ce0b6913ccef54e35d688cf0873726d1d1")
    prior = obj(O/"QUALIFICATION.json", old["qualification_sha256"])
    qualification = obj(Q/"QUALIFICATION.json",
        "0fbf97580dee967cf070f3ee1c27850df2e3333be8ef8f115c470638d7fa16cb")
    seal = obj(Q/"NATIVE_OUTPUT_SEAL.json",
        "49326d6edfd23be9915b2754c20758fb11ddad8140af41446f75a1167168fbea")
    cases = obj(Q/"CASE_DECLARATIONS.json",
        "08465d5dc8a89ab3dc8397dd203bbaba1cc3eea11992f9b03f97cbcb987a631d")
    words = ["3ff0000000000000","3f947ae147ae147b","3f747ae147ae147b",
             "3fb999999999999a","4010000000000000","3f947ae147ae147b"]
    delta, rho, lam, beta, bound, reward_bound = [F.from_float(struct.unpack(">d",bytes.fromhex(w))[0]) for w in words]
    check(delta == 1 and rho > lam >= 0, "fixed negative-domain inverse derivative")
    low_slope, high_slope = 1/(1+rho), 1/(1+rho-lam)
    check(old["scale"] == 10**10 and prior["passed"] and qualification["passed"], "original gates")
    scale = old["scale"]; fixed = F(10_000_000, scale); rows = []
    for saved in old["rows"]:
        budget = saved["budget"]; name = "holding_reduction_"+str(budget)
        case = next(c for c in cases if c["name"] == name)
        native = next(r for r in qualification["records"] if r["name"] == name)
        graph = obj(O/("b"+str(budget)+"-native_ndu/GRAPH.json"), case["source_identity"])
        check(case["objective"] == graph["objective"] and case["old_bindings"] == graph["bindings"], "identical old declared objective")
        check(graph["profile_words"] == words == graph["objective"]["profile_f64_words"], "old graph exact f64 profile")
        check([struct.pack(">d",v).hex() for v in case["profile"]] == words, "new graph exact f64 profile")
        costs = graph["objective"]["cost_schema"]
        check(costs["setup_ticks"] == 10_000_000 and costs["ticks_per_cu"] == scale
              and costs["native_operation_ticks"] == 1, "same declared setup tariff")
        comparison = next(c for c in prior["comparisons"] if c["mac_budget"] == budget)
        values = comparison["generation_values_in_declared_cu"]
        names = [k for k in values if k != "native_ndu"]
        check(len(names) == 8 and all(comparison["setup_fee_ticks"][k] == 10_000_000 for k in names), "eight actual baselines share c0")
        check(comparison["setup_included_once"] and comparison["physical_cost_included_once"], "no setup or resource duplication")
        best_interval = [max(F.from_float(values[k][i]) for k in names) for i in (0,1)]
        blo,bhi = map(F.from_float,saved["baseline_generation"])
        check([blo,bhi] == best_interval and values[saved["baseline"]] == saved["baseline_generation"], "selected sealed baseline also bounds the best of all eight")
        input_name = name+"/input.tsv"; output_name = name+"/stdout.tsv"
        input_raw = read(Q/input_name,seal["raw_artifacts"][input_name])
        output_raw = read(Q/output_name,seal["raw_artifacts"][output_name])
        input_rows = input_raw.decode("ascii").splitlines()
        output_rows = output_raw.decode("ascii").splitlines()
        check(input_rows[2].split("\t") == ["PROFILE",*words]
              and output_rows[3].split("\t") == ["PROFILE",*words], "actual original input/output profile")
        check(output_rows[2].split("\t") == ["INPUT",hashlib.sha256(input_raw).hexdigest()], "actual input digest echo")
        root = output_rows[5].split("\t")
        check(len(root) == 9 and root[0] == "ROOT" and root[8] == "1", "actual accepted root record")
        actual_policy = [float(root[4]),float(root[5])]; work = int(root[7])
        check(actual_policy == native["root_policy"] and work == native["work"], "reported policy and work match actual bytes")
        check(work == {1000000:106525,1300000:26951,1610000:62414}[budget], "original single-run work counts")
        check(native["prior_comparison"]["new_setup_fee_ticks"] == 10_000_000+work, "actual new declared fee")
        check(native["prior_comparison"]["old_work"] == saved["native_work"], "old negative result retained")
        nlo,nhi = map(F.from_float,actual_policy); fee = F(work,scale)
        check(-bound <= nlo-fixed-fee <= nhi-fixed-fee <= 0 and -bound <= blo-fixed <= bhi-fixed <= 0,
              "both complete-setup arguments in the negative admitted domain")
        check(fixed+fee <= reward_bound and fixed <= reward_bound, "setup reward bound")
        dlo,dhi = nlo-bhi-fee,nhi-blo-fee
        lower = dlo*(low_slope if dlo >= 0 else high_slope)
        upper = dhi*(high_slope if dhi >= 0 else low_slope)
        verdict = "strictly_positive" if lower > 0 else "strictly_negative" if upper < 0 else "unresolved"
        claimed = next(r for r in review["declared_cost_consequences"]["rows"] if r["budget"] == budget)
        check(claimed["pre_setup_difference_bounds"] == [fraction_record(dlo),fraction_record(dhi)],
              "original exact input-difference fractions")
        check(claimed["complete_declared_setup_utility_difference_bounds"] == [fraction_record(lower),fraction_record(upper)],
              "original exact complete-setup difference bounds and outward decimal labels")
        check(claimed["conclusion"] == verdict, "reported sign")
        rows.append(dict(budget=budget,best_baseline=saved["baseline"],new_work=work,
            old_work=saved["native_work"],profile_words=words,shared_setup_ticks=10_000_000,
            baseline_best_group_interval_is_sealed=True,
            pre_setup_difference=[fraction_record(dlo),fraction_record(dhi)],
            full_setup_difference=[fraction_record(lower),fraction_record(upper)],conclusion=verdict))
    check([r["conclusion"] for r in rows] == ["strictly_negative","strictly_negative","strictly_positive"], "three reported signs")
    result = dict(schema="hepta.independent-progress-tail-declared-cost-review.v1",passed=True,
        checks=checks,original_identities=identities,rows=rows,
        inverse_derivative_bounds=[fraction_record(low_slope),fraction_record(high_slope)],
        proof=[
            "With delta=1, H(u)=(1+rho)u+lambda*logcosh(u), H(0)=0 and H'>0 on the real line. Negative setup arguments have negative inverse values.",
            "On u<=0, -1<=tanh(u)<=0, hence 1/(1+rho)<=g'(x)<=1/(1+rho-lambda). These use the exact dyadics represented by the original binary64 words.",
            "For d=x_new-x_base, integrating g' between the two endpoints gives min(d*s_low,d*s_high)<=g(x_new)-g(x_base)<=max(d*s_low,d*s_high). Each bounding function is increasing in d.",
            "The common c0 cancels only in d; both utilities remain g(J-c0-extra_fee). Bounds on d come from existing outward generation intervals and exact integer work/S.",
            "The old selected baseline interval equals the coordinatewise maximum of all eight original baseline intervals; every baseline uses the same c0. No unknown action or different target is compared."],
        additional_model_calls=0,additional_native_calls=0,additional_root_solves=0,training_updates=0,
        imported_candidate_code=False,
        scope="Algebra on existing deterministic three-model development graphs and a declared work tariff. Not a new decoder deployment, physical-cost identification, repeated CPU benchmark, natural-quality comparison, or setup-optimal algorithm proof.")
    raw=(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    with (OUT/"REVIEW.json").open("xb") as f:f.write(raw)
    print(json.dumps(dict(path=str(OUT/"REVIEW.json"),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),checks=checks,rows=rows)))


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        value=dict(error_type=type(error).__name__,error=str(error),checks=checks,
                   traceback=traceback.format_exc(),original_identities=identities)
        with (OUT/"FAILED.json").open("x") as handle:json.dump(value,handle,indent=2)
        raise
