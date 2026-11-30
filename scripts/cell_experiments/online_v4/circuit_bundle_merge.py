"""Combine pinned router statistics into the existing blind bundle format.

No Cell is constructed or called. Model and runtime bytes are checked locally;
source consent, producer identity and utility remain separate caller decisions.
The exact original outer state schema is retained for unmodified append callers.
"""

from copy import deepcopy
from dataclasses import asdict
import hashlib
import os
from pathlib import Path
import time

from .. import coding_sft, data
from . import circuit_bundle as circuit, circuit_bundle_online as bundles
from . import (
    circuit_router,
    circuit_router_merge as merge,
    circuit_router_online as online,
)
from .circuit_contract import digest, is_sha, require


def _contract(bundle):
    return {
        "models": bundle["models"],
        "runtime": bundle["runtime"],
        "runtime_binding": bundle.get("runtime_binding"),
        "plan": bundle["router"]["plan"],
        "graphs": bundle["router"]["graphs"],
        "budget": bundle["budget"],
    }


def _lineage(source, state_pins, bundle_pins):
    bundle = source["bundle"]
    fields = (
        "merge_parent_bundle_digests",
        "merge_parent_bundle_state_digests",
        "merge_plan_digest",
    )
    present = [field in bundle for field in fields]
    require(not any(present) or all(present), "incomplete bundle merge lineage")
    inherited_bundles, inherited_states = [], []
    if all(present):
        inherited_bundles, inherited_states = (bundle[field] for field in fields[:2])
        require(
            bundle.get("parent") is None
            and source["parent_state_digest"] is None
            and is_sha(bundle["merge_plan_digest"])
            and all(
                isinstance(values, list)
                and 2 <= len(values) <= merge.MAX_STATES
                and all(is_sha(value) for value in values)
                and len(set(values)) == len(values)
                for values in (inherited_bundles, inherited_states)
            )
            and len(inherited_bundles) == len(inherited_states),
            "invalid bundle merge lineage",
        )
    require(
        source["parent_state_digest"] not in state_pins
        and bundle.get("parent") not in bundle_pins
        and not state_pins.intersection(inherited_states)
        and not bundle_pins.intersection(inherited_bundles),
        "source bundle already includes another supplied parent",
    )


def merge_bundle_states(
    state_paths,
    expected_state_digests,
    materials,
    out,
    *,
    runtime_artifacts_root=None,
):
    """Return a normal BUNDLE with a resumable original ROUTER_STATE.json.

    The pins identify complete retained bundle states, independently of the
    source paths. Multi-parent custody is explicit in the bundle and merge plan;
    neither original single-parent field names an arbitrary source as parent.
    """
    started, cpu_started = time.perf_counter(), time.process_time()
    require(os.name == "posix", "bundle merge requires POSIX regular-file custody")
    require(
        isinstance(state_paths, list)
        and 2 <= len(state_paths) <= merge.MAX_STATES
        and isinstance(expected_state_digests, list)
        and len(state_paths) == len(expected_state_digests)
        and all(is_sha(pin) for pin in expected_state_digests)
        and len(set(expected_state_digests)) == len(state_paths),
        "two to 32 bundle-state paths and independent distinct pins required",
    )
    directory = Path(out)
    require(not directory.exists(), "bundle merge output already exists")
    sources, input_bytes = [], 0
    for pin, path in sorted(zip(expected_state_digests, state_paths, strict=True)):
        source = bundles._read_pinned_state(path, pin)
        input_bytes += len(data.canonical(source))
        require(
            input_bytes <= merge.MAX_INPUT_BYTES,
            "bundle merge input byte limit exceeded",
        )
        actual = circuit.checked_bundle(
            source["bundle"], materials, runtime_artifacts_root=runtime_artifacts_root
        )
        require(actual == source["bundle_digest"], "retained bundle digest differs")
        if sources:
            require(
                _contract(source["bundle"]) == _contract(sources[0][1]["bundle"]),
                "source models, runtime, plan, graphs or budget differ",
            )
        sources.append((pin, source))
    common = _contract(sources[0][1]["bundle"])
    models = deepcopy(common["models"])
    budget = circuit.Budget(**common["budget"])
    graphs = [circuit._graph(row) for row in common["graphs"]]
    plan = circuit_router.restore_plan(common["plan"])
    cells = circuit._registry(models, budget)
    binding = online._binding(plan, graphs, cells, budget, circuit.PROFILE)
    state_pins = set(expected_state_digests)
    bundle_pins = {source["bundle_digest"] for _, source in sources}
    require(len(bundle_pins) == len(sources), "duplicate source bundles")
    inputs, inner_states, inner_pins = {}, [], []
    row_count = 0
    for _, source in sources:
        _lineage(source, state_pins, bundle_pins)
        bundle, state, pin = (
            source["bundle"],
            source["router_state"],
            source["router_state_digest"],
        )
        restored = online._restore(
            state, pin, binding, plan.feature_dimensions + 1, len(graphs)
        )
        router = bundle["router"]
        require(
            pin == router.get("incremental_state_digest")
            and state["weights"] == router["weights"]
            and [row["record_digest"] for row in restored["rows"]]
            == router["training_record_digests"]
            and [row["task_id"] for row in restored["rows"]]
            == router.get("training_task_ids"),
            "retained bundle, router and state differ",
        )
        row_count += len(restored["rows"])
        require(row_count <= 4096, "bounded cumulative A records required")
        for row in bundle["router_training_inputs"]:
            key = row["record_sha256"]
            require(key not in inputs, "overlapping bundle training records")
            inputs[key] = deepcopy(row)
        inner_states.append(state)
        inner_pins.append(pin)
    router, report, state = merge.merge_router_states(
        inner_states,
        inner_pins,
        graphs,
        cells,
        budget,
        directory,
        plan=plan,
        execution_profile=circuit.PROFILE,
    )
    merge_plan = {
        "schema": "hepta.circuit-bundle-merge-plan.v1",
        "sources": [
            {
                "bundle_state_digest": pin,
                "bundle_digest": source["bundle_digest"],
                "router_state_digest": source["router_state_digest"],
            }
            for pin, source in sources
        ],
        "contract_digest": digest(common),
        "router_merge_plan_digest": report["plan_digest"],
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_authority_reverified": False,
    }
    bundle = {
        "schema": circuit.SCHEMA,
        "family": circuit.FAMILY,
        "parent": None,
        "merge_parent_bundle_digests": sorted(bundle_pins),
        "merge_parent_bundle_state_digests": sorted(state_pins),
        "merge_plan_digest": digest(merge_plan),
        "router_training_inputs": [
            inputs[row["record_digest"]] for row in state["rows"]
        ],
        "budget": asdict(budget),
        "models": models,
        "runtime": deepcopy(common["runtime"]),
        "router": router.record,
        "router_sha256": router.expected_digest,
    }
    if common["runtime_binding"] is not None:
        bundle["runtime_binding"] = deepcopy(common["runtime_binding"])
    bundle_digest = circuit.checked_bundle(
        bundle, materials, runtime_artifacts_root=runtime_artifacts_root
    )
    persisted = {
        "schema": bundles.SCHEMA,
        "parent_state_digest": None,
        "bundle": bundle,
        "bundle_digest": bundle_digest,
        "router_state": state,
        "router_state_digest": digest(state),
    }
    require(
        len(data.canonical(persisted)) + 1 <= bundles.MAX_STATE_BYTES,
        "persisted bundle-state byte limit exceeded",
    )
    coding_sft.write_new(directory / "BUNDLE_MERGE_PLAN.json", merge_plan)
    coding_sft.write_new(directory / "BUNDLE.json", bundle)
    coding_sft.write_new(directory / bundles.STATE_NAME, persisted)
    coding_sft.write_new(
        directory / "RESUME.json",
        {
            "schema": "hepta.incremental-circuit-resume.v1",
            "state_path": bundles.STATE_NAME,
            "state_digest": digest(persisted),
            "bundle_digest": bundle_digest,
            "router_digest": router.expected_digest,
            "new_record_count": 0,
            "cumulative_record_count": len(inputs),
            "research_only": True,
        },
    )
    coding_sft.write_new(
        directory / "BUNDLE_MERGE.json",
        {
            "schema": "hepta.circuit-bundle-merge-result.v1",
            "status": "COMPLETE",
            "plan_digest": digest(merge_plan),
            "bundle_digest": bundle_digest,
            "state_digest": digest(persisted),
            "source_state_count": len(sources),
            "cumulative_rows": len(inputs),
            "serialized_input_bytes": input_bytes,
            "marginal_search_cost": report["marginal_search_cost"],
            "cumulative_search_cost": report["cumulative_search_cost"],
            "prior_rows_regenerated": 0,
            "body_wall_seconds": time.perf_counter() - started,
            "body_cpu_seconds": time.process_time() - cpu_started,
            "cost_scope": "local pinned-file reads, artifact verification, router merge and bundle/state writes; caller measures transport, final report and return",
            "full_system_cost_known": False,
            "scientific_qualification": False,
            "source_authority_reverified": False,
            "scope": "same fixed Cell models and runtime; no model loading, forward calls, source authorization, privacy, Byzantine, adoption or reward claim",
        },
    )
    return bundle
