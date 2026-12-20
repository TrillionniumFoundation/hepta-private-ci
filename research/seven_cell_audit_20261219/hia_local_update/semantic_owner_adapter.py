"""Restricted diagonal Q24 candidates for the existing Python semantic owner.

Only the native f0 computes submitted updates. The host preserves a zero bias,
zero off-diagonal entries and an exact Q12 identity encoder. This research
adapter grants no native Agentd authority and does not implement dense SGD.
"""

import copy
import json
import struct
import time

import numpy as np
from build import require
from check import packed
from generate_source import Q, S
from hepta_cells.bundle import validate_local_update
from hepta_cells.component_types import digest
from hepta_cells.semantic import (
    CallableFeatureBackend,
    LocalHead,
    LocalObjective,
    SemanticBinding,
    SemanticCell,
    SharedSemanticPool,
)
from hepta_cells.semantic_component import (
    SemanticComponent,
    semantic_bundle,
    semantic_components,
)
from hepta_cells.temporal import TrainingAttemptError


def profile(dimensions, library_sha256):
    require(
        type(dimensions) is int and 1 <= dimensions <= 1024, "native dimension range"
    )
    return {
        "schema": "hepta.hia-diagonal-semantic.v1",
        "dimensions": dimensions,
        "library_sha256": library_sha256,
        "inputs": "identity on exact Q12 values in [-1,1]; no real-input quantizer",
        "targets": "exact Q12 coordinates in [-1,1]",
        "weights": "diagonal Q24 in [-1,1]; bias and offdiagonal exactly zero",
        "objective": "LocalObjective MSE = mean over rows and coordinates(error^2)",
        "update": "one row per native call; eta=2^-k; equivalent masked MSE rate=eta*d/2",
        "rounding": "project to [-1,1], then Q24 nearest, half ties toward +infinity",
    }


def binding_for(dimensions, library_sha256):
    p = profile(dimensions, library_sha256)
    return SemanticBinding(
        base=digest(["parameter-free-identity-provider", dimensions]),
        model=digest(["diagonal-output-coordinates", dimensions]),
        encoder=digest(["identity-exact-q12", dimensions]),
        tokenizer=digest("no-tokenizer-numeric-coordinates"),
        numeric_profile=digest(p),
    )


def encode_exact_q12(rows, dimensions):
    values = np.asarray(rows, dtype=np.float64)
    require(values.shape == (len(rows), dimensions), "identity feature shape")
    require(
        np.isfinite(values).all() and (np.abs(values) <= 1).all(), "Q12 input range"
    )
    scaled = values * Q
    require(
        np.array_equal(scaled, np.floor(scaled)),
        "inputs must already lie on the Q12 grid",
    )
    return values


def component(weights_q24, library_sha256, bundle=None):
    d = len(weights_q24)
    binding = binding_for(d, library_sha256)
    require(
        all(type(w) is int and -S <= w <= S for w in weights_q24), "exact Q24 weights"
    )
    pool = SharedSemanticPool()
    pool.register_backend(
        CallableFeatureBackend(
            binding, d, lambda rows: encode_exact_q12(rows, d), lambda: binding.base
        )
    )
    cell = SemanticCell(
        "mem",
        binding,
        LocalHead(np.diag(np.asarray(weights_q24) / S), np.zeros(d)),
        LocalObjective("mse", d, "diagonal-quantized-regression"),
    )
    return SemanticComponent(
        pool, cell, bundle or semantic_bundle(cell, "hia:diag:source")
    )


def weights(component, library_sha256):
    require(type(component) is SemanticComponent, "canonical semantic component")
    _ = component.identity
    cell, head = component._cell, component._cell.head
    d = cell.objective.output_dim
    require(
        cell.cell_id == "mem" and cell.binding == binding_for(d, library_sha256),
        "frozen identity encoder/profile",
    )
    require(
        cell.objective == LocalObjective("mse", d, "diagonal-quantized-regression"),
        "restricted MSE objective",
    )
    require(head.second is None and head.first.shape == (d, d), "direct square head")
    require(np.count_nonzero(head.bias) == 0, "bias is frozen at zero")
    diagonal = np.diag(head.first)
    require(
        np.array_equal(head.first, np.diag(diagonal)), "offdiagonal is frozen at zero"
    )
    scaled = diagonal * S
    require(
        (np.abs(scaled) <= S).all() and np.array_equal(scaled, np.floor(scaled)),
        "exact bounded Q24 diagonal",
    )
    return [int(v) for v in scaled]


def update_rule(dimensions, library_sha256, rows):
    return digest(
        {
            "profile": profile(dimensions, library_sha256),
            "schedule": [row["k"] for row in rows],
            "optimizer": "native diagonal projected online LMS; no hidden optimizer state",
        }
    )


def retained_training(owner, partition, source, rows, dimensions):
    require(type(rows) is list and 1 <= len(rows) <= 128, "bounded online update count")
    snapshot = owner.population_snapshot()
    versions = {v["cell_id"]: v for v in snapshot["versions"]}
    require(
        partition.cell_id == "mem"
        and versions["mem"]["identity"] == source.identity.digest,
        "current owner source",
    )
    seen, evidence = set(), []
    for row in rows:
        require(
            type(row) is dict and set(row) == {"request", "xq", "yq", "k"},
            "exact training row",
        )
        require(type(row["k"]) is int and 0 <= row["k"] <= 12, "native rate exponent")
        for name in ("xq", "yq"):
            require(
                type(row[name]) is list
                and len(row[name]) == dimensions
                and all(type(v) is int and -Q <= v <= Q for v in row[name]),
                "bounded exact Q12 sample",
            )
        require(
            type(row["request"]) is str and row["request"] not in seen,
            "unique original observation",
        )
        seen.add(row["request"])
        stored = owner.db.execute(
            "SELECT payload,receipt,status FROM intents WHERE partition=? AND request=?",
            (partition.digest, row["request"]),
        ).fetchone()
        require(
            stored is not None and stored["status"] == "committed",
            "committed training observation",
        )
        payload, receipt = json.loads(stored["payload"]), json.loads(stored["receipt"])
        require(
            payload == {"inputs": [[v / Q for v in row["xq"]]]}
            and receipt["state_applied"]
            and receipt["identity_digest"] == source.identity.digest
            and receipt["population"]["logical_epoch"]
            == versions["mem"]["logical_epoch"],
            "original source and input binding",
        )
        require(
            owner.db.execute(
                "SELECT 1 FROM population_consumed WHERE partition=? AND request=?",
                (partition.digest, row["request"]),
            ).fetchone()
            is None,
            "observation already consumed",
        )
        evidence.append(
            {
                "partition": partition.digest,
                "request": row["request"],
                "payload_sha256": digest(payload),
                "receipt_sha256": digest(receipt),
            }
        )
    return snapshot["digest"], evidence


def propose_native(owner, partition, source, rows, native, evaluation_profile):
    """Read real observations, execute native updates, return a candidate only."""
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    before = native.calls, native.coordinates, native.native_ns
    receipt = {
        "schema": "hepta.hia-diagonal-semantic-training.v1",
        "status": "started",
        "native_library_sha256": native.library_sha256,
        "completed_updates": 0,
    }
    try:
        rows = copy.deepcopy(rows)
        initial = weights(source, native.library_sha256)
        d, source_identity = len(initial), source.identity.digest
        snapshot, observations = retained_training(owner, partition, source, rows, d)
        local = source._invocation_cell()
        inputs = [np.asarray(row["xq"], dtype=np.float64) / Q for row in rows]
        backend, domain, items, _, _ = source._pool._prepare(local, inputs, len(rows))
        require(
            domain is None and np.array_equal(backend.encode(items), inputs),
            "actual identity encoder",
        )
        data = {
            "rows": rows,
            "observations": observations,
            "source_identity": source_identity,
            "target_provenance": "host-supplied Q12 targets; original owner input intents retain x only",
        }
        receipt.update(
            source_identity=source_identity,
            dataset=data,
            dataset_sha256=digest(data),
            profile=profile(d, native.library_sha256),
            initial_q24=initial,
            owner_source_population_digest=snapshot,
        )
        current = list(initial)
        for row in rows:
            # No host-computed gradient enters these three buffers.
            current = native.call(
                packed(current, "i"),
                b"\x6d" * (4 * d),
                struct.pack("<QQ", row["k"], d) + packed(row["xq"] + row["yq"], "h"),
            )
            receipt["completed_updates"] += 1
        require(
            owner.population_snapshot()["digest"] == snapshot,
            "owner versions changed during proposal",
        )
        require(
            source.identity.digest == source_identity
            and weights(source, native.library_sha256) == initial,
            "parent changed",
        )
        cell = SemanticCell(
            "mem",
            local.binding,
            LocalHead(np.diag(np.asarray(current) / S), np.zeros(d)),
            local.objective,
            local.budget,
        )
        bundle = source.bundle.successor(
            "hia:diag:candidate",
            semantic_components(cell),
            receipt["dataset_sha256"],
            update_rule(d, native.library_sha256, rows),
            evaluation_profile,
        )
        validate_local_update("shared_semantic", source.bundle, bundle)
        candidate = SemanticComponent(source._pool, cell, bundle)
        require(
            weights(candidate, native.library_sha256) == current,
            "published exact native diagonal",
        )
        receipt.update(
            status="completed_candidate_only",
            final_q24=current,
            candidate_identity=candidate.identity.digest,
            source_bundle=source.bundle.digest(),
            candidate_bundle=candidate.bundle.digest(),
        )
        return candidate, receipt
    except Exception as error:
        receipt.update(status="failed", error=f"{type(error).__name__}: {error}")
        raise TrainingAttemptError(str(error), receipt) from error
    finally:
        receipt.update(
            native_calls=native.calls - before[0],
            coordinates=native.coordinates - before[1],
            native_span_ns=native.native_ns - before[2],
            wall_ns=time.perf_counter_ns() - started,
            process_cpu_ns=time.process_time_ns() - cpu,
            cost_scope="actual native calls/coordinates and host spans; no hardware FLOP or energy claim",
        )
