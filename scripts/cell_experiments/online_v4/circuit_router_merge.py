"""Merge disjoint, independently pinned router epochs without replaying Cells.

This exchanges unregularized sufficient statistics in one common coordinate
system. It neither authenticates the producers nor hides their training data.
Source authority, present consent, independent utility and FinalUse remain the
caller's separate obligations. Cell parameters and graph topology stay fixed.
"""

import copy
from dataclasses import asdict
import hashlib
from pathlib import Path
import time

import numpy as np

from .. import data
from . import circuit_router as batch, circuit_router_online as online
from .circuit_contract import digest, is_sha, require, write_new


MAX_STATES = 32
MAX_INPUT_BYTES = 16 * 1024 * 1024


def merge_router_states(
    states,
    expected_state_digests,
    graphs,
    cells,
    budget,
    output_dir,
    *,
    plan,
    execution_profile="verified_v4",
):
    """Return a frozen router, a cost report and an append-compatible state.

    Every expected digest comes from the caller's independently retained pin.
    Parents are sorted by that digest so network arrival order cannot choose a
    different FP64 reduction order. Overlapping cumulative states are refused;
    subtracting an alleged shared ancestor would need a different contract.
    """
    started, cpu_started = time.perf_counter(), time.process_time()
    require(
        isinstance(states, list)
        and 2 <= len(states) <= MAX_STATES
        and isinstance(expected_state_digests, list)
        and len(states) == len(expected_state_digests)
        and all(is_sha(pin) for pin in expected_state_digests)
        and len(set(expected_state_digests)) == len(states),
        "two to 32 distinct states and independent pins required",
    )
    directory = Path(output_dir)
    require(not directory.exists(), "merge output already exists")
    binding = online._binding(plan, graphs, cells, budget, execution_profile)
    width, outputs = plan.feature_dimensions + 1, len(graphs)
    parents = sorted(zip(expected_state_digests, states, strict=True))
    parent_set = set(expected_state_digests)
    rows, history, restored = [], [], []
    input_bytes = 0
    for pin, state in parents:
        input_bytes += len(data.canonical(state))
        require(input_bytes <= MAX_INPUT_BYTES, "merge input byte limit exceeded")
        part = online._restore(state, pin, binding, width, outputs)
        ancestor = state.get("parent_state_digest")
        merge_parents = state.get("merge_parent_state_digests", [])
        require(
            "parent_state_digest" in state
            and (ancestor is None or is_sha(ancestor))
            and ("merge_parent_state_digests" in state)
            == ("merge_plan_digest" in state)
            and isinstance(merge_parents, list)
            and all(is_sha(value) for value in merge_parents)
            and len(set(merge_parents)) == len(merge_parents)
            and (
                "merge_parent_state_digests" not in state
                or 2 <= len(merge_parents) <= MAX_STATES
                and ancestor is None
                and is_sha(state.get("merge_plan_digest"))
            ),
            "invalid source state lineage",
        )
        require(
            ancestor not in parent_set and not parent_set.intersection(merge_parents),
            "source state already includes another supplied parent",
        )
        rows.extend(part["rows"])
        history.extend(part["batches"])
        require(len(rows) <= 4096, "bounded cumulative A records required")
        restored.append(part)
    for key in ("task_id", "record_id", "record_digest"):
        require(
            len({row[key] for row in rows}) == len(rows),
            "overlapping or aliased training rows: " + key,
        )
    for key in ("batch_plan_digest", "batch_search_digest"):
        require(
            len({item[key] for item in history}) == len(history),
            "replayed training batch: " + key,
        )
    validation_wall = time.perf_counter() - started
    tick, cpu = time.perf_counter(), time.process_time()
    gram = np.zeros((width, width))
    rhs = np.zeros((width, outputs))
    yty = np.zeros((outputs, outputs))
    with np.errstate(over="ignore", invalid="ignore"):
        for part in restored:
            gram += part["gram"]
            rhs += part["rhs"]
            yty += part["yty"]
    require(
        all(np.isfinite(value).all() for value in (gram, rhs, yty)),
        "merged statistics are not finite",
    )
    online._validate_moments(gram, rhs, yty, len(rows))
    # Each parent stores X'X, not X'X + ridge*I. Add the global prior once.
    hessian = gram + plan.ridge * np.eye(width)
    weights = np.linalg.solve(hessian, rhs).T
    inverse = np.linalg.solve(hessian, np.eye(width))
    require(
        online._numerically_consistent(gram, rhs, inverse, weights, plan.ridge),
        "merged state cannot solve the common objective",
    )
    solve_wall, solve_cpu = time.perf_counter() - tick, time.process_time() - cpu
    parent_digests = [pin for pin, _ in parents]
    merge_plan = {
        "schema": "hepta.router-merge-plan.v1",
        "binding_digest": digest(binding),
        "parent_state_digests": parent_digests,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "row_count": len(rows),
        "reduction": "ascending parent digest; sequential FP64 sum of unregularized moments",
        "objective": binding["objective"],
        "prior_generation_reexecution": False,
    }
    state = {
        "schema": online.SCHEMA,
        "binding": binding,
        "parent_state_digest": None,
        "merge_parent_state_digests": parent_digests,
        "merge_plan_digest": digest(merge_plan),
        "rows": rows,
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
    state_digest = digest(state)
    # Apply the original cold-restore gate before publishing a usable state.
    online._restore(state, state_digest, binding, width, outputs)
    router_record = {
        "schema": "hepta.prompt-graph-router.v4",
        "plan": asdict(plan),
        "graphs": [asdict(graph) for graph in graphs],
        "weights": weights.tolist(),
        "cell_registry_digest": digest(
            {name: asdict(cell) for name, cell in sorted(cells.items())}
        ),
        "budget_digest": digest(asdict(budget)),
        "training_plan_digest": digest(merge_plan),
        "training_record_digests": [row["record_digest"] for row in rows],
        "training_task_ids": [row["task_id"] for row in rows],
        "feature_spec": "signed SHA256 lexical hashes of original prompt; L2 normalize; bias=1",
        "training_only": "A",
        "frozen": True,
        "incremental_state_digest": state_digest,
    }
    router = batch.FrozenRouter(router_record, digest(router_record))
    directory.mkdir(parents=True, exist_ok=False)
    write_new(directory / "MERGE_PLAN.json", merge_plan)
    write_new(directory / "ONLINE_ROUTER.json", router.record)
    write_new(directory / "STATE.json", state)
    report = {
        "schema": "hepta.router-merge-result.v1",
        "status": "COMPLETE",
        "plan_digest": digest(merge_plan),
        "parent_state_digests": parent_digests,
        "state_digest": state_digest,
        "router_digest": router.expected_digest,
        "cumulative_rows": len(rows),
        "source_state_count": len(states),
        "serialized_input_bytes": input_bytes,
        "marginal_search_cost": dict.fromkeys(online.COUNTERS, 0),
        "cumulative_search_cost": {
            key: sum(item[key] for item in history) for key in online.COUNTERS
        },
        "prior_rows_regenerated": 0,
        "state_validation_wall_seconds": validation_wall,
        "statistics_merge_wall_seconds": solve_wall,
        "statistics_merge_cpu_seconds": solve_cpu,
        "body_wall_seconds": time.perf_counter() - started,
        "body_cpu_seconds": time.process_time() - cpu_started,
        "cost_scope": "input validation, merge, solve, cold-restore gate and state/router writes; caller measures transport and final report publication",
        "full_system_cost_complete": False,
        "full_system_cost_known": False,
        "scientific_qualification": False,
        "source_authority_reverified": False,
        "scope": "same fixed graph and Cells; disjoint pinned router statistics only; no privacy, Byzantine robustness, Cell-weight learning, adoption or reward claim",
    }
    write_new(directory / "MERGE.json", report)
    return router, report, copy.deepcopy(state)
