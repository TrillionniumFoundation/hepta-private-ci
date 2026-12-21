"""Retained experimental population policy inside the existing SQLite owner.

Host callbacks and components remain trusted. Policy/receipt digests establish
consistency, not source authentication, scientific benefit or native authority.
All writes below run in the caller's existing owner transaction.
"""

import json
from dataclasses import asdict

from .bundle import Bundle, validate_local_update
from .component_types import CellError, ComponentIdentity, _bounded_json
from .population import PopulationPlan
from .population_session import (
    annotate_session,
    initialize_sessions,
    reject_session_transition,
)


class PopulationPolicy:
    def __init__(self, db, plan):
        self.db = db
        for statement in (
            "CREATE TABLE IF NOT EXISTS population_plan(singleton INTEGER PRIMARY KEY CHECK(singleton=1), digest TEXT NOT NULL, record TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS population_current(cell_id TEXT PRIMARY KEY, identity TEXT NOT NULL, bundle TEXT, epoch INTEGER NOT NULL)",
            "CREATE TABLE IF NOT EXISTS population_partitions(partition TEXT PRIMARY KEY, cell_id TEXT NOT NULL, epoch INTEGER NOT NULL)",
            "CREATE TABLE IF NOT EXISTS population_consumed(partition TEXT NOT NULL, request TEXT NOT NULL, PRIMARY KEY(partition,request))",
        ):
            db.execute(statement)
        if plan is not None and type(plan) is not PopulationPlan:
            raise CellError("population must be an exact PopulationPlan")
        saved = db.execute("SELECT * FROM population_plan WHERE singleton=1").fetchone()
        if saved:
            retained = PopulationPlan.from_record(json.loads(saved["record"]))
            if retained.digest != saved["digest"] or (
                plan is not None and plan != retained
            ):
                raise CellError("population differs from the retained owner policy")
            self.plan = retained
        else:
            # Every created partition retains an initial checkpoint. A planned
            # owner cannot become unplanned merely by losing every policy table.
            # Existing unplanned owners have no top-level population annotation.
            if any(
                "population" in json.loads(checkpoint["snapshot"])
                for checkpoint in db.execute("SELECT snapshot FROM checkpoints")
            ):
                raise CellError(
                    "retained population checkpoints have lost their original policy"
                )
            if any(
                db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                for table in (
                    "population_current",
                    "population_partitions",
                    "population_consumed",
                )
            ):
                raise CellError(
                    "retained population rows have lost their original policy"
                )
            if plan is not None:
                if db.execute("SELECT count(*) FROM cells").fetchone()[0]:
                    raise CellError(
                        "existing unplanned cells require an explicit migration"
                    )
                db.execute(
                    "INSERT INTO population_plan VALUES(1,?,?)",
                    (plan.digest, _bounded_json(plan.record())),
                )
            self.plan = plan
        if self.plan is not None:
            missing = db.execute(
                "SELECT 1 FROM cells c LEFT JOIN population_partitions p ON p.partition=c.partition WHERE p.partition IS NULL "
                "UNION ALL SELECT 1 FROM population_partitions p LEFT JOIN cells c ON c.partition=p.partition "
                "LEFT JOIN population_current v ON v.cell_id=p.cell_id WHERE c.partition IS NULL OR v.cell_id IS NULL OR p.epoch>v.epoch "
                "UNION ALL SELECT 1 FROM population_current v LEFT JOIN population_partitions p ON p.cell_id=v.cell_id WHERE p.partition IS NULL LIMIT 1"
            ).fetchone()
            if missing:
                raise CellError("retained population admission rows are incomplete")
        initialize_sessions(db, self.plan)

    def describe(self, partition, component):
        # Lazy imports avoid the existing component -> lifecycle import cycle.
        from .deterministic import (
            ExactRetriever,
            NumericAlgorithm,
            RuleVerifier,
            ToolCell,
        )
        from .native_parameter_observations import NativeParameterCandidate
        from .native_persistent_memory import NativePersistentMemoryComponent
        from .native_persistent_pair import NativePersistentPairComponent
        from .native_ring_delay import NativeRingDelayComponent
        from .native_temporal_component import NativeTemporalComponent
        from .native_temporal_parameters import KERNEL as PARAMETER_KERNEL
        from .parameterized_native_temporal import ParameterizedNativeTemporalComponent
        from .population_timed import PopulationTimedComponent
        from .semantic_component import SemanticComponent
        from .temporal_component import TemporalComponent

        spec = self.plan.spec(partition)
        bundle = None
        if type(component) is SemanticComponent:
            family, kernel = "shared_semantic", "shared_head"
            if component._cell.cell_id != spec.cell_id:
                raise CellError("semantic component belongs to another logical cell")
            bundle = component.bundle
        elif type(component) is NativePersistentMemoryComponent:
            family, kernel = "persistent_memory", "hia_first_cue_q24"
            if component.cell_id != spec.cell_id or component.episode_id != partition.run_id:
                raise CellError("persistent memory belongs to another cell or run")
        elif type(component) is NativePersistentPairComponent:
            family, kernel = "persistent_memory", "hia_first_latest_pair_q24"
            if component.cell_id != spec.cell_id or component.episode_id != partition.run_id:
                raise CellError("persistent pair belongs to another cell or run")
        elif type(component) is NativeRingDelayComponent:
            family, kernel = "persistent_memory", "hia_ring_delay_q24"
            if component.cell_id != spec.cell_id or component.episode_id != partition.run_id:
                raise CellError("ring delay belongs to another cell or run")
        elif type(component) is NativeTemporalComponent:
            family, kernel = "stateful_temporal", "hia_rot2_be"
            if (
                component.cell_id != spec.cell_id
                or component.episode_id != partition.run_id
            ):
                raise CellError(
                    "native temporal component belongs to another cell or run"
                )
        elif type(component) in (
            ParameterizedNativeTemporalComponent,
            NativeParameterCandidate,
        ):
            family, kernel = "stateful_temporal", PARAMETER_KERNEL
            if (
                component.cell_id != spec.cell_id
                or component.episode_id != partition.run_id
            ):
                raise CellError("native parameters belong to another cell or run")
            # This slot retains a tagged parameter artifact, never a fake Bundle.
            bundle = component.parameters
        elif type(component) in (TemporalComponent, PopulationTimedComponent):
            family, kernel = "stateful_temporal", component.kernel.config.kind
            if (
                component.kernel.cell_id != spec.cell_id
                or component.episode_id != partition.run_id
            ):
                raise CellError("temporal component belongs to another cell or run")
            bundle = component.bundle
        else:
            kinds = {
                ExactRetriever: "retrieval",
                NumericAlgorithm: "numerical",
                RuleVerifier: "rule_verifier",
                ToolCell: "tool_wrapper",
            }
            if type(component) not in kinds:
                raise CellError(
                    "component class is not admitted by the population registry"
                )
            family, kernel = "deterministic", kinds[type(component)]
        if (family, kernel) != (spec.family, spec.kernel):
            raise CellError("actual component differs from the frozen family or kernel")
        identity = component.identity
        if bundle is not None and bundle.digest() != identity.bundle_digest:
            raise CellError("actual bundle differs from the component identity")
        return spec, identity, bundle

    def create(self, partition, component, budget, total_work_units):
        if self.plan is None:
            return
        spec, identity, bundle = self.describe(partition, component)
        if budget != spec.budget or total_work_units != spec.total_work_units:
            raise CellError("creation budget differs from the frozen population plan")
        current = self.db.execute(
            "SELECT * FROM population_current WHERE cell_id=?", (spec.cell_id,)
        ).fetchone()
        expected = (
            ComponentIdentity(**json.loads(current["identity"])).digest
            if current
            else spec.initial_identity
        )
        if identity.digest != expected:
            raise CellError(
                "new run must load the currently admitted logical-cell version"
            )
        if current is None:
            self.db.execute(
                "INSERT INTO population_current VALUES(?,?,?,0)",
                (
                    spec.cell_id,
                    _bounded_json(asdict(identity)),
                    _bounded_json(bundle.record()) if bundle is not None else None,
                ),
            )
        self.db.execute(
            "INSERT INTO population_partitions VALUES(?,?,?)",
            (partition.digest, spec.cell_id, current["epoch"] if current else 0),
        )

    def observations(self, cell_id, identity, epoch):
        rows = self.db.execute(
            "SELECT i.partition,i.request,i.payload,i.receipt FROM intents i "
            "JOIN population_partitions p ON p.partition=i.partition "
            "LEFT JOIN population_consumed c ON c.partition=i.partition AND c.request=i.request "
            "WHERE p.cell_id=? AND i.identity=? AND i.status='committed' AND c.request IS NULL",
            (cell_id, _bounded_json(asdict(identity))),
        )
        observed = []
        for row in rows:
            receipt, payload = json.loads(row["receipt"]), json.loads(row["payload"])
            if (
                receipt["status"] == "committed"
                and receipt["state_applied"] is True
                and receipt.get("population", {}).get("logical_epoch") == epoch
                and isinstance(payload, dict)
                and (
                    payload.get("operation") == "observe" or set(payload) == {"inputs"}
                )
            ):
                observed.append((row["partition"], row["request"]))
        return observed

    def transition(self, partition, component, current, mode):
        reject_session_transition(self.db, partition)
        if self.plan is None:
            return
        spec, identity, bundle = self.describe(partition, component)
        from .native_parameter_observations import (
            NativeParameterCandidate,
            validate_native_observations,
        )
        from .native_temporal_component import IMPLEMENTATION as NATIVE_IMPLEMENTATION
        from .native_temporal_parameters import (
            IMPLEMENTATION as PARAMETER_IMPLEMENTATION,
        )
        from .native_temporal_parameters import NativeTemporalParameters
        from .population_timed import IMPLEMENTATION, execution_binding
        from .native_persistent_memory import IMPLEMENTATION as MEMORY_IMPLEMENTATION
        from .native_persistent_pair import IMPLEMENTATION as PAIR_IMPLEMENTATION

        if {MEMORY_IMPLEMENTATION, PAIR_IMPLEMENTATION} & {current.implementation, identity.implementation}:
            state = json.loads(self.db.execute(
                "SELECT state FROM cells WHERE partition=?", (partition.digest,)
            ).fetchone()["state"])
            if current != identity or state.get("execution_binding") != component.execution_binding:
                raise CellError("frozen persistent memory transition changed version or run")

        if {IMPLEMENTATION, NATIVE_IMPLEMENTATION, PARAMETER_IMPLEMENTATION} & {
            current.implementation,
            identity.implementation,
        }:
            state = json.loads(
                self.db.execute(
                    "SELECT state FROM cells WHERE partition=?", (partition.digest,)
                ).fetchone()["state"]
            )
            if (
                current.implementation != identity.implementation
                or current.configuration_digest != identity.configuration_digest
                or state.get("execution_binding") != execution_binding(component)
            ):
                raise CellError("timed transition changed encoding or run binding")
        if mode not in ("adopt", "rollback"):
            return
        latest = self.db.execute(
            "SELECT * FROM population_current WHERE cell_id=?", (spec.cell_id,)
        ).fetchone()
        active = self.db.execute(
            "SELECT epoch FROM population_partitions WHERE partition=?",
            (partition.digest,),
        ).fetchone()
        if (
            latest is None
            or active is None
            or active["epoch"] != latest["epoch"]
            or ComponentIdentity(**json.loads(latest["identity"])) != current
        ):
            raise CellError("another run has already changed the logical-cell version")
        if latest["epoch"] >= 2**63 - 1:
            raise CellError("logical-cell epoch exhausted")
        if mode == "adopt":
            if not spec.plastic or bundle is None or latest["bundle"] is None:
                raise CellError("this logical cell is frozen")
            native_parameters = type(bundle) is NativeTemporalParameters
            source_record = json.loads(latest["bundle"])
            source = (
                NativeTemporalParameters.from_record(source_record)
                if native_parameters
                else Bundle(**source_record)
            )
            if source.digest() != current.bundle_digest:
                raise CellError(
                    "retained source bundle differs from the active identity"
                )
            if native_parameters:
                if type(component) is not NativeParameterCandidate:
                    raise CellError(
                        "native adoption requires its typed observation candidate"
                    )
                observed = validate_native_observations(
                    self,
                    spec,
                    current,
                    latest["epoch"],
                    source,
                    bundle,
                    component.observation_manifest,
                )
            else:
                validate_local_update(spec.family, source, bundle, spec.trainable)
                if (
                    bundle.training_lineage["update_rule"] != spec.update_rule
                    or bundle.training_lineage["evaluation_profile"]
                    != spec.evaluation_profile
                ):
                    raise CellError(
                        "candidate changed the frozen update or evaluation rule"
                    )
                observed = self.observations(spec.cell_id, current, latest["epoch"])
            if len(observed) < spec.min_observations:
                raise CellError(
                    "not enough unused committed observations for an update"
                )
            self.db.executemany("INSERT INTO population_consumed VALUES(?,?)", observed)
        self.db.execute(
            "UPDATE population_current SET identity=?,bundle=?,epoch=epoch+1 WHERE cell_id=?",
            (
                _bounded_json(asdict(identity)),
                _bounded_json(bundle.record()) if bundle is not None else None,
                spec.cell_id,
            ),
        )
        self.db.execute(
            "UPDATE population_partitions SET epoch=? WHERE partition=?",
            (latest["epoch"] + 1, partition.digest),
        )

    def annotate(self, partition, record):
        annotate_session(self.db, partition, record)
        if self.plan is not None:
            spec = self.plan.spec(partition)
            row = self.db.execute(
                "SELECT epoch FROM population_partitions WHERE partition=?",
                (partition.digest,),
            ).fetchone()
            if row is None:
                raise CellError("partition has lost its population admission")
            record["population"] = {
                "plan_digest": self.plan.digest,
                "lineage": spec.lineage,
                "cell_id": spec.cell_id,
                "trainable": spec.trainable,
                "logical_epoch": row["epoch"],
            }
