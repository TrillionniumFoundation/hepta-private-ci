#!/usr/bin/env python3
"""One bounded diagnostic replay of already-seen observations, never training."""
import argparse
from collections import Counter
from fractions import Fraction
import importlib
import json
import math
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import zipfile

# Prevent repository-local bytecode writes before importing the local contract.
sys.dont_write_bytecode = True
import contract
from contract import ARRAYS, DEPENDENCIES, FAMILIES, MODEL_ID, RUNTIME_ID, SOURCE_BASE
from contract import WEIGHT_SHA, check_quota, check_sources, json_bytes, line
from contract import read_bounded, read_panel, require, sha, write_new


def interrupted(signum, frame):
    raise RuntimeError("frozen process deadline reached")


def replay_actor(model, observations, arrays, index, counts, guard, np):
    # The actor API receives only observations and its own complete prior state.
    counts["actor_initial"] += 1
    state = model.initial()
    arrays["log_joint"][index, 0] = state.log_joint
    arrays["joint"][index, 0] = state.joint
    p = model.bank.emission[:, 1, 0].astype(np.float64)
    h = model.bank.transition[:, 1, 0].astype(np.float64)
    redraw = model.regime_prior.astype(np.float64)
    redraw /= redraw.sum()
    rho = float(model.reset[0])
    loss = brier = 0.
    for t, sign in enumerate(observations):
        guard()
        require(state.cursor == t, "original pre-observation cursor")
        counts["actor_forecast"] += 1
        forecast = model.forecast_plus(state)
        require(math.isfinite(forecast) and 0 < forecast < 1, "proper observation forecast")
        arrays["forecast_plus"][index, t] = forecast
        current = arrays["joint"][index, t]
        gamma = (2*p-1)*(1-2*h) if t else 2*p-1
        effective_rho = rho if t else 0.
        w = current.sum(axis=1)
        mean = float((current[:, 0]-current[:, 1]).sum())
        eg = float(np.dot(w, gamma))
        cross = float(np.dot(gamma, current[:, 0]-current[:, 1]))
        covariance = cross-eg*mean
        redraw_gamma = float(np.dot(redraw, gamma))
        gain = (1-effective_rho)*eg+effective_rho*redraw_gamma
        marginal, correlated = gain*mean, (1-effective_rho)*covariance
        predicted = marginal+correlated
        residual = predicted-(2*forecast-1)
        require(abs(residual) <= 1e-12, "pre-frozen decomposition tolerance")
        arrays["decomposition"][index, t] = [
            mean, eg, cross, covariance, redraw_gamma, gain,
            marginal, correlated, predicted, residual,
        ]
        plus = sign == "+"
        loss -= float(np.log(forecast) if plus else np.log1p(-forecast))
        brier += (forecast-int(plus))**2
        counts["actor_step"] += 1
        state, _ = model.step(1 if plus else -1, state)
        require(state.cursor == t+1 and state.model_id == MODEL_ID and
                state.runtime_id == RUNTIME_ID, "one original state transition")
        arrays["log_joint"][index, t+1] = state.log_joint
        arrays["joint"][index, t+1] = state.joint
        counts["actor_outputs"] += 1
        values = model.outputs(state)
        require(values.shape == (2,) and np.isfinite(values).all()
                and np.all(values >= 0) and np.all(values <= 1+1e-12)
                and abs(float(values.sum())-1) <= 1e-12, "latent probability readout")
        arrays["outputs"][index, t] = values
    return state, loss, brier


def replay_oracle(observations, hazard, arrays, index, counts):
    # Known-law diagnostic only: exact scalar posterior, no hidden-path input.
    p, q = Fraction(4, 5), Fraction(1, 2)
    arrays["oracle_posterior_plus"][index, 0] = float(q)
    loss = brier = 0.
    for t, sign in enumerate(observations):
        q_before = hazard+(1-2*hazard)*q if t else q
        forecast = (1-p)+(2*p-1)*q_before
        counts["oracle_forecast"] += 1
        arrays["oracle_forecast_plus"][index, t] = float(forecast)
        plus = sign == "+"
        probability = forecast if plus else 1-forecast
        loss -= math.log(float(probability))
        brier += (float(forecast)-int(plus))**2
        q = q_before*(p if plus else 1-p)/probability
        counts["oracle_update"] += 1
        require(0 < q < 1 and q.numerator.bit_length() <= 1024 and
                q.denominator.bit_length() <= 1024, "bounded exact oracle")
        arrays["oracle_posterior_plus"][index, t+1] = float(q)
    return q, loss, brier


def summarize(episodes):
    result = {}
    for family in FAMILIES:
        selected = [row for row in episodes if row["family"] == family]
        require(len(selected) == 256, "no omitted failed-family episode")
        deltas = []
        for row in selected:
            a, o, old = row["regime"], row["oracle"], row["saved_baselines"]
            deltas.append({
                "terminal_nll_regime_minus_oracle": a["terminal_nll"]-o["terminal_nll"],
                "terminal_brier_regime_minus_oracle": a["terminal_brier"]-o["terminal_brier"],
                "observation_nll_regime_minus_oracle": (a["observation_nll"]-o["observation_nll"])/64,
                "observation_brier_regime_minus_oracle": (a["observation_brier"]-o["observation_brier"])/64,
                "accuracy_regime_minus_oracle": a["correct"]-o["correct"],
                "accuracy_regime_minus_saved_base": a["correct"]-old["base"]["correct"],
                "accuracy_regime_minus_saved_hcsn_fast": a["correct"]-old["hcsn_fast"]["correct"],
                "observation_nll_regime_minus_saved_base":
                    (a["observation_nll"]-old["base"]["observation_nll"])/64,
                "observation_nll_regime_minus_saved_hcsn_fast":
                    (a["observation_nll"]-old["hcsn_fast"]["observation_nll"])/64,
            })
        paired = [{key: (deltas[2*i][key]+deltas[2*i+1][key])/2
                   for key in deltas[0]} for i in range(128)]
        result[family] = {
            "records": 256, "paired_units": 128,
            "descriptive_mean_differences": {
                key: math.fsum(pair[key] for pair in paired)/128 for key in paired[0]},
            "complete_paired_differences": paired,
            "regime_correct": sum(row["regime"]["correct"] for row in selected),
            "oracle_correct": sum(row["oracle"]["correct"] for row in selected),
            "proper_losses_lower_is_better": True,
            "confidence_or_population_claim": False,
        }
    return result


def main():
    started = time.perf_counter()
    cpu_before = resource.getrusage(resource.RUSAGE_SELF)
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.root.resolve(strict=True), args.output.resolve()
    counts, phase, completed_rows = Counter(), "source-admission", 0
    output.mkdir(parents=True, exist_ok=False)
    arrays = {}
    try:
        sys.dont_write_bytecode = True
        protocol_raw = read_bounded(args.protocol, 65536)
        require(sha(protocol_raw) == args.protocol_sha256, "frozen diagnostic protocol bytes")
        protocol = json.loads(protocol_raw)
        require(protocol["schema"] == "hepta.pred-old-panel-diagnostic.protocol.v1",
                "diagnostic protocol schema")
        require(Path(__file__).resolve() == root/SOURCE_BASE/"replay.py" and
                Path(contract.__file__).resolve() == root/SOURCE_BASE/"contract.py",
                "executed source location")
        require(protocol["budgets"]["process_cpu_seconds"] == 180 and
                protocol["budgets"]["main_wall_seconds"] == 240 and
                protocol["budgets"]["total_output_bytes"] == 67108864,
                "frozen process limits")
        before = check_sources(root, protocol)
        resource.setrlimit(resource.RLIMIT_CPU, (180, 181))
        signal.signal(signal.SIGXCPU, interrupted)
        signal.signal(signal.SIGALRM, interrupted)
        signal.signal(signal.SIGTERM, interrupted)
        signal.alarm(max(1, math.ceil(240-(time.perf_counter()-started))))

        def guard():
            require(time.perf_counter()-started <= 240, "frozen main wall budget")

        rows, original_protocol = read_panel(args.archive)
        weight_bytes = read_bounded(args.weights, 2682)
        require(len(weight_bytes) == 2682 and sha(weight_bytes) == WEIGHT_SHA,
                "original artifact bytes")
        (output/"PROTOCOL.json").write_bytes(protocol_raw)
        (output/"ORIGINAL_REGIME.npz").write_bytes(weight_bytes)
        (output/"SELECTED_ORIGINAL_RECORDS.jsonl").write_bytes(b"".join(line(row) for row in rows))
        # Preserve exact runtime source, with explicit empty local import scaffolding.
        package = output/"runtime"/"_hepta_frozen_pred"
        package.mkdir(parents=True)
        (package/"__init__.py").write_bytes(b"")
        for relative in DEPENDENCIES:
            module_directory = package/Path(relative).parent.name
            module_directory.mkdir()
            (module_directory/"__init__.py").write_bytes(b"")
            (module_directory/"model.py").write_bytes((root/relative).read_bytes())
        for name in contract.SCRIPTS:
            (output/name).write_bytes((root/SOURCE_BASE/name).read_bytes())
        require("_hepta_frozen_pred" not in sys.modules, "fresh isolated runtime namespace")
        sys.path.insert(0, str(output/"runtime"))
        phase = "runtime-load"
        import numpy as np
        module = importlib.import_module("_hepta_frozen_pred.regime_belief_20261231.model")
        require(module.RUNTIME_ID == RUNTIME_ID, "original runtime identity")
        counts["candidate_load"] += 1
        model = module.RegimeBelief.loads(weight_bytes)
        require(model.identity == MODEL_ID and model.bank.identity == contract.BASE_ID,
                "unaltered original model identity")
        for name, shape in ARRAYS.items():
            array = np.lib.format.open_memmap(output/(name+".npy"), mode="w+",
                                             dtype="<f8", shape=shape)
            array[:] = np.nan
            require((output/(name+".npy")).stat().st_size-array.nbytes <= 256,
                    "fixed NPY header allowance")
            arrays[name] = array
        write_new(output/"START.json", {
            "schema": "hepta.pred-old-panel-diagnostic.start.v1",
            "protocol_sha256": args.protocol_sha256, "model_id": MODEL_ID,
            "runtime_id": RUNTIME_ID, "python": sys.version.split()[0],
            "numpy": np.__version__, "old_records": 512, "new_samples": 0,
            "provider_calls": 0, "attempt": 1, "source_hashes": before,
        })
        phase, episodes = "old-observation-replay", []
        with (output/"EPISODES.jsonl").open("xb") as stream:
            for index, row in enumerate(rows):
                guard()
                state, loss, brier = replay_actor(
                    model, row["observations"], arrays, index, counts, guard, np)
                hazard = Fraction(1, 8) if row["family"] == FAMILIES[0] else Fraction(1, 4)
                q, oracle_loss, oracle_brier = replay_oracle(
                    row["observations"], hazard, arrays, index, counts)
                target = int(row["label"] == 1)
                values = arrays["outputs"][index, -1]
                score = float(values[0]-values[1])
                require(abs(score-row["scores"]["regime"]) <= 1e-12 and
                        abs(loss-row["prequential_log_loss"]["regime"]) <= 1e-10 and
                        (score > 0) == (row["scores"]["regime"] > 0),
                        "unchanged old terminal decision and observation loss")
                terminal_log_probability = float(np.logaddexp.reduce(
                    state.log_joint[:, 0 if target else 1]))
                episode = {
                    "index": index, "family": row["family"], "pair": row["pair"],
                    "mirror": row["mirror"], "input_sha256": row["input_sha256"],
                    "cursor": state.cursor, "terminal_label": row["label"],
                    "regime": {
                        "observation_nll": loss, "observation_brier": brier,
                        "terminal_nll": -terminal_log_probability,
                        "terminal_brier": (float(values[0])-target)**2,
                        "correct": int((1 if score > 0 else -1) == row["label"]),
                        "score": score,
                    },
                    "oracle": {
                        "observation_nll": oracle_loss, "observation_brier": oracle_brier,
                        "terminal_nll": -math.log(float(q if target else 1-q)),
                        "terminal_brier": (float(q)-target)**2,
                        "correct": int((1 if q > Fraction(1, 2) else -1) == row["label"]),
                    },
                    "oracle_terminal_exact": [str(q.numerator), str(q.denominator)],
                    "saved_baselines": {
                        name: {"score": row["scores"][name],
                               "observation_nll": row["prequential_log_loss"][name],
                               "correct": int((1 if row["scores"][name] > 0 else -1)
                                              == row["label"])}
                        for name in ("base", "hcsn_fast")},
                    "per_step_latent_truth_available": False,
                }
                episodes.append(episode)
                stream.write(line(episode))
                stream.flush()
                completed_rows = index+1
                if completed_rows % 8 == 0:
                    for array in arrays.values():
                        array.flush()
                    check_quota(output)
        for array in arrays.values():
            array.flush()
        phase = "independent-saved-trace-check"
        import verify_saved
        require(Path(verify_saved.__file__).resolve() == root/SOURCE_BASE/"verify_saved.py",
                "independent checker source location")
        verification = verify_saved.verify_saved(output, args.archive, counts)
        counts["saved_probability_reference_steps"] = verification["probability_domain_reference_steps"]
        counts["saved_independent_exact_oracle_updates"] = verification["independent_exact_oracle_updates"]
        require(all(counts[name] == expected for name, expected in protocol["maximum_calls"].items()),
                "all declared direct work counts")
        guard()
        after = check_sources(root, protocol)
        require(after == before and sha(read_bounded(args.weights, 2682)) == WEIGHT_SHA,
                "runtime and weights unchanged")
        write_new(output/"SAVED_TRACE_CHECK.json", verification)
        result = {
            "schema": "hepta.pred-old-panel-diagnostic.result.v1", "accepted": True,
            "scope": "Already-seen two-family diagnosis; not a holdout, treatment or adoption test.",
            "new_samples": 0, "records": 512, "paired_units": 256,
            "original_observation_steps": 32768,
            "actual_entry_calls": {name: counts[name] for name in protocol["maximum_calls"]},
            "entry_counts_include_failed_attempts": True,
            "frozen_source_derived_message_evaluations": 65536,
            "calls_are_api_entries_not_primitive_arithmetic_counts": True,
            "source_before": before, "source_after": after, "model_id": MODEL_ID,
            "protocol_sha256": args.protocol_sha256, "families": summarize(episodes),
            "original_ten_family_gate_changed": False, "production_adoption": False,
            "per_step_latent_scores": None,
            "elapsed_main_through_trace_check_seconds": time.perf_counter()-started,
        }
        write_new(output/"RESULT.json", result)
        check_quota(output)
        phase = "archive-and-readback"
        files = sorted(p for p in output.rglob("*") if p.is_file())
        manifest = {str(p.relative_to(output)): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                    for p in files}
        write_new(output/"ARTIFACT_MANIFEST.json", {"schema": "hepta.pred-diagnostic.manifest.v1",
                                                   "files": manifest})
        files.append(output/"ARTIFACT_MANIFEST.json")
        with zipfile.ZipFile(output/"RAW_DIAGNOSTIC.zip", "x", compression=zipfile.ZIP_STORED) as bundle:
            for path in files:
                entry = zipfile.ZipInfo(str(path.relative_to(output)), (1980, 1, 1, 0, 0, 0))
                bundle.writestr(entry, path.read_bytes())
        with zipfile.ZipFile(output/"RAW_DIAGNOSTIC.zip") as bundle:
            require(len(bundle.namelist()) == len(files), "complete raw archive")
            for path in files:
                require(bundle.read(str(path.relative_to(output))) == path.read_bytes(),
                        "archive full-byte readback")
        guard()
        quota = check_quota(output)
        cpu_after = resource.getrusage(resource.RUSAGE_SELF)
        terminal = {
            "schema": "hepta.pred-old-panel-diagnostic.execution.v1", "exit_code": 0,
            "accepted": True, "completed_rows": completed_rows,
            "elapsed_main_through_archive_readback_seconds": time.perf_counter()-started,
            "cpu_window_user_seconds": cpu_after.ru_utime-cpu_before.ru_utime,
            "cpu_window_system_seconds": cpu_after.ru_stime-cpu_before.ru_stime,
            "time_excludes": "Script parsing/stdlib imports before main and this final receipt/stdout.",
            "raw_zip_sha256": sha((output/"RAW_DIAGNOSTIC.zip").read_bytes()),
            "raw_zip_bytes": (output/"RAW_DIAGNOSTIC.zip").stat().st_size,
            "quota_before_final_receipt": quota, "new_provider_jobs": 0,
        }
        write_new(output/"EXECUTION_TERMINAL.json", terminal)
        check_quota(output)
        guard()
        signal.alarm(0)
        print(json.dumps(terminal, sort_keys=True, allow_nan=False), flush=True)
        return 0
    except BaseException as error:
        signal.alarm(0)
        for array in arrays.values():
            try:
                array.flush()
            except Exception:
                pass
        failure = {
            "schema": "hepta.pred-old-panel-diagnostic.failure.v1", "accepted": False,
            "phase": phase, "completed_rows": completed_rows, "actual_entry_calls": dict(counts),
            "error_type": type(error).__name__, "elapsed_main_seconds": time.perf_counter()-started,
            "partial_artifacts_retained": True, "new_samples": 0, "provider_jobs": 0,
        }
        write_new(output/"FAILURE.json", failure)
        traceback.print_exc()
        print(json.dumps(failure, sort_keys=True, allow_nan=False), flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
