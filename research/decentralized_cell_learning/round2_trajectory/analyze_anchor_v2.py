"""Replay frozen V2 archives; compare actual native anchors and lexical control."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

from task_domain import ACTIONS, ALIASES, Q24, canonical, digest
from prepare_native import measured, write

HERE = Path(__file__).resolve().parent


def lexical_control(tasks):
    rows = []
    for task in tasks:
        matches = [action for action, alias in zip(ACTIONS, ALIASES)
                   if any(re.search(r"\b" + re.escape(term) + r"\b", task["instruction"].lower())
                          for term in (action, alias))]
        chosen = matches[0] if len(matches) == 1 else None
        rows.append({"task_id": task["task_id"], "split": task["split"],
                     "predicted_action": chosen, "correct": chosen == task["expected_action"], "matches": matches})
    scores = {s: {"correct": sum(r["correct"] for r in rows if r["split"] == s),
                  "total": sum(r["split"] == s for r in rows)} for s in ("future", "retention", "next_use")}
    return {"profile": "hepta.predeclared.lexical-control.v2", "scores": scores, "rows": rows,
            "pattern_source": "fixed action names and original training aliases",
            "independent_natural_language_generalization": False}


def run(args):
    sys.path.insert(0, str(args.chain_repo / "scripts"))
    import dev_native_head_evaluation as reader
    args.output.mkdir(parents=True, exist_ok=False)
    prep = args.preparation
    control = lexical_control(json.loads((prep / "tasks.oracle.json").read_bytes()))
    write(args.output / "KEYWORD_BASELINE.json", control)
    pins = json.loads((prep / "ADMISSION_PINS.json").read_bytes())
    reviewed = {n: reader.review(prep.parent / ("chain-anchor-v2-" + n), p) for n, p in pins.items()}
    write(args.output / "ARCHIVE_REVIEWS.json", reviewed)
    admission = json.loads((prep / "anchor_constrained.admission.json").read_bytes())
    heads = {"parent": admission["parent"], **{n: json.loads((prep / (n + ".snapshot.json")).read_bytes()) for n in pins}}
    anchors = [t for t in json.loads((HERE / "frozen/tasks.oracle.json").read_bytes()) if t["split"] == "parent"]
    queries = [{"task_id": t["task_id"], "features_q24": t["features_q24"],
                "feature_digest": reader.feature_digest(t["features_q24"])} for t in anchors]
    outputs, results = {}, {}
    for name, head in heads.items():
        request = reader.request_for(admission, head, queries)
        payload = canonical(request) + b"\n"
        write(args.output / (name + ".request.json"), request)
        raw, observation = measured([args.executable], payload)
        outputs[name] = reader.verify_native(raw, payload)
        (args.output / (name + ".stdout.json")).write_bytes(raw)
        write(args.output / (name + ".execution.json"), observation)
    for name, output in outputs.items():
        rows = []
        for task, old, new in zip(anchors, outputs["parent"]["queries"], output["queries"]):
            left, right = old["action_logits_q24"], new["action_logits_q24"]
            a, b = max(range(8), key=left.__getitem__), max(range(8), key=right.__getitem__)
            rows.append({"task_id": task["task_id"], "parent_action": ACTIONS[a], "candidate_action": ACTIONS[b],
                         "expected_action": task["expected_action"], "max_score_drift_q24": max(abs(x-y) for x,y in zip(left,right)),
                         "parent_correct": ACTIONS[a] == task["expected_action"], "candidate_correct": ACTIONS[b] == task["expected_action"]})
        results[name] = {"head_digest": heads[name]["head_digest"], "total": len(rows),
                         "correct": sum(r["candidate_correct"] for r in rows),
                         "individual_regressions": sum(r["parent_correct"] and not r["candidate_correct"] for r in rows),
                         "argmax_changes": sum(r["parent_action"] != r["candidate_action"] for r in rows),
                         "max_score_drift_q24": max(r["max_score_drift_q24"] for r in rows), "rows": rows}
    fit = json.loads((prep / "FIT_REPORT.json").read_bytes())["candidates"]["anchor_constrained"]
    # Difference of two native truncated dot products contributes at most 2/Q24.
    bound = fit["max_anchor_drift_real"] + max((sum(abs(v) for v in t["features_q24"]) / Q24 + 1) / (2*Q24) + 2/Q24 for t in anchors)
    actual = results["anchor_constrained"]["max_score_drift_q24"] / Q24
    if actual > bound:
        raise ValueError("native constrained anchor error exceeds derived bound")
    summary = {"profile": "hepta.anchor-edit.native-audit.v2", "native_results": results,
               "native_anchor_error_bound": bound, "native_anchor_error": actual, "native_replay_verified": True,
               "reviewed_completion_sha256": {n: digest(r) for n,r in reviewed.items()}, "keyword_scores": control["scores"],
               "fixed_anchor_preservation_implies_unseen_retention": False,
               "executable_sha256": hashlib.sha256(args.executable.read_bytes()).hexdigest()}
    write(args.output / "ANALYSIS.json", summary)
    print(json.dumps({**summary, "native_results": {n: {k:v for k,v in r.items() if k != "rows"} for n,r in results.items()}}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("chain-repo", "preparation", "executable", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
