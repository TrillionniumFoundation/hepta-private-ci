"""Exercise retained heads through the existing experimental SQLite CellOwner."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

from .lifecycle import Budget, CellOwner, Partition
from .retention import RetentionBank
from .retention_controls import Monolith
from .semantic import CallableFeatureBackend, LocalObjective, SemanticBinding
from .semantic import SemanticCell, SharedSemanticPool, _digest
from .semantic_component import SemanticComponent, semantic_bundle
from .software_retention import BoundSoftwareBank, validate_encoder


def restore(root, specification):
    families = dict(monolith=Monolith, factor=RetentionBank, software=BoundSoftwareBank)
    if specification["kind"] not in families:
        raise ValueError("unknown checkpoint model family")
    cls = families[specification["kind"]]
    kwargs = (
        dict(encoder_identity=specification["encoder_identity"])
        if specification["kind"] == "software"
        else {}
    )
    model, cursor = cls.restore(
        root / specification["checkpoint"],
        manifest_sha256=specification["checkpoint_sha256"],
        plan_sha256=specification["plan_sha256"],
        **kwargs,
    )
    if model.digest != specification["model_digest"] or cursor != 3:
        raise ValueError("next use requires the sealed post-C model")
    return model


def components(model, specification, calls):
    width = model.head(model.tasks[0]).first.shape[0]
    pin = _digest("numeric-identity-features-v1", width)
    binding = SemanticBinding(*(pin for _ in range(5)))
    target, domain = "declared-numeric-function", "retention-numeric"
    if specification["kind"] == "software":
        if (
            not isinstance(model, BoundSoftwareBank)
            or validate_encoder(specification["encoder_identity"]) != model.encoder_json
        ):
            raise ValueError(
                "software next use requires the committed encoder identity"
            )
        binding, pin = model.semantic_binding, model.semantic_binding.base
        target, domain = "goal_error", "retention-software"
    pool = SharedSemanticPool()

    def encode(rows):
        calls["encoder_calls"] += 1
        return np.asarray(rows, dtype=np.float64)

    pool.register_backend(CallableFeatureBackend(binding, width, encode, lambda: pin))
    result = {}
    for task in model.tasks:
        cell = SemanticCell(
            task, binding, model.head(task), LocalObjective("mse", 1, target)
        )
        component = SemanticComponent(pool, cell, semantic_bundle(cell, model.digest))
        partition = Partition(domain, specification["identity"], task, "next-use")
        result[task] = partition, component
    return result


def cold(directory):
    root = Path(directory)
    specification = json.loads((root / "NEXT_USE.json").read_text())
    model = restore(root, specification)
    counters = {"encoder_calls": 0}
    ports = components(model, specification, counters)
    owner = CellOwner(root / "owner.sqlite")
    replay, fresh = {}, {}
    try:
        for task, (partition, component) in ports.items():
            payload = {"inputs": specification["inputs"][task][:2]}
            replay[task] = owner.step(partition, component, "original", payload)
        replay_calls = counters["encoder_calls"]
        for task, (partition, component) in ports.items():
            fresh[task] = owner.step(
                partition,
                component,
                "fresh-after-reopen",
                {"inputs": specification["inputs"][task][2:4]},
            )
    finally:
        owner.close()
    return dict(
        model_digest=model.digest,
        replay=replay,
        fresh=fresh,
        replay_encoder_calls=replay_calls,
        fresh_encoder_calls=counters["encoder_calls"] - replay_calls,
    )


def qualify_next_use(directory, model, specification, inputs):
    """Record original serving, cold replay and actual fresh inference, with no labels."""
    root = Path(directory)
    specification = dict(
        specification, inputs={t: x.tolist() for t, x in inputs.items()}
    )
    raw = json.dumps(specification, sort_keys=True, allow_nan=False).encode()
    with (root / "NEXT_USE.json").open("xb") as stream:
        stream.write(raw)
    counters = {"encoder_calls": 0}
    ports = components(model, specification, counters)
    owner = CellOwner(root / "owner.sqlite")
    originals = {}
    try:
        for task, (partition, component) in ports.items():
            owner.create(
                partition,
                component,
                budget=Budget(max_elapsed_ms=60000, max_work_units=1000000),
                total_work_units=2000000,
            )
            originals[task] = owner.step(
                partition,
                component,
                "original",
                {"inputs": specification["inputs"][task][:2]},
            )
            if originals[task]["status"] != "committed":
                raise RuntimeError("original next-use inference did not commit")
    finally:
        owner.close()
    started = time.perf_counter_ns()
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "hepta_cells.retention_next_use",
            "--cold",
            str(root.resolve()),
        ],
        cwd=Path(__file__).parents[1],
        capture_output=True,
        text=True,
        timeout=60,
    )
    record = dict(
        returncode=process.returncode,
        stdout=process.stdout,
        stderr=process.stderr,
        wall_ns=time.perf_counter_ns() - started,
    )
    with (root / "COLD_PROCESS.json").open("x") as stream:
        json.dump(record, stream, sort_keys=True)
    if process.returncode != 0:
        raise RuntimeError("cold execution failed; original process evidence retained")
    observed = json.loads(process.stdout)
    if observed["replay"] != originals or observed["replay_encoder_calls"] != 0:
        raise RuntimeError(
            "cold replay changed original receipts or repeated inference"
        )
    if observed["fresh_encoder_calls"] != len(model.tasks):
        raise RuntimeError(
            "fresh request did not execute one actual encoder call per task"
        )
    for task in model.tasks:
        receipt = observed["fresh"][task]
        if receipt["status"] != "committed":
            raise RuntimeError("post-recovery next use did not commit")
        actual = np.asarray(receipt["output"]["logits"])
        expected = model.head(task).predict(inputs[task][2:4])
        if not np.array_equal(actual, expected):
            raise RuntimeError("cold checkpoint changed fresh predictions")
    return dict(
        checkpoint_digest=model.digest,
        input_sha256=hashlib.sha256(raw).hexdigest(),
        original_encoder_calls=counters["encoder_calls"],
        cold_replay_encoder_calls=0,
        fresh_encoder_calls=observed["fresh_encoder_calls"],
        replay_receipts_equal=True,
        fresh_predictions_equal=True,
        cold_process_wall_ns=record["wall_ns"],
        feature_execution="archived committed features; no foundation-model reload",
        scope="experimental Python CellOwner, not native daemon adoption",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cold", required=True)
    print(json.dumps(cold(parser.parse_args().cold), allow_nan=False))
