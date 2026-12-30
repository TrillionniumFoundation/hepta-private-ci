"""Fresh-process inference and supervised native-state feedback on one cohort."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from owner_data import (BUDGET, GRAPH, GROUP, TOTAL, JointCellOwner, components,
                        part, sha, write_json)
from cutover import binding, native_credit_contract, native_score
from hepta_cells.component_types import CellError, digest
from hepta_pred1.models import softmax
from models import choose, load_models
from hia_state import NativeKernel, Q, advance_in_transaction, read_state


def current_components(config, run):
    result = components(config["artifact_root"], config["output"], run=run)
    for name in ("mem", "pred"):
        result[name] = load_models(Path(config["output"]) / ("producer-" + name), run)[name + "_candidate"]
    return result


def episode(owner, config, data, index, trace, score):
    snapshot = config["accepted_snapshot"]
    output, run = Path(config["output"]), "serve:" + str(index)
    cells = current_components(config, run)
    for name in ("mem", "pred"):
        if owner.db.execute("SELECT 1 FROM cells WHERE partition=?", (part(name, run).digest,)).fetchone() is None:
            owner.create(part(name, run), cells[name], budget=BUDGET, total_work_units=TOTAL)

    def consume(label, steps, **kwargs):
        return owner.consume(GROUP, run + ":" + label, snapshot, steps, **kwargs)

    perceived = consume("perception", [(part("perc"), cells["perc"], run + ":perceive",
                                        {"inputs": [data["cue"][index].tolist()]})])
    cue = perceived["step_receipts"][0]["output"]["logits"][0]
    steps = [(part("mem", run), cells["mem"], "goal:read", {"inputs": [cue]})]
    steps.extend((part("pred", run), cells["pred"], "observe:" + str(cursor),
                  {"operation": "observe", "cursor": cursor, "observation": event.tolist()})
                 for cursor, event in enumerate(data["history"][index]))
    steps.extend((part("pred", run), cells["pred"], "predict:" + str(action),
                  {"operation": "predict", "action": [float(action)]}) for action in (-1, 1))
    modeled = consume("models", steps)
    goal = softmax(np.asarray(modeled["step_receipts"][0]["output"]["logits"]))[0]
    outcomes = softmax(np.asarray([r["output"]["logits"] for r in modeled["step_receipts"][-2:]]))
    reference_goal = softmax(cells["mem"]._cell.head.predict(np.asarray([cue])))[0]
    reference_outcomes = softmax(np.asarray([cells["pred"].kernel._model.forward(
        data["history"][index:index + 1], np.asarray([[float(action)]]))[0] for action in (-1, 1)]))
    probability_error = float(max(np.max(np.abs(goal - reference_goal)), np.max(np.abs(outcomes - reference_outcomes))))
    if probability_error > 1e-12:
        raise CellError("durable original inference differs from the restored batched models")
    controlled = consume("control", [(part("ctrl"), cells["ctrl"], run + ":score:" + str(action),
        {"left": goal.tolist(), "right": outcomes[j].tolist()}) for j, action in enumerate((-1, 1))])
    values = [r["output"]["value"] for r in controlled["step_receipts"]]
    action = (-1, 1)[int(values[1] > values[0])]
    if action != int(choose(reference_goal[None], reference_outcomes[None])[0]):
        raise CellError("original CTRL action differs from the frozen composition")
    verified = consume("verify", [(part("verify"), cells["verify"], run + ":verify",
        {"action": action, "consumer": controlled["consumer_id"], "snapshot": digest(snapshot)})])
    if verified["step_receipts"][0]["output"]["passed"] is not True:
        raise CellError("original verifier did not approve the synthetic action")

    # Teacher truth first enters native feedback after the action is fixed by
    # the actual PERC/MEM/PRED/CTRL/VERIFY receipts. It is never a model input.
    probability = float(goal[1])
    quantized = max(1, min(Q - 1, round(probability * Q)))
    feedback = {"schema": "hepta.integration.supervised-head-feedback.v1", "episode": index,
        "accepted_snapshot_digest": digest(snapshot), "features_q24": [round(x * Q) for x in cue] + [Q],
        "probability": probability, "probability_q24": quantized,
        "quantization_error": abs(probability - quantized / Q), "teacher_label": int(data["goal"][index]),
        "emitted_action": action, "task_correct": bool(action == data["optimal_action"][index]),
        "model_consumer_digest": digest(modeled), "verification_consumer_digest": digest(verified),
        "score_native_identity": score.identity, "decay_q24": Q // 4,
        "implementation_sha256": sha(Path(__file__)),
        "scope": "supervised log-likelihood derivative of the goal logit difference; not a sampled-policy estimator"}
    plan_file = output / ("feedback_plan_" + str(index) + ".json")
    if plan_file.exists():
        plan = json.loads(plan_file.read_text())
        if plan["feedback"] != feedback:
            raise CellError("retained feedback differs from the original inference")
    else:
        current = read_state(owner.db, config["native_binding"])
        plan = {"feedback": feedback, "expected_cursor": current["cursor"],
                "expected_state_digest": current["state_digest"]}
        write_json(plan_file, plan)

    def finalize(conn, accepted, request_digest, receipts):
        if accepted != snapshot or receipts[0]["output"]["value"] != action:
            raise CellError("feedback does not follow the original accepted action")
        raw = score.score(feedback["features_q24"], quantized, feedback["teacher_label"])
        receipt = advance_in_transaction(conn, config["native_binding"], {
            "invocation_id": run + ":supervised", "expected_cursor": plan["expected_cursor"],
            "expected_state_digest": plan["expected_state_digest"], "decay": Q // 4,
            "drive": raw["scores"], "activation": [Q] * 5}, trace)
        return {"feedback_plan_digest": digest(plan), "consumer_request_digest": request_digest,
                "raw_score": raw, "trace": receipt, "task_correct": feedback["task_correct"],
                "no_parameter_update_claim": True}

    acted = consume("action", [(part("act"), cells["act"], run + ":emit", {"left": [action], "right": [1]})],
                    finalizer=finalize, finalizer_digest=digest(plan))
    return {"episode": index, "action": action, "correct": feedback["task_correct"],
            "probability_max_difference": probability_error,
            "consumers": {label: digest(receipt) for label, receipt in (
                ("perception", perceived), ("models", modeled), ("control", controlled), ("verify", verified), ("action", acted))},
            "native_state_receipt": acted["state_receipt"], "external_effects": 0}


def validate_native_contract(config, trace, score):
    snapshot, contract = config["accepted_snapshot"], config["native_credit_contract"]
    definition = {"partitions": sorted([m["partition"] for m in snapshot["members"]], key=lambda p: p["cell_id"]),
                  "graph_digest": digest({"roles": GRAPH, "native_credit": contract}),
                  "population_plan_digest": snapshot["population_plan_digest"]}
    if (contract != native_credit_contract(score, trace) or digest(definition) != snapshot["definition_digest"]
        or config["native_binding"] != binding(snapshot, trace)):
        raise CellError("native feedback contract or binding differs from the accepted graph")


def serve(config, start, stop, replay_prefix=False):
    output = Path(config["output"])
    if sha(output / "SERVING.npz") != config["serving_sha256"]:
        raise CellError("serving dataset differs from the retained independent phase")
    with np.load(output / "SERVING.npz", allow_pickle=False) as saved:
        data = {name: saved[name].copy() for name in saved.files}
    trace = NativeKernel(Path(__file__).resolve().parents[2], output / "native-cache")
    score = native_score(config["score_root"])
    validate_native_contract(config, trace, score)
    owner = JointCellOwner(output / "owner.sqlite")
    try:
        before_intents = owner.db.execute("SELECT count(*) FROM intents").fetchone()[0]
        replay = episode(owner, config, data, 0, trace, score) if replay_prefix else None
        if replay_prefix and (trace.native_calls or score.native_calls):
            raise CellError("a committed prefix replay repeated native feedback")
        results = [episode(owner, config, data, index, trace, score) for index in range(start, stop)]
        return {"pid": __import__("os").getpid(), "start": start, "stop": stop, "replayed_prefix": replay,
                "episodes": results, "score_native_calls": score.native_calls, "trace_native_calls": trace.native_calls,
                "new_intents": owner.db.execute("SELECT count(*) FROM intents").fetchone()[0] - before_intents,
                "state": read_state(owner.db, config["native_binding"]), "accepted_snapshot": owner.snapshot(GROUP)}
    finally:
        owner.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--start", required=True, type=int)
    parser.add_argument("--stop", required=True, type=int)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--replay-prefix", action="store_true")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    result = serve(config, args.start, args.stop, args.replay_prefix)
    write_json(args.receipt, result)
    print(json.dumps({key: result[key] for key in ("start", "stop", "score_native_calls", "trace_native_calls", "new_intents")}))


if __name__ == "__main__":
    main()
