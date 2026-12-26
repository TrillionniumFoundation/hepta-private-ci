"""First frozen qualification of the owner-row integer identity check."""

import argparse
import copy
import gzip
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import time
import traceback

import identity_audit as ia


def check(condition, label):
    if not condition:
        raise AssertionError(label)


def small_data(actions=1):
    return {"feature_width":1,"action_width":actions,
            "rows":[{"features_q24":[0],"targets_q24":[0]*actions,"sample_id":"01"*32}],
            "gram":[[0,0],[0,ia.Q**2]],"rhs":[[0]*actions,[0]*actions]}


def small_alphabet():
    cases = []
    for name, coefficients in [("one_coordinate",[1,0,0]),("three_coordinates",[1,1,1])]:
        data = small_data()
        data["gram"][0] = coefficients[:2]
        data["rhs"][0][0] = coefficients[2]
        accepted = 0
        for values in product([-1,0,1],repeat=3):
            outcome = ia.audit(data,[list(values)])["accepted"]
            expected = sum(a*b for a,b in zip(coefficients,values)) == 0
            check(outcome == expected,"small alphabet independent dot identity")
            accepted += outcome
        check(accepted <= 9,"small alphabet false acceptance bound")
        if name == "one_coordinate":
            check(accepted == 9,"small alphabet bound attained")
        cases.append({"name":name,"accepted":accepted,"total":27,"bound_count":9})
    return cases


def determinant3(a):
    return (a[0][0]*(a[1][1]*a[2][2]-a[1][2]*a[2][1])
            -a[0][1]*(a[1][0]*a[2][2]-a[1][2]*a[2][0])
            +a[0][2]*(a[1][0]*a[2][1]-a[1][1]*a[2][0]))


def known_challenge_counterexample():
    # Three public small vectors. The wrong declaration is chosen afterwards.
    suffix = [[1,2,3,4],[2,-1,2,1],[3,1,-1,2]]
    error = [(-1)**j*determinant3([[v for k,v in enumerate(row) if k != j]
                                  for row in suffix]) for j in range(4)]
    check(any(error),"nonzero adaptive declaration error")
    check(all(sum(a*b for a,b in zip(error,row)) == 0 for row in suffix),"adaptive nullspace identity")
    challenges = [[1,2]+suffix[0],[-2,1]+suffix[1],[3,-1]+suffix[2]]
    data = small_data(actions=4)
    data["rhs"][0] = error
    result = ia.audit(data,challenges)
    check(result["accepted"],"known challenge counterexample must remain accepted")
    return {"accepted":True,"nonzero_rhs_error":error,"challenges":challenges,
            "conditions_satisfied":False,
            "meaning":"Wrong declaration selected after these public challenges; outside fixed-before-independent-challenge theorem."}


def rejection_controls():
    requests = []
    data = small_data()
    for name, mutate in [
        ("row_float",lambda d:d["rows"][0]["features_q24"].__setitem__(0,0.0)),
        ("row_bool",lambda d:d["rows"][0]["features_q24"].__setitem__(0,True)),
        ("row_out_of_range",lambda d:d["rows"][0]["features_q24"].__setitem__(0,ia.ROW_LIMIT+1)),
        ("moment_out_of_range",lambda d:d["gram"][0].__setitem__(0,ia.ROW_LIMIT**2+1)),
        ("moment_shape",lambda d:d["gram"].pop()),
        ("duplicate_row_id",lambda d:d["rows"].append(copy.deepcopy(d["rows"][0]))),
        ("zero_width",lambda d:d.__setitem__("feature_width",0)),
    ]:
        changed = copy.deepcopy(data)
        mutate(changed)
        requests.append((name,changed,[[1,1,1]]))
    requests += [("challenge_out_of_range",data,[[ia.CHALLENGE_LIMIT,1,1]]),
                 ("challenge_empty",data,[]),
                 ("challenge_shape",data,[[1,1]])]
    out = []
    for name, item, challenges in requests:
        try:
            ia.audit(item,challenges)
        except ValueError as error:
            out.append({"name":name,"rejected":True,"reason":str(error)})
        else:
            raise AssertionError("invalid input accepted: "+name)
    return out


def qualify(directory):
    started, cpu = time.perf_counter(),time.process_time()
    frozen_bytes = gzip.decompress((directory/"fixed_inputs.json.gz").read_bytes())
    frozen = json.loads(frozen_bytes)
    manifest = json.loads((directory/"SOURCE_MANIFEST.json").read_bytes())
    record = json.loads((directory/"CHALLENGES.json").read_bytes())
    for name, metadata in manifest["files"].items():
        data = (directory/name).read_bytes()
        check(len(data) == metadata["bytes"] and hashlib.sha256(data).hexdigest() == metadata["sha256"],"frozen source identity: "+name)
    check(record["fixed_inputs_sha256"] == hashlib.sha256(frozen_bytes).hexdigest(),"challenge binds frozen declarations")
    check(record["source_manifest_sha256"] == hashlib.sha256((directory/"SOURCE_MANIFEST.json").read_bytes()).hexdigest(),"challenge binds source freeze")
    challenges = record["challenges"]
    check(len(challenges) == frozen["rounds"] == 3 and frozen["challenge_bits"] == 48,"fixed challenge profile")
    result = {"schema":"hepta.owner-row-moment-identity.qualification.v1","passed":False,
              "cases":[],"failure":None,
              "theoretical_wrong_fixed_claim_acceptance_upper_bound":"1/2^144",
              "probability_claim_requires_external_protocol_conditions":True}
    try:
        for case in frozen["cases"]:
            outcome = ia.audit(case["data"],challenges)
            check(outcome["accepted"] is case["expected_accept"],"fixed case outcome: "+case["name"])
            result["cases"].append({"name":case["name"],"expected_accept":case["expected_accept"],"result":outcome})
        result["small_alphabet"] = small_alphabet()
        result["known_challenge_counterexample"] = known_challenge_counterexample()
        result["rejections"] = rejection_controls()
        # Symbolic domain extremes, not an allocation or full matrix run.
        max_a = 81*(1 << 27)*(1 << 47)
        max_product = (1 << 27)*max_a
        max_accumulator = (1 << 16)*max_product
        check(max_a < 1 << 81 and max_product < 1 << 108
              and max_accumulator < 1 << 124 and 2*max_accumulator < 1 << 125,"analytic i128 extrema")
        result["domain_bounds"] = {"max_inner_dot":str(max_a),"max_outer_product":str(max_product),
                                   "max_accumulator":str(max_accumulator),"max_difference":str(2*max_accumulator),
                                   "less_than_i128_max":2*max_accumulator < ia.I128_MAX}
        result["operation_counts"] = {
            "maximum_profile_three_challenges":3*(65536*(2*65+16)+65*(65+16)),
            "maximum_profile_symmetric_full":65536*(65*66//2+65*16),
            "actual_merged_three_challenges":sum(x["multiplications"] for x in result["cases"][2]["result"]["rounds"]),
            "actual_merged_symmetric_full":768*(9*10//2+9*3),
            "scope":"Multiplication counts for stated loops; not complete execution or transport cost."}
        result["passed"] = True
    except Exception:
        result["failure"] = traceback.format_exc()
    result["source_sha256"] = {name:metadata["sha256"] for name,metadata in manifest["files"].items()}
    result["challenge_sha256"] = hashlib.sha256((directory/"CHALLENGES.json").read_bytes()).hexdigest()
    result["execution"] = {"python":platform.python_version(),"wall_seconds":time.perf_counter()-started,
                            "cpu_seconds":time.process_time()-cpu}
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("preserve first results")
    result=qualify(Path(__file__).resolve().parent)
    with args.output.open("x") as handle:
        json.dump(result,handle,ensure_ascii=False,indent=2)
        handle.write("\n")
    print(json.dumps({"passed":result["passed"],"cases":len(result["cases"]),"failure":result["failure"],"execution":result["execution"]}))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
