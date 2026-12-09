"""One frozen causal-forecast campaign; no label enters a learner before release."""
import csv
from dataclasses import replace
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

SOURCE = Path(__file__).resolve().parent
MANIFEST = json.loads((SOURCE / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
for name, entry in MANIFEST["files"].items():
    raw = (SOURCE / name).read_bytes()
    assert entry == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
PLAN = json.loads((SOURCE / "PLAN.json").read_text())
assert PLAN["status"] == "FROZEN before first Model import, data RNG draw or campaign"
sys.path.insert(0, str(SOURCE / "vendor"))
import numpy as np
from audit import SourceAudit
from chronology import ChronologyRefusal, EvaluationArchive, ReleaseSchedule
from hmm_task import ORACLE_COST, binary_nll_from_logits, generate, oracle_probabilities
from learners import ARMS, Learner
from records import COST, canonical, full_state, same_state, sha, write_json

ORACLES = ("bayes", "memoryless")
ALL_ARMS = (*ARMS, *ORACLES)
RESULTS = SOURCE / "results"
RESULTS.mkdir(exist_ok=False)
AUDIT = SourceAudit(RESULTS / "source-audit")
REFUSALS, FINAL_CHECKPOINTS, TIMINGS = [], [], []
with (SOURCE / "independent_oracle/all_256_histories.csv").open() as stream:
    ORACLE_TABLE = {row["history"]: Fraction(int(row["posterior_numerator"]), int(row["posterior_denominator"]))
                    for row in csv.DictReader(stream)}
assert len(ORACLE_TABLE) == 256


def timed(category, repeat, arm, episode, operation):
    row = {"category": category, "repeat": repeat, "arm": arm, "episode": episode, "completed": False}
    TIMINGS.append(row)
    wall, cpu = time.perf_counter(), time.process_time()
    record_before = dict(COST)
    auxiliary_before = {name: dict(value) for name, value in AUDIT.aux.items()}
    try:
        result = operation()
        row["completed"] = True
        return result
    finally:
        row.update(wall_s=time.perf_counter()-wall, process_cpu_s=time.process_time()-cpu)
        row["record_cost_delta"] = {key: value-record_before[key] for key, value in COST.items()}
        row["auxiliary_cost_delta"] = {
            name: {field: value[field]-auxiliary_before.get(name, {}).get(field, 0)
                   for field in ("attempted", "input_bytes", "output_bytes")}
            for name, value in AUDIT.aux.items()}


def refuse(repeat, name, code, operation, learners):
    wall, cpu = time.perf_counter(), time.process_time()
    count = AUDIT.attempts()
    before = [canonical(full_state(learner.model, learner.source_sha)) for learner in learners]
    record = {"repeat": repeat, "id": name, "expected": code, "completed": False, "passed": False}
    REFUSALS.append(record)
    try:
        try:
            operation()
        except ChronologyRefusal as error:
            record.update(completed=True, code=str(error))
            assert str(error) == code
        else:
            raise AssertionError("Expected chronology refusal: " + name)
    except BaseException:
        record["error"] = traceback.format_exc()
        raise
    finally:
        record.update(source_calls=AUDIT.attempts()-count,
                      states_unchanged=before == [canonical(full_state(learner.model, learner.source_sha)) for learner in learners],
                      wall_s=time.perf_counter()-wall, process_cpu_s=time.process_time()-cpu)
    assert record["source_calls"] == 0 and record["states_unchanged"]
    record["passed"] = True


def probability_logits(probability):
    assert np.isfinite(probability).all() and ((probability > 0) & (probability < 1)).all()
    return np.stack((np.log1p(-probability), np.log(probability)), axis=1)


def compare_gradient_and_state(learners, episode):
    source = AUDIT.gradient_events[-1]
    assert source["scope"] == learners[0].label + ":update:" + str(episode)
    raw = (learners[1].directory / "updates" / str(episode).zfill(3) / "raw-proposal.json").read_bytes()
    proposal = json.loads(raw)
    maximum = 0.0
    with np.load(AUDIT.directory / source["file"], allow_pickle=False) as actual:
        assert set(actual.files) == set(proposal["gradients"])
        for key in actual.files:
            packed = proposal["gradients"][key]
            candidate = np.frombuffer(bytes.fromhex(packed["hex"]), dtype=packed["dtype"]).reshape(packed["shape"])
            np.testing.assert_allclose(actual[key], candidate, **PLAN["equivalence_tolerance"])
            maximum = max(maximum, float(np.max(np.abs(actual[key]-candidate))))
    return maximum, same_state(learners[0].model, learners[1].model, **PLAN["equivalence_tolerance"])


def run_repeat(spec, directory, progress):
    task = PLAN["task"]
    assert task["length"] == 8 and task["transition_flip"] == "1/8" and task["observation_flip"] == "1/4"
    train = evaluation = None
    try:
        progress["data_rng_attempted"] += 1
        train = timed("control_generate", spec["repeat"], "training", None,
                      lambda: generate(spec["training_seed"], task["training_episodes"], task["length"]))
        progress["data_rng_completed"] += 1
        progress["data_rng_attempted"] += 1
        evaluation = timed("control_generate", spec["repeat"], "evaluation", None,
                           lambda: generate(spec["evaluation_seed"], task["evaluation_episodes"], task["length"]))
        progress["data_rng_completed"] += 1
        config = dict(PLAN["model"], seed=spec["model_seed"])
        learners = []
        for arm in ARMS:
            with AUDIT.scope(str(spec["repeat"]) + ":" + arm + ":construct", "setup"):
                learners.append(timed("learner_construct", spec["repeat"], arm, None,
                                      lambda: Learner(arm, config, PLAN["controls"], directory / arm, AUDIT)))
        for other in learners[1:]:
            assert same_state(learners[0].model, other.model, 0, 0) == 0
        schedule = ReleaseSchedule(spec["repeat"], train, task["label_delay"], ALL_ARMS, directory / "training-chronology")
        archive = EvaluationArchive(evaluation, ALL_ARMS, directory / "evaluation-predictions")
        refuse(spec["repeat"], "evaluation_unsealed", "EVALUATION_PREDICTIONS_UNSEALED", archive.labels_for_scoring, learners)
        released = []
        state_error = prediction_error = gradient_error = 0.0
        for clock in range(task["training_episodes"] + task["label_delay"]):
            timed("control_tick", spec["repeat"], None, clock, lambda: schedule.tick(clock))
            if clock == 0:
                refuse(spec["repeat"], "future_observation", "OBSERVATION_NOT_AVAILABLE", lambda: schedule.observe(1), learners)
                refuse(spec["repeat"], "label_before_due", "LABEL_NOT_DUE", lambda: schedule.release(0), learners)
            if clock == task["label_delay"]:
                refuse(spec["repeat"], "label_before_current_forecasts", "FORECASTS_NOT_COMMITTED", lambda: schedule.release(0), learners)
            if clock < task["training_episodes"]:
                view = timed("control_observe", spec["repeat"], None, clock, lambda: schedule.observe(clock))
                if clock == 0:
                    changed = view.history.copy(); changed[0, 0, 0] *= -1
                    fake = replace(view, history=changed)
                    refuse(spec["repeat"], "forecast_history_modified", "FORECAST_HISTORY",
                           lambda: schedule.commit(ARMS[0], fake, np.zeros((1, 2)), {}, "0"*64), learners)
                predictions = {}
                for learner in learners:
                    logits, state, state_digest = timed("learner_predict_complete", spec["repeat"], learner.arm, clock,
                                                       lambda: learner.predict(view))
                    timed("control_commit", spec["repeat"], learner.arm, clock,
                          lambda: schedule.commit(learner.arm, view, logits, state, state_digest))
                    predictions[learner.arm] = logits
                np.testing.assert_allclose(predictions[ARMS[0]], predictions[ARMS[1]], **PLAN["equivalence_tolerance"])
                prediction_error = max(prediction_error, float(np.max(np.abs(predictions[ARMS[0]]-predictions[ARMS[1]]))))
                oracle = timed("analytic_oracles", spec["repeat"], None, clock,
                               lambda: oracle_probabilities(view.history, ORACLE_TABLE))
                for name, probability in oracle.items():
                    known = {"oracle": name, "q": "1/8", "eta": "1/4", "prior": "1/2"}
                    timed("control_oracle_commit", spec["repeat"], name, clock,
                          lambda: schedule.commit(name, view, probability_logits(probability), known, sha(canonical(known))))
            due = clock - task["label_delay"]
            if due < 0:
                continue
            label = timed("control_release", spec["repeat"], None, due, lambda: schedule.release(due))
            view = schedule.views[due]
            if due == 0:
                changed = view.history.copy(); changed[0, 0, 0] *= -1
                refuse(spec["repeat"], "replay_history_modified", "REPLAY_HISTORY",
                       lambda: schedule.verify_replay(replace(view, history=changed), label), learners)
                refuse(spec["repeat"], "released_label_value_changed", "RELEASED_LABEL_IDENTITY",
                       lambda: schedule.verify_replay(view, replace(label, value=1-label.value)), learners)
                refuse(spec["repeat"], "released_label_tick_changed", "RELEASED_LABEL_IDENTITY",
                       lambda: schedule.verify_replay(view, replace(label, released_tick=label.released_tick-1)), learners)
            for learner in learners:
                replay = timed("control_verify_replay", spec["repeat"], learner.arm, due,
                               lambda: schedule.verify_replay(view, label))
                timed("learner_update_complete", spec["repeat"], learner.arm, due,
                      lambda: learner.update(replay, label, schedule.forecasts[(learner.arm, due)]["sha256"]))
            ge, se = timed("control_equivalence", spec["repeat"], None, due,
                           lambda: compare_gradient_and_state(learners, due))
            state_error, gradient_error = max(state_error, se), max(gradient_error, ge)
            released.append(label.value)
            progress["completed_training_targets"] += 1
        chronology = schedule.finish()
        assert all(learner.model.steps == task["training_episodes"] and not learner.pending for learner in learners)
        ages = [row["gradient_age_in_updates"] for row in learners[2].updates]
        assert ages == [min(index, task["label_delay"]) for index in range(task["training_episodes"])]
        observed = archive.observations()
        eval_logits = {}
        for learner in learners:
            logits, state = timed("learner_evaluation_complete", spec["repeat"], learner.arm, None,
                                  lambda: learner.predict_evaluation(observed))
            timed("control_evaluation_commit", spec["repeat"], learner.arm, None,
                  lambda: archive.commit(learner.arm, logits, state))
            eval_logits[learner.arm] = logits
        oracle = timed("analytic_oracles", spec["repeat"], None, "evaluation",
                       lambda: oracle_probabilities(observed, ORACLE_TABLE))
        for name, probability in oracle.items():
            logits = probability_logits(probability)
            timed("control_evaluation_commit", spec["repeat"], name, None,
                  lambda: archive.commit(name, logits, {"oracle": name, "q": "1/8", "eta": "1/4", "prior": "1/2"}))
            eval_logits[name] = logits
        targets = timed("control_evaluation_release", spec["repeat"], None, None, archive.labels_for_scoring)
        np.testing.assert_allclose(eval_logits[ARMS[0]], eval_logits[ARMS[1]], **PLAN["equivalence_tolerance"])
        prediction_error = max(prediction_error, float(np.max(np.abs(eval_logits[ARMS[0]]-eval_logits[ARMS[1]]))))
        training_targets = np.array(released, dtype=np.int64)
        assert np.array_equal(training_targets, train["target"])
        scores, arrays = {}, {}
        for arm in ALL_ARMS:
            training_logits = np.concatenate([schedule.forecasts[(arm, episode)]["logits"] for episode in range(len(training_targets))])
            prequential = binary_nll_from_logits(training_logits, training_targets)
            heldout = binary_nll_from_logits(eval_logits[arm], targets)
            assert np.isfinite(prequential).all() and np.isfinite(heldout).all()
            if arm in ARMS:
                learner = learners[ARMS.index(arm)]
                for name, logits, values, expected in (("prequential", training_logits, training_targets, prequential),
                                                       ("evaluation", eval_logits[arm], targets, heldout)):
                    loss = timed("learner_score_complete", spec["repeat"], arm, name,
                                 lambda: learner.score_archived_logits(name, logits, values))
                    np.testing.assert_allclose(loss, expected.mean(), **PLAN["equivalence_tolerance"])
            arrays[arm + "_prequential_nll"], arrays[arm + "_evaluation_nll"] = prequential, heldout
            arrays[arm + "_evaluation_logits"] = eval_logits[arm]
            scores[arm] = {"prequential_mean_nll": float(prequential.mean()), "evaluation_mean_nll": float(heldout.mean())}
        for arm in ARMS:
            delta = arrays[arm + "_evaluation_nll"] - arrays["memoryless_evaluation_nll"]
            scores[arm]["paired_minus_memoryless_mean"] = float(delta.mean())
            scores[arm]["conditional_pair_sample_se"] = float(delta.std(ddof=1) / np.sqrt(len(delta)))
            paired = arrays[arm + "_evaluation_nll"] - arrays["bptt_replay_evaluation_nll"]
            scores[arm]["paired_minus_bptt_mean"] = float(paired.mean())
        arrays["training_targets"], arrays["evaluation_targets"] = training_targets, targets
        with (directory / "scores.npz").open("xb") as stream:
            np.savez_compressed(stream, **arrays)
        for learner in learners:
            state = full_state(learner.model, learner.source_sha)
            final = {"repeat": spec["repeat"], "arm": learner.arm,
                     "path": str(learner.last_checkpoint.relative_to(RESULTS)),
                     "checkpoint_sha256": sha(learner.last_checkpoint.read_bytes()),
                     "state": state, "state_sha256": sha(canonical(state))}
            if learner.arm != "bptt_replay":
                final["transition_digest"] = learner.updates[-1]["current_transition_after"]
            FINAL_CHECKPOINTS.append(final)
        train_histories = {tuple(row[:, 0]) for row in train["observed"]}
        collisions = sum(tuple(row[:, 0]) in train_histories for row in evaluation["observed"])
        return {"chronology": chronology, "stale_gradient_ages": ages, "max_equivalence_state_error": state_error,
                "max_equivalence_gradient_error": gradient_error, "evaluation_histories_seen_in_training": collisions,
                "max_equivalence_logit_error": prediction_error, "scores": scores,
                "learning_advantage_inference": None,
                "statistical_scope": "One synthetic family, two training repetitions; prequential samples adapt and are not iid. Evaluation SE is conditional on that fitted model, not across training runs.",
                "future_target_differs_from_last_hidden_count": int(np.count_nonzero(train["target"] != train["latent"][:, -2]))}
    finally:
        # Label-containing controls become files only after learner work has stopped, including on failure.
        controls = {}
        for name, data in (("training", train), ("evaluation", evaluation)):
            if data is not None:
                controls.update({name + "_" + key: value for key, value in data.items()})
        with (directory / "control-data.npz").open("xb") as stream:
            np.savez_compressed(stream, **controls)


def main():
    started = time.perf_counter()
    report = {"schema": "hepta.hmm-delayed-forecast.results.v1", "attempted_repetitions": 0,
              "completed_repetitions": 0, "passed_repetitions": 0, "repetitions": [],
              "data_rng_attempted": 0, "data_rng_completed": 0, "completed_training_targets": 0,
              "plan_sha256": hashlib.sha256((SOURCE / "PLAN.json").read_bytes()).hexdigest()}
    AUDIT.start()
    try:
        for spec in PLAN["repetitions"]:
            directory = RESULTS / ("repeat-" + str(spec["repeat"])); directory.mkdir()
            row = {"repeat": spec["repeat"], "completed": False, "passed": False}
            report["attempted_repetitions"] += 1; report["repetitions"].append(row)
            try:
                row["result"] = run_repeat(spec, directory, report)
                row.update(completed=True, passed=True)
                report["passed_repetitions"] += 1
            except BaseException:
                row.update(completed=True, error=traceback.format_exc())
                break
            finally:
                report["completed_repetitions"] += 1
                write_json(directory / "repeat.json", row)
    finally:
        AUDIT.stop()
    audit = AUDIT.finish()
    write_json(RESULTS / "refusals.json", REFUSALS)
    write_json(RESULTS / "final-checkpoints.json", FINAL_CHECKPOINTS)
    write_json(RESULTS / "timings.json", TIMINGS)
    report.update(cold_attempted=False, cold_completed=False)
    try:
        assert report["passed_repetitions"] == 2
        report["cold_attempted"] = True
        command = [sys.executable, str(SOURCE / "cold_readback.py"), str(RESULTS)]
        report["cold_command"] = command
        cold_started = time.perf_counter()
        cold_usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        try:
            cold = subprocess.run(command, capture_output=True, cwd=SOURCE, timeout=PLAN["cold_timeout_s"])
            report["cold_completed"] = True
        except subprocess.TimeoutExpired as error:
            (RESULTS / "cold.stdout").write_bytes(error.stdout or b"")
            (RESULTS / "cold.stderr").write_bytes(error.stderr or b"")
            raise
        finally:
            cold_usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
            report.update(cold_subprocess_wall_s=time.perf_counter()-cold_started,
                          cold_subprocess_user_s=cold_usage_after.ru_utime-cold_usage_before.ru_utime,
                          cold_subprocess_system_s=cold_usage_after.ru_stime-cold_usage_before.ru_stime)
        (RESULTS / "cold.stdout").write_bytes(cold.stdout); (RESULTS / "cold.stderr").write_bytes(cold.stderr)
        report["cold_returncode"] = cold.returncode
        assert cold.returncode == 0
        recovered = json.loads((RESULTS / "cold-report.json").read_text())
        assert recovered["passed"]
        totals = {key: {field: value[field] + recovered["audit"]["source_calls"][key][field] for field in value}
                  for key, value in audit["source_calls"].items()}
        for key, expected in PLAN["budget"]["source_calls"].items():
            assert totals[key]["attempted"] == totals[key]["returned"] == expected
            assert totals[key]["exceptions"] == 0
        assert not audit["source_exceptions"] and not recovered["audit"]["source_exceptions"]
        assert len(AUDIT.transitions) == 192 and all(row["completed"] and row["after"]-row["before"] == 1 for row in AUDIT.transitions)
        assert len(REFUSALS) == 16 and all(row["passed"] and row["completed"] and row["source_calls"] == 0 and row["states_unchanged"] for row in REFUSALS)
        assert sorted((row["repeat"], row["id"], row["code"]) for row in REFUSALS) == sorted(
            (spec["repeat"], name, code) for spec in PLAN["repetitions"] for name, code in PLAN["refusal_cases"].items())
        assert report["data_rng_attempted"] == report["data_rng_completed"] == 4
        assert ORACLE_COST == PLAN["budget"]["oracle_calls"]
        for name, expected in PLAN["budget"]["auxiliary_exact_calls"].items():
            main_value = audit["auxiliary_calls"].get(name, {})
            cold_value = recovered["audit"]["auxiliary_calls"].get(name, {})
            assert main_value.get("attempted", 0) + cold_value.get("attempted", 0) == expected
            assert main_value.get("returned", 0) + cold_value.get("returned", 0) == expected
            assert main_value.get("exceptions", 0) + cold_value.get("exceptions", 0) == 0
        assert sum(row["state_rows_processed"] for row in audit["scopes"]) == PLAN["budget"]["state_rows_processed"]
        assert sum(row["head_rows_processed"] for row in audit["scopes"]) == PLAN["budget"]["head_rows_processed"]
        report.update(source_calls_total=totals, all_checks_passed=True)
    except BaseException:
        report.update(all_checks_passed=False, acceptance_error=traceback.format_exc())
    report.update(observed_physical_steps=sum(row.get("after", row["before"])-row["before"] for row in AUDIT.transitions),
                  oracle_cost=dict(ORACLE_COST), record_cost=dict(COST), wall_s=time.perf_counter()-started,
                  environment={"python": sys.version, "numpy": np.__version__},
                  resource_usage={"main_user_s": resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                                  "main_system_s": resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                                  "main_maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                                  "cold_user_s": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime,
                                  "cold_system_s": resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime})
    write_json(RESULTS / "report.json", report)
    manifest = {str(path.relative_to(RESULTS)): {"bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                for path in sorted(RESULTS.rglob("*")) if path.is_file()}
    write_json(RESULTS / "ARTIFACT_MANIFEST.json", manifest)
    print(json.dumps(report, indent=2))
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
