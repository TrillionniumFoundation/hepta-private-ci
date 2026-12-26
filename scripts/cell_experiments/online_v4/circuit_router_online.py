"""Append authorized A observations without regenerating earlier graph searches.

The caller pins every restored state independently. The state is an engineering
training artifact: it grants no source authority, adoption, or FinalUse.
"""

import copy
from dataclasses import asdict
import hashlib
from pathlib import Path
import time

import numpy as np

from . import circuit_router as batch
from .circuit_contract import digest, is_sha, require, validate, write_new


SCHEMA = "hepta.online-router-state.v1"
HISTORY_SCHEMA = "hepta.online-router-history-state.v1"
COUNTERS = (
    "search_model_calls",
    "search_verifier_calls",
    "search_input_tokens",
    "search_output_tokens",
)


def state_schema(plan):
    return (
        HISTORY_SCHEMA if isinstance(plan, batch.VisibleHistoryRouterPlan) else SCHEMA
    )


def _binding(plan, graphs, cells, budget, execution_profile):
    batch._validate_plan(plan)
    require(
        execution_profile in ("verified_v4", "local_last_answer_v1"),
        "unsupported router training execution profile",
    )
    require(
        isinstance(graphs, list) and 1 <= len(graphs) <= 32,
        "bounded declared graph search required",
    )
    require(
        len({graph.graph_id for graph in graphs}) == len(graphs)
        and len({(graph.path, graph.edges) for graph in graphs}) == len(graphs),
        "duplicate graph identity or topology",
    )
    for graph in graphs:
        validate(cells, graph, budget)
    return {
        "plan": asdict(plan),
        "graphs": [asdict(graph) for graph in graphs],
        "cells": {name: asdict(cell) for name, cell in sorted(cells.items())},
        "budget": asdict(budget),
        "execution_profile": execution_profile,
        "source_sha256": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (Path(batch.__file__), Path(__file__))
        },
        "objective": "sum squared per-task graph utility error + ridge * all coefficients squared",
        "features": (
            batch.feature_spec(plan)
            if isinstance(plan, batch.VisibleHistoryRouterPlan)
            else "fixed per-prompt lexical hashes; per-row L2 normalization; regularized unit bias"
        ),
    }


def _numerically_consistent(gram, rhs, inverse, weights, ridge):
    hessian = gram + ridge * np.eye(len(gram))
    if not all(np.isfinite(value).all() for value in (hessian, rhs, inverse, weights)):
        return False
    precision_error = np.linalg.norm(hessian @ inverse - np.eye(len(gram)), ord=np.inf)
    residual = np.linalg.norm(hessian @ weights.T - rhs, ord=np.inf)
    scale = max(
        1.0,
        np.linalg.norm(hessian, ord=np.inf) * np.linalg.norm(weights, ord=1),
        np.linalg.norm(rhs, ord=np.inf),
    )
    return bool(
        np.isfinite((precision_error, residual, scale)).all()
        and precision_error <= 5e-8
        and residual <= 5e-10 * scale
        and np.allclose(inverse, inverse.T, rtol=1e-12, atol=1e-12)
    )


def _validate_moments(gram, rhs, yty, row_count):
    """Check representable sample geometry, without authenticating historical rows."""
    augmented = np.block([[gram, rhs], [rhs.T, yty]])
    diagonal = np.diag(augmented)
    require(np.all(diagonal >= 0), "negative prior moment energy")
    require(
        np.all((diagonal == 0) | (diagonal >= np.finfo(np.float64).tiny)),
        "subnormal moment energy has insufficient relative precision",
    )
    # A coordinate with exactly zero squared energy has no nonzero samples.
    zero = diagonal == 0
    require(
        np.all(augmented[zero, :] == 0) and np.all(augmented[:, zero] == 0),
        "zero prior moment energy has nonzero cross moments",
    )
    active = ~zero
    scales = np.sqrt(diagonal[active])
    large = np.maximum(scales[:, None], scales[None, :])
    small = np.minimum(scales[:, None], scales[None, :])
    # Divide by the larger factor first: representable, valid cross moments
    # cannot overflow merely because two coordinates use different units.
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        correlation = (augmented[np.ix_(active, active)] / large) / small
    tolerance = 64 * np.finfo(np.float64).eps * max(row_count, len(augmented))
    require(
        np.isfinite(correlation).all()
        and np.all(np.abs(correlation) <= 1 + tolerance)
        and np.allclose(correlation, correlation.T, rtol=0, atol=tolerance),
        "invalid prior normalized cross moments",
    )
    require(gram[-1, -1] == row_count, "prior unit bias differs from row count")
    with np.errstate(over="ignore", invalid="ignore"):
        energy = float(np.trace(gram[:-1, :-1]))
    require(np.isfinite(energy), "prior feature energy is not representable")
    normalized_rows = round(energy)
    require(
        0 <= normalized_rows <= row_count
        and abs(energy - normalized_rows) <= tolerance * max(1, row_count),
        "prior features do not have per-row unit or zero energy",
    )
    eigenvalues = np.linalg.eigvalsh((correlation + correlation.T) * 0.5)
    threshold = tolerance * max(1.0, float(np.linalg.norm(correlation, ord=np.inf)))
    require(
        eigenvalues[0] >= -threshold
        and np.count_nonzero(eigenvalues > threshold) <= row_count,
        "prior sufficient statistics are not feasible for the declared rows",
    )


def _restore(previous_state, expected_digest, binding, width, outputs):
    require(
        (previous_state is None) == (expected_digest is None),
        "restored state and independent expected digest are required together",
    )
    if previous_state is None:
        inverse = np.eye(width) / binding["plan"]["ridge"]
        require(np.isfinite(inverse).all(), "ridge inverse is not representable")
        return {
            "rows": [],
            "batches": [],
            "gram": np.zeros((width, width)),
            "rhs": np.zeros((width, outputs)),
            "yty": np.zeros((outputs, outputs)),
            "inverse": inverse,
            "weights": np.zeros((outputs, width)),
        }
    require(
        isinstance(previous_state, dict)
        and is_sha(expected_digest)
        and digest(previous_state) == expected_digest,
        "restored state identity differs",
    )
    state = copy.deepcopy(previous_state)
    require(
        state.get("schema") == state_schema(batch.restore_plan(binding["plan"]))
        and digest(state.get("binding")) == digest(binding),
        "router model, graph, objective, runtime or feature binding changed",
    )
    rows = state.get("rows")
    require(
        isinstance(rows, list) and 1 <= len(rows) <= 4096, "invalid prior row count"
    )
    require(
        all(
            isinstance(row, dict)
            and set(row) == {"task_id", "record_id", "record_digest"}
            and all(
                isinstance(row[key], str) and 0 < len(row[key].encode()) <= 512
                for key in ("task_id", "record_id")
            )
            and is_sha(row["record_digest"])
            for row in rows
        ),
        "invalid prior row identity",
    )
    require(
        all(
            len({row[key] for row in rows}) == len(rows)
            for key in ("task_id", "record_id")
        ),
        "duplicate prior training rows",
    )
    batches = state.get("batches")
    require(
        isinstance(batches, list)
        and 1 <= len(batches) <= len(rows)
        and all(
            isinstance(item, dict)
            and is_sha(item.get("batch_plan_digest"))
            and is_sha(item.get("batch_search_digest"))
            and type(item.get("row_count")) is int
            and 1 <= item["row_count"] <= 4096
            and all(type(item.get(key)) is int and item[key] >= 0 for key in COUNTERS)
            for item in batches
        )
        and sum(item["row_count"] for item in batches) == len(rows),
        "invalid inherited batch inventory",
    )
    matrices = {}
    for key, shape in (
        ("gram", (width, width)),
        ("rhs", (width, outputs)),
        ("yty", (outputs, outputs)),
        ("inverse", (width, width)),
        ("weights", (outputs, width)),
    ):
        raw = state.get(key)
        require(
            isinstance(raw, list)
            and len(raw) == shape[0]
            and all(
                isinstance(row, list)
                and len(row) == shape[1]
                and all(type(item) in (int, float) for item in row)
                for row in raw
            ),
            "invalid prior numeric matrix " + key,
        )
        try:
            value = np.asarray(raw, dtype=np.float64)
        except (OverflowError, TypeError, ValueError) as error:
            raise ValueError("invalid prior " + key) from error
        require(
            value.shape == shape and np.isfinite(value).all(), "invalid prior " + key
        )
        matrices[key] = value
    _validate_moments(matrices["gram"], matrices["rhs"], matrices["yty"], len(rows))
    require(
        _numerically_consistent(
            matrices["gram"],
            matrices["rhs"],
            matrices["inverse"],
            matrices["weights"],
            binding["plan"]["ridge"],
        ),
        "prior RLS state does not solve the declared objective",
    )
    return {"rows": rows, "batches": batches, **matrices}


def fit_incremental_router(
    records,
    graphs,
    cells,
    budget,
    generate,
    verify,
    output_dir,
    *,
    plan,
    previous_state=None,
    expected_state_digest=None,
    execution_profile="verified_v4",
):
    """Return the cumulative FrozenRouter, cost report, and independently pinnable state.

    A generation callback runs only for the new batch. Use the returned router
    for subsequent routing; batch/ROUTER.json intentionally describes only the
    new observations. Restoring a different model or feature epoch requires a
    separate full fit, because old counterfactual outcomes are then stale.
    """
    started, cpu_started = time.perf_counter(), time.process_time()
    binding = _binding(plan, graphs, cells, budget, execution_profile)
    state = _restore(
        previous_state,
        expected_state_digest,
        binding,
        plan.feature_dimensions + 1,
        len(graphs),
    )
    require(
        isinstance(records, list)
        and 1 <= len(records) <= 4096
        and len(state["rows"]) + len(records) <= 4096,
        "bounded cumulative A records required",
    )
    require(
        all(
            row.get("split") == "train"
            and row.get("authorization", {}).get("training_allowed") is True
            for row in records
        ),
        "router fitting accepts authorized A only",
    )
    added = [
        {
            "task_id": row["task_id"],
            "record_id": row["record_id"],
            "record_digest": digest(row),
        }
        for row in records
    ]
    all_rows = state["rows"] + added
    require(
        all(
            isinstance(row[key], str) and 0 < len(row[key].encode()) <= 512
            for row in all_rows
            for key in ("task_id", "record_id")
        ),
        "invalid training row identity",
    )
    require(
        all(
            len({row[key] for row in all_rows}) == len(all_rows)
            for key in ("task_id", "record_id")
        ),
        "duplicate or replaced A row; read the retained prior result instead of replaying",
    )
    validation_wall = time.perf_counter() - started
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=False)
    plan_record = {
        "schema": "hepta.incremental-router-plan.v1",
        "binding_digest": digest(binding),
        "parent_state_digest": expected_state_digest,
        "prior_rows": len(state["rows"]),
        "new_rows": added,
        "objective": binding["objective"],
        "prior_generation_reexecution": False,
    }
    write_new(directory / "ONLINE_PLAN.json", plan_record)
    new_router, search = batch.fit_router(
        records,
        graphs,
        cells,
        budget,
        generate,
        verify,
        directory / "batch",
        plan=plan,
        execution_profile=execution_profile,
    )
    tick, cpu = time.perf_counter(), time.process_time()
    observations = {
        (row["task_id"], row["graph_id"]): row for row in search["observations"]
    }
    require(
        len(observations) == len(records) * len(graphs),
        "incomplete new graph observations",
    )
    gram, rhs, yty = (state[key] for key in ("gram", "rhs", "yty"))
    inverse, weights = state["inverse"], state["weights"]
    recursive_valid = True
    for record in records:
        x, _ = batch.router_features(record, plan)
        y = np.asarray(
            [observations[(record["task_id"], g.graph_id)]["utility"] for g in graphs]
        )
        gram += np.outer(x, x)
        rhs += np.outer(x, y)
        yty += np.outer(y, y)
        if recursive_valid:
            projected = inverse @ x
            denominator = 1 + x @ projected
            recursive_valid = bool(np.isfinite(denominator) and denominator > 0)
            if recursive_valid:
                weights += np.outer(y - weights @ x, projected / denominator)
                inverse -= np.outer(projected, projected) / denominator
    fallback = not recursive_valid or not _numerically_consistent(
        gram, rhs, inverse, weights, plan.ridge
    )
    if fallback:
        hessian = gram + plan.ridge * np.eye(len(gram))
        weights = np.linalg.solve(hessian, rhs).T
        inverse = np.linalg.solve(hessian, np.eye(len(gram)))
    require(
        _numerically_consistent(gram, rhs, inverse, weights, plan.ridge),
        "updated RLS state cannot solve the declared objective",
    )
    # A successful update must satisfy the same geometry gate as its next
    # restore. Search attempts survive a failure; no usable state is published.
    _validate_moments(gram, rhs, yty, len(all_rows))
    solve_wall, solve_cpu = time.perf_counter() - tick, time.process_time() - cpu
    history = state["batches"] + [
        {
            "batch_plan_digest": search["plan_digest"],
            "batch_search_digest": digest(search),
            "row_count": len(records),
            **{key: search[key] for key in COUNTERS},
        }
    ]
    cumulative = {
        "schema": state_schema(plan),
        "binding": binding,
        "parent_state_digest": expected_state_digest,
        "rows": all_rows,
        "batches": history,
        **{
            key: value.tolist()
            for key, value in (
                ("gram", gram),
                ("rhs", rhs),
                ("yty", yty),
                ("inverse", inverse),
                ("weights", weights),
            )
        },
    }
    cumulative_digest = digest(cumulative)
    router_record = copy.deepcopy(new_router.record)
    router_record.update(
        weights=weights.tolist(),
        training_plan_digest=digest(plan_record),
        training_record_digests=[row["record_digest"] for row in all_rows],
        training_task_ids=[row["task_id"] for row in all_rows],
        incremental_state_digest=cumulative_digest,
    )
    router = batch.FrozenRouter(router_record, digest(router_record))
    write_new(directory / "ONLINE_ROUTER.json", router.record)
    write_new(directory / "STATE.json", cumulative)
    report = {
        "schema": "hepta.incremental-router-result.v1",
        "status": "COMPLETE",
        "plan_digest": digest(plan_record),
        "parent_state_digest": expected_state_digest,
        "state_digest": cumulative_digest,
        "router_digest": router.expected_digest,
        "batch_search_digest": digest(search),
        "new_rows": len(records),
        "cumulative_rows": len(all_rows),
        "marginal_search_cost": {key: search[key] for key in COUNTERS},
        "cumulative_search_cost": {
            key: sum(item[key] for item in history) for key in COUNTERS
        },
        "prior_rows_regenerated": 0,
        "state_validation_wall_seconds": validation_wall,
        "statistics_update_wall_seconds": solve_wall,
        "statistics_update_cpu_seconds": solve_cpu,
        "direct_solve_fallback": fallback,
        "body_wall_seconds": time.perf_counter() - started,
        "body_cpu_seconds": time.process_time() - cpu_started,
        "cost_scope": "body includes fresh batch search, its solve, state validation, RLS, and state/router writes; outer caller measures final report write and process lifecycle",
        "scientific_qualification": False,
        "scope": "same fixed graph and Cell outcomes; prompt-router coefficients only; not Cell-weight learning or learned-Circuit superiority",
    }
    write_new(directory / "ONLINE_SEARCH.json", report)
    return router, report, cumulative
