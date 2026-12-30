"""Atomic cohort transitions inside the pinned, trusted Python CellOwner.

This is an extension of that owner and its SQLite database, not a second writer
or native adoption authority. Component/qualifier callbacks remain trusted.
"""

from dataclasses import asdict
import json

from source_pin import verify_source

SOURCE = verify_source()

from hepta_cells.component_types import (
    Budget, CellError, ComponentIdentity, Partition, PendingExecution,
    Qualification, RequestConflict, _bounded_json, _hex, _token, digest,
)
from hepta_cells.lifecycle import CellOwner
from joint_consumer import JointConsumerMixin


def proposal(snapshot, replacements, *, transition_state_digest=None):
    """Freeze the entire evaluated cohort, including unchanged dependencies."""
    source = json.loads(_bounded_json(snapshot))
    if type(replacements) is not dict or not 1 <= len(replacements) <= 3:
        raise CellError("a joint proposal requires one to three explicit replacements")
    members = {entry["partition"]["cell_id"]: entry for entry in source["members"]}
    if not set(replacements) <= set(members):
        raise CellError("replacement is outside the frozen group")
    targets = []
    for name, member in sorted(members.items()):
        identity = CellOwner._identity(replacements[name]) if name in replacements else ComponentIdentity(**member["identity"])
        targets.append({"cell_id": name, "identity": asdict(identity)})
    record = {"source_digest": digest(source), "target_members": targets}
    if transition_state_digest is not None:
        _hex(transition_state_digest)
        record["transition_state_digest"] = transition_state_digest
    return {**record, "candidate_digest": digest(record)}


class JointCellOwner(JointConsumerMixin, CellOwner):
    """Add a bounded cohort to the existing owner, with one transaction writer."""

    def __init__(self, database, qualify=None, *, limits=None, population=None):
        self._active_consumer = None
        self._unleased_step = None
        super().__init__(database, qualify, limits=limits, population=population)
        if self.population_plan is None:
            self.close()
            raise CellError("joint owner requires the retained PopulationPlan")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS joint_groups(
                group_id TEXT PRIMARY KEY, definition TEXT NOT NULL,
                epoch INTEGER NOT NULL, snapshot_digest TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS joint_members(
                partition TEXT PRIMARY KEY, group_id TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS joint_transitions(
                operation_id TEXT PRIMARY KEY, group_id TEXT NOT NULL,
                request_digest TEXT NOT NULL, receipt TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS joint_consumers(
                consumer_id TEXT PRIMARY KEY, group_id TEXT NOT NULL,
                request_digest TEXT NOT NULL, request TEXT NOT NULL,
                status TEXT NOT NULL, receipt TEXT);
        """)

    def _begin(self):
        super()._begin()
        if self._active_consumer is not None:
            consumer_id, request_digest = self._active_consumer
            row = self.db.execute("SELECT status,request_digest FROM joint_consumers WHERE consumer_id=?", (consumer_id,)).fetchone()
            if row is None or row["status"] != "pending" or row["request_digest"] != request_digest:
                self.db.rollback()
                raise CellError("consumer lease no longer permits step reservation")
        if self._unleased_step is not None:
            held = self.db.execute("SELECT 1 FROM joint_members m JOIN population_partitions p ON p.partition=m.partition JOIN joint_consumers c ON c.group_id=m.group_id WHERE p.cell_id=? AND c.status='pending'", (self._unleased_step,)).fetchone()
            if held:
                self.db.rollback()
                raise PendingExecution("group consumer holds this logical cell; use explicit readback/resume")

    def step(self, partition, component, request_id, payload):
        previous = self._unleased_step
        self._unleased_step = partition.cell_id
        try:
            return super().step(partition, component, request_id, payload)
        finally:
            self._unleased_step = previous

    def _group(self, group_id):
        _token(group_id)
        row = self.db.execute("SELECT * FROM joint_groups WHERE group_id=?", (group_id,)).fetchone()
        if row is None:
            raise CellError("unknown joint group")
        return dict(row)

    def _pending_dependencies(self, group_id):
        return self.db.execute("SELECT 1 FROM joint_members m JOIN population_partitions a ON a.partition=m.partition JOIN population_partitions p ON p.cell_id=a.cell_id JOIN intents i ON i.partition=p.partition WHERE m.group_id=? AND i.status='pending' LIMIT 1", (group_id,)).fetchone() is not None

    def _snapshot(self, group_id, *, check_saved=True):
        group = self._group(group_id)
        definition = json.loads(group["definition"])
        members = []
        for item in definition["partitions"]:
            part = Partition(**item)
            cell = self._cell(part)
            current = self.db.execute("SELECT * FROM population_current WHERE cell_id=?", (part.cell_id,)).fetchone()
            active = self.db.execute("SELECT epoch FROM population_partitions WHERE partition=?", (part.digest,)).fetchone()
            if current is None or active is None or cell["identity"] != current["identity"] or active["epoch"] != current["epoch"]:
                raise CellError("group anchor differs from the active logical-cell version")
            members.append({"partition": item, "identity": json.loads(cell["identity"]), "owner_generation": cell["generation"], "logical_epoch": current["epoch"]})
        result = {"schema": "hepta.joint-owner-snapshot.v1", "group_id": group_id, "group_epoch": group["epoch"], "definition_digest": digest(definition), "population_plan_digest": self.population_plan.digest, "members": members}
        if check_saved and digest(result) != group["snapshot_digest"]:
            raise CellError("group versions changed outside the joint transition")
        return result

    def snapshot(self, group_id):
        self._begin()
        try:
            result = self._snapshot(group_id)
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def register_group(self, group_id, partitions, graph_digest):
        _token(group_id)
        _hex(graph_digest)
        parts = tuple(partitions)
        if not 2 <= len(parts) <= 128 or any(type(p) is not Partition for p in parts):
            raise CellError("a group requires two to 128 canonical partitions")
        if len({p.cell_id for p in parts}) != len(parts):
            raise CellError("a group has exactly one anchor per logical cell")
        definition = {"partitions": [asdict(p) for p in sorted(parts, key=lambda p: p.cell_id)], "graph_digest": graph_digest, "population_plan_digest": self.population_plan.digest}
        encoded = _bounded_json(definition)
        self._begin()
        try:
            prior = self.db.execute("SELECT * FROM joint_groups WHERE group_id=?", (group_id,)).fetchone()
            if prior:
                if prior["definition"] != encoded:
                    raise RequestConflict("joint group ID already binds another definition")
                result = self._snapshot(group_id)
            else:
                if self.db.execute("SELECT count(*) FROM joint_groups").fetchone()[0] >= 32:
                    raise CellError("joint group capacity exhausted")
                for part in parts:
                    self.population_plan.spec(part)
                    self._idle(part)
                    if self.db.execute("SELECT 1 FROM joint_members m JOIN population_partitions p ON p.partition=m.partition WHERE p.cell_id=?", (part.cell_id,)).fetchone():
                        raise CellError("logical cell already belongs to a joint group")
                self.db.execute("INSERT INTO joint_groups VALUES(?,?,0,'')", (group_id, encoded))
                self.db.executemany("INSERT INTO joint_members VALUES(?,?)", [(p.digest, group_id) for p in parts])
                result = self._snapshot(group_id, check_saved=False)
                self.db.execute("UPDATE joint_groups SET snapshot_digest=? WHERE group_id=?", (digest(result), group_id))
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def _transition(self, partition, *args, **kwargs):
        if self.db.execute("SELECT 1 FROM joint_members m JOIN population_partitions p ON p.partition=m.partition WHERE p.cell_id=?", (partition.cell_id,)).fetchone():
            raise CellError("registered group member requires a joint transition")
        return super()._transition(partition, *args, **kwargs)

    def transition_receipt(self, operation_id):
        """Read an existing acknowledgment; this grants no mutation permission."""
        _token(operation_id)
        row = self.db.execute("SELECT receipt FROM joint_transitions WHERE operation_id=?", (operation_id,)).fetchone()
        return json.loads(row["receipt"]) if row else None

    def adopt_joint(self, group_id, operation_id, expected_snapshot, replacements, evaluation_digest, *, transition_state=None, transition_state_digest=None):
        return self._change_joint(group_id, operation_id, expected_snapshot, replacements, evaluation_digest, "adopt", transition_state, transition_state_digest)

    def rollback_joint(self, group_id, operation_id, expected_snapshot, replacements, evaluation_digest, *, transition_state=None, transition_state_digest=None):
        return self._change_joint(group_id, operation_id, expected_snapshot, replacements, evaluation_digest, "rollback", transition_state, transition_state_digest)

    def _change_joint(self, group_id, operation_id, expected_snapshot, replacements, evaluation_digest, mode, transition_state, transition_state_digest):
        _token(group_id)
        _token(operation_id)
        _hex(evaluation_digest)
        if (transition_state is None) != (transition_state_digest is None):
            raise CellError("state transition must bind its exact host implementation digest")
        source = json.loads(_bounded_json(expected_snapshot))
        components = dict(replacements)
        bound = proposal(source, components, transition_state_digest=transition_state_digest)
        request = {"mode": mode, "group_id": group_id, "proposal": bound, "evaluation_digest": evaluation_digest}
        request_digest = digest(request)
        prior = self.db.execute("SELECT * FROM joint_transitions WHERE operation_id=?", (operation_id,)).fetchone()
        if prior:
            if prior["request_digest"] != request_digest:
                raise RequestConflict("joint operation ID has different arguments")
            return json.loads(prior["receipt"])
        checked = Qualification(bound["source_digest"], bound["candidate_digest"], evaluation_digest)
        frozen = asdict(checked)
        if self.qualify is None or self.qualify(checked) is not True or asdict(checked) != frozen:
            raise CellError("host did not qualify the complete joint candidate")
        if proposal(source, components, transition_state_digest=transition_state_digest) != bound:
            raise CellError("component identity changed during joint qualification")
        self._begin()
        try:
            prior = self.db.execute("SELECT * FROM joint_transitions WHERE operation_id=?", (operation_id,)).fetchone()
            if prior:
                if prior["request_digest"] != request_digest:
                    raise RequestConflict("joint operation ID has different arguments")
                self.db.commit()
                return json.loads(prior["receipt"])
            if source != self._snapshot(group_id):
                raise CellError("joint predecessor snapshot is stale")
            if source["group_epoch"] >= 2**63 - 1:
                raise CellError("joint epoch exhausted")
            if self.db.execute("SELECT 1 FROM joint_consumers WHERE group_id=? AND status='pending'", (group_id,)).fetchone():
                raise PendingExecution("a joint consumer requires completion or explicit reconciliation")
            if self._pending_dependencies(group_id):
                raise PendingExecution("a dependency run has an unresolved original operation")
            if self.db.execute("SELECT count(*) FROM joint_transitions").fetchone()[0] >= self.limits.max_epochs:
                raise CellError("joint transition capacity exhausted")
            checkpoints = {}
            for member in source["members"]:
                part = Partition(**member["partition"])
                if part.cell_id not in components:
                    continue
                component = components[part.cell_id]
                identity = self._identity(component)
                current = ComponentIdentity(**member["identity"])
                if identity == current:
                    raise CellError("joint replacement contains no identity change")
                cell = self._cell(part)
                self._idle(part)
                self._capacity("epochs", part)
                self._capacity("checkpoints", part)
                if mode == "rollback" and not self.db.execute("SELECT 1 FROM history WHERE partition=? AND identity=?", (part.digest, identity.digest)).fetchone():
                    raise CellError("rollback member was never admitted for this partition")
                self._population.transition(part, component, current, mode)
                state = _bounded_json(self._initial(component, identity), Budget(**json.loads(cell["budget"])).max_state_bytes)
                generation = cell["generation"] + 1
                self.db.execute("UPDATE cells SET identity=?,generation=?,sequence=sequence+1,state=? WHERE partition=?", (_bounded_json(asdict(identity)), generation, state, part.digest))
                self.db.execute("INSERT INTO history VALUES(?,?,?)", (part.digest, generation, identity.digest))
                checkpoints[part.cell_id] = self._checkpoint(part, self._cell(part))
            if proposal(source, components, transition_state_digest=transition_state_digest) != bound:
                raise CellError("component identity changed during joint transition")
            self.db.execute("UPDATE joint_groups SET epoch=epoch+1 WHERE group_id=?", (group_id,))
            accepted = self._snapshot(group_id, check_saved=False)
            self.db.execute("UPDATE joint_groups SET snapshot_digest=? WHERE group_id=?", (digest(accepted), group_id))
            state_receipt = None
            if transition_state is not None:
                state_receipt = json.loads(_bounded_json(transition_state(self.db, json.loads(_bounded_json(source)), json.loads(_bounded_json(accepted)), operation_id)))
                if not self.db.in_transaction:
                    raise CellError("trusted state transition violated the transaction-neutral contract")
                if self._snapshot(group_id) != accepted or proposal(source, components, transition_state_digest=transition_state_digest) != bound:
                    raise CellError("state transition changed the qualified model cohort")
            receipt = {"schema": "hepta.joint-transition-receipt.v1", "operation_id": operation_id, "request_digest": request_digest, "mode": mode, "qualification": frozen, "source_snapshot": source, "accepted_snapshot": accepted, "checkpoints": checkpoints, "transition_state_receipt": state_receipt}
            encoded = _bounded_json(receipt)
            self.db.execute("INSERT INTO joint_transitions VALUES(?,?,?,?)", (operation_id, group_id, request_digest, encoded))
            self.db.commit()
            return json.loads(encoded)
        except BaseException:
            self.db.rollback()
            raise
