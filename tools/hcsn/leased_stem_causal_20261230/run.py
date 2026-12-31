"""Create-only, source-bound train/validation/frozen-holdout experiment."""
import argparse
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
import numpy as np
from .features import Engine, fit_candidates
from .statistics import paired_summary, summarize_replicas
from .task import episode, losses, readout_rows

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROTOCOL = json.loads((HERE / "PROTOCOL.json").read_text())
ACTIONS = np.array([-1, 0, 1])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_manifest():
    paths = [HERE / name for name in ("PROTOCOL.json", "task.py", "features.py", "statistics.py", "run.py")]
    paths += [ROOT / "tools/hcsn" / name for name in (
        "leased_stem_20261230/model.py", "leased_stem_20261230/hia_kernel.py",
        "leased_stem_20261230/affine_step.hepta", "direct_stem_20261227/program.py",
        "direct_stem_20261227/source_profiles.py", "direct_stem_20261227/upstream/config.py",
        "direct_stem_20261227/upstream/model.py", "direct_stem_20261227/__init__.py",
        "direct_stem_20261227/upstream/__init__.py", "theta_memory_20261229/memory.py",
        "foundation_20261227/artifacts.py", "foundation_20261227/__init__.py")]
    return {str(path.relative_to(ROOT)): sha(path) for path in paths}


def write_json(path, data, exclusive=True):
    with Path(path).open("x" if exclusive else "w") as f:
        json.dump(data, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def clock():
    return time.perf_counter(), time.process_time()


def duration(start):
    return dict(wall_seconds=time.perf_counter() - start[0], cpu_seconds=time.process_time() - start[1])


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def learned_prediction(features, weights):
    prediction = features @ weights.astype(float)
    scores = features @ readout_rows(weights, PROTOCOL["action_penalty"]).astype(float).T
    return prediction, ACTIONS[np.argmax(scores, axis=1)]


def analytic_prediction(prediction):
    scores = -2 * prediction[:, None] * ACTIONS - (1 + PROTOCOL["action_penalty"]) * ACTIONS ** 2
    return prediction, ACTIONS[np.argmax(scores, axis=1)]


def measure(prediction, action, targets):
    mse, cost, regret = losses(prediction, action, targets, PROTOCOL["action_penalty"])
    return (dict(mse=float(mse.mean()), action_cost=float(cost.mean()), hindsight_regret=float(regret.mean()),
                 nonzero_action_fraction=float(np.mean(action != 0))), (mse, cost, regret))


def panel_predictions(data, heads, stateless):
    result = {}
    for arm in PROTOCOL["arms"]:
        if arm.startswith("stem_"):
            actual = data["features"][arm + ":outputs"]
            result[arm] = actual[:, 8], ACTIONS[np.argmax(actual[:, 20:23], axis=1)]
        else:
            result[arm] = learned_prediction(data["features"][arm], heads[arm])
    for suffix in ("zero", "frozen"):
        result["fixed_full_head_" + suffix] = learned_prediction(data["features"]["stem_" + suffix], heads["stem_full"])
    actual = data["features"]["state_swap:outputs"]
    result["fixed_full_head_swapped"] = actual[:, 8], ACTIONS[np.argmax(actual[:, 20:23], axis=1)]
    result["selected_stateless"] = result[stateless]
    for name, key in (("known_process_kalman", "kalman"), ("hidden_state_oracle", "hidden"), ("last_observation", "last")):
        result[name] = analytic_prediction(data[key])
    result["zero_prior"] = analytic_prediction(np.zeros_like(data["targets"]))
    return result


def mechanical(engine):
    item = episode(PROTOCOL, 0, "mechanical", 0)
    changed = item["inputs"].copy()
    changed[16:, 1] *= -1
    first, _ = engine.extract(item["inputs"], item["elapsed"], [15], "mechanical_prefix_original")
    second, _ = engine.extract(changed, item["elapsed"], [15], "mechanical_prefix_changed_tail")
    if any(not np.array_equal(first[key], second[key]) for key in first):
        raise AssertionError("future input changed prefix features")
    weights = np.zeros(71, np.float32)
    weights[[0, 64, 70]] = [.3, .7, -.1]
    materialized = engine.materialize(weights, PROTOCOL["action_penalty"])
    state = None
    for x, dt in zip(item["inputs"][:8], item["elapsed"][:8]):
        out, state, features = engine.step(materialized, state, x, dt, "mechanical_materialized")
        expected, action = learned_prediction(features[None], weights)
        if abs(out[8] - expected[0]) > 2e-8 or ACTIONS[np.argmax(out[20:23])] != action[0]:
            raise AssertionError("materialized PRED/ACT disagrees")
    positive, negative = np.zeros((8, 32)), np.zeros((8, 32))
    positive[:, 3], negative[:, 3] = 1, 1
    positive[0, 1], negative[0, 1] = .8, -.8
    plus, _ = engine.extract(positive, np.ones(8), [7], "mechanical_history_positive")
    minus, _ = engine.extract(negative, np.ones(8), [7], "mechanical_history_negative")
    if np.max(np.abs(plus["stem_full"] - minus["stem_full"])) <= 1e-12:
        raise AssertionError("full features have no detectable carried history")
    if any(not np.array_equal(plus[key], minus[key]) for key in ("stem_zero", "stem_frozen")):
        raise AssertionError("stateless ablation carries history")
    return dict(prefix_causality=True, materialized_PRED_ACT=True, carried_history=True,
                state_ablation_removes_history=True, task_labels_used=False,
                scope="Mechanical checks only; no learned capability measurement")


def progress(output, artifact, value, engine):
    record = dict(value, at_utc=utc(), attempted_calls=engine.calls, completed_calls=engine.completed,
                  feature_seconds=engine.seconds, linear_feature_events=engine.linear_events)
    write_json(output / "PROGRESS.json", record, exclusive=False)
    if artifact:
        write_json(artifact, record, exclusive=False)
    print(json.dumps({k: record[k] for k in ("phase", "at_utc", "replica", "split") if k in record}), flush=True)


def train_and_freeze(engine, output, artifact, sources):
    heads, records = {}, []
    for replica in range(PROTOCOL["replicas"]):
        started = clock()
        progress(output, artifact, dict(phase="train_validation_started", replica=replica, test_generated=False), engine)
        training = engine.collect(PROTOCOL, replica, "train", PROTOCOL["counts"]["train"])
        validation = engine.collect(PROTOCOL, replica, "validation", PROTOCOL["counts"]["validation"])
        record = dict(replica=replica, arms={}, train_rows=len(training["targets"]),
                      validation_rows=len(validation["targets"]), test_generated=False,
                      train_identity_sha256=hashlib.sha256(json.dumps(training["identities"], sort_keys=True).encode()).hexdigest(),
                      validation_identity_sha256=hashlib.sha256(json.dumps(validation["identities"], sort_keys=True).encode()).hexdigest())
        for arm in PROTOCOL["arms"]:
            candidates, fit_cost = fit_candidates(training["features"][arm], training["targets"], PROTOCOL["ridge"])
            values = []
            for lam, weights in zip(PROTOCOL["ridge"], candidates):
                prediction, action = learned_prediction(validation["features"][arm], weights)
                metrics, _ = measure(prediction, action, validation["targets"])
                values.append(dict(ridge=lam, metrics=metrics, head_l2=float(np.linalg.norm(weights.astype(float))),
                                   head_sha256=hashlib.sha256(weights.tobytes()).hexdigest()))
            selected = min(range(len(values)), key=lambda i: values[i]["metrics"]["mse"])
            heads[f"r{replica}__{arm}"] = candidates[selected]
            record["arms"][arm] = dict(selected_index=selected, selected=values[selected], all_candidates=values, cost=fit_cost)
        stateless = min(("stem_zero", "stem_frozen"), key=lambda key: record["arms"][key]["selected"]["metrics"]["mse"])
        record["selected_stateless"] = stateless
        fitted = engine.materialize(heads[f"r{replica}__stem_full"], PROTOCOL["action_penalty"])
        serialized = fitted.dumps()
        restored = type(fitted).loads(serialized)
        if replica == 0:
            (output / "first_replica_stem.npz").write_bytes(serialized)
        sample = episode(PROTOCOL, replica, "validation", 0)
        state = None
        for x, dt in zip(sample["inputs"], sample["elapsed"]):
            actual, state, features = engine.step(restored, state, x, dt, "validation_materialized_replay")
        weights = heads[f"r{replica}__stem_full"]
        expected, action = learned_prediction(validation["features"]["stem_full"][:1], weights)
        roundoff = 16 * np.finfo(float).eps * len(weights) * max(1., float(np.sum(np.abs(weights * features))))
        if abs(actual[8] - expected[0]) > roundoff or ACTIONS[np.argmax(actual[20:23])] != action[0]:
            raise AssertionError("stored model replay does not match selected F32 head")
        record["materialized_model"] = dict(model_id=fitted.identity, core_id=fitted.core_id,
            bytes=len(serialized), sha256=hashlib.sha256(serialized).hexdigest(),
            prediction_absolute_error=float(abs(actual[8] - expected[0])), diagnostic_roundoff_tolerance=roundoff,
            action_equal=True)
        record["cost"] = duration(started)
        records.append(record)
        write_json(output / f"TRAIN_VALIDATION_r{replica}.json", record)
        progress(output, artifact, dict(phase="train_validation_complete", replica=replica, test_generated=False), engine)
    np.savez(output / "frozen_heads.npz", **heads)
    selection = dict(schema="hepta.leased-stem-causal.selection.v2", frozen_at_utc=utc(), test_generated=False,
                     protocol_sha256=sha(HERE / "PROTOCOL.json"), sources=sources,
                     heads_sha256=sha(output / "frozen_heads.npz"), records=records)
    planning = {}
    for metric, margin in PROTOCOL["practical_margins"].items():
        planning[metric] = paired_summary([
            r["arms"][r["selected_stateless"]]["selected"]["metrics"][metric] -
            r["arms"]["stem_full"]["selected"]["metrics"][metric] for r in records], margin)
    selection["validation_only_variance_diagnostic_not_test_evidence"] = planning
    write_json(output / "FROZEN_SELECTION.json", selection)
    with np.load(output / "frozen_heads.npz", allow_pickle=False) as archive:
        frozen = {key: archive[key].copy() for key in archive.files}
    if sha(output / "frozen_heads.npz") != selection["heads_sha256"] or sources != source_manifest():
        raise AssertionError("source or selected heads changed before holdout")
    return frozen, selection


def evaluate_holdout(engine, output, artifact, frozen, selection):
    records, started = [], clock()
    binding = sha(output / "FROZEN_SELECTION.json")
    write_json(output / "HOLDOUT_START.json", dict(at_utc=utc(), frozen_selection_sha256=binding,
               heads_sha256=selection["heads_sha256"], completed_training_replicas=8))
    with gzip.open(output / "EPISODES.jsonl.gz", "wt", encoding="utf-8") as raw:
        for replica in range(PROTOCOL["replicas"]):
            heads = {arm: frozen[f"r{replica}__{arm}"] for arm in PROTOCOL["arms"]}
            engine.models = {arm: engine.materialize(heads[arm], PROTOCOL["action_penalty"])
                             for arm in ("stem_full", "stem_zero", "stem_frozen")}
            stateless = selection["records"][replica]["selected_stateless"]
            for split in ("test_id", "test_shift"):
                panel_start = clock()
                progress(output, artifact, dict(phase="holdout_started", replica=replica, split=split,
                         frozen_selection_sha256=binding, test_generated=True), engine)
                data = engine.collect(PROTOCOL, replica, split, PROTOCOL["counts"][split], swapped=True)
                predictions = panel_predictions(data, heads, stateless)
                methods, arrays = {}, {}
                for method, (prediction, action) in predictions.items():
                    methods[method], arrays[method] = measure(prediction, action, data["targets"])
                for i, identity in enumerate(data["identities"]):
                    item = dict(identity, target=float(data["targets"][i]), methods={})
                    for method, (prediction, action) in predictions.items():
                        mse, cost, regret = arrays[method]
                        item["methods"][method] = dict(prediction=float(prediction[i]), action=int(action[i]),
                            mse=float(mse[i]), action_cost=float(cost[i]), hindsight_regret=float(regret[i]))
                    raw.write(json.dumps(item, sort_keys=True, allow_nan=False) + "\n")
                raw.flush()
                changes = {method: int(np.count_nonzero(action != predictions["stem_full"][1]))
                           for method, (_, action) in predictions.items() if method.startswith("fixed_full_head_")}
                record = dict(replica=replica, split=split, count=len(data["targets"]), methods=methods,
                              selected_stateless=stateless, fixed_head_action_changes=changes,
                              cost=duration(panel_start), frozen_selection_sha256=binding)
                records.append(record)
                write_json(output / f"HOLDOUT_r{replica}_{split}.json", record)
                progress(output, artifact, dict(phase="holdout_complete", replica=replica, split=split,
                         frozen_selection_sha256=binding, test_generated=True), engine)
    if binding != sha(output / "FROZEN_SELECTION.json") or selection["heads_sha256"] != sha(output / "frozen_heads.npz"):
        raise AssertionError("frozen selection changed during holdout")
    return records, duration(started)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--mechanical", action="store_true")
    parser.add_argument("--progress-artifact")
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started, sources = clock(), source_manifest()
    write_json(output / "SOURCE_FREEZE.json", dict(at_utc=utc(), sources=sources,
        protocol_sha256=sha(HERE / "PROTOCOL.json"), training_validation_test_generated=False))
    engine = None
    try:
        engine = Engine()
        identity = dict(model_id=engine.stem.identity, core_id=engine.stem.core_id,
                        runtime_id=engine.stem.runtime, numpy=np.__version__, python=sys.version,
                        platform=platform.platform(), backend="numpy-f64", native_calls=0,
                        core_F32_slots=sum(v.size for v in engine.stem.core.values()),
                        complete_readout_F32_slots=engine.stem.readout.size,
                        continuous_F64_state_slots=sum(v.size for v in (engine.initial.boundary, engine.initial.ready, engine.initial.memory)),
                        config=json.loads(engine.stem.config_json))
        write_json(output / "RUNTIME.json", identity)
        if args.mechanical:
            result = dict(schema="hepta.leased-stem-causal.mechanical.v2", checks=mechanical(engine),
                          identity=identity, sources=sources, cost=duration(started),
                          attempted_calls=engine.calls, completed_calls=engine.completed,
                          linear_feature_events=engine.linear_events, feature_seconds=engine.seconds,
                          training_validation_test_runs=0)
            write_json(output / "MECHANICAL.json", result)
            print(json.dumps(dict(mechanical_passed=True, completed_calls=sum(engine.completed.values()))))
            return
        training_started = clock()
        frozen, selection = train_and_freeze(engine, output, args.progress_artifact, sources)
        training_cost = duration(training_started)
        records, testing_cost = evaluate_holdout(engine, output, args.progress_artifact, frozen, selection)
        if sources != source_manifest():
            raise AssertionError("source changed during execution")
        expected_calls = 407936
        if sum(engine.calls.values()) != expected_calls or engine.calls != engine.completed:
            raise AssertionError("forward call accounting mismatch")
        result = dict(schema="hepta.leased-stem-causal.result.v2", completed_at_utc=utc(),
                      execution_complete=True, identity=identity, sources=sources,
                      summary=summarize_replicas(records), holdout_records=records,
                      frozen_selection_sha256=sha(output / "FROZEN_SELECTION.json"),
                      frozen_heads_sha256=sha(output / "frozen_heads.npz"),
                      episodes_sha256=sha(output / "EPISODES.jsonl.gz"),
                      cost=dict(total=duration(started), training_validation=training_cost, holdout=testing_cost,
                          attempted_calls=engine.calls, completed_calls=engine.completed,
                          total_forward_calls=sum(engine.completed.values()), feature_seconds=engine.seconds,
                          linear_feature_events=engine.linear_events, svd_calls=48, ridge_candidates=384,
                          candidate_validation_prediction_rows=12288, gradient_steps=0, native_calls=0,
                          unique_training_episodes=512, training_labels=2560, validation_episodes=256,
                          test_episodes=2048, peak_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
                      budget=dict(learned_head_slots_per_arm=71, learned_head_bytes_per_arm=284,
                          stem_fixed_core_slots=identity["core_F32_slots"], stem_state_scalars=316,
                          EMA_state_scalars=64, lag_state_scalars=46, kalman_state_scalars=6,
                          equality="Same head slots/data/ridge grid; whole core compute and state budgets are reported, not claimed equal"),
                      scope=PROTOCOL["scope"])
        result["limitations"] = [
            "Finite synthetic rotating-Gaussian task; shift changes only declared parameters.",
            "ACT is a terminal intervention derived from PRED, not a separate learned control system.",
            "Fixed-head ablations may be off-distribution; retrained ablations are primary.",
            "All eight replicas share one authored fixed core; evidence is not across learned cores.",
            "Sign test gate has low power; failed gate does not prove absence of useful state.",
            "Only F32 readouts learned; no continuous-core parameter update or RSI.",
            "Known-process Kalman and latent-state oracle have explicitly privileged information."]
        write_json(output / "RESULT.json", result)
        progress(output, args.progress_artifact, dict(phase="complete", execution_complete=True,
                 all_four_gates_pass=result["summary"]["all_four_gates_pass"]), engine)
        print(json.dumps(dict(execution_complete=True, total_forward_calls=expected_calls,
                   all_four_gates_pass=result["summary"]["all_four_gates_pass"])), flush=True)
    except BaseException as error:
        write_json(output / "FAILURE.json", dict(at_utc=utc(), error_type=type(error).__name__,
            error=str(error), traceback=traceback.format_exc(), cost=duration(started), sources=sources,
            attempted_calls={} if engine is None else engine.calls,
            completed_calls={} if engine is None else engine.completed))
        raise


if __name__ == "__main__":
    main()
