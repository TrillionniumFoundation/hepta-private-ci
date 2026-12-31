"""Independent exact arithmetic on the saved 12 constant-field query records."""
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time
import uuid

ROOT = Path(__file__).resolve().parent
SUMMARY_SHA = "8c01e792a261592a20d14bbfccaf89a055cc08e0afe3963047ca0268b10a7c2e"
COUNTS = {"steps":384,"field_transform_terms":88704,"rounded_s_coefficients":18432,
          "integrated_r_coefficients":18816,"recurrence_convolution_terms":306432,
          "residual_convolution_terms":395136,"queries":14}


def require(value, name):
    if not value:
        raise ValueError(name)


def run():
    started = time.perf_counter()
    raw = (ROOT/"SUMMARY.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SUMMARY_SHA, "Saved summary identity")
    data = json.loads(raw)
    receipt = json.loads((ROOT/"PUBLIC_RECEIPT.json").read_text())
    require(data["accepted"] and data["status"] == "accepted", "Original acceptance")
    require(data["execution_id"] == receipt["science_execution_id"] ==
        "4b976621-112a-4185-9073-f4da2328fef5", "Original execution identity")
    require(data["counts"] == receipt["counts"] == COUNTS, "All admitted work counters")
    require(data["source_commit"] == receipt["science_source_commit"] ==
        "22d8988d0e3186328a0d6f5919c100c4e7e69e35", "Frozen science identity")
    require(data["source_sha256"] == receipt["source_sha256"], "Source digest binding")
    require(len(data["checks"]) == 5 and all(x["passed"] for x in data["checks"]), "Five gates")
    require(data["reference_calls_completed"] == data["reference_call_attempts"] == 12
        and data["queries_completed"] == data["query_attempts"] == 14
        and data["invalid_query_attempts"] == 6, "Separate attempted/completed counts")
    rows, maxima = [], {"value":F(0), "derivative":F(0)}
    require([case["constant"] for case in data["cases"]] == ["-1","0","1"], "Three cases")
    for case in data["cases"]:
        require(case["status"] == "completed" and case["accepted"]
            and case["C1_connections"] and case["exact_integrals"], "Case recorded gates")
        require([row["x"] for row in case["queries"]] == ["0","1/2","17/20","16"], "Query domain")
        for row in case["queries"]:
            for quantity in ("value","derivative"):
                actual, real = F(row[quantity]), F(row["real_"+quantity])
                lower, upper = map(F, row["reference_"+quantity])
                bound = F(row["numeric_"+quantity+"_error"])
                reference_error = max(abs(actual-lower), abs(actual-upper))
                require(lower <= upper, "Reference interval order")
                require(reference_error == F(row["reference_"+quantity+"_error_upper"]),
                        "Reference arithmetic identity")
                require(0 <= reference_error <= bound <= F(1,10**13), "Exact scalar gate")
                require(abs(actual-real) <= bound, "Actual returned rounding contained")
                require(F(row["ideal_"+quantity+"_error"]) == bound, "Zero field error")
                maxima[quantity] = max(maxima[quantity], bound)
            require(F(row["real_derivative"]) < 0, "Monotone real forward")
            if row["x"] == "0":
                require(F(row["real_value"]) == 1, "Value matching at zero")
            if row["x"] == "16":
                require(F(row["real_value"]) == 0, "Upper absorbing value")
            rows.append(dict(constant=case["constant"], x=row["x"], passed=True))
    require(len(rows) == 12, "Full point count")
    for key,value in maxima.items():
        require(value == F(receipt["saved_error_maxima"]["numeric_"+key+"_error"]),
                "Receipt maximum equals all rows")
    require(receipt["release"]["owned_worker_reaped"]
        and receipt["durable_job"]["state"] == "succeeded"
        and receipt["durable_job"]["exit_code"] == 0, "Original worker terminal")
    require(receipt["resources"]["parent_rlimit_as_bytes"]
        +receipt["resources"]["worker_rlimit_as_bytes"] ==
        receipt["resources"]["actual_total_address_space_limit_bytes"] == 768*1024*1024,
        "Actual address-space sum")
    result = dict(schema="hepta.hcsn.shooting-constants.root-saved-review.v1",
        execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
        accepted=True, original_execution_id=data["execution_id"], summary_sha256=SUMMARY_SHA,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        query_points=12, scalar_enclosures=24, source_and_counter_bindings=True,
        maxima={k:dict(exact=str(v), display_float=float(v)) for k,v in maxima.items()},
        new_solver_calls=0, new_closed_form_references=0, new_financial_calls=0,
        scope="Saved query arithmetic only. C1 joins/residual propagation and interval oracle remain declared dependencies.",
        seconds=time.perf_counter()-started)
    (ROOT/"ROOT_SAVED_REVIEW.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,separators=(",",":")))


if __name__ == "__main__":
    run()
