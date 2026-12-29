"""One finite continuing owner and complete outer action observations."""
from fractions import Fraction as F
from pathlib import Path
import time

from risk_budget_ledger import RiskLedger, RiskPlan

from research.cell_federation.memory_router_adapter.authority import AuthorityRegistry
from research.cell_federation.memory_router_adapter.epoch_control_journal import ControlJournal
from research.cell_federation.memory_router_adapter.epoch_risk import RiskContinuity
from research.cell_federation.memory_router_adapter.epoch_worker import EpochHostWorker
from research.cell_federation.memory_router_adapter.io_bound import (
    MAX_CONTROL, publish_json, read_bounded, write_new)
from research.cell_federation.memory_router_adapter.model_observation import origin_view
from research.cell_federation.memory_router_adapter.records import (
    AuthorityKey, decoded, digest, encoded, require)
from .build_v1 import load_compiled_build
from .control_fixtures_v1 import DEVICE, models
from .owner_v1 import EditableFeedbackOwner
from .port_v1 import EditableReadoutPort
from .records_v1 import PROFILE, WITNESS_QUERY
from .views_v1 import latest_view, map_view, snapshot_view

RISK_RECORD_SHA = "b4283772da2e5edf99be09960b37da69f8a37e714715e5af6d561620a74621c0"


def gain_view(value):
    return dict(identity=value.identity, model=value.model.identity,
        anchor=value.anchor_words, function=value.function_digest,
        products=value.products, noise=value.noise, physical_error_numerators=value.physical_error_numerators,
        vertices=value.native_vertices_digest, build=value.build_identity,
        execution=value.execution_id, result=value.result_digest, journal=value.journal_digest)


def status_view(port):
    result = port.status()
    result["attempts"] = tuple(decoded(raw) for raw in result["attempts"])
    return result


def worker_view(worker):
    result = worker.status()
    result["attempts"] = tuple(decoded(raw) for raw in result["attempts"])
    return result


class Control:
    def __init__(self, directory, protocol, compiled_receipt, pin, risk_record_path):
        self.root = Path(directory)
        self.root.mkdir(mode=0o700)
        self.protocol, self.actions, self.captures = protocol, [], []
        self.owner = self.port = self.inputs = self.registry = self.risk = None
        self.workers = ()
        self._journal = ControlJournal(self.root/"EVENTS.jsonl")
        self._events = 0
        self._compiled = load_compiled_build(compiled_receipt, pin)
        raw = read_bounded(Path(risk_record_path), 65536)
        require(digest(raw) == RISK_RECORD_SHA, "actual_existing_risk_record")
        self.risk_record = decoded(raw)
        record = self.risk_record
        risk_path = Path(record["path"])
        require(risk_path.is_file() and not risk_path.is_symlink(), "existing_ledger_required")
        risk_raw = read_bounded(risk_path, MAX_CONTROL)
        require(len(risk_raw) == record["bytes"] and digest(risk_raw) == record["sha256_before"],
                "same_existing_risk_database")
        write_new(self.root/"EXISTING_RISK_BEFORE.raw", risk_raw, MAX_CONTROL)
        self.models = models(protocol, pin.binary_sha256)
        fixture_dir = self.root/"models"
        fixture_dir.mkdir()
        for name, model in self.models.items():
            directory = fixture_dir/name
            directory.mkdir()
            for filename, value in (("artifact.bin", model.artifact),
                    ("manifest.json", model.manifest), ("selected.json", model.selected_json)):
                write_new(directory/filename, value, MAX_CONTROL)
        keys = tuple(model.endpoint(WITNESS_QUERY).authority_key(self._compiled.identity)
                     for model in self.models.values())
        self.registry = AuthorityRegistry(digest(b"editable-control-model-registry"), keys)
        self.input_key = AuthorityKey(digest(b"editable-control-fixed-synthetic-input-domain"),
                                      pin.binary_sha256, DEVICE, self._compiled.identity)
        self.inputs = AuthorityRegistry(digest(b"editable-control-input-registry"), (self.input_key,))
        self.port = EditableReadoutPort(self.registry, compiled_receipt, pin, self.root/"native")
        plan = record["plan"]
        require(plan == dict(plan_id="query-owner-control-Q01",
            protocol_sha256="cb5ebd5d091668b51b52dd3236f33d84cdeb4448b929f5c96caf42c7844f7a18",
            global_alpha="1/100", maximum_trials=8), "existing_plan_unchanged")
        ledger = RiskLedger(risk_path, RiskPlan(plan["plan_id"], plan["protocol_sha256"],
                                              F(plan["global_alpha"]), plan["maximum_trials"]))
        self.risk = RiskContinuity(ledger)
        self.workers = tuple(EpochHostWorker(self.root/("worker-"+str(slot)), slot)
                             for slot in range(2))
        self.owner = EditableFeedbackOwner(self.port, self.inputs, self.input_key, self.risk,
                                          self.workers, self.root/"owner")
        self.event("created", dict(profile=digest(PROFILE), build=self._compiled.identity,
            model_identities={name:value.identity for name, value in self.models.items()},
            synthetic_source_authority_only=True, new_ledger_creates=0, new_trials=0))
        self.capture("created")

    def event(self, name, data):
        require(self._events < 512, "finite_control_event_budget")
        self._journal.event(name, dict(sequence=self._events, monotonic_ns=time.monotonic_ns(),
                                       data=data))
        self._events += 1

    def action(self, name, execute):
        require(len(self.actions) < 13, "finite_owner_action_budget")
        started, cpu = time.monotonic_ns(), time.process_time_ns()
        row = dict(ordinal=len(self.actions), name=name, entry_monotonic_ns=started,
            method_entered=False, method_returned=False, status="entered")
        self.actions.append(row)
        primary = None
        try:
            self.event("action_request", dict(name=name, ordinal=row["ordinal"]))
            row["method_entered"] = True
            result = execute()
            row["method_returned"] = True
            row["actual_return_monotonic_ns"] = time.monotonic_ns()
            require(self.port.status()["failed"] is False
                    and not self.owner.snapshot().poisoned, "late_native_or_owner_failure")
            self.event("action_return", dict(name=name, ordinal=row["ordinal"],
                actual_owner_frontier=self.owner.snapshot().frontier))
            row["status"] = "returned"
            return result
        except BaseException as exc:
            primary = exc
            row.update(status="failed", error_type=type(exc).__name__, error=str(exc)[:2048])
            raise
        finally:
            row.update(action_work_through_final_checks_wall_ns=time.monotonic_ns()-started,
                action_process_cpu_ns_excluding_children=time.process_time_ns()-cpu,
                cost_scope="request journal, actual method, post-return checks; excludes this terminal receipt write")
            try:
                publish_json(self.root/("ACTION_"+str(row["ordinal"]).zfill(2)+".json"), row)
            except BaseException as exc:
                row["terminal_persistence_error"] = dict(type=type(exc).__name__, message=str(exc))
                if primary is None:
                    raise

    def retain_return(self, name, value):
        from .records_v1 import Snapshot
        if type(value) is Snapshot:
            observed = dict(snapshot=snapshot_view(value))
        else:
            require(type(value) is dict and "snapshot" in value, "known_owner_return_shape")
            observed = dict(value, snapshot=snapshot_view(value["snapshot"]))
        publish_json(self.root/("RETURN_"+name+".json"), observed)
        return observed

    def capture(self, name):
        require(name.replace("_", "").isalnum() and len(self.captures) < 24,
                "finite_capture_name_and_count")
        snapshot, history = self.owner.snapshot(), self.owner.histories()
        require(history["states"] == () or history["states"][-1][1] == snapshot.state,
                "single_thread_capture_current_state")
        value = dict(snapshot=snapshot_view(snapshot), states=history["states"],
            maps=tuple(map_view(x) for x in history["maps"]),
            latest=tuple(latest_view(x) for x in history["latest"]),
            origins=tuple(origin_view(x) for x in history["origins"]),
            gains=tuple(gain_view(x) for x in history["gains"]),
            state_models=history["state_models"], attempts=history["attempts"],
            publications=history["publications"], last_failure=history["last_failure"],
            port=status_view(self.port), workers=tuple(worker_view(x) for x in self.workers),
            risk=self.risk.status(), input_registry=self.inputs.status(),
            model_registry=self.registry.status())
        raw = encoded(value)
        write_new(self.root/("CAPTURE_"+name+".json"), raw, MAX_CONTROL)
        self.captures.append(dict(name=name, bytes=len(raw), sha256=digest(raw)))
        self.event("captured", dict(name=name, bytes=len(raw), sha256=digest(raw)))
        return value

    def retain_books(self):
        books = dict(risk=self.risk.events(), input_authority=self.inputs.events(),
            model_authority=self.registry.events(), owner_memory=self.owner.events())
        for name, events in books.items():
            raw = b"".join(event+b"\n" for event in events)
            write_new(self.root/(name+".jsonl"), raw, 16777216)
        risk_raw = read_bounded(Path(self.risk_record["path"]), MAX_CONTROL)
        write_new(self.root/"EXISTING_RISK_AFTER.raw", risk_raw, MAX_CONTROL)
        require(len(risk_raw) == self.risk_record["bytes"]
                and digest(risk_raw) == self.risk_record["sha256_before"],
                "existing_ledger_unchanged_after_gate")
        self._compiled.check()
        return dict(records={name:len(events) for name, events in books.items()},
            risk_file_sha256=digest(risk_raw), compiled_inputs_unchanged=True,
            new_ledger_creates=0, new_risk_trials=0)

    def seal_journal(self):
        return self._journal.seal()
