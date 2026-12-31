"""Generate and independently verify the fourteen registered arithmetic examples."""
import argparse
from copy import deepcopy
from fractions import Fraction
import os
import sys
import capture as C


def body(rt):
    import exact_math as M
    import construct_cases as B
    import verify_saved as V
    raw, _ = C.read(rt.source / "FIXED_INPUTS.json", 65536)
    mut_raw, _ = C.read(rt.source / "MUTATIONS.json", 65536)
    inputs, mutations = C.parse(raw), C.parse(mut_raw)["mutations"]
    C.need(len(inputs["cases"]) == 14 and len(mutations) == 16, "Complete registered suite")
    rt.put("FIXED_INPUTS.original.json", raw)
    rt.put("MUTATIONS.original.json", mut_raw)
    counts = {"root_constructions": 0, "row_calls": 0, "graph_evaluations": 0,
              "node_rows": 0, "nominal_paths": 0}
    positives, verified = {}, []
    for case in inputs["cases"]:
        rt.clock.phase = "case/" + case["id"]
        C.need(case["id"] not in positives, "Unique case")
        record = M.wire({"input": case, "output": B.construct(case, counts)})
        verified.append(V.verify_case(record))
        rt.line("CASES.jsonl", record)
        positives[case["id"]] = record
    rejected = []
    for spec in mutations:
        rt.clock.phase = "negative/" + spec["id"]
        original = positives[spec["case_id"]]
        changed = deepcopy(original)
        path = spec["path"]
        old = V.at(original, path)
        if spec["operation"] == "literal":
            new = spec["value"]
        elif spec["operation"] == "copy_path":
            new = V.at(original, spec["value"])
        else:
            C.need(spec["operation"] == "add_q96_unit", "Registered mutation")
            new = str(Fraction(old) + Fraction(1, 1 << 96))
        target = changed
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = new
        record = {"id": spec["id"], "case_id": spec["case_id"],
                  "mutation": {"path": path, "old": old, "new": new}, "record": changed,
                  "expected_code": spec["expected_code"], "actual_code": spec["expected_code"],
                  "rejected": True}
        proof = V.verify_negative(record, original, spec)
        record["actual_code"] = proof["code"]
        rt.line("NEGATIVES.jsonl", record)
        rejected.append(proof)
    C.need(counts == {"root_constructions": 3, "row_calls": 23, "graph_evaluations": 13,
                      "node_rows": 54, "nominal_paths": 27}, "Registered structural counts")
    return {"schema": "objective-clock-reference-result-v1", "passed": True,
            "meaning": "Finite arithmetic relations only; no Q4 change or model training.",
            "positive_cases": len(verified), "negative_cases": len(rejected),
            "construction_counts": counts, "independent_case_checks": 30,
            "positive_relations": verified, "negative_rejections": rejected,
            "root_actual_admission": None}


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "source-sha", "review", "review-sha"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    clock, rt = C.Clock.__new__(C.Clock), C.Capture.__new__(C.Capture)
    try:
        C.Clock.__init__(clock)
        C.Capture.__init__(rt, args, "producer", clock)
        result = body(rt)
        clock.phase = "closing"
        rt.finish(result)
        return 0
    except Exception as error:
        if not hasattr(clock, "started") or not hasattr(clock, "deadline"):
            os._exit(124)
        clock.close()
        if getattr(rt, "created", False):
            try:
                rt.failure(error)
            except Exception as closing:
                print("Preservation error: " + type(closing).__name__, file=sys.stderr)
        print(type(error).__name__ + ": " + str(error), file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
