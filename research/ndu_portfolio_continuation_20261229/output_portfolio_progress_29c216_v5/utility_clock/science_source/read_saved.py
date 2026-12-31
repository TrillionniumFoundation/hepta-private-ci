"""Fresh saved-only consumer; no producer import or root construction."""
import argparse
import os
from pathlib import Path
import sys
import capture as C
import verify_saved as V


def records(raw, count):
    lines = raw.splitlines(keepends=True)
    C.need(len(lines) == count and all(x.endswith(b"\n") and len(x) <= C.RECORD_CAP for x in lines),
           "Complete bounded JSONL records")
    return [C.parse(x) for x in lines]


def consume(rt, args):
    p = Path(args.producer)
    names = {x.name for x in p.iterdir()}
    expected_names = {"SOURCE_BEFORE.json", "ROOT_REVIEW.original.json", "SOURCE_MANIFEST.original.json",
        "FIXED_INPUTS.original.json", "MUTATIONS.original.json", "CASES.jsonl", "NEGATIVES.jsonl",
        "SOURCE_AFTER.json", "RESULT.json", "INDEX.json", "RECEIPT.json"}
    C.need(names == expected_names and all(x.is_file() and not x.is_symlink() for x in p.iterdir()),
           "Complete producer namespace")
    before, raws = {}, {}
    for name in sorted(names):
        raw, token = C.read(p / name, C.STREAM_CAP)
        raws[name] = raw
        before[name] = {"pin": C.pin(raw), "token": token}
    index, receipt = C.parse(raws["INDEX.json"]), C.parse(raws["RECEIPT.json"])
    C.need(len(raws["INDEX.json"]) <= C.RECORD_CAP and len(raws["RECEIPT.json"]) <= C.RECORD_CAP
           and sum(map(len, raws.values())) <= C.TOTAL_CAP, "All closing originals obey aggregate caps")
    origin = rt.root_review["producer"]
    C.need(C.pin(raws["INDEX.json"])["sha256"] == origin["index_sha256"] and
           C.pin(raws["RECEIPT.json"])["sha256"] == origin["receipt_sha256"], "Actual root-bound close")
    C.need(set(index) == {"files", "reserved_bytes"} and type(index["files"]) is dict and
           type(index["reserved_bytes"]) is int and 0 <= index["reserved_bytes"] <= C.TOTAL_CAP,
           "Typed complete closing index")
    C.need(set(receipt) == {"passed", "mode", "task", "source_manifest_sha256", "index"},
           "Exact receipt schema")
    C.need(names == set(index["files"]) | {"INDEX.json", "RECEIPT.json"}, "All original files")
    C.need(receipt["passed"] is True and receipt["mode"] == "producer" and receipt["task"] == C.TASK
           and receipt["source_manifest_sha256"] == args.source_sha
           and V.same(receipt["index"], C.pin(raws["INDEX.json"])), "Producer closing receipt")
    for name, expected in index["files"].items():
        C.need(V.same(C.pin(raws[name]), expected), "Every original pin")
        C.need(len(raws[name]) <= (C.STREAM_CAP if name.endswith(".jsonl") else C.RECORD_CAP),
               "Original per-file cap")
    C.need(sum(p["bytes"] for p in index["files"].values()) == index["reserved_bytes"],
           "Successful nonrefundable reservation closes")
    C.need(V.same(C.parse(raws["SOURCE_BEFORE.json"]), C.parse(raws["SOURCE_AFTER.json"]))
           and V.same(C.parse(raws["SOURCE_AFTER.json"]), rt.before), "Same complete source snapshot")
    current_manifest, _ = C.read(rt.source / "SOURCE_MANIFEST.json", 65536)
    C.need(raws["SOURCE_MANIFEST.original.json"] == current_manifest,
           "Exact original source manifest")
    review = C.parse(raws["ROOT_REVIEW.original.json"])
    C.need(set(review) == {"schema", "approved", "mode", "task", "source_manifest_sha256", "producer"}
           and review["schema"] == "objective-clock-root-review-v1" and review["producer"] is None
           and review["approved"] is True and review["mode"] == "producer" and review["task"] == C.TASK
           and review["source_manifest_sha256"] == args.source_sha, "Original producer root review")
    input_raw, _ = C.read(rt.source / "FIXED_INPUTS.json", 65536)
    mutation_raw, _ = C.read(rt.source / "MUTATIONS.json", 65536)
    C.need(raws["FIXED_INPUTS.original.json"] == input_raw and
           raws["MUTATIONS.original.json"] == mutation_raw, "Registered complete inputs")
    inputs, specs = C.parse(input_raw)["cases"], C.parse(mutation_raw)["mutations"]
    positives = records(raws["CASES.jsonl"], 14)
    negatives = records(raws["NEGATIVES.jsonl"], 16)
    accepted = []
    for case, record in zip(inputs, positives):
        rt.clock.phase = "saved/" + case["id"]
        C.need(V.same(case, record["input"]), "Full original case")
        accepted.append(V.verify_case(record))
    by_id = {r["input"]["id"]: r for r in positives}
    C.need(len(by_id) == 14, "Unique positives")
    rejected = []
    for spec, record in zip(specs, negatives):
        rt.clock.phase = "saved-negative/" + spec["id"]
        rejected.append(V.verify_negative(record, by_id[spec["case_id"]], spec))
    producer_result = C.parse(raws["RESULT.json"])
    C.need(set(producer_result) == {"schema", "passed", "meaning", "positive_cases", "negative_cases",
           "construction_counts", "independent_case_checks", "positive_relations", "negative_rejections",
           "root_actual_admission"} and producer_result["schema"] == "objective-clock-reference-result-v1"
           and producer_result["root_actual_admission"] is None and
           V.same(producer_result["independent_case_checks"], 30) and
           V.same(producer_result["construction_counts"], {"root_constructions": 3, "row_calls": 23,
                  "graph_evaluations": 13, "node_rows": 54, "nominal_paths": 27}),
           "Exact registered producer counts")
    C.need(producer_result["passed"] is True and V.same(producer_result["positive_cases"], 14)
           and V.same(producer_result["negative_cases"], 16)
           and V.same(producer_result["positive_relations"], accepted)
           and V.same(producer_result["negative_rejections"], rejected), "Complete producer relation report")
    C.need(producer_result["meaning"] ==
           "Finite arithmetic relations only; no Q4 change or model training.", "Original result scope")
    after = {}
    C.need({x.name for x in p.iterdir()} == names, "Stable producer namespace")
    for name in sorted(names):
        raw, token = C.read(p / name, C.STREAM_CAP)
        C.need(raw == raws[name], "All producer bytes unchanged")
        after[name] = {"pin": C.pin(raw), "token": token}
    C.need(V.same(before, after), "All producer tokens unchanged")
    rt.put("PRODUCER_FILES.json", C.encode({"path": str(p), "before": before, "after": after}))
    return {"schema": "objective-clock-saved-result-v1", "passed": True,
            "positive_cases": 14, "negative_cases": 16, "independent_case_checks": 30,
            "root_constructions": 0, "producer_imports": 0,
            "positive_relations": accepted, "negative_rejections": rejected,
            "source_manifest_sha256": args.source_sha, "root_actual_admission": None}


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "source-sha", "review", "review-sha", "producer"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    clock, rt = C.Clock.__new__(C.Clock), C.Capture.__new__(C.Capture)
    try:
        C.Clock.__init__(clock)
        C.Capture.__init__(rt, args, "reader", clock)
        result = consume(rt, args)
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
