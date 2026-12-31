"""Fixed new-seed panel. Forecasts are committed before current observations."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

import numpy as np

from .model import ARTIFACTS, ARTIFACT_COMMIT, ARTIFACT_SHA256, ClockOrgan

ROOT = Path(__file__).resolve().parent
PAIRS, SEED_BASE, DIAGNOSTIC_TOLERANCE = 16, 881000, 1e-10


def sha(data):
    return hashlib.sha256(data).hexdigest()


def array_hash(value):
    a = np.ascontiguousarray(value, dtype="<f8")
    return sha(json.dumps(dict(shape=list(a.shape), dtype="<f8"), sort_keys=True).encode()+a.tobytes())


def canonical_hash(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def write_json(path, value):
    with Path(path).open("x") as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def sources():
    paths = [ROOT/name for name in ("model.py", "qualify.py", "PROTOCOL_ZH.md", "MATHEMATICS_ZH.md")]
    paths += [ROOT.parent/"leased_stem_20261230"/name
              for name in ("model.py", "hia_kernel.py", "affine_step.hepta")]
    paths += [ROOT.parent/"direct_stem_20261227/upstream/config.py", ROOT.parent/"theta_memory_20261229/memory.py"]
    paths += [ARTIFACTS/("evidence_"+name+".npz") for name in ARTIFACT_SHA256]
    return {str(path.relative_to(ROOT.parents[2])): sha(path.read_bytes()) for path in paths}


def scenarios():
    rows = [dict(kind="stationary", p=p, hazard=h, n=n)
            for p, h, n in itertools.product((.65, .8, .95), (0., .03125, .125), (32, 96))]
    for kind in ("forced_switch", "hazard_shift", "reliability_shift"):
        for n in (32, 96):
            rows.append(dict(kind=kind, n=n, p=.95 if kind == "reliability_shift" else .8,
                             hazard=.03125 if kind == "reliability_shift" else 0.))
    return [dict(row, index=index, name=f"s{index:02d}") for index, row in enumerate(rows)]


def episode_pair(spec, pair):
    n, seed = spec["n"], SEED_BASE+1000*spec["index"]+pair
    rng = np.random.Generator(np.random.PCG64(seed))
    flips, correctness = rng.random(n), rng.random(n)
    nuisance = rng.uniform(-1., 1., (n, 31))
    truth, p, h = np.ones(n, dtype=np.int8), np.full(n, spec["p"]), np.full(n, spec["hazard"])
    if spec["kind"] == "hazard_shift":
        h[n//2:] = .25
    if spec["kind"] == "reliability_shift":
        p[n//2:] = .6
    for t in range(1, n):
        flip = (t == 3*n//4) if spec["kind"] == "forced_switch" else flips[t] < h[t]
        truth[t] = -truth[t-1] if flip else truth[t-1]
    signs = np.where(correctness < p, 1, -1)
    for mirror in (1, -1):
        latent, observations = truth*mirror, truth*mirror*signs
        inputs = np.zeros((n+1, 32), dtype="<f8")
        inputs[:n, 0], inputs[:n, 1:] = observations, nuisance
        yield dict(seed=seed, pair=pair, mirror=mirror, inputs=inputs,
                   observations=observations, truth=latent, nuisance_hash=array_hash(nuisance))


def prediction(score):
    return 1 if score > 0 else -1


def consume(inputs):
    """Only numeric inputs reach the organ. Latent labels/scenarios stay outside."""
    if np.iscomplexobj(inputs):
        raise ValueError("real numeric inputs required before F64 conversion")
    inputs = np.asarray(inputs, dtype=np.float64)
    if inputs.ndim != 2 or inputs.shape[1] != 32 or len(inputs) < 2 or np.any(inputs[-1] != 0):
        raise ValueError("N observations followed by an all-zero numeric32 query required")
    organ, transcript, losses, next_correct = ClockOrgan(), [], Counter(), Counter()
    brier, bins = Counter(), {}
    for index, x in enumerate(inputs[:-1]):
        forecast = organ.predict()
        if forecast["index"] != index or any(v != index for v in forecast["core_cursors_before"].values()):
            raise AssertionError("forecast must use the previous event frontier")
        observed = organ.observe(x)
        for name, loss in observed["losses"].items():
            losses[name] += loss
            next_correct[name] += int(prediction(forecast["probabilities"][name]-.5) == observed["observation"])
            p, y = forecast["probabilities"][name], (observed["observation"]+1)/2
            brier[name] += (p-y)**2
            slots = bins.setdefault(name, [dict(count=0, sum_probability=0., sum_outcome=0.) for _ in range(10)])
            slot = slots[min(9, int(10*p))]
            slot["count"] += 1
            slot["sum_probability"] += p
            slot["sum_outcome"] += y
        transcript.append(dict(forecast=forecast, observed=observed))
    terminal = organ.terminal_query()
    n = len(inputs)-1
    for name, state in organ.states.items():
        if state.core_id != organ.cells[name].core_id or state.cursor != n+1 or state.physical_time != n+1:
            raise AssertionError("independent core identity/clock frontier changed")
    regrets, residuals = {}, {}
    for prefix in ("hcsn", "ewma"):
        expert = np.array([losses[prefix+"_fast"], losses[prefix+"_slow"], losses["uniform"]])
        regrets[prefix] = losses[prefix+"_mix"]-float(np.min(expert))
        residuals[prefix] = losses[prefix+"_mix"]-(math.log(3)-float(np.logaddexp.reduce(-expert)))
    expert = np.asarray(terminal["bayes_component_losses"])
    regrets["unknown_bayes"] = losses["unknown_bayes"]-float(np.min(expert))
    residuals["unknown_bayes"] = losses["unknown_bayes"]-(math.log(12)-float(np.logaddexp.reduce(-expert)))
    checks = dict(query_does_not_learn=terminal["gate_weights_unchanged_by_query"],
        mixture_identity_matches=all(abs(v) <= DIAGNOSTIC_TOLERANCE for v in residuals.values()),
        finite_regret_checks=all(-DIAGNOSTIC_TOLERANCE <= value <= math.log(12 if name == "unknown_bayes" else 3)+DIAGNOSTIC_TOLERANCE
                                for name, value in regrets.items()))
    return dict(observations=n, input_hash=array_hash(inputs), transcript=transcript,
                losses=dict(losses), next_observation_correct=dict(next_correct), terminal=terminal,
                brier_sum=dict(brier), calibration_bins=bins,
                regret=regrets, mixture_identity_residual=residuals, checks=checks,
                models={name: dict(model_id=cell.identity, core_id=cell.core_id, runtime_id=cell.runtime)
                        for name, cell in organ.cells.items()})


def cold_consume(input_path, output_path):
    frozen = sources()
    result = consume(np.load(input_path, allow_pickle=False))
    if frozen != sources():
        raise RuntimeError("source/artifact changed during cold consumption")
    write_json(output_path, dict(result=result, source_sha256=frozen, result_sha256=canonical_hash(result)))
    print(json.dumps(dict(output=str(output_path), observations=result["observations"],
                          actual_forward_calls=result["terminal"]["actual_forward_calls"])))


def cold_check(directory, inputs, expected):
    input_path, receipt_path = directory/"COLD_INPUTS.npy", directory/"COLD_CONSUMER.json"
    with input_path.open("xb") as f:
        np.save(f, inputs, allow_pickle=False)
    command = [sys.executable, "-m", __package__+".qualify", "--cold-inputs", str(input_path),
               "--cold-output", str(receipt_path)]
    process = subprocess.run(command, capture_output=True, text=True, timeout=120)
    if process.returncode != 0:
        raise RuntimeError("cold consumer failed: "+process.stderr[-3000:])
    receipt = json.loads(receipt_path.read_text())
    return dict(exit_code=process.returncode, stdout=process.stdout, stderr=process.stderr,
        receipt_file=receipt_path.name, receipt_sha256=sha(receipt_path.read_bytes()),
        input_file=input_path.name, input_sha256=sha(input_path.read_bytes()),
        expected_result_sha256=canonical_hash(expected), actual_result_sha256=receipt["result_sha256"],
        all_numeric_records_match=canonical_hash(expected) == receipt["result_sha256"],
        observations=receipt["result"]["observations"],
        actual_forward_calls=receipt["result"]["terminal"]["actual_forward_calls"])


def aggregate(tables, groups, result, target):
    for group in groups:
        table = tables.setdefault(group, {})
        for name, loss in result["losses"].items():
            row = table.setdefault(name, Counter())
            score = result["terminal"]["scores"][name]
            row["episodes"] += 1
            row["observed_events"] += result["observations"]
            row["sum_log_loss"] += loss
            row["sum_brier"] += result["brier_sum"][name]
            bins = row.setdefault("calibration_bins", [dict(count=0, sum_probability=0., sum_outcome=0.) for _ in range(10)])
            for dst, src in zip(bins, result["calibration_bins"][name]):
                for field in dst:
                    dst[field] += src[field]
            row["next_observation_correct"] += result["next_observation_correct"][name]
            row["terminal_correct"] += int(prediction(score) == target)
            row["terminal_zero_scores"] += int(score == 0)


def run(directory, protocol_commit):
    if not re.fullmatch(r"[0-9a-f]{40}", protocol_commit):
        raise ValueError("a published 40-hex preregistration commit is required")
    started, frozen = time.perf_counter(), sources()
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    specs, tables, pair_results, files, changes = scenarios(), {}, [], [], {}
    episode_count, observed_count, forward_calls, all_checks = 0, 0, 0, True
    cold_inputs, cold_expected, dataset_hash = None, None, hashlib.sha256()
    max_regret, max_identity_residual = {}, {}
    for spec in specs:
        path = directory/("EPISODES_"+spec["name"]+".jsonl")
        lines = 0
        with path.open("x") as stream:
            for pair in range(PAIRS):
                pair_rows = []
                for episode in episode_pair(spec, pair):
                    result = consume(episode["inputs"])
                    target = int(episode["truth"][-1])
                    if spec["index"] == 0 and pair == 0 and episode["mirror"] == 1:
                        cold_inputs, cold_expected = episode["inputs"].copy(), result
                    aggregate(tables, ("all", spec["name"], spec["kind"], "N_"+str(spec["n"])), result, target)
                    transitions = {}
                    for label, old, new in (("fast_to_slow", "hcsn_fast", "hcsn_slow"),
                            ("fast_to_mix", "hcsn_fast", "hcsn_mix"), ("equal_to_mix", "hcsn_equal", "hcsn_mix"),
                            ("ewma_mix_to_hcsn_mix", "ewma_mix", "hcsn_mix")):
                        ca = prediction(result["terminal"]["scores"][old]) == target
                        cb = prediction(result["terminal"]["scores"][new]) == target
                        category = "both_correct" if ca and cb else "loss" if ca else "repair" if cb else "both_wrong"
                        transitions[label] = category
                        for group in ("all", spec["name"]):
                            changes.setdefault(group, {}).setdefault(label, Counter())[category] += 1
                    row = dict(scenario=spec, seed=episode["seed"], pair=pair, mirror=episode["mirror"],
                        observations=episode["observations"].tolist(), truth_for_evaluation=episode["truth"].tolist(),
                        target_for_evaluation=target, nuisance_hash=episode["nuisance_hash"],
                        terminal_transitions=transitions, result=result)
                    stream.write(json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n")
                    pair_rows.append(row)
                    lines += 1
                    episode_count += 1
                    observed_count += result["observations"]
                    forward_calls += result["terminal"]["actual_forward_calls"]
                    all_checks &= all(result["checks"].values())
                    for name, value in result["regret"].items():
                        max_regret[name] = max(max_regret.get(name, -math.inf), value)
                    for name, value in result["mixture_identity_residual"].items():
                        max_identity_residual[name] = max(max_identity_residual.get(name, 0.), abs(value))
                    dataset_hash.update((spec["name"]+":"+str(pair)+":"+str(episode["mirror"])+":").encode())
                    dataset_hash.update(np.ascontiguousarray(episode["inputs"], dtype="<f8").tobytes())
                plus, minus = pair_rows
                mirrors_ok = (plus["nuisance_hash"] == minus["nuisance_hash"]
                    and all(a == -b for a, b in zip(plus["observations"], minus["observations"]))
                    and all(a == -b for a, b in zip(plus["truth_for_evaluation"], minus["truth_for_evaluation"])))
                all_checks &= mirrors_ok
                means = {name: sum(r["result"]["losses"][name] for r in pair_rows)/(2*spec["n"])
                         for name in plus["result"]["losses"]}
                accuracy = {name: sum(int(prediction(r["result"]["terminal"]["scores"][name]) == r["target_for_evaluation"])
                                     for r in pair_rows)/2 for name in means}
                pair_results.append(dict(scenario=spec["name"], pair=pair, mirrors_valid=mirrors_ok,
                    mean_log_loss_per_observation=means, terminal_accuracy=accuracy,
                    hcsn_mix_minus_ewma_mix_log_loss=means["hcsn_mix"]-means["ewma_mix"],
                    hcsn_mix_minus_fast_log_loss=means["hcsn_mix"]-means["hcsn_fast"]))
        files.append(dict(path=path.name, bytes=path.stat().st_size, sha256=sha(path.read_bytes()), lines=lines))
    for table in tables.values():
        for row in table.values():
            row["mean_log_loss_per_observation"] = row["sum_log_loss"]/row["observed_events"]
            row["mean_brier"] = row["sum_brier"]/row["observed_events"]
            row["bin_absolute_calibration_error"] = sum(abs(b["sum_outcome"]-b["sum_probability"])
                for b in row["calibration_bins"])/row["observed_events"]
            row["next_observation_accuracy"] = row["next_observation_correct"]/row["observed_events"]
            row["terminal_accuracy"] = row["terminal_correct"]/row["episodes"]
    cold = cold_check(directory, cold_inputs, cold_expected)
    checks = dict(all_episode_checks=bool(all_checks), all_768_episodes_executed=episode_count == 768,
        all_49152_observations_executed=observed_count == 49152,
        main_forward_count_matches=forward_calls == 2*(observed_count+episode_count),
        cold_32_observations_and_query_match=cold["observations"] == 32 and cold["actual_forward_calls"] == 66
            and cold["all_numeric_records_match"], sources_and_artifacts_unchanged=frozen == sources())
    result = dict(schema="hepta.hcsn.unlabelled-clock-organ-panel.v1", protocol_commit=protocol_commit,
        artifact_commit=ARTIFACT_COMMIT, source_sha256=frozen, artifact_sha256=ARTIFACT_SHA256,
        runtime=dict(python=platform.python_version(), numpy=np.__version__, machine=platform.machine()),
        models=cold_expected["models"], scenarios=specs, episodes=episode_count, observed_events=observed_count,
        main_model_forward_calls=forward_calls, cold_model_forward_calls=cold["actual_forward_calls"],
        all_model_forward_calls=forward_calls+cold["actual_forward_calls"], tables=tables, paired_results=pair_results,
        terminal_loss_repair=changes, calibration_bin_edges=[i/10 for i in range(11)],
        statistical_unit="One shared-noise mirror pair; 16 independent-seed pairs per scenario.",
        dataset_input_sha256=dataset_hash.hexdigest(), episode_files=files, cold_consumer=cold, checks=checks,
        maximum_episode_regret=max_regret, maximum_mixture_identity_residual=max_identity_residual,
        diagnostic_tolerance=DIAGNOSTIC_TOLERANCE, elapsed_seconds=time.perf_counter()-started,
        limitations=["Prequential observed-data loss and terminal latent accuracy are distinct targets.",
            "The terminal raw-margin mixture is a heuristic without a latent-accuracy regret guarantee.",
            "Gate weights are online state; core/readout parameters and artifacts are unchanged.",
            "Same logistic map and update for EWMA do not imply equal calibration of its scalar score.",
            "The HMM bank has fixed candidate assumptions, not the true scenario parameters.",
            "Log(3)/log(12) guarantees are ideal-real observed-loss statements; F64 residual checks are finite diagnostics.",
            "No task family, seed, sequence length, true p/h, latent labels or future transition enters the predictor.",
            "This panel does not newly qualify the gate as HIA-native, semantic learning or persistent RSI."])
    write_json(directory/"QUALIFICATION.json", result)
    print(json.dumps(dict(output=str(directory/"QUALIFICATION.json"), checks=checks,
                          main_model_forward_calls=forward_calls, cold_model_forward_calls=cold["actual_forward_calls"]), indent=2))
    if not all(checks.values()):
        raise SystemExit("Finite qualification check failed; original evidence is retained.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--cold-inputs", type=Path)
    parser.add_argument("--output-directory", type=Path)
    parser.add_argument("--protocol-commit")
    parser.add_argument("--cold-output", type=Path)
    args = parser.parse_args()
    if args.cold_inputs is not None:
        if args.cold_output is None:
            parser.error("--cold-inputs requires --cold-output")
        cold_consume(args.cold_inputs, args.cold_output)
    else:
        if args.output_directory is None or args.protocol_commit is None:
            parser.error("--run requires --output-directory and --protocol-commit")
        run(args.output_directory, args.protocol_commit)
