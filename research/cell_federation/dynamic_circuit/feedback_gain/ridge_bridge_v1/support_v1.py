"""One sequential owner and producer, with explicitly predeclared local keys."""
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
from research.cell_federation.memory_router_adapter.records import (
    AuthorityKey, decoded, digest, require)
from ..online_head_owner.build_v1 import load_compiled_build
from ..online_head_owner.control_support_v1 import Control, RISK_RECORD_SHA
from ..online_head_owner.owner_v1 import EditableFeedbackOwner
from ..online_head_owner.port_v1 import EditableReadoutPort
from ..online_head_owner.records_v1 import WITNESS_QUERY
from ..ridge_producer_v1.build_v1 import load_compiled_build as load_producer_build
from ..ridge_producer_v1.plan_v1 import Plan, recipe_scope
from ..ridge_producer_v1.producer_v1 import Producer
from .fixtures_v1 import DEVICE, IDENTITIES, original_model


class BridgeControl(Control):
    """Reuses original audit/capture methods, never the old control constructor."""
    def __init__(self, directory, protocol, owner_receipt, owner_pin,
                 producer_receipt, producer_pin, risk_record_path):
        self.root = Path(directory)
        self.root.mkdir(mode=0o700)
        self.protocol, self.actions, self.captures = protocol, [], []
        self.owner = self.port = self.inputs = self.registry = self.risk = None
        self.producer = self.production = self.production_action = None
        self.workers = ()
        self._journal = ControlJournal(self.root/"EVENTS.jsonl")
        self._events = 0
        self._compiled = load_compiled_build(owner_receipt, owner_pin)
        self.producer_build = load_producer_build(producer_receipt, producer_pin)
        require(self._compiled.identity != self.producer_build.identity,
                "distinct_actual_compiled_builder_identities")
        self.source = original_model(protocol, owner_pin.binary_sha256)
        self.models = {"source":self.source}
        self.recipe = recipe_scope(self.source,
            producer_build_identity=self.producer_build.identity, **IDENTITIES)
        selected = decoded(self.source.selected_json)
        candidate_keys = tuple(AuthorityKey(self.recipe, selected["runtime_digest"],
            selected["device_digest"], build)
            for build in (self.producer_build.identity, self._compiled.identity))
        source_keys = tuple(self.source.endpoint(WITNESS_QUERY).authority_key(build)
            for build in (self.producer_build.identity, self._compiled.identity))
        keys = source_keys+candidate_keys
        require(len(set(keys)) == 4, "four_explicit_original_and_recipe_build_keys")
        self.registry = AuthorityRegistry(digest(b"ridge-bridge-model-registry-v1"), keys)
        self.input_key = AuthorityKey(digest(b"ridge-bridge-fixed-synthetic-input-domain-v1"),
            owner_pin.binary_sha256, DEVICE, self._compiled.identity)
        self.producer_input_key = candidate_keys[0]
        self.inputs = AuthorityRegistry(digest(b"ridge-bridge-input-registry-v1"),
                                        (self.input_key, self.producer_input_key))
        fixture_dir = self.root/"source"
        fixture_dir.mkdir()
        for name, raw in (("artifact.bin", self.source.artifact), ("manifest.json", self.source.manifest),
                          ("selected.json", self.source.selected_json)):
            write_new(fixture_dir/name, raw, MAX_CONTROL)
        publish_json(self.root/"PREDECLARED_KEYS.json", dict(
            source_model=self.source.identity, recipe=self.recipe, identities=IDENTITIES,
            recipe_uses_producer_build=self.producer_build.identity,
            owner_build=self._compiled.identity, model_keys=keys,
            input_keys=(self.input_key, self.producer_input_key),
            source_authority="explicit local synthetic control only",
            owner_created=False, recipe_is_not_a_frontier_or_grant=True))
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
        plan = record["plan"]
        require(plan == dict(plan_id="query-owner-control-Q01",
            protocol_sha256="cb5ebd5d091668b51b52dd3236f33d84cdeb4448b929f5c96caf42c7844f7a18",
            global_alpha="1/100", maximum_trials=8), "existing_plan_unchanged")
        ledger = RiskLedger(risk_path, RiskPlan(plan["plan_id"], plan["protocol_sha256"],
                                              F(plan["global_alpha"]), plan["maximum_trials"]))
        self.risk = RiskContinuity(ledger)
        self.port = EditableReadoutPort(self.registry, owner_receipt, owner_pin, self.root/"native")
        self.workers = tuple(EpochHostWorker(self.root/("worker-"+str(slot)), slot)
                             for slot in range(2))
        self.owner = EditableFeedbackOwner(self.port, self.inputs, self.input_key, self.risk,
                                          self.workers, self.root/"owner")
        self.producer = Producer(self.root/"producer", producer_receipt, producer_pin,
            input_registry=self.inputs, model_registry=self.registry,
            input_key=self.producer_input_key)
        self.event("bridge_created", dict(source=self.source.identity,
            recipe=self.recipe, builds=(self._compiled.identity, self.producer_build.identity),
            same_actual_registries=True, new_ledger_creates=0, new_trials=0))
        self.capture("created")

    def produce(self, original):
        require(self.production_action is None and self.owner.snapshot() is original,
                "one_producer_with_actual_current_snapshot")
        began, cpu = time.monotonic_ns(), time.process_time_ns()
        row = dict(entry_monotonic_ns=began, method_entered=False,
            method_returned=False, verified_candidate_returned=False, status="entered")
        self.production_action = row
        primary = None
        try:
            plan = Plan(original, **IDENTITIES)
            require(plan.model is original.active.gain.model
                    and plan.authority_keys(self.producer_build.identity)[1] == self.producer_input_key,
                    "actual_plan_source_and_same_recipe")
            self.event("producer_request", dict(frontier=original.frontier,
                source=plan.model.identity, recipe=self.recipe))
            row["method_entered"] = True
            production = self.producer.run(plan, label="B01.producer")
            row["method_returned"] = True
            row["actual_return_monotonic_ns"] = time.monotonic_ns()
            self.production = production
            require(production.original_snapshot is original
                    and self.owner.snapshot() is original, "owner_unchanged_during_producer")
            candidate = self.producer.verified_candidate(production)
            row["verified_candidate_returned"] = True
            require(production.status == "candidate_ready"
                    and candidate is production.candidate, "actual_candidate_private_return")
            manifest = decoded(candidate.manifest)
            require(manifest["source_set_sha256"] == self.recipe
                    and manifest["generation"] == decoded(self.source.manifest)["generation"]+1,
                    "actual_candidate_recipe_and_serving_generation")
            publish_json(self.root/"PRODUCER_HANDOFF.json", dict(
                original_frontier=original.frontier, original_model=self.source.identity,
                candidate=candidate.identity, result_sha256=digest(production.result_bytes),
                journal_sha256=production.journal_sha256, execution=production.execution_id,
                same_original_snapshot_object=True, current_owner_unchanged=True,
                candidate_is_actual_private_return=True, new_permission_granted=False))
            self.event("producer_return", dict(frontier=original.frontier, candidate=candidate.identity))
            row["status"] = "returned"
            return candidate
        except BaseException as error:
            primary = error
            row.update(status="failed", error_type=type(error).__name__, error=str(error)[:2048])
            raise
        finally:
            row.update(work_before_terminal_receipt_wall_ns=time.monotonic_ns()-began,
                process_cpu_ns_excluding_children=time.process_time_ns()-cpu,
                cost_scope="entry through exact return verification; outer process includes this final persistence")
            try:
                publish_json(self.root/"PRODUCER_ACTION.json", row)
            except BaseException as error:
                row["terminal_persistence_error"] = dict(type=type(error).__name__, message=str(error))
                if primary is None:
                    raise

    def retain_books(self):
        books = super().retain_books()
        self.producer_build.check()
        books["producer_build_unchanged"] = True
        return books
