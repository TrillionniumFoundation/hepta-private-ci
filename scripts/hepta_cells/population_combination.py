"""Atomic inference-composition adoption in one trusted SQLite research owner.

Circuit digests are host declarations, not verified execution graphs. Model
identities do not bind optimizer or live trajectory state. Pins fence fresh
execution, not the provenance of bare values passed between components.
"""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
import hashlib
import json
import uuid

from .bundle import Bundle, validate_local_update
from .component_types import (
    CellError,
    ComponentIdentity,
    Partition,
    PendingExecution,
    RequestConflict,
    _bounded_json,
    _hex,
    _token,
    digest,
)


@dataclass(frozen=True)
class GroupProposal:
    """Canonical JSON bytes freeze nested records across a trusted callback."""

    body: str

    def __post_init__(self):
        if type(self.body) is not str:
            raise CellError("proposal must contain canonical JSON")
        value = json.loads(self.body)
        if (
            type(value) is not dict
            or _bounded_json(value) != self.body
            or set(value) != {"schema", "operation_id", "parent", "candidates"}
            or value["schema"] != "hepta.population-group-proposal.v1"
        ):
            raise CellError("invalid group proposal schema")
        _token(value["operation_id"])

    @classmethod
    def from_record(cls, record):
        return cls(_bounded_json(record))

    def record(self):
        return json.loads(self.body)

    @property
    def digest(self):
        return digest(self.record())


@dataclass(frozen=True)
class GroupQualification:
    proposal_digest: str
    evaluation_digest: str

    def __post_init__(self):
        _hex(self.proposal_digest)
        _hex(self.evaluation_digest)

    def record(self):
        return asdict(self)

    @classmethod
    def from_record(cls, record):
        value = json.loads(_bounded_json(record))
        if set(value) != {"proposal_digest", "evaluation_digest"}:
            raise CellError("invalid group qualification schema")
        return cls(**value)


class CombinationPolicy:
    def __init__(self, owner):
        self.owner, self.db = owner, owner.db
        self._was_managed = False
        for statement in (
            "CREATE TABLE IF NOT EXISTS population_composition(singleton INTEGER PRIMARY KEY CHECK(singleton=1), owner_instance TEXT NOT NULL, circuit_digest TEXT NOT NULL, generation INTEGER NOT NULL, record TEXT NOT NULL, digest TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS population_run_composition(run_id TEXT PRIMARY KEY, pin_digest TEXT)",
            "CREATE TABLE IF NOT EXISTS population_group_adoptions(operation_id TEXT PRIMARY KEY, request_digest TEXT NOT NULL, generation INTEGER UNIQUE NOT NULL, receipt TEXT NOT NULL, receipt_digest TEXT NOT NULL)",
        ):
            self.db.execute(statement)
        active = self._active()
        marked = any(
            "composition" in json.loads(r[0])
            for r in self.db.execute("SELECT snapshot FROM checkpoints")
        )
        if active is None:
            if marked or any(
                self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                for table in (
                    "population_run_composition",
                    "population_group_adoptions",
                )
            ):
                raise CellError("managed composition metadata is missing")
            return
        for partition, saved in self._initial_partitions():
            row = self.db.execute(
                "SELECT pin_digest FROM population_run_composition WHERE run_id=?",
                (partition.run_id,),
            ).fetchone()
            expected = saved.get("composition", {}).get("run_pin")
            if row is None or row[0] != expected:
                raise CellError("retained run composition pin is missing or changed")

    @contextmanager
    def _transaction(self):
        was_managed = self._was_managed
        self.owner._begin()
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            self._was_managed = was_managed
            raise

    def _initial_partitions(self):
        for row in self.db.execute("SELECT partition FROM cells"):
            saved = self.db.execute(
                "SELECT digest,snapshot FROM checkpoints WHERE partition=? ORDER BY rowid LIMIT 1",
                (row[0],),
            ).fetchone()
            if saved is None:
                raise CellError("partition has lost its initial checkpoint")
            value = json.loads(saved["snapshot"])
            if (
                hashlib.sha256(saved["snapshot"].encode()).hexdigest()
                != saved["digest"]
            ):
                raise CellError("initial checkpoint integrity failed")
            partition = Partition(**value["partition"])
            self.owner.population_plan.spec(partition)
            if partition.digest != row[0]:
                raise CellError("initial checkpoint belongs to another partition")
            yield partition, value

    def _record(self, owner_instance, circuit, generation):
        plan = self.owner.population_plan
        if plan is None:
            raise CellError("composition requires a retained population")
        _token(owner_instance)
        _hex(circuit)
        if type(generation) is not int or not 0 <= generation < 2**63:
            raise CellError("invalid composition generation")
        rows = {
            r["cell_id"]: r for r in self.db.execute("SELECT * FROM population_current")
        }
        if set(rows) != {s.cell_id for s in plan.cells}:
            raise CellError("complete population current vector is required")
        members = []
        for spec in plan.cells:
            row = rows[spec.cell_id]
            identity = ComponentIdentity(**json.loads(row["identity"]))
            if not 0 <= row["epoch"] < 2**63:
                raise CellError("invalid logical-cell epoch")
            representation = asdict(identity)
            if row["bundle"] is not None:
                bundle = Bundle(**json.loads(row["bundle"]))
                if bundle.digest() != identity.bundle_digest:
                    raise CellError("current bundle differs from retained identity")
                variable = (
                    {"heads"}
                    if spec.trainable == "heads"
                    else {"base", "heads"}
                    if spec.trainable == "kernel_and_heads"
                    else set()
                )
                representation = {
                    k: v for k, v in bundle.components.items() if k not in variable
                }
            members.append(
                dict(
                    cell_id=spec.cell_id,
                    identity=asdict(identity),
                    identity_digest=identity.digest,
                    logical_epoch=row["epoch"],
                    representation_digest=digest(representation),
                )
            )
        return dict(
            schema="hepta.population-composition.v1",
            owner_instance=owner_instance,
            principal_id=plan.principal_id,
            agent_id=plan.agent_id,
            plan_digest=plan.digest,
            circuit_digest=circuit,
            generation=generation,
            members=members,
            representation_digest=digest(
                [[m["cell_id"], m["representation_digest"]] for m in members]
            ),
        )

    def _active(self, *, journal=True):
        row = self.db.execute(
            "SELECT * FROM population_composition WHERE singleton=1"
        ).fetchone()
        if row is None:
            if (
                self._was_managed
                or any(
                    self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                    for table in (
                        "population_run_composition",
                        "population_group_adoptions",
                    )
                )
                or any(
                    "composition" in json.loads(r[0])
                    for r in self.db.execute("SELECT snapshot FROM checkpoints")
                )
            ):
                raise CellError("managed composition metadata is missing")
            return None
        self._was_managed = True
        record = self._record(
            row["owner_instance"], row["circuit_digest"], row["generation"]
        )
        if _bounded_json(record) != row["record"] or digest(record) != row["digest"]:
            raise CellError("managed composition differs from actual current vector")
        if (
            journal
            and self.db.execute(
                "SELECT count(*) FROM population_group_adoptions"
            ).fetchone()[0]
            != row["generation"]
        ):
            raise CellError("managed composition operation journal is incomplete")
        return dict(record, digest=row["digest"])

    def manage(self, circuit_digest):
        _hex(circuit_digest)
        with self._transaction():
            active = self._active()
            if active is not None:
                if active["circuit_digest"] != circuit_digest:
                    raise CellError("managed circuit binding cannot be replaced")
                return active
            if self.db.execute(
                "SELECT 1 FROM intents WHERE status='pending'"
            ).fetchone():
                raise PendingExecution("pending intent prevents composition management")
            record = self._record("owner:" + uuid.uuid4().hex, circuit_digest, 0)
            self.db.execute(
                "INSERT INTO population_composition VALUES(1,?,?,?,?,?)",
                (
                    record["owner_instance"],
                    circuit_digest,
                    0,
                    _bounded_json(record),
                    digest(record),
                ),
            )
            # Retire legacy runs instead of relabelling their previous trajectory.
            partitions = list(self._initial_partitions())
            self.db.executemany(
                "INSERT INTO population_run_composition VALUES(?,NULL)",
                [(run,) for run in sorted({p.run_id for p, _ in partitions})],
            )
            anchor = partitions[0][0]
            self.owner._checkpoint(anchor, self.owner._cell(anchor))
            return dict(record, digest=digest(record))

    def snapshot(self):
        with self._transaction():
            active = self._active()
            if active is None:
                raise CellError("population is not composition-managed")
            return active

    def admit_creation(self, partition):
        active = self._active()
        if active is None:
            return
        self.owner.population_plan.spec(partition)
        row = self.db.execute(
            "SELECT pin_digest FROM population_run_composition WHERE run_id=?",
            (partition.run_id,),
        ).fetchone()
        if row is None:
            if any(p.run_id == partition.run_id for p, _ in self._initial_partitions()):
                raise CellError("existing run has lost its immutable composition pin")
            self.db.execute(
                "INSERT INTO population_run_composition VALUES(?,?)",
                (partition.run_id, active["digest"]),
            )
        elif row[0] != active["digest"]:
            raise CellError("run is pinned to another or pre-managed composition")

    def require_current(self, partition, identity):
        active = self._active()
        if active is None:
            return
        self.owner.population_plan.spec(partition)
        pin = self.db.execute(
            "SELECT pin_digest FROM population_run_composition WHERE run_id=?",
            (partition.run_id,),
        ).fetchone()
        member = next(m for m in active["members"] if m["cell_id"] == partition.cell_id)
        admitted = self.db.execute(
            "SELECT epoch FROM population_partitions WHERE partition=?",
            (partition.digest,),
        ).fetchone()
        if (
            pin is None
            or pin[0] != active["digest"]
            or member["identity"] != asdict(identity)
            or admitted is None
            or admitted[0] != member["logical_epoch"]
        ):
            raise CellError("fresh execution requires the run's current composition")

    def require_unmanaged_transition(self):
        if self._active() is not None:
            raise CellError("managed population requires a group transition")

    def annotate(self, partition, record):
        active = self._active(journal=False)
        if active is not None:
            pin = self.db.execute(
                "SELECT pin_digest FROM population_run_composition WHERE run_id=?",
                (partition.run_id,),
            ).fetchone()
            record["composition"] = dict(
                recorded_composition_digest=active["digest"],
                run_pin=pin[0] if pin else None,
                pin_matched_at_record=pin is not None and pin[0] == active["digest"],
            )

    def _candidates(self, candidates):
        plan = self.owner.population_plan
        if (
            type(candidates) not in (list, tuple)
            or not 1 <= len(candidates) <= plan.max_plastic_cells
        ):
            raise CellError("candidate group is empty or exceeds the plasticity cap")
        records, seen = [], set()
        for partition, component in candidates:
            spec, identity, bundle = self.owner._population.describe(
                partition, component
            )
            if spec.cell_id in seen or not spec.plastic or bundle is None:
                raise CellError("group contains duplicate or frozen cells")
            seen.add(spec.cell_id)
            cell = self.owner._cell(partition)
            current = self.db.execute(
                "SELECT * FROM population_current WHERE cell_id=?", (spec.cell_id,)
            ).fetchone()
            admitted = self.db.execute(
                "SELECT epoch FROM population_partitions WHERE partition=?",
                (partition.digest,),
            ).fetchone()
            if (
                current is None
                or admitted is None
                or admitted[0] != current["epoch"]
                or current["identity"] != cell["identity"]
            ):
                raise CellError("candidate source partition is not the current parent")
            source = ComponentIdentity(**json.loads(cell["identity"]))
            try:
                validate_local_update(
                    spec.family,
                    Bundle(**json.loads(current["bundle"])),
                    bundle,
                    spec.trainable,
                )
            except ValueError as error:
                raise CellError(str(error)) from error
            if (
                bundle.training_lineage["update_rule"] != spec.update_rule
                or bundle.training_lineage["evaluation_profile"]
                != spec.evaluation_profile
            ):
                raise CellError("candidate changed the frozen learning contract")
            observed = sorted(
                self.owner._population.observations(
                    spec.cell_id, source, current["epoch"]
                )
            )
            if len(observed) < spec.min_observations:
                raise CellError("not enough unused committed observations for a group")
            records.append(
                dict(
                    partition=asdict(partition),
                    local_epoch=cell["generation"],
                    source_identity=asdict(source),
                    candidate_identity=asdict(identity),
                    candidate_bundle=bundle.record(),
                    observations=[list(v) for v in observed],
                )
            )
        return sorted(records, key=lambda r: r["partition"]["cell_id"])

    def prepare(self, operation_id, parent, candidates):
        _token(operation_id)
        parent = json.loads(_bounded_json(parent))
        with self._transaction():
            active = self._active()
            if active is None or parent != active:
                raise CellError("group parent differs from the complete current vector")
            return GroupProposal.from_record(
                dict(
                    schema="hepta.population-group-proposal.v1",
                    operation_id=operation_id,
                    parent=parent,
                    candidates=self._candidates(candidates),
                )
            )

    def _prior(self, proposal, request_digest):
        record = proposal.record()
        active = self._active()
        if active is None or any(
            record["parent"].get(k) != active[k]
            for k in (
                "owner_instance",
                "principal_id",
                "agent_id",
                "plan_digest",
                "circuit_digest",
            )
        ):
            raise CellError("group proposal belongs to another owner or circuit")
        row = self.db.execute(
            "SELECT * FROM population_group_adoptions WHERE operation_id=?",
            (record["operation_id"],),
        ).fetchone()
        if row is None:
            return None
        if row["request_digest"] != request_digest:
            raise RequestConflict("group operation ID is bound to another request")
        receipt = json.loads(row["receipt"])
        if (
            digest(receipt) != row["receipt_digest"]
            or receipt["request_digest"] != request_digest
            or receipt["proposal_digest"] != proposal.digest
        ):
            raise CellError("group terminal receipt integrity failed")
        return receipt

    def adopt(self, proposal, candidates, qualification):
        if (
            type(proposal) is not GroupProposal
            or type(qualification) is not GroupQualification
        ):
            raise CellError("canonical group proposal and qualification are required")
        checked = GroupProposal(proposal.body)
        approved = GroupQualification.from_record(qualification.record())
        if approved.proposal_digest != checked.digest:
            raise CellError("qualification names another complete proposal")
        expected_body, expected_approval = checked.body, approved.record()
        request_digest = digest(
            dict(proposal=checked.record(), qualification=approved.record())
        )
        # Exact historical replay precedes current-parent CAS and host callbacks.
        with self._transaction():
            prior = self._prior(checked, request_digest)
            if prior is not None:
                self._verify_candidate_identities(checked, candidates)
                return prior
        if (
            self.owner.qualify_group is None
            or self.owner.qualify_group(checked, approved) is not True
        ):
            raise CellError("trusted host did not qualify the complete combination")
        returned = GroupProposal(checked.body)
        returned_approval = GroupQualification.from_record(approved.record())
        if (
            returned.body != expected_body
            or returned_approval.record() != expected_approval
        ):
            raise CellError("group qualification changed during host validation")
        checked, approved = returned, returned_approval
        with self._transaction():
            prior = self._prior(checked, request_digest)
            if prior is not None:
                self._verify_candidate_identities(checked, candidates)
                return prior
            record = checked.record()
            if record["parent"] != self._active():
                raise CellError("group parent vector changed during qualification")
            if self.db.execute(
                "SELECT 1 FROM intents WHERE status='pending'"
            ).fetchone():
                raise PendingExecution(
                    "pending population intent prevents group adoption"
                )
            if self._candidates(candidates) != record["candidates"]:
                raise CellError("candidate preparation or observation set changed")
            generation = record["parent"]["generation"] + 1
            if generation >= 2**63:
                raise CellError("composition generation exhausted")
            by_partition = {p.digest: c for p, c in candidates}
            for target in record["candidates"]:
                partition = Partition(**target["partition"])
                identity = ComponentIdentity(**target["candidate_identity"])
                self.owner._transition_row(
                    partition,
                    by_partition[partition.digest],
                    identity,
                    ComponentIdentity(**target["source_identity"]).digest,
                    "adopt",
                )
            after = self._record(
                record["parent"]["owner_instance"],
                record["parent"]["circuit_digest"],
                generation,
            )
            self.db.execute(
                "UPDATE population_composition SET generation=?,record=?,digest=? WHERE singleton=1",
                (generation, _bounded_json(after), digest(after)),
            )
            checkpoints = []
            for target in record["candidates"]:
                partition = Partition(**target["partition"])
                checkpoints.append(
                    self.owner._checkpoint(partition, self.owner._cell(partition))
                )
            receipt = dict(
                schema="hepta.population-group-terminal.v1",
                status="committed",
                operation_id=record["operation_id"],
                request_digest=request_digest,
                proposal_digest=checked.digest,
                evaluation_digest=approved.evaluation_digest,
                parent=record["parent"],
                committed_composition=dict(after, digest=digest(after)),
                checkpoints=checkpoints,
                scope="historical local transaction terminal; not a claim that this composition remains current",
            )
            self.db.execute(
                "INSERT INTO population_group_adoptions VALUES(?,?,?,?,?)",
                (
                    record["operation_id"],
                    request_digest,
                    generation,
                    _bounded_json(receipt),
                    digest(receipt),
                ),
            )
            return receipt

    def _verify_candidate_identities(self, proposal, candidates):
        if type(candidates) not in (list, tuple):
            raise CellError("replay requires the same candidate set")
        supplied = []
        for partition, component in candidates:
            _, identity, bundle = self.owner._population.describe(partition, component)
            supplied.append(
                dict(
                    partition=asdict(partition),
                    candidate_identity=asdict(identity),
                    candidate_bundle=bundle.record() if bundle else None,
                )
            )
        expected = [
            {k: r[k] for k in ("partition", "candidate_identity", "candidate_bundle")}
            for r in proposal.record()["candidates"]
        ]
        if sorted(supplied, key=lambda r: r["partition"]["cell_id"]) != expected:
            raise RequestConflict("replay candidates differ from the original group")
