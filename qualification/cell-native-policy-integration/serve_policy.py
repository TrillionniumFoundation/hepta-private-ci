"""Consume the accepted native-trained cohort through the versioned owner."""

import argparse
import json
import os
from pathlib import Path

import numpy as np

from producer import GROUP, PolicyCellOwner, components, digest, part, require, sha, write_json
from decisions import graph_contract
from cutover import binding, native_credit_contract, native_score
from hia_state import NativeKernel, read_state
from serve import episode
from integration import verify_source


def serve(config, start, stop, replay_prefix=False):
    verify_source(config["source_freeze"])
    output = Path(config["output"])
    require(sha(output / "SERVING.npz") == config["serving_sha256"], "retained serving data changed")
    with np.load(output / "SERVING.npz", allow_pickle=False) as saved:
        data = {key: saved[key].copy() for key in saved.files}
    trace = NativeKernel(Path(__file__).resolve().parents[2], output / "native-cache")
    score = native_score(config["score_root"])
    snapshot, graph = config["accepted_snapshot"], graph_contract(score, trace)
    definition = {"partitions": sorted([m["partition"] for m in snapshot["members"]], key=lambda p: p["cell_id"]),
        "graph_digest": digest(graph), "population_plan_digest": snapshot["population_plan_digest"]}
    require(graph == config["graph_contract"] and native_credit_contract(score, trace) == config["native_credit_contract"] and
            digest(definition) == snapshot["definition_digest"] and config["native_binding"] == binding(snapshot, trace),
            "serving contract differs from the accepted native producer, representation or trace")
    owner = PolicyCellOwner(output / "owner.sqlite")
    try:
        require(owner.policy_snapshot() == config["accepted_policy"], "serving policy predecessor differs")
        learn = next(member for member in snapshot["members"] if member["partition"]["cell_id"] == "learn")
        require(digest(learn["identity"]) == components(config, output)["learn"].identity.digest, "group LEARN identity changed")
        learn_before = owner.db.execute("SELECT count(*) FROM intents WHERE partition=?", (part("learn").digest,)).fetchone()[0]
        before = owner.db.execute("SELECT count(*) FROM intents").fetchone()[0]
        prefix = episode(owner, config, data, 0, trace, score) if replay_prefix else None
        require(not replay_prefix or not (trace.native_calls or score.native_calls), "prefix replay repeated native work")
        results = [episode(owner, config, data, index, trace, score) for index in range(start, stop)]
        require(owner.policy_snapshot() == config["accepted_policy"], "serving changed the accepted rule or model cohort")
        require(owner.db.execute("SELECT count(*) FROM intents WHERE partition=?", (part("learn").digest,)).fetchone()[0] == learn_before,
                "serving unexpectedly invoked a LEARN component")
        verify_source(config["source_freeze"])
        return {"pid": os.getpid(), "start": start, "stop": stop, "replayed_prefix": prefix, "episodes": results,
            "score_native_calls": score.native_calls, "trace_native_calls": trace.native_calls,
            "accepted_learn_identity": learn["identity"], "legacy_learn_object_constructed_but_not_consumed": True,
            "new_intents": owner.db.execute("SELECT count(*) FROM intents").fetchone()[0] - before,
            "state": read_state(owner.db, config["native_binding"]), "accepted_snapshot": owner.snapshot(GROUP)}
    finally:
        owner.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--start", required=True, type=int)
    parser.add_argument("--stop", required=True, type=int)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--replay-prefix", action="store_true")
    args = parser.parse_args()
    result = serve(json.loads(args.config.read_text()), args.start, args.stop, args.replay_prefix)
    write_json(args.receipt, result)
    print(json.dumps({key: result[key] for key in ("start", "stop", "score_native_calls", "trace_native_calls", "new_intents")}))
