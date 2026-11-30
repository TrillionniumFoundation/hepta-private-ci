"""Persistent append mode for the existing local Cell bundle fitting entry."""

from contextlib import closing
from dataclasses import asdict
import os
from pathlib import Path
import stat

from .. import adoption, coding_sft, data
from . import circuit_bundle as circuit, circuit_router, circuit_router_online as online
from .circuit_contract import digest, is_sha, require


SCHEMA = "hepta.incremental-circuit-bundle-state.v1"
STATE_NAME = "ROUTER_STATE.json"
MAX_STATE_BYTES = 8 * 1024 * 1024


def _read_pinned_state(path, expected):
    require(is_sha(expected), "independent bundle-state digest required")
    path = Path(path)
    require(path.is_absolute(), "absolute retained bundle-state path required")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as source:
        info = os.fstat(source.fileno())
        require(
            stat.S_ISREG(info.st_mode) and 0 < info.st_size <= MAX_STATE_BYTES,
            "bounded regular bundle-state file required",
        )
        raw = source.read(MAX_STATE_BYTES + 1)
    require(0 < len(raw) <= MAX_STATE_BYTES, "bundle-state byte limit exceeded")
    state = data._parse(raw)
    require(
        isinstance(state, dict)
        and set(state)
        == {
            "schema",
            "parent_state_digest",
            "bundle",
            "bundle_digest",
            "router_state",
            "router_state_digest",
        }
        and state.get("schema") == SCHEMA
        and (
            state["parent_state_digest"] is None or is_sha(state["parent_state_digest"])
        )
        and is_sha(state["bundle_digest"])
        and is_sha(state["router_state_digest"])
        and digest(state) == expected,
        "retained bundle-state identity differs",
    )
    return state


def fit_bundle_append(
    records,
    models,
    graphs,
    budget,
    materials,
    out,
    *,
    parent=None,
    router_plan=None,
    previous_state_path=None,
    expected_state_digest=None,
    runtime_artifacts_manifest=None,
    runtime_artifacts_root=None,
    expected_runtime_artifacts=None,
):
    """Fit new A through LocalCells and return a normal cumulatively routed bundle.

    Restore the caller-pinned ROUTER_STATE.json from the preceding output. The
    state contains the full preceding bundle and its token-input bindings; no
    mutable latest pointer or state-file self-digest supplies a resume pin.
    """
    require(
        os.name == "posix",
        "persistent append profile requires POSIX regular-file state custody",
    )
    require(parent is None or is_sha(parent), "invalid bundle parent")
    runtime_binding = None
    runtime_options = (
        runtime_artifacts_manifest,
        runtime_artifacts_root,
        expected_runtime_artifacts,
    )
    if any(value is not None for value in runtime_options):
        runtime_binding = circuit.bind_runtime(*runtime_options)
        runtime_artifacts_root = Path(runtime_artifacts_root).resolve(strict=True)
    plan = (
        circuit_router.RouterPlan(circuit.execution_binding(runtime_binding))
        if router_plan is None
        else router_plan
    )
    circuit_router._validate_plan(plan)
    require(
        plan.execution_binding_digest == circuit.execution_binding(runtime_binding),
        "router execution binding differs",
    )
    require(
        (previous_state_path is None) == (expected_state_digest is None),
        "retained bundle-state path and independent digest are required together",
    )
    require(
        isinstance(records, list) and 1 <= len(records) <= 4096,
        "bounded new A records required",
    )
    for record in records:
        data.validate_record(record, require_outcome=False)
        require(
            record["split"] == "train"
            and record["authorization"]["training_allowed"] is True,
            "router fitting accepts authorized A only",
        )
    cells = circuit._registry(models, budget)
    for graph in graphs:
        circuit._check_graph(cells, graph, budget)
    # Verify actual base, adapter, tokenizer and all other loadable file bytes
    # before any model construction, both on a new epoch and on resume.
    for model in models.values():
        coding_sft.verify_model(model, materials)
    inner, inner_digest, training_inputs = None, None, []
    if previous_state_path is not None:
        previous = _read_pinned_state(previous_state_path, expected_state_digest)
        prior_bundle = previous["bundle"]
        require(
            prior_bundle.get("runtime_binding") == runtime_binding,
            "retained declared runtime binding differs; no profile upgrade or downgrade",
        )
        prior_bundle_digest = circuit.checked_bundle(
            prior_bundle, materials, runtime_artifacts_root=runtime_artifacts_root
        )
        inner, inner_digest = previous["router_state"], previous["router_state_digest"]
        require(
            prior_bundle_digest == previous["bundle_digest"]
            and inner_digest
            == digest(inner)
            == prior_bundle["router"]["incremental_state_digest"]
            and inner["weights"] == prior_bundle["router"]["weights"]
            and [row["record_digest"] for row in inner["rows"]]
            == prior_bundle["router"]["training_record_digests"]
            and [row["task_id"] for row in inner["rows"]]
            == prior_bundle["router"]["training_task_ids"],
            "retained bundle and router state differ",
        )
        require(
            parent is None or parent == prior_bundle_digest,
            "requested bundle parent differs from pinned state",
        )
        parent = prior_bundle_digest
        training_inputs = list(prior_bundle["router_training_inputs"])
    binding = online._binding(plan, graphs, cells, budget, circuit.PROFILE)
    restored = online._restore(
        inner, inner_digest, binding, plan.feature_dimensions + 1, len(graphs)
    )
    require(
        len(restored["rows"]) + len(records) <= 4096,
        "bounded cumulative A records required",
    )
    for key in ("task_id", "record_id"):
        ids = [row[key] for row in restored["rows"]] + [row[key] for row in records]
        require(
            len(set(ids)) == len(ids),
            "duplicate or replaced A row; read the retained prior result instead of replaying",
        )
    require(
        not Path(out).exists(),
        "output already exists; retained attempts are not redispatched",
    )
    with closing(circuit.LocalCells(models, materials)) as backend:
        router, report, state = online.fit_incremental_router(
            records,
            graphs,
            cells,
            budget,
            backend.generate,
            data.verify_answer,
            out,
            plan=plan,
            previous_state=inner,
            expected_state_digest=inner_digest,
            execution_profile=circuit.PROFILE,
        )
    search = adoption.read_json(Path(out) / "batch/SEARCH.json")
    require(digest(search) == report["batch_search_digest"], "new graph search changed")
    for index, record in enumerate(records):
        observed = search["observations"][index * len(graphs)]
        result = adoption.read_json(Path(out) / "batch" / observed["result_path"])
        require(
            observed["task_id"] == record["task_id"]
            and digest(result) == observed["result_digest"],
            "router training source or generated evidence changed",
        )
        training_inputs.append(
            {
                "record_sha256": digest(record),
                "input_ids_sha256": result["nodes"][0]["output"]["input_ids_sha256"],
            }
        )
    bundle = {
        "schema": circuit.SCHEMA,
        "family": circuit.FAMILY,
        "parent": parent,
        "router_training_inputs": training_inputs,
        "budget": asdict(budget),
        "models": models,
        "runtime": circuit._settings(models[min(models)]),
        "router": router.record,
        "router_sha256": router.expected_digest,
    }
    if runtime_binding is not None:
        bundle["runtime_binding"] = runtime_binding
    bundle_digest = circuit.checked_bundle(
        bundle, materials, runtime_artifacts_root=runtime_artifacts_root
    )
    persisted = {
        "schema": SCHEMA,
        "parent_state_digest": expected_state_digest,
        "bundle": bundle,
        "bundle_digest": bundle_digest,
        "router_state": state,
        "router_state_digest": digest(state),
    }
    require(
        len(data.canonical(persisted)) + 1 <= MAX_STATE_BYTES,
        "persisted bundle-state byte limit exceeded",
    )
    coding_sft.write_new(Path(out) / "BUNDLE.json", bundle)
    coding_sft.write_new(Path(out) / STATE_NAME, persisted)
    coding_sft.write_new(
        Path(out) / "RESUME.json",
        {
            "schema": "hepta.incremental-circuit-resume.v1",
            "state_path": STATE_NAME,
            "state_digest": digest(persisted),
            "bundle_digest": bundle_digest,
            "router_digest": router.expected_digest,
            "new_record_count": len(records),
            "cumulative_record_count": len(training_inputs),
            "research_only": True,
        },
    )
    return bundle
