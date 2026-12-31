"""Producer entry. Execution requires a separate actual root review."""
import argparse
import copy
from pathlib import Path

from case_input import read_fixed
from finite_control import solve
from bounded_runtime import dispatch, encoded, parsed, pin, read_file, need

MUTATIONS_SHA256 = "9a28d14b9e4172272da62b22cda5373308707227d9e3690f39c8bbb078e87883"


def lookup(obj, path):
    value = obj
    for part in path:
        value = value[part]
    return value


def body(runtime):
    raw, _ = read_file(runtime.source / "INPUT.json", 65536)
    original, cases, tolerance = read_fixed(raw)
    runtime.emit("INPUT.original.json", raw)
    registry_raw, _ = read_file(runtime.source / "MUTATIONS.json", 65536)
    need(pin(registry_raw)["sha256"] == MUTATIONS_SHA256, "Fixed complete mutation registry")
    registry = parsed(registry_raw)
    need(registry["negative_count"] == 16 and
         [x["id"] for x in registry["cases"]] == ["N" + str(i).zfill(2) for i in range(1, 17)],
         "All sixteen registered mutations")
    runtime.emit("MUTATIONS.original.json", registry_raw)
    index, results = [], {}
    for number, (source, case) in enumerate(zip(original["cases"], cases), 1):
        runtime.clock.work()
        answer = solve(case, source, tolerance)
        filename = "CASE" + str(number).zfill(2) + ".json"
        raw_answer = encoded(answer)
        kept_pin = runtime.emit(filename, raw_answer)
        index.append({"case_id": case["id"], "file": filename, "pin": kept_pin,
                      "policy_count": answer["policy_count"], "status": answer["status"]})
        results[case["id"]] = (filename, kept_pin)
    negatives = []
    for spec in registry["cases"]:
        runtime.clock.work()
        filename, base_pin = results[spec["case_id"]]
        base_raw, _ = read_file(runtime.out / filename)
        need(pin(base_raw) == base_pin, "Complete unchanged original base case")
        base = parsed(base_raw)
        mutation = copy.deepcopy(base)
        operation = spec["operation"]
        replacement = (copy.deepcopy(lookup(base, operation["copy_from"]))
                       if "copy_from" in operation else copy.deepcopy(operation["value"]))
        owner = lookup(mutation, operation["path"][:-1])
        leaf = operation["path"][-1]
        need(encoded(owner[leaf]) != encoded(replacement), "Negative must be a non-no-op")
        owner[leaf] = replacement
        need(encoded(mutation) != base_raw, "Complete mutation differs from its retained base")
        negative = {"schema": "ndu.gplus.finite-control.negative.v1", "registration": spec,
                    "base_file": filename, "base_pin": base_pin, "mutated": mutation}
        output_name = spec["id"] + ".json"
        negative_pin = runtime.emit(output_name, encoded(negative))
        negatives.append({"id": spec["id"], "file": output_name, "pin": negative_pin})
    runtime.emit("CASE_INDEX.json", encoded({"schema": "ndu.gplus.finite-control.case-index.v1",
                                           "cases": index, "negatives": negatives}))
    return {"schema": "ndu.gplus.finite-control.producer-result.v1", "passed": True,
            "meaning": "Complete producer output; independent saved verification still required",
            "cases": index, "negative_count": len(negatives), "negative_status": "CREATED_NOT_VERIFIED",
            "complete_policy_count": sum(x["policy_count"] for x in index),
            "actual_admission": None, "gradients_or_564_graph_claimed": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--review", required=True)
    parser.add_argument("--review-sha", required=True)
    args = parser.parse_args()
    return dispatch("producer", args, body)


if __name__ == "__main__":
    raise SystemExit(main())
