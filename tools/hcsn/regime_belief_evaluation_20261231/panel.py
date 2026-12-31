"""Freeze once, then evaluate immutable weights without fitting or selection."""
import argparse
from datetime import datetime, timezone
import json
import gzip
from pathlib import Path
import platform
import subprocess
import sys
import time

import numpy as np

from ..numeric_belief_20261231.compiler import compile_bank
from ..numeric_belief_20261231.model import Belief
from ..regime_belief_20261231.model import RegimeBelief
from .protocol import BASE_COMMIT, PAIRS, SCENARIOS, SEED_BASE
from .protocol import histories, sha, source_hashes, validate_baseline, write_json
from .reaggregate import aggregate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def freeze(output, baseline_root, candidate_freeze):
    baseline = validate_baseline(baseline_root)
    original = Path(candidate_freeze).resolve(strict=True)
    frozen_raw = (original / "FROZEN.json").read_bytes()
    frozen = json.loads(frozen_raw)
    candidate_raw = (original / "regime_rho_1_128.npz").read_bytes()
    candidate = RegimeBelief.loads(candidate_raw)
    expected = frozen["artifacts"]["regime_rho_1_128.npz"]
    if sha(candidate_raw) != expected["artifact_sha256"] or candidate.identity != expected["identity"]:
        raise ValueError("pre-existing candidate freeze differs")
    for name in ("model.py", "compiler.py"):
        if sha((HERE.parent / "regime_belief_20261231" / name).read_bytes()) != frozen["sources"][name]:
            raise ValueError("candidate source changed after its own freeze")
    for name, expected_hash in frozen["dependencies"].items():
        if sha((ROOT / name).read_bytes()) != expected_hash:
            raise ValueError("candidate dependency changed after its own freeze")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    base, _ = compile_bank()
    artifacts = {}
    for name, model, raw in (("base", base, base.dumps()), ("regime", candidate, candidate_raw)):
        (output / (name + ".npz")).write_bytes(raw)
        artifacts[name] = dict(model_id=model.identity, artifact_sha256=sha(raw))
    (output / "CANDIDATE_FREEZE.json").write_bytes(frozen_raw)
    rows = list(histories())
    with (output / "INPUTS.jsonl").open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
    protocol = dict(schema="hepta.regime-belief-panel.v1",
        purpose="diagnostic new-seed panel; not powered for 2pp family noninferiority",
        promotion_eligible=False,
        frozen_utc=datetime.now(timezone.utc).isoformat(), source_hashes=source_hashes(ROOT),
        baseline_manifest=baseline, historical_commit=BASE_COMMIT,
        baseline_local_scaffolding=["tools/__init__.py", "tools/hcsn/__init__.py"],
        seed_base=SEED_BASE, independent_pairs_per_family=PAIRS, scenarios=SCENARIOS,
        independent_units="one seed and its sign mirror; the two records are dependent",
        examples=len(rows), independent_pairs=len(rows)//2,
        inputs_sha256=sha((output / "INPUTS.jsonl").read_bytes()),
        artifacts=artifacts, authored_parameters=frozen["profile"],
        candidate_freeze_sha256=sha(frozen_raw),
        actors_receive="observations only; no seed, family, latent state, p, h or future phase",
        nuisance_coordinates="zero for the historical numeric32 actors",
        old_family_gate="static gain >=5pp; every other original family >=-2pp versus HCSN fast",
        new_family_gate="each new family terminal change >=-2pp versus numeric base",
        novel_gain_gate="mean per-episode per-observation log-loss improves; mean terminal accuracy does not fall",
        statistical_summary="paired-cluster Hoeffding: total alpha=.05 across 10 family differences and one overall difference; accuracy differences in [-1,1]",
        statistical_adoption="all finite gates, each family lower bound >=-.02 and overall lower bound >0; pilot itself is non-promotable",
        selection="one pre-frozen candidate; no sweep, fitting, early stopping or sample resizing",
        gradient_steps=0, gpu_training=False, production_adoption=False)
    write_json(output / "PROTOCOL.json", protocol)
    return dict(output=str(output), protocol_sha256=sha((output / "PROTOCOL.json").read_bytes()),
                inputs_sha256=protocol["inputs_sha256"], models=artifacts)


def consume(model, observations):
    state, loss = model.initial(), 0.
    for sign in observations:
        p = model.forecast_plus(state)
        if not np.isfinite(p) or not 0 < p < 1:
            raise ValueError("invalid pre-observation probability")
        observation = 1 if sign == "+" else -1
        loss -= float(np.log(p) if observation == 1 else np.log1p(-p))
        state, _ = model.step(observation, state)
    values = model.outputs(state)
    return dict(score=float(values[0]-values[1]), prequential_log_loss=loss, cursor=state.cursor)


def run(output, baseline_root):
    output = Path(output).resolve(strict=True)
    protocol = json.loads((output / "PROTOCOL.json").read_text())
    if source_hashes(ROOT) != protocol["source_hashes"]:
        raise ValueError("source changed after freeze")
    if validate_baseline(baseline_root) != protocol["baseline_manifest"]:
        raise ValueError("historical baseline changed after freeze")
    if sha((output / "INPUTS.jsonl").read_bytes()) != protocol["inputs_sha256"]:
        raise ValueError("input bytes changed after freeze")
    if sha((output / "CANDIDATE_FREEZE.json").read_bytes()) != protocol["candidate_freeze_sha256"]:
        raise ValueError("candidate freeze receipt changed")
    models = {}
    for name, codec in (("base", Belief), ("regime", RegimeBelief)):
        raw = (output / (name + ".npz")).read_bytes()
        model = codec.loads(raw)
        if (sha(raw) != protocol["artifacts"][name]["artifact_sha256"]
                or model.identity != protocol["artifacts"][name]["model_id"]):
            raise ValueError("frozen artifact mismatch")
        models[name] = model
    start = time.perf_counter()
    write_json(output / "START.json", dict(utc=datetime.now(timezone.utc).isoformat(),
        protocol_sha256=sha((output / "PROTOCOL.json").read_bytes()),
        python=platform.python_version(), numpy=np.__version__, local_cpu_only=True))
    command = [sys.executable, "-B", str(HERE / "historical.py"),
        "--source", str(Path(baseline_root).resolve()), "--inputs", str(output / "INPUTS.jsonl"),
        "--output", str(output / "BASELINES.jsonl.gz")]
    with (output / "baseline.stdout").open("x") as stdout, (output / "baseline.stderr").open("x") as stderr:
        completed = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=2400)
    if completed.returncode:
        raise RuntimeError("historical actor failed; original logs retained")
    baseline_seconds = time.perf_counter()-start
    inputs = [json.loads(line) for line in (output / "INPUTS.jsonl").read_text().splitlines()]
    old = [json.loads(line) for line in gzip.open(output / "BASELINES.jsonl.gz", "rt", encoding="utf-8").read().splitlines()]
    if len(inputs) != protocol["examples"] or len(old) != len(inputs):
        raise ValueError("incomplete baseline records")
    records = []
    with gzip.open(output / "RECORDS.jsonl.gz", "xt", encoding="utf-8") as stream:
        for row, baseline in zip(inputs, old):
            input_sha = sha(row["observations"].encode())
            if baseline["input_sha256"] != input_sha:
                raise ValueError("baseline observation identity mismatch")
            results = {name: consume(model, row["observations"]) for name, model in models.items()}
            record = dict(row, input_sha256=input_sha,
                scores=dict(baseline["scores"], **{k: v["score"] for k, v in results.items()}),
                prequential_log_loss=dict(baseline["prequential_log_loss"],
                                         **{k: v["prequential_log_loss"] for k, v in results.items()}),
                numeric_forward_calls=2*len(row["observations"]),
                numeric_forecast_calls=2*len(row["observations"]),
                historical_core_calls=baseline["hcsn_core_calls"])
            records.append(record)
            stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
    if source_hashes(ROOT) != protocol["source_hashes"]:
        raise ValueError("evaluated source changed during execution")
    if validate_baseline(baseline_root) != protocol["baseline_manifest"]:
        raise ValueError("historical dependencies changed during execution")
    result = aggregate(records, protocol)
    result.update(utc=datetime.now(timezone.utc).isoformat(), baseline_seconds=baseline_seconds,
        elapsed_seconds=time.perf_counter()-start,
        protocol_sha256=sha((output / "PROTOCOL.json").read_bytes()),
        records_sha256=sha((output / "RECORDS.jsonl.gz").read_bytes()),
        inputs_sha256=protocol["inputs_sha256"], source_hashes=protocol["source_hashes"],
        original_observation_steps=sum(len(r["observations"]) for r in records),
        numeric_forward_calls=sum(r["numeric_forward_calls"] for r in records),
        numeric_forecast_calls=sum(r["numeric_forecast_calls"] for r in records),
        historical_core_calls=sum(r["historical_core_calls"] for r in records),
        gradient_steps=0, optimizer_steps=0, gpu_training=False, production_adoption=False)
    write_json(output / "RESULT.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("freeze", "run"))
    parser.add_argument("--output", required=True)
    parser.add_argument("--baseline-root", required=True)
    parser.add_argument("--candidate-freeze")
    arguments = parser.parse_args()
    if arguments.mode == "freeze":
        value = freeze(arguments.output, arguments.baseline_root, arguments.candidate_freeze)
    else:
        value = run(arguments.output, arguments.baseline_root)
    print(json.dumps(value, sort_keys=True, allow_nan=False), flush=True)
