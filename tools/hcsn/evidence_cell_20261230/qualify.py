"""Predeclared finite noisy-evidence panel; run only after its protocol is committed."""
import argparse
from collections import Counter
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

import numpy as np

from .model import FROZEN_MODEL_SHA256, duration_report, edit_relation, make_cell, make_pair
from ..leased_stem_20261230.model import Stem, immutable


ROOT = Path(__file__).resolve().parent
FAMILIES = ("static", "markov", "forced_switch")
SEED_BASES = dict(static=701000, markov=702000, forced_switch=703000)
CORRECT_PROBABILITY = dict(static=.65, markov=.8, forced_switch=.8)
PAIRS, OBSERVATIONS, ELAPSED = 128, 64, 1.
CALLS = Counter()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def array_hash(value):
    a = np.ascontiguousarray(value, dtype="<f8")
    return sha(json.dumps(dict(shape=list(a.shape), dtype="<f8"), sort_keys=True).encode()+a.tobytes())


def source_hashes():
    names = [ROOT/"model.py", ROOT/"qualify.py", ROOT/"PROTOCOL_ZH.md"]
    names += [ROOT.parent/"leased_stem_20261230"/name
              for name in ("model.py", "hia_kernel.py", "affine_step.hepta")]
    names += [ROOT.parent/"direct_stem_20261227/upstream/config.py",
              ROOT.parent/"theta_memory_20261229/memory.py"]
    result = {str(path.relative_to(ROOT.parents[2])): sha(path.read_bytes()) for path in names}
    if result["tools/hcsn/leased_stem_20261230/model.py"] != FROZEN_MODEL_SHA256:
        raise ValueError("the frozen Stem source changed")
    return result


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def counted_step(cell, x, state, group, native=None):
    result = cell.step(x, state, elapsed=ELAPSED, native=native)
    CALLS[group] += 1
    return result


def numeric_record(y, state, features):
    return dict(outputs=array_hash(y), features=array_hash(features),
                boundary=array_hash(state.boundary), ready=array_hash(state.ready),
                memory=array_hash(state.memory), cursor=state.cursor,
                physical_time=float(state.physical_time).hex(),
                receipt=state.receipt, receipt_cursor=state.receipt_cursor)


def sign(score):
    if not np.isfinite(score):
        raise ValueError("finite score required")
    return 1 if score > 0 else -1  # Forced binary task; exact zero uses the fixed -1 tie-break.


def margin(outputs):
    if not (np.array_equal(outputs[8:10], outputs[12:14])
            and np.array_equal(outputs[8:10], outputs[20:22])):
        raise AssertionError("authored PRED/CTRL/ACT channels diverged")
    inactive = [i for i in range(28) if i not in (8, 9, 12, 13, 20, 21)]
    if np.any(outputs[inactive] != 0):
        raise AssertionError("an undeclared output channel became active")
    return float(outputs[9]-outputs[8])


def episode_pair(family, pair):
    seed = SEED_BASES[family]+pair
    rng = np.random.Generator(np.random.PCG64(seed))
    flip_uniform = rng.random(OBSERVATIONS)
    correct_uniform = rng.random(OBSERVATIONS)
    nuisance = rng.uniform(-1., 1., (OBSERVATIONS, 31))
    truth = np.ones(OBSERVATIONS, dtype=np.int8)
    for t in range(1, OBSERVATIONS):
        flip = ((family == "markov" and flip_uniform[t] < .125)
                or (family == "forced_switch" and t == 48))
        truth[t] = -truth[t-1] if flip else truth[t-1]
    noise_sign = np.where(correct_uniform < CORRECT_PROBABILITY[family], 1, -1)
    for mirror in (1, -1):
        latent, observations = truth*mirror, truth*mirror*noise_sign
        inputs = np.zeros((OBSERVATIONS+1, 32), dtype="<f8")
        inputs[:OBSERVATIONS, 0], inputs[:OBSERVATIONS, 1:] = observations, nuisance
        yield dict(family=family, pair=pair, seed=seed, mirror=mirror,
                   truth=latent, observations=observations, inputs=inputs,
                   nuisance_hash=array_hash(nuisance))


def baseline_scores(family, observations, decays):
    scores = dict(last=float(observations[-1]), majority=float(np.sum(observations)))
    for name, decay in decays.items():
        z = 0.
        for value in observations:
            z = decay*z+(1-decay)*float(value)
        scores["ewma_"+name] = decay*z  # The zero query is one additional decay event.
    probability = CORRECT_PROBABILITY[family]
    evidence = math.log(probability/(1-probability))
    if family in ("static", "forced_switch"):
        # Integer sufficient statistic preserves exact ties before multiplying.
        statistic = 0
        for t, observed in enumerate(observations):
            if family == "forced_switch" and t == 48:
                statistic = -statistic
            statistic += int(observed)
        scores["known_process_bayes"] = statistic*evidence
        return scores
    log_odds = 0.
    for t, observed in enumerate(observations):
        if family == "markov" and t:
            log_odds = float(np.logaddexp(math.log(.875)+log_odds, math.log(.125))
                             -np.logaddexp(math.log(.125)+log_odds, math.log(.875)))
        log_odds += float(observed)*evidence
    scores["known_process_bayes"] = log_odds
    return scores


def cell_episode(cell, inputs, capture_trace):
    state, trace = cell.initial(), []
    for x in inputs[:-1]:
        y, state, features = counted_step(cell, x, state, "panel_observation")
        if capture_trace:
            trace.append(numeric_record(y, state, features))
    before_query = state
    y, state, features = counted_step(cell, inputs[-1], before_query, "panel_query")
    if capture_trace:
        trace.append(numeric_record(y, state, features))
    erased = replace(before_query, boundary=immutable(np.zeros_like(before_query.boundary)),
                     ready=immutable(np.zeros_like(before_query.ready)),
                     memory=immutable(np.zeros_like(before_query.memory)))
    ey, es, ef = counted_step(cell, inputs[-1], erased, "panel_ablation_query")
    if (es.cursor != state.cursor or es.physical_time != state.physical_time
            or state.cursor != 65 or state.physical_time != 65.):
        raise AssertionError("normal and erased queries must preserve the same event/time frontier")
    return dict(score=margin(y), erased_score=margin(ey),
                final=numeric_record(y, state, features), erased_final=numeric_record(ey, es, ef)), trace


def consume_npz(artifact, inputs_path, output):
    frozen = source_hashes()
    cell = Stem.loads(Path(artifact).read_bytes())
    inputs = np.load(inputs_path, allow_pickle=False)
    if inputs.shape != (65, 32):
        raise ValueError("exactly 64 observations plus one query required")
    state, records = cell.initial(), []
    for x in inputs:
        y, state, features = counted_step(cell, x, state, "cold_consumer")
        records.append(numeric_record(y, state, features))
    result = dict(model_id=cell.identity, core_id=cell.core_id, runtime_id=cell.runtime,
                  artifact_sha256=sha(Path(artifact).read_bytes()), input_hash=array_hash(inputs),
                  actual_forward_calls=CALLS["cold_consumer"], records=records,
                  final_margin=margin(y), source_sha256=frozen)
    if frozen != source_hashes():
        raise RuntimeError("sources changed during cold consumption")
    write_json(output, result)
    print(json.dumps(dict(output=str(output), actual_forward_calls=result["actual_forward_calls"])))


def cold_checks(directory, artifacts, inputs, expected, cells):
    inputs_path = directory/"COLD_INPUTS.npy"
    with inputs_path.open("xb") as stream:
        np.save(stream, inputs, allow_pickle=False)
    results = {}
    for name in ("fast", "slow"):
        output = directory/("COLD_"+name.upper()+".json")
        command = [sys.executable, "-m", __package__+".qualify", "--consume-npz", str(artifacts[name]),
                   "--inputs", str(inputs_path), "--child-output", str(output)]
        process = subprocess.run(command, capture_output=True, text=True, timeout=120)
        if process.returncode != 0:
            raise RuntimeError("cold consumer failed: "+process.stderr[-3000:])
        receipt = json.loads(output.read_text())
        results[name] = dict(exit_code=process.returncode, stdout=process.stdout, stderr=process.stderr,
            receipt_file=output.name, receipt_sha256=sha(output.read_bytes()),
            actual_forward_calls=receipt["actual_forward_calls"],
            model_identity_matches=receipt["model_id"] == cells[name].identity,
            input_hash_matches=receipt["input_hash"] == array_hash(inputs),
            all_65_numeric_records_match=receipt["records"] == expected[name])
    return results


def native_checks(build, cells, inputs):
    if build is None:
        return dict(status="not_requested", actual_native_exports=0,
                    limitation="No HIA equality claim is made without an executed native comparison.")
    from ..leased_stem_20261230.hia_kernel import NativeAffineStep
    native, records = NativeAffineStep(build), {}
    for name, reference in cells.items():
        candidate = make_cell(name, backend="hia-f64")
        a, b, comparisons = reference.initial(), candidate.initial(), []
        before = native.calls
        errors = dict(outputs=0., features=0., boundary=0., ready=0., memory=0.)
        for index, x in enumerate(inputs):
            ya, a, fa = counted_step(reference, x, a, "native_reference")
            yb, b, fb = counted_step(candidate, x, b, "hia_native", native)
            left, right = numeric_record(ya, a, fa), numeric_record(yb, b, fb)
            comparisons.append(dict(event=index, bitwise_numeric_match=left == right,
                                    numpy=left, hia=right))
            for field, va, vb in (("outputs", ya, yb), ("features", fa, fb),
                                 ("boundary", a.boundary, b.boundary),
                                 ("ready", a.ready, b.ready), ("memory", a.memory, b.memory)):
                errors[field] = max(errors[field], float(np.max(abs(va-vb))))
        records[name] = dict(numpy_model=reference.identity, hia_model=candidate.identity,
            numpy_core=reference.core_id, hia_core=candidate.core_id,
            events_compared=len(comparisons), actual_native_exports=native.calls-before,
            all_bitwise_numeric_equal=all(item["bitwise_numeric_match"] for item in comparisons),
            max_absolute_errors=errors, comparisons=comparisons)
    return dict(status="executed", actual_native_exports=native.calls,
                build_receipt=native.receipt, cells=records,
                limitation="Only affine state arithmetic is HIA-native; projections, nonlinear coefficients and readout remain NumPy.")


def update_counts(counts, family, scores, target):
    for group in ("all", family):
        table = counts.setdefault(group, {})
        for method, value in scores.items():
            row = table.setdefault(method, Counter())
            prediction = sign(value)
            row["episodes"] += 1
            row["correct"] += int(prediction == target)
            row["wrong"] += int(prediction != target)
            row["ties"] += int(value == 0)
            row["positive_predictions"] += int(prediction == 1)
            row["negative_predictions"] += int(prediction == -1)


def run(directory, protocol_commit, hia_build):
    if not re.fullmatch(r"[0-9a-f]{40}", protocol_commit):
        raise ValueError("record the 40-hex commit that fixed this protocol before running")
    started, frozen = time.perf_counter(), source_hashes()
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    cells, artifacts = make_pair(), {}
    relation = edit_relation(cells)
    durations = {name: duration_report(cell, name) for name, cell in cells.items()}
    decays = {name: report["boundary_decay"][0] for name, report in durations.items()}
    for name, cell in cells.items():
        artifacts[name] = directory/("evidence_"+name+".npz")
        with artifacts[name].open("xb") as stream:
            stream.write(cell.dumps())
    counts, transitions, mirrors, cold_expected, cold_inputs = {}, {}, [], {}, None
    pair_results, episode_count, dataset_digest = [], 0, hashlib.sha256()
    rows_path = directory/"EPISODES.jsonl"
    with rows_path.open("x") as stream:
        for family in FAMILIES:
            for pair in range(PAIRS):
                pair_rows = []
                for episode in episode_pair(family, pair):
                    inputs = episode["inputs"]
                    capture = family == "static" and pair == 0 and episode["mirror"] == 1
                    results = {}
                    for name, cell in cells.items():
                        results[name], trace = cell_episode(cell, inputs, capture)
                        if capture:
                            cold_expected[name], cold_inputs = trace, inputs.copy()
                    scores = baseline_scores(family, episode["observations"], decays)
                    for name, result in results.items():
                        scores["hcsn_"+name], scores["erased_"+name] = result["score"], result["erased_score"]
                    scores["known_family_router"] = results["slow" if family == "static" else "fast"]["score"]
                    target = int(episode["truth"][-1])
                    correct = {name: sign(value) == target for name, value in scores.items()}
                    transition = ("both_correct" if correct["hcsn_fast"] and correct["hcsn_slow"] else
                                  "loss" if correct["hcsn_fast"] else
                                  "repair" if correct["hcsn_slow"] else "both_wrong")
                    for group in ("all", family):
                        transitions.setdefault(group, Counter())[transition] += 1
                    update_counts(counts, family, scores, target)
                    row = dict(family=family, pair=pair, seed=episode["seed"], mirror=episode["mirror"],
                        target=target, truth_for_evaluation=episode["truth"].tolist(),
                        observations=episode["observations"].tolist(), input_shape=[65, 32], input_dtype="<f8",
                        input_hash=array_hash(inputs), nuisance_hash=episode["nuisance_hash"],
                        scores=scores, predictions={name: sign(value) for name, value in scores.items()},
                        correct=correct, fast_to_slow=transition, cells=results)
                    encoded = json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n"
                    stream.write(encoded)
                    dataset_digest.update((family+":"+str(pair)+":"+str(episode["mirror"])+":").encode())
                    dataset_digest.update(np.ascontiguousarray(inputs, dtype="<f8").tobytes())
                    pair_rows.append(row)
                    episode_count += 1
                plus, minus = pair_rows
                mirrors.append(dict(family=family, pair=pair,
                    observations_negated=all(a == -b for a, b in zip(plus["observations"], minus["observations"])),
                    truth_negated=all(a == -b for a, b in zip(plus["truth_for_evaluation"], minus["truth_for_evaluation"])),
                    nuisance_same=plus["nuisance_hash"] == minus["nuisance_hash"],
                    score_antisymmetry={name: value == -minus["scores"][name] for name, value in plus["scores"].items()}))
                pair_accuracy = {name: (int(plus["correct"][name])+int(minus["correct"][name]))/2
                                 for name in plus["scores"]}
                pair_results.append(dict(family=family, pair=pair, accuracy=pair_accuracy,
                    slow_minus_fast=pair_accuracy["hcsn_slow"]-pair_accuracy["hcsn_fast"],
                    router_minus_fast=pair_accuracy["known_family_router"]-pair_accuracy["hcsn_fast"]))
    for table in counts.values():
        for row in table.values():
            row["accuracy"] = row["correct"]/row["episodes"]
    for table in transitions.values():
        for category in ("both_correct", "loss", "repair", "both_wrong"):
            table.setdefault(category, 0)
    cold = cold_checks(directory, artifacts, cold_inputs, cold_expected, cells)
    native = native_checks(hia_build, cells, cold_inputs)
    checks = dict(all_768_episodes_executed=episode_count == 768,
        all_mirror_inputs_valid=all(m["observations_negated"] and m["truth_negated"] and m["nuisance_same"] for m in mirrors),
        erased_queries_all_tied=all(counts["all"]["erased_"+name]["ties"] == episode_count for name in cells),
        erased_balanced_accuracy_is_half=all(counts["all"]["erased_"+name]["accuracy"] == .5 for name in cells),
        npz_cold_consumers_match=all(r["model_identity_matches"] and r["input_hash_matches"]
            and r["all_65_numeric_records_match"] and r["actual_forward_calls"] == 65 for r in cold.values()),
        sources_unchanged=frozen == source_hashes())
    if native["status"] == "executed":
        checks["hia_all_130_events_bitwise_equal"] = all(r["all_bitwise_numeric_equal"] for r in native["cells"].values())
    result = dict(schema="hepta.hcsn.authored-evidence-cell-panel.v1", protocol_commit=protocol_commit,
        protocol_commit_resolution="Supplied preregistration reference; this runner does not query GitHub.",
        source_sha256=frozen, runtime=dict(python=platform.python_version(), numpy=np.__version__,
            machine=platform.machine()), cells={name: dict(model_id=cell.identity, core_id=cell.core_id,
            runtime_id=cell.runtime, artifact=artifacts[name].name,
            artifact_sha256=sha(artifacts[name].read_bytes())) for name, cell in cells.items()},
        model_edit=relation, duration_reports=durations, actual_forward_calls=dict(CALLS),
        cold_process_actual_forward_calls=sum(r["actual_forward_calls"] for r in cold.values()),
        episodes=episode_count, counts=counts, fast_to_slow=transitions, mirrors=mirrors,
        statistical_unit="One shared-noise mirror pair; 128 pairs per family, not 256 independent samples.",
        paired_results=pair_results, dataset_input_sha256=dataset_digest.hexdigest(),
        episode_records_file=rows_path.name, episode_records_sha256=sha(rows_path.read_bytes()),
        cold_consumers=cold, hia=native, checks=checks, elapsed_seconds=time.perf_counter()-started,
        limitations=["Finite prescribed binary evidence tasks, not a semantic foundation model qualification.",
            "Scores are margins, not probabilities; exactly zero predicts -1 for every method and is separately counted.",
            "PRED/CTRL/ACT are copies of one binary judgment, not three independent capabilities.",
            "The router is given the task family; no task recognition is inferred.",
            "Known-process Bayes uses the specified observation accuracy and transition process.",
            "No dataset, sample, label, optimizer, gradient or GPU is used to construct the weights.",
            "HIA agreement is finite arithmetic parity, not whole-program refinement or semantic correctness.",
            "Changing time.bias changes core_id; this panel does not authorize live state relabeling."])
    write_json(directory/"QUALIFICATION.json", result)
    print(json.dumps(dict(output=str(directory/"QUALIFICATION.json"), checks=checks,
                          actual_forward_calls=dict(CALLS), episodes=episode_count), indent=2))
    if not all(checks.values()):
        raise SystemExit("A mechanical qualification check failed; retained evidence must be reviewed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--consume-npz", type=Path)
    parser.add_argument("--output-directory", type=Path)
    parser.add_argument("--protocol-commit")
    parser.add_argument("--hia-build", type=Path)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--child-output", type=Path)
    args = parser.parse_args()
    if args.consume_npz:
        if args.inputs is None or args.child_output is None:
            parser.error("cold consumption requires --inputs and --child-output")
        consume_npz(args.consume_npz, args.inputs, args.child_output)
    else:
        if args.output_directory is None or args.protocol_commit is None:
            parser.error("panel execution requires --output-directory and --protocol-commit")
        run(args.output_directory, args.protocol_commit, args.hia_build)
