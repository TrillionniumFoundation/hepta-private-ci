"""Fresh-split mode exposure; no modification of frozen v2 artifacts."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import platform
import resource
import sys
import traceback
import numpy as np
from ..run import ROOT, sha, write_json, clock, duration, utc, source_manifest as prior_sources
from ..task import losses
from .features import ModeEngine, all_features, fit, policy, select_hidden
from .statistics import summarize

HERE = Path(__file__).resolve().parent
PROTOCOL = json.loads((HERE / "PROTOCOL.json").read_text())


def sources():
    result = prior_sources()
    for name in ("PROTOCOL.json", "features.py", "statistics.py", "run.py"):
        path = HERE / name
        result[str(path.relative_to(ROOT))] = sha(path)
    return result


def evaluate(prediction, target):
    outputs = policy(prediction, PROTOCOL["action_penalty"])
    mse, cost, regret = losses(prediction, outputs["action"], target, PROTOCOL["action_penalty"])
    outputs.update(mse=mse, action_cost=cost, hindsight_regret=regret)
    metrics = {name: float(outputs[name].mean()) for name in ("mse", "action_cost", "hindsight_regret")}
    metrics.update(nonzero_action_fraction=float(np.mean(outputs["action"] != 0)),
        maximum_bounded_score=float(outputs["score_max_abs"].max()),
        bounded_argmax_mismatches=int(np.sum(outputs["action"] != outputs["raw_action"])),
        q24_action_mismatches=int(np.sum(outputs["action"] != outputs["q24_action"])))
    return metrics, outputs


def profile_identity(engine, arm, indices, weights, source_hashes):
    metadata = dict(schema="hepta.research.leased-mode71.v1", arm=arm, selected_hidden=indices,
        core_id=engine.stem.core_id, runtime_id=engine.stem.runtime, rates=engine.stem.rates.tolist(),
        mode_weights=engine.stem.memory_weights.tolist(), sources=source_hashes,
        action_contract="three-valid-actions;common-positive-bounded-f64;no-fourth-row")
    return hashlib.sha256(json.dumps(metadata, sort_keys=True).encode() + weights.tobytes()).hexdigest()


def progress(output, artifact, engine, **fields):
    value = dict(fields, at_utc=utc(), attempted_calls=engine.calls, completed_calls=engine.completed,
                 feature_seconds=engine.seconds, linear_feature_events=engine.linear_events)
    write_json(output / "PROGRESS.json", value, exclusive=False)
    if artifact:
        write_json(artifact, value, exclusive=False)
    print(json.dumps({key: value[key] for key in ("phase", "replica", "split", "at_utc") if key in value}), flush=True)


def mechanical(engine):
    x = np.zeros((16, 32)); x[:, 1] = .8 * np.sin(np.arange(16) * .4); x[:, 3] = 1
    dt = np.resize([.5, 1., 1.5], 16); changed = x.copy(); changed[8:, 1] *= -1
    original, _ = engine.extract(x, dt, list(range(16)), "mechanical_original")
    altered, _ = engine.extract(changed, dt, list(range(16)), "mechanical_future_tail")
    if any(not np.array_equal(original[k][:8], altered[k][:8]) for k in original):
        raise AssertionError("future leak")
    indices, _ = select_hidden(original["stem_full"][:, :64])
    values = all_features(dict(features=original), indices)
    raw = values["mode_raw"][:, :60].reshape(-1, 4, 15)
    diff = values["mode_diff"][:, :60].reshape(-1, 4, 15)
    reconstructed = np.concatenate((diff[:, :, :1], diff[:, :, :1] + 2 * np.cumsum(diff[:, :, 1:], axis=2)), axis=2)
    error = float(np.max(np.abs(raw - reconstructed)))
    if error > 1e-14 or len(set(indices)) != 8:
        raise AssertionError("named basis or selected hidden mismatch")
    positive = np.zeros((8, 32)); positive[:, 3] = 1; positive[0, 1] = .8
    negative = positive.copy(); negative[0, 1] = -.8
    first, _ = engine.extract(positive, np.ones(8), [7], "mechanical_positive")
    second, _ = engine.extract(negative, np.ones(8), [7], "mechanical_negative")
    if any(not np.array_equal(first[k], second[k]) for k in ("stem_zero:bank", "stem_frozen:bank")):
        raise AssertionError("stateless bank carries history")
    control = policy(np.array([-1e30, -.6, 0., .6, 1e30]))
    if not np.array_equal(control["action"], control["raw_action"]):
        raise AssertionError("bounded action policy changed manual argmax")
    return dict(future_prefix_equal=True, stateless_history_removed=True,
        raw_difference_reconstruction_max_error=error, hidden_indices=indices,
        named_feature_width=71, bounded_three_action_contract=True, task_seed_runs=0)


def train(engine, output, artifact, frozen_sources):
    heads, records = {}, []
    for replica in range(8):
        started = clock()
        progress(output, artifact, engine, phase="train_validation_started", replica=replica, test_generated=False)
        training = engine.collect(PROTOCOL, replica, "train", 64)
        validation = engine.collect(PROTOCOL, replica, "validation", 32)
        transform_start = clock()
        indices, residuals = select_hidden(training["features"]["stem_full"][:, :64])
        train_features, val_features = all_features(training, indices), all_features(validation, indices)
        record = dict(replica=replica, selected_hidden=indices, selection_residual_norms=residuals,
            transform_cost=duration(transform_start), arms={}, test_generated=False,
            train_input_identity_sha256=hashlib.sha256(json.dumps(training["identities"], sort_keys=True).encode()).hexdigest(),
            validation_input_identity_sha256=hashlib.sha256(json.dumps(validation["identities"], sort_keys=True).encode()).hexdigest())
        for arm in PROTOCOL["arms"]:
            candidates, diagnostics, fit_cost = fit(train_features[arm], training["targets"], PROTOCOL["ridge"])
            rows = []
            for lam, weights, diagnostic in zip(PROTOCOL["ridge"], candidates, diagnostics):
                metrics, _ = evaluate(val_features[arm] @ weights.astype(float), validation["targets"])
                rows.append(dict(ridge=lam, metrics=metrics, diagnostic=diagnostic,
                    head_sha256=hashlib.sha256(weights.tobytes()).hexdigest()))
            selected = min(range(8), key=lambda i: rows[i]["metrics"]["mse"])
            weights = candidates[selected]
            heads[f"r{replica}__{arm}"] = weights
            record["arms"][arm] = dict(selected_index=selected, selected=rows[selected], all_candidates=rows,
                fit=fit_cost, profile_identity=profile_identity(engine, arm, indices, weights, frozen_sources))
        record["selected_stateless"] = {
            family: min((zero, frozen), key=lambda key: record["arms"][key]["selected"]["metrics"]["mse"])
            for family, zero, frozen in (("stem", "stem_zero", "stem_frozen"),
                ("mode_raw", "mode_raw_zero", "mode_raw_frozen"),
                ("mode_diff", "mode_diff_zero", "mode_diff_frozen"))}
        record["cost"] = duration(started)
        records.append(record)
        write_json(output / f"TRAIN_VALIDATION_r{replica}.json", record)
        progress(output, artifact, engine, phase="train_validation_complete", replica=replica, test_generated=False)
    np.savez(output / "FROZEN_HEADS.npz", **heads)
    selection = dict(schema="hepta.leased-mode-exposure.selection.v3", frozen_at_utc=utc(),
        test_generated=False, sources=frozen_sources, records=records,
        heads_sha256=sha(output / "FROZEN_HEADS.npz"), runtime_id=engine.stem.runtime, core_id=engine.stem.core_id,
        complete_legacy_probe_model_id=engine.stem.identity, scope="New mode readout is not legacy28-row weights")
    write_json(output / "FROZEN_SELECTION.json", selection)
    with np.load(output / "FROZEN_HEADS.npz", allow_pickle=False) as archive:
        frozen = {key: np.frombuffer(archive[key].astype("<f4").tobytes(), dtype="<f4") for key in archive.files}
    for record in records:
        for arm in PROTOCOL["arms"]:
            weights = frozen[f"r{record['replica']}__{arm}"]
            if weights.flags.writeable or profile_identity(engine, arm, record["selected_hidden"], weights, frozen_sources) != record["arms"][arm]["profile_identity"]:
                raise AssertionError("restored frozen profile identity mismatch")
    if sources() != frozen_sources or sha(output / "FROZEN_HEADS.npz") != selection["heads_sha256"]:
        raise AssertionError("source or heads changed before holdout")
    return frozen, selection


def predictions(features, data, heads, selected):
    result = {arm: features[arm] @ heads[arm].astype(float) for arm in PROTOCOL["arms"]}
    for family, root in (("stem", "stem_full"), ("mode_raw", "mode_raw"), ("mode_diff", "mode_diff")):
        for suffix in ("zero", "frozen", "swapped"):
            result[family + "_fixed_head_" + suffix] = features[family + "_" + suffix] @ heads[root].astype(float)
        result["selected_" + family + "_stateless"] = result[selected[family]]
    for name, key in (("known_process_kalman", "kalman"), ("hidden_state_oracle", "hidden"), ("last_observation", "last")):
        result[name] = data[key]
    result["zero_prior"] = np.zeros_like(data["targets"])
    return result


def holdout(engine, output, artifact, heads, selection):
    records, started = [], clock()
    binding = sha(output / "FROZEN_SELECTION.json")
    write_json(output / "HOLDOUT_START.json", dict(at_utc=utc(), frozen_selection_sha256=binding, completed_training_replicas=8))
    with gzip.open(output / "EPISODES.jsonl.gz", "wt", encoding="utf-8") as raw:
        for replica in range(8):
            chosen = selection["records"][replica]
            replica_heads = {arm: heads[f"r{replica}__{arm}"] for arm in PROTOCOL["arms"]}
            for split in ("test_id", "test_shift"):
                panel_start = clock()
                progress(output, artifact, engine, phase="holdout_started", replica=replica, split=split,
                         frozen_selection_sha256=binding, test_generated=True)
                data = engine.collect(PROTOCOL, replica, split, 128, swapped=True)
                transform_start = clock()
                features = all_features(data, chosen["selected_hidden"])
                estimates = predictions(features, data, replica_heads, chosen["selected_stateless"])
                methods, arrays = {}, {}
                for name, estimate in estimates.items():
                    methods[name], arrays[name] = evaluate(estimate, data["targets"])
                transform_cost = duration(transform_start)
                for i, identity in enumerate(data["identities"]):
                    row = dict(identity, target=float(data["targets"][i]), methods={})
                    for name, values in arrays.items():
                        row["methods"][name] = {key: int(value[i]) if key.endswith("action") else float(value[i])
                            for key, value in values.items()}
                    raw.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
                raw.flush()
                record = dict(replica=replica, split=split, count=128, methods=methods,
                    selected_hidden=chosen["selected_hidden"], selected_stateless=chosen["selected_stateless"],
                    transform_readout_cost=transform_cost, cost=duration(panel_start), frozen_selection_sha256=binding)
                records.append(record)
                write_json(output / f"HOLDOUT_r{replica}_{split}.json", record)
                progress(output, artifact, engine, phase="holdout_complete", replica=replica, split=split, test_generated=True)
    if sha(output / "FROZEN_SELECTION.json") != binding or sha(output / "FROZEN_HEADS.npz") != selection["heads_sha256"]:
        raise AssertionError("frozen profiles changed during holdout")
    return records, duration(started)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--mechanical", action="store_true")
    parser.add_argument("--progress-artifact")
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started, frozen_sources = clock(), sources()
    write_json(output / "SOURCE_FREEZE.json", dict(at_utc=utc(), sources=frozen_sources, task_seed_runs=0))
    engine = None
    try:
        engine = ModeEngine()
        identity = dict(core_id=engine.stem.core_id, legacy_probe_model_id=engine.stem.identity,
            runtime_id=engine.stem.runtime, numpy=np.__version__, python=sys.version, platform=platform.platform(),
            core_F32_slots=sum(v.size for v in engine.stem.core.values()), continuous_F64_state_slots=316,
            mode_rates=engine.stem.rates.tolist(), mode_weights=engine.stem.memory_weights.tolist(),
            readout_contract="new named71 state consumer and bounded3 action;not legacy Rust28-row")
        write_json(output / "RUNTIME.json", identity)
        if args.mechanical:
            write_json(output / "MECHANICAL.json", dict(checks=mechanical(engine), sources=frozen_sources,
                identity=identity, cost=duration(started), attempted_calls=engine.calls,
                completed_calls=engine.completed, task_seed_runs=0))
            print(json.dumps(dict(mechanical_passed=True, calls=sum(engine.calls.values()))))
            return
        train_start = clock()
        heads, selection = train(engine, output, args.progress_artifact, frozen_sources)
        train_cost = duration(train_start)
        records, test_cost = holdout(engine, output, args.progress_artifact, heads, selection)
        if sources() != frozen_sources or engine.calls != engine.completed or sum(engine.calls.values()) != 407552:
            raise AssertionError("source/call accounting changed")
        result = dict(schema="hepta.leased-mode-exposure.result.v3", execution_complete=True, completed_at_utc=utc(),
            sources=frozen_sources, identity=identity, summary=summarize(records), holdout_records=records,
            frozen_selection_sha256=sha(output / "FROZEN_SELECTION.json"), frozen_heads_sha256=sha(output / "FROZEN_HEADS.npz"),
            episodes_sha256=sha(output / "EPISODES.jsonl.gz"),
            cost=dict(total=duration(started), training_validation=train_cost, holdout=test_cost,
                attempted_calls=engine.calls, completed_calls=engine.completed, feature_seconds=engine.seconds,
                total_forward_calls=sum(engine.calls.values()), linear_feature_events=engine.linear_events,
                svd_calls=104, ridge_candidates=832, candidate_validation_rows=26624,
                unique_training_episodes=512, training_labels=2560, validation_episodes=256, test_episodes=2048,
                peak_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, gradient_steps=0, native_calls=0),
            budget=dict(F32_head_slots_per_arm=71, active_free_directions_upper_bound=69,
                complete_source_state_scalars=316, exposed_mode_scalars=60, selected_hidden_count=8,
                interpretation="Actual numerical rank in training records;not equal compute or guaranteed independent knowledge"),
            scope=PROTOCOL["scope"], limitations=[
                "Fresh episodes from the same two task distributions,not new task families.",
                "Raw/diff share real linear span but use different named standardized ridge metrics.",
                "Mode exposure discards56 original hidden coordinates;no representation dominance proof.",
                "New state consumer is not the legacy Rust readout despite equal column count.",
                "Bounded3 scores alone do not qualify production ingress,PRED ports,owner adoption or RSI.",
                "Q24 action mismatch is diagnostic;primary action uses bounded F64 scores.",
                "Fixed-head interventions are diagnostic;retrained ablations and all baselines retained."])
        write_json(output / "RESULT.json", result)
        progress(output, args.progress_artifact, engine, phase="complete", execution_complete=True,
                 gates_passed=result["summary"]["gates_passed"])
        print(json.dumps(dict(execution_complete=True, calls=407552, gates_passed=result["summary"]["gates_passed"])))
    except BaseException as error:
        write_json(output / "FAILURE.json", dict(at_utc=utc(), error_type=type(error).__name__, error=str(error),
            traceback=traceback.format_exc(), cost=duration(started), sources=frozen_sources,
            attempted_calls={} if engine is None else engine.calls, completed_calls={} if engine is None else engine.completed))
        raise


if __name__ == "__main__":
    main()
