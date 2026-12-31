"""Synthetic adapter fixtures only; does not import or call Arena or legacy math."""
import copy
from pathlib import Path
from handle_actual_common import canonical, identity, strict_json
from handle_actual_contract import PINS, QUALIFIED_PINS, ARENA_LIMITS, CONTEXT_BUDGET, INPUT_SCHEMA
from handle_actual_bindings import IDENTITY_KEYS, PLAN
from handle_actual_documents import document_contract


def synthetic_context(rows=(4, 5)):
    return {"identities": {key: "1" * 64 for key in IDENTITY_KEYS}, "rows": list(rows),
            "domain": [["0", "1"], ["1", "1"]], "budget": dict(CONTEXT_BUDGET)}


def profile_fixture(directory):
    import handle_actual_contract as constants
    records = {key: dict(path=str(directory / (key + ".json")), **value)
               for key, value in {**PINS, **QUALIFIED_PINS}.items()}
    return {"schema": INPUT_SCHEMA, "kind": "actual-state-projection-readonly",
        "records": records, "context_sha256": constants.CONTEXT_SHA,
        "arena_limits": dict(ARENA_LIMITS),
        "dimensions": {"constraints": 42, "feature": 768, "selected": 764},
        "logical_shards": [[0, 11], [11, 22], [22, 32], [32, 42]],
        "historical_archive_sha256": constants.HISTORICAL_ARCHIVE_SHA,
        "historical_apply_cpu_seconds": 10.461276729, "fixed_plan": copy.deepcopy(PLAN)}


def metadata_fixture(directory):
    context = synthetic_context(range(4, 768))
    context_id = identity(canonical(context))
    profile = profile_fixture(directory)
    records = dict(profile["records"])
    qfiles = {}
    for i in range(16):
        name = "synthetic_source_" + str(i) + ".py"
        row = {"bytes": 0, "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}
        qfiles[name] = row
        records["source:qualified_wrapper/" + name] = dict(path=str(directory / name), **row)
    controls = {"schema": "hepta.verified-handles.synthetic-controls.v1", "attempted": 12,
        "passed": 12, "all_nested_children_terminal": True, "actual_inputs": 0,
        "npz_reads": 0, "model_forwards": 0, "new_candidates": 0}
    operator = {"schema": "hepta.verified-handles.qualification-operator.v1", "status": "passed",
        "passed": True, "source_unchanged": True, "valid_controls": True, "retries": 0,
        "child": {"child_terminal_received": True, "child_exit_code": 0,
                  "terminal_unknown": False, "wall_timed_out": False},
        **{k: 0 for k in ("actual_inputs", "npz_reads", "model_forwards", "new_candidates")}}
    public = {"schema": "hepta.compact-wire.readonly-result.v1", "status": "passed",
        "bound_bytes_unchanged": True, "experiment_attempts": 1, "experiment_completions": 1,
        "all_exact_comparisons_passed": True,
        "comparisons": [{"attempted": True, "completed": True, "equal": True} for _ in range(13)],
        "fixed_plan": dict(PLAN, unique_additions=4, unique_removals=1, binary_encodes=5,
            binary_decodes_with_rebuild=5, immutable_ledger_transitions=12),
        "final_states": {"forward": PINS["expected_full"], "withdrawal": PINS["expected_withdrawn"]},
        "freeze_sha256": PINS["wire_source_freeze"]["sha256"],
        "bindings_before": {"forward_input": PINS["forward_input"],
            "withdrawal_input": PINS["withdrawal_input"], "context": PINS["context_metadata"]}}
    artifacts = [{"name": "FORWARD_STATE.private.json", **PINS["expected_full"]},
        {"name": "WITHDRAWAL_STATE.private.json", **PINS["expected_withdrawn"]},
        {"name": "WIRE_PUBLIC_RESULTS.json", **PINS["wire_public"]},
        {"name": "CONTEXT_BOOTSTRAP.private.json", "bytes": 4264, "sha256": context_id["sha256"]}]
    artifacts += [{"name": "MESSAGE_" + str(i) + ".private.hac", "bytes": 1, "sha256": "0" * 64}
                  for i in range(5)]
    docs = {"context_metadata": context, "wire_public": public,
        "wire_seal": {"schema": "hepta.compact-wire.readonly-seal.v1", "status": "passed",
            "freeze_sha256": public["freeze_sha256"], "files": artifacts},
        "wire_operator": {"schema": "hepta.compact-wire.readonly-operator.v2", "status": "passed",
            "public": PINS["wire_public"], "child_terminal_received": True, "child_exit_code": 0,
            "terminal_unknown": False, "cleanup_completed": True,
            "sources_unchanged": True, "freeze_unchanged": True},
        "wire_source_freeze": {"schema": "hepta.compact-wire.readonly-freeze.v1",
            "operator_version": 2, "context_value_sha256": context_id["sha256"],
            "files": {str(i): {} for i in range(63)},
            "qualification": {"passed": True, "cleanup_passed": True}},
        "ancestor_public": {"schema": "hepta.affine-ledger.readonly-result.v1", "status": "passed",
            "context_value_sha256": context_id["sha256"], "all_exact_comparisons_passed": True},
        "package_manifest": {"schema": "hepta.compact-wire.private-actual-package.v1",
            "source_freeze": PINS["wire_source_freeze"], "actual_public": PINS["wire_public"],
            "actual_operator": PINS["wire_operator"], "NPZ_included": False},
        "qualified_source_freeze": {"status": "prepared_not_executed",
            "qualification_runs_completed": 0, "files": qfiles},
        "qualified_controls": controls, "qualified_operator": operator}
    return docs, profile, records, context_id["sha256"]


def columns(context, value):
    segment = [["0", "1"], ["1", "1"], [str(value), "1"], ["0", "1"]]
    return [[copy.deepcopy(segment)] for _ in context["rows"]]


def state_wire(context, additions, tombstones):
    active = [int(a["columns"][0][0][2][0]) for a in additions if a["tag"] not in tombstones]
    return {"schema": "hepta.affine-ledger.state.v1", "context": context,
            "additions": copy.deepcopy(sorted(additions, key=lambda a: a["tag"])),
            "tombstones": sorted(tombstones), "visible": columns(context, max([0] + active))}


def tiny_fixture():
    context = synthetic_context()
    wires, summaries = [], []
    for i in range(4):
        payload = {"tag": "logical-shard-" + str(i), "origin": "fixed-logical-shard",
                   "raw_sha256": str(i + 2) * 64, "columns": columns(context, i + 1)}
        wire = {"schema": "hepta.affine-ledger.message.v1", "context": context,
                "kind": "add", "payload": payload}
        wires.append(wire)
        summaries.append({"tag": payload["tag"], "raw_sha256": payload["raw_sha256"],
                          "message_bytes": len(canonical(wire))})
    remove = {"schema": "hepta.affine-ledger.message.v1", "context": context, "kind": "remove",
              "payload": {"tag": "logical-shard-1"}}
    initial = state_wire(context, [], [])
    full = state_wire(context, [x["payload"] for x in wires], [])
    end = state_wire(context, [x["payload"] for x in wires], ["logical-shard-1"])
    forward = {"schema": "hepta.affine-ledger.cli-input.v1", "initial_state": initial,
               "operations": [{"op": "apply", "message": m} for m in wires + [wires[2]]]}
    withdrawal = {"schema": "hepta.affine-ledger.cli-input.v1", "initial_state": full,
               "operations": [{"op": "apply", "message": m} for m in (remove, wires[1], remove)]}
    docs = {"forward_input": forward, "withdrawal_input": withdrawal,
            "expected_full": full, "expected_withdrawn": end,
            "ancestor_public": {"batch_summaries": summaries}}
    raw = {k: canonical(v) for k, v in docs.items() if k != "ancestor_public"}
    return docs, raw, context


class MockState:
    def __init__(self, wire):
        self.wire = wire


class MockArena:
    """No real handles/registry/Fraction operations; a visible test double."""
    def __init__(self, context, fail_apply=None):
        self.context, self.fail_apply = context, fail_apply
        self.messages, self.states, self.apply_count = [], [], 0

    def start(self, trace, legacy=(), committed=False):
        trace.update(status="completed", completed=True, registry_committed=committed,
                     wrapper_work={"units_attempted": 1, "units_completed": 1},
                     legacy_calls=[{"api": x, "completed": True, "status": "completed"}
                                   for x in legacy])

    def admit_message_json(self, raw, trace):
        value = strict_json(raw); self.messages.append(value)
        self.start(trace, ("restore_message",), True)
        return value

    def admit_state_json(self, raw, trace):
        state = MockState(strict_json(raw)); self.states.append(state)
        self.start(trace, ("restore_state",), True)
        return state

    def apply(self, state, message, trace):
        self.apply_count += 1
        if self.apply_count == self.fail_apply:
            trace.update(status="failed", completed=False, registry_committed=False,
                legacy_calls=[{"api": "assemble", "completed": False, "work": {"units_attempted": 7}}])
            raise RuntimeError("synthetic late apply failure")
        tag = message["payload"]["tag"]
        existing = {x["tag"]: x for x in state.wire["additions"]}
        tombstones = set(state.wire["tombstones"])
        if (message["kind"] == "add" and tag in existing) or (
                message["kind"] == "remove" and tag in tombstones):
            self.start(trace)
            return state
        if message["kind"] == "add":
            existing[tag] = message["payload"]
        else:
            tombstones.add(tag)
        new = MockState(state_wire(self.context, list(existing.values()), tombstones))
        self.states.append(new); self.start(trace, ("assemble",), True)
        return new

    def export_state_json(self, handle, trace):
        self.start(trace, ("checked_state_bytes",))
        return canonical(handle.wire)

    def usage(self, trace):
        self.start(trace)
        return {"states": len(self.states), "additions": 4, "removals": 1,
                "payload_cache_bytes": 1, "state_byte_charge": 1, "empty_registered": False}

    def close(self, trace):
        self.start(trace, committed=True)


class MockRuntime:
    def __init__(self, fail_apply=None):
        self.fail_apply = fail_apply

    def open(self, raw, trace):
        arena = MockArena(strict_json(raw), self.fail_apply)
        arena.start(trace, ("read_context",))
        return arena


def write_engine_fixture(directory):
    docs, raw, context = tiny_fixture()
    from handle_actual_bindings import METADATA_ROLES
    records = {}
    for key in set(METADATA_ROLES) | set(raw):
        data = raw.get(key, canonical(docs.get(key, {})))
        path = directory / (key + ".json")
        path.write_bytes(data)
        records[key] = dict(path=str(path), **identity(data))
    return {"records": records, "context_sha256": identity(canonical(context))["sha256"]}, context

