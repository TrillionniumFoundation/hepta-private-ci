"""Exact Q8 margin proofs and a shared four-state Q4 controller.

No physical graph, risk, derivative, model or training evaluation is performed.
The online actor consumes only past-event memory and the current legal mask.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

ACTIONS = ("stop", "reset", "A", "B")
EVENTS = (("reset",),) + tuple(("flow", a, i) for a in ("A", "B") for i in range(4))
TRANSITION = ((3, 1, 3, 3, 2, 3, 3, 3, 3), (3,) * 9,
              (1, 3, 3, 3, 3, 3, 3, 3, 3), (3,) * 9)
WEIGHTS = ((0, 0, 0, 2), (0, 0, 2, 0), (2, 0, 0, 0), (0, 2, 0, 0))
REQUIRED = ("A", "B", "reset", "stop")
REGISTERED = {
    "schema": "ndu.q8.actor-reference.inputs.v1",
    "alias": {"features": [[1, 0], [1, 0]], "labels": [1, -1],
              "rhs": [1, 1], "multipliers": [1, 1]},
    "affine_aba": {"features": [[1, -1], [1, 0], [1, 1]], "labels": [1, -1, 1],
                   "rhs": [1, 1, 1], "multipliers": [1, 2, 1]},
    "visible_lift_observations": [
        {"x": -1, "history": [["flow", "A", 1]]},
        {"x": 0, "history": [["flow", "A", 3], ["reset"]]},
        {"x": 1, "history": [["flow", "B", 2]]}],
    "offline_lift_labels": ["A", "B", "A"],
    "history_limits": {"flows": 2, "resets": 1, "resource": 8},
    "scope": "Q8 finite algebra and exact Q4 controller representation only"}


class Rejected(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(ok, code):
    if ok is not True:
        raise Rejected(code)


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "DUPLICATE_KEY")
        result[key] = value
    return result


def contradiction(spec):
    features, labels = spec["features"], spec["labels"]
    rhs, weights = spec["rhs"], spec["multipliers"]
    need(len(features) == len(labels) == len(rhs) == len(weights) <= 3, "DUAL_SHAPE")
    need(all(len(row) == 2 and all(type(v) is int for v in row) for row in features), "DUAL_INTEGER_ROWS")
    need(all(type(v) is int for v in labels + rhs + weights), "DUAL_INTEGER_VALUES")
    need(all(v in (-1, 1) for v in labels) and all(v >= 0 for v in weights), "DUAL_SIGNS")
    rows = [[labels[i] * v for v in row] for i, row in enumerate(features)]
    left = [sum(weights[i] * rows[i][j] for i in range(len(rows))) for j in range(2)]
    right = sum(a * b for a, b in zip(rhs, weights))
    need(left == [0, 0] and right > 0, "STRICT_LINEAR_CONTRADICTION")
    return {"signed_margin_rows": rows, "weighted_left": left, "weighted_rhs": right,
            "conclusion": "No real affine weights satisfy all registered margins"}


def event_tuple(raw):
    need(type(raw) in (list, tuple), "EVENT_TYPE")
    event = tuple(raw)
    if event and event[0] == "reset":
        need(event == ("reset",), "RESET_EVENT")
    else:
        need(len(event) == 3 and type(event[0]) is str and event[0] == "flow"
             and type(event[1]) is str and event[1] in ("A", "B")
             and type(event[2]) is int and 0 <= event[2] <= 3, "FLOW_EVENT")
    need(event in EVENTS, "REGISTERED_EVENT")
    return event


def lift_action(observation):
    need(type(observation) is dict and set(observation) == {"x", "history"}, "VISIBLE_ONLY")
    x, history = observation["x"], observation["history"]
    need(type(x) is int and x in (-1, 0, 1), "VISIBLE_X")
    need(type(history) is list and len(history) <= 3, "VISIBLE_HISTORY")
    events = [event_tuple(e) for e in history]
    feature = (1, x, int(any(e == ("reset",) for e in events)))
    scores = {"A": feature[0] - 2 * feature[2], "B": 0}
    return {"feature": feature, "scores": scores,
            "action": "A" if scores["A"] > scores["B"] else "B"}


def memory_step(memory, event, transitions=TRANSITION):
    need(type(memory) is int and 0 <= memory <= 3, "MEMORY_TYPE")
    return transitions[memory][EVENTS.index(event_tuple(event))]


def actor(memory, legal):
    need(type(memory) is int and 0 <= memory <= 3, "MEMORY_TYPE")
    need(type(legal) is tuple and len(legal) == len(set(legal))
         and all(type(a) is str and a in ACTIONS for a in legal), "LEGAL_MASK")
    need(REQUIRED[memory] in legal, "POLICY_INFEASIBLE")
    scores = tuple(WEIGHTS[j][memory] for j in range(4))
    choice = max(legal, key=lambda a: scores[ACTIONS.index(a)])
    need(choice == REQUIRED[memory], "SHARED_SCORE_SELECTION")
    return choice, scores


def direct_history_rule(history):
    if history == (): return "A"
    if history == (("flow", "A", 0),): return "B"
    if history == (("flow", "A", 3),): return "reset"
    if history == (("flow", "A", 3), ("reset",)): return "B"
    return "stop"


def verify_all_histories(transitions=TRANSITION):
    records = []
    def visit(history, n, k, budget, memory):
        need(len(records) < 300 and budget >= 1, "HISTORY_BOUNDS")
        legal = ("stop",) + (("reset",) if k else ()) + (("A", "B") if n else ())
        chosen, scores = actor(memory, legal)
        need(chosen == direct_history_rule(history), "EXACT_POLICY_MISMATCH")
        records.append({"history": history, "n": n, "k": k, "budget": budget,
                        "memory": memory, "legal": legal, "scores": scores, "action": chosen})
        if k:
            e = ("reset",)
            visit(history + (e,), n, k - 1, budget - 1, memory_step(memory, e, transitions))
        if n:
            for label in ("A", "B"):
                for atom in range(4):
                    e = ("flow", label, atom)
                    visit(history + (e,), n - 1, k, budget - 2 - int(atom == 3),
                          memory_step(memory, e, transitions))
    visit((), 2, 1, 8, 0)
    need(len(records) == 282, "COMPLETE_HISTORY_COUNT")
    return records


def reject(name, code, call):
    try:
        call()
    except Rejected as error:
        need(error.code == code, "WRONG_REJECTION_REASON")
        return {"id": name, "rejected": True, "code": error.code}
    raise Rejected("NEGATIVE_ACCEPTED")


def run(data):
    need(encoded(data) == encoded(REGISTERED), "EXACT_REGISTERED_INPUT")
    alias, aba = contradiction(data["alias"]), contradiction(data["affine_aba"])
    lift = [lift_action(x) for x in data["visible_lift_observations"]]
    for row, target in zip(lift, data["offline_lift_labels"]):
        need(row["action"] == target, "LIFT_OFFLINE_LABEL")
        other = "B" if target == "A" else "A"
        need(row["scores"][target] - row["scores"][other] >= 1, "LIFT_STRICT_MARGIN")
    histories = verify_all_histories()
    bad_transition = list(TRANSITION)
    bad_transition[2] = (3,) * 9
    bad_dual = dict(data["affine_aba"], multipliers=[1, 1, 1])
    bad_visibility = dict(data["visible_lift_observations"][0], future_label="A")
    negatives = [
        reject("N01", "STRICT_LINEAR_CONTRADICTION", lambda: contradiction(bad_dual)),
        reject("N02", "VISIBLE_ONLY", lambda: lift_action(bad_visibility)),
        reject("N03", "EXACT_POLICY_MISMATCH", lambda: verify_all_histories(tuple(bad_transition))),
        reject("N04", "POLICY_INFEASIBLE", lambda: actor(1, ("stop", "reset", "A"))),
        reject("N05", "MEMORY_TYPE", lambda: actor(True, ACTIONS)),
        reject("N06", "FLOW_EVENT", lambda: lift_action(
            {"x": 0, "history": [["reset"], ["future_label", "A"]]}))]
    return {"schema": "ndu.q8.actor-reference.result.v1", "passed": True,
            "alias_contradiction": alias, "affine_aba_contradiction": aba,
            "visible_lift": lift, "controller": {"states": 4, "transitions": TRANSITION,
                "event_order": EVENTS, "action_order": ACTIONS, "shared_score_weights": WEIGHTS},
            "abstract_histories": histories, "abstract_history_count": len(histories),
            "negative_checks": negatives, "physical_graphs_evaluated": 0,
            "risk_or_gradient_calls": 0, "training_updates": 0,
            "same_Q4_policy_for_both_requests_and_all_registered_theta": True,
            "optimal_table_shared_actor_claimed": False, "HIA_execution_claimed": False,
            "independent_peer_actual": None}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    started = time.monotonic_ns()
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    source_path, input_path = Path(__file__).resolve(), Path(args.input)
    source_raw, input_raw = source_path.read_bytes(), input_path.read_bytes()
    need(len(input_raw) <= 65536, "INPUT_BYTES")
    data = json.loads(input_raw, object_pairs_hook=strict_object)
    out = Path(args.out)
    out.mkdir(parents=False, exist_ok=False)
    result = run(data)
    outputs = {}
    for name, raw in (("SOURCE.py", source_raw), ("INPUTS.original.json", input_raw),
                      ("RESULT.json", encoded(result))):
        need(len(raw) <= (1 << 20), "ARTIFACT_BYTES")
        with (out / name).open("xb") as handle:
            handle.write(raw); handle.flush(); os.fsync(handle.fileno())
        outputs[name] = pin(raw)
    need(source_path.read_bytes() == source_raw and input_path.read_bytes() == input_raw, "ORIGINALS_CHANGED")
    process = {"schema": "ndu.q8.actor-reference.process.v1", "source": pin(source_raw),
               "input": pin(input_raw), "elapsed_ns": time.monotonic_ns() - started,
               "pid": os.getpid(), "python": sys.version, "rlimit_cpu": [10, 15],
               "rlimit_as": 128 << 20, "rlimit_fsize": 2 << 20,
               "output_files": outputs, "status": "COMPLETE"}
    raw = encoded(process)
    with (out / "PROCESS.json").open("xb") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    print(json.dumps({"passed": True, "source": pin(source_raw), "input": pin(input_raw),
                      "result": outputs["RESULT.json"], "process": pin(raw),
                      "abstract_histories": 282, "negatives": 6}, sort_keys=True))


if __name__ == "__main__":
    main()

