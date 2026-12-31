"""Frozen same-panel recovery validation; no new independent task samples."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

import numpy as np

from .compiler import compile_bank, replace_component, flat_weights
from .model import DividedBelief

HERE = Path(__file__).resolve().parent
BASE_COMMIT = "589c5815f21d8612d0dcc931cd27a98addd58649"
SEED_BASE, PAIRS = 81010000, 128
SCENARIOS = (
    ("static_iid", 64, .65, 0., ()),
    ("markov_iid", 64, .8, .125, ()),
    ("forced_iid", 64, .8, 0., (48,)),
    ("static_long_shift", 128, .6, 0., ()),
    ("markov_high_hazard", 64, .8, .25, ()),
    ("double_switch", 96, .8, 0., (32, 80)),
)
ORIGINAL_COUNTS = {
    "static_iid": (186, 244, 244),
    "markov_iid": (210, 198, 198),
    "forced_iid": (240, 236, 238),
    "static_long_shift": (166, 234, 238),
    "markov_high_hazard": (204, 200, 194),
    "double_switch": (246, 250, 250),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def histories():
    for group, (name, length, reliability, hazard, switches) in enumerate(SCENARIOS):
        for pair in range(PAIRS):
            seed = SEED_BASE+100000*group+pair
            rng = np.random.Generator(np.random.PCG64(seed))
            flip, correct = rng.random(length), rng.random(length)
            truth = np.ones(length, dtype=int)
            for index in range(1, length):
                changed = index in switches or flip[index] < hazard
                truth[index] = -truth[index-1] if changed else truth[index-1]
            observation = truth*np.where(correct < reliability, 1, -1)
            for mirror in (1, -1):
                yield dict(group=name, pair=pair, seed=seed, mirror=mirror,
                    label=int(mirror*truth[-1]),
                    observations="".join("+" if x*mirror == 1 else "-" for x in observation))


def consume(model, observations, *, divided=False):
    state = model.initial()
    child = DividedBelief(model, state, (tuple(range(6)), tuple(range(6, 12)))) if divided else None
    loss = 0.
    for sign in observations:
        p = model.forecast_plus(state)
        observation = 1 if sign == "+" else -1
        loss -= float(np.log(p if observation == 1 else 1-p))
        state, _ = child.step(observation) if divided else model.step(observation, state)
    output = model.outputs(state)
    return dict(score=float(output[0]-output[1]), next_log_loss=loss,
                posterior=state.log_joint.tolist(), cursor=state.cursor)


def run(output, baseline_root):
    started = time.perf_counter()
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    base, spec = compile_bank()
    candidate, edits = base, []
    for index in (3, 7, 11):
        candidate, receipt = replace_component(candidate, index, hazard=.25)
        edits.append(receipt)
    models = {"numeric_base": base, "numeric_h25": candidate}
    for name, model in models.items():
        (output/(name+".npz")).write_bytes(model.dumps())
    source_hashes = {p.name: sha(p.read_bytes()) for p in HERE.glob("*.py")}
    baseline_root = Path(baseline_root).resolve()
    baseline_hashes = {str(p.relative_to(baseline_root)): sha(p.read_bytes())
                       for p in baseline_root.rglob("*.py")}
    protocol = dict(schema="hepta.numeric-belief-recovery-panel.v2", source_hashes=source_hashes,
        baseline_source_hashes=baseline_hashes, authored_weights=spec, edits=edits,
        seed_base=SEED_BASE, independent_pairs_per_family=PAIRS, scenarios=SCENARIOS,
        source_commit_for_historical_baselines=BASE_COMMIT,
        nuisance_coordinates="zero for every actor",
        clock="one observation; terminal does not advance belief",
        models={name:dict(identity=m.identity, artifact_sha256=sha(m.dumps()),
                         raw_f32_sha256=sha(flat_weights(m).tobytes())) for name,m in models.items()},
        finite_quality_gate="static gains >=5pp and other family changes >=-2pp versus hcsn_fast",
        gradient_steps=0, optimizer_steps=0, examples_used_to_fit_weights=0,
        production_adoption=False, written_before_recovery_evaluation=True,
        purpose="Recovery verification after temporary filesystem reset",
        original_result_utc="2026-12-31T10:25:33.951020+00:00",
        original_counts_from_observed_tool_output=ORIGINAL_COUNTS,
        new_independent_samples=0, original_raw_files_recovered=False)
    save(output/"PROTOCOL.json", protocol)
    rows = list(histories())
    with (output/"INPUTS.jsonl").open("x") as stream:
        for row in rows:
            stream.write(json.dumps(row, separators=(",", ":"))+"\n")
    input_hash = sha((output/"INPUTS.jsonl").read_bytes())
    if input_hash != "6e0ebf8505954814e483ec29ec76d6a574aed7a60242c73294cb58ad3af2be49":
        raise RuntimeError("Recovered observations differ from original panel")
    command = [sys.executable, "-B", str(HERE/"baseline_worker.py"),
               "--source", str(baseline_root), "--input", str(output/"INPUTS.jsonl"),
               "--output", str(output/"BASELINES.jsonl")]
    baseline_start = time.perf_counter()
    proc = subprocess.run(command, capture_output=True, text=True, timeout=360)
    (output/"baseline.stdout").write_text(proc.stdout)
    (output/"baseline.stderr").write_text(proc.stderr)
    if proc.returncode:
        raise RuntimeError("Historical baseline failed; diagnostics retained")
    baseline_seconds = time.perf_counter()-baseline_start
    baselines = [json.loads(line) for line in (output/"BASELINES.jsonl").read_text().splitlines()]
    if len(rows) != len(baselines):
        raise RuntimeError("Baseline record count differs")
    tables, differences, calls, division_equal = {}, [], 0, True
    with (output/"EPISODES.jsonl").open("x") as stream:
        for index, (row, old) in enumerate(zip(rows, baselines)):
            if old["input_sha256"] != sha(row["observations"].encode()):
                raise RuntimeError("Baseline observation binding differs")
            outputs = {name: consume(model, row["observations"]) for name,model in models.items()}
            calls += 2*len(row["observations"])
            if index % 64 == 0:
                divided = consume(candidate, row["observations"], divided=True)
                calls += len(row["observations"])
                division_equal &= divided == outputs["numeric_h25"]
            scores = dict(old["scores"], **{name:v["score"] for name,v in outputs.items()})
            scores["erase_memory"] = 1. if row["observations"][-1] == "+" else -1.
            scores["constant"] = 0.
            scores["reverse_readout"] = -outputs["numeric_base"]["score"]
            table = tables.setdefault(row["group"], {name:0 for name in scores})
            for name, score in scores.items():
                table[name] += int((1 if score > 0 else -1) == row["label"])
            record = dict(row, scores=scores,
                numeric_next_log_loss={name:v["next_log_loss"] for name,v in outputs.items()})
            stream.write(json.dumps(record, separators=(",", ":"))+"\n")
            differences.append(abs(scores["numeric_base"]-scores["unknown_bayes"]))
    if source_hashes != {p.name:sha(p.read_bytes()) for p in HERE.glob("*.py")}:
        raise RuntimeError("Recovered source changed during evaluation")
    if baseline_hashes != {str(p.relative_to(baseline_root)):sha(p.read_bytes())
                           for p in baseline_root.rglob("*.py")}:
        raise RuntimeError("Historical baseline source changed")
    gains = {name: {g:100*(v[name]-v["hcsn_fast"])/(2*PAIRS)
                    for g,v in tables.items()} for name in models}
    gates = {name: all(delta >= (5. if g.startswith("static") else -2.)
                       for g,delta in table.items()) for name,table in gains.items()}
    reproduced = all(tuple(tables[g][n] for n in ("hcsn_fast", "numeric_base", "numeric_h25"))
                     == expected for g,expected in ORIGINAL_COUNTS.items())
    result = dict(schema="hepta.numeric-belief-recovery-result.v2",
        utc=datetime.now(timezone.utc).isoformat(), status="completed",
        recovery_validation=True, new_independent_samples=0, original_counts_reproduced=reproduced,
        episodes=len(rows), independent_pairs=len(rows)//2,
        counts_by_family=tables, denominator_per_family=2*PAIRS,
        changes_pp_vs_hcsn_fast=gains, finite_quality_gate=gates,
        numeric_forward_calls=calls, historical_forward_calls=sum(x["core_calls"] for x in baselines),
        division_bit_identical=division_equal, division_checked_episodes=24,
        old_vs_q16_maximum_score_difference=max(differences),
        baseline_seconds=baseline_seconds, elapsed_seconds=time.perf_counter()-started,
        python=platform.python_version(), numpy=np.__version__,
        protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()), input_sha256=input_hash,
        gradient_steps=0, optimizer_steps=0, gpu_training=False, production_adoption=False)
    save(output/"RESULT.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    if not reproduced:
        raise RuntimeError("Recovered task counts differ; preserve results for investigation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--baseline-root", required=True)
    args = parser.parse_args()
    run(args.output, args.baseline_root)
