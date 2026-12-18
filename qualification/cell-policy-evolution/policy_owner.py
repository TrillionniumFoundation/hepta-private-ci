"""Evaluated, rule-only policy versions inside the original research owner.

The host evaluator and state-transition callback remain trusted. This extension
does not modify the original source, objectives, evaluator policy or resources.
"""

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cell-joint-adoption"))

from joint_owner import JointCellOwner
from hepta_cells.component_types import CellError, RequestConflict, _bounded_json, _hex, _token, digest
from hepta_cells.population import PopulationPlan


@dataclass(frozen=True)
class PolicyQualification:
    source_snapshot_digest: str
    migration_digest: str
    evaluation_digest: str
    evaluator_digest: str


def migration_proposal(source, target, rule_contract, state_transition_digest):
    """Only update-rule identifiers may change in a successor PopulationPlan."""
    source = json.loads(_bounded_json(source, 262144))
    if type(target) is not PopulationPlan:
        raise CellError("migration requires an exact immutable PopulationPlan")
    old = PopulationPlan.from_record(source["population_plan"])
    if old.digest != source["population_plan_digest"]:
        raise CellError("source plan digest differs from its immutable record")
    expected, proposed = old.record(), target.record()
    changed = {}
    for before, after in zip(expected["cells"], proposed["cells"]):
        if before["cell_id"] != after["cell_id"]:
            raise CellError("policy migration cannot replace logical cells")
        if before["update_rule"] != after["update_rule"]:
            if before["trainable"] == "frozen":
                raise CellError("policy migration cannot create plasticity")
            changed[before["cell_id"]] = {"old": before["update_rule"], "new": after["update_rule"]}
            before["update_rule"] = after["update_rule"]
    if expected != proposed or not 1 <= len(changed) <= 3:
        raise CellError("only one to three existing plastic update rules may change")
    contract = json.loads(_bounded_json(rule_contract))
    if type(contract) is not dict or set(contract) != set(changed):
        raise CellError("every changed rule requires its own implementation contract")
    for cell, fields in contract.items():
        if type(fields) is not dict or set(fields) != {"update_rule", "implementation_digest", "configuration_digest"}:
            raise CellError("learning-rule contract fields differ")
        for value in fields.values():
            _hex(value)
        if fields["update_rule"] != changed[cell]["new"]:
            raise CellError("implementation contract names another update rule")
    _hex(state_transition_digest)
    record = {"schema": "hepta.policy-migration-proposal.v1", "source_digest": digest(source),
              "target_plan": proposed, "changed_rules": changed, "rule_contract": contract,
              "state_transition_digest": state_transition_digest,
              "envelope_digest": source["envelope_digest"]}
    return {**record, "migration_digest": digest(record)}


class PolicyCellOwner(JointCellOwner):
    """Version policy through the same owner connection and original journal."""

    def __init__(self, database, qualify=None, *, policy_qualify=None, envelope=None, **kwargs):
        self._policy_ready = False
        self.policy_qualify = policy_qualify
        super().__init__(database, qualify, **kwargs)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS policy_meta_v1(
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), epoch INTEGER NOT NULL, envelope TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS policy_versions_v1(
                epoch INTEGER PRIMARY KEY, plan_digest TEXT NOT NULL, plan TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS policy_migrations_v1(
                operation_id TEXT PRIMARY KEY, request_digest TEXT NOT NULL, receipt TEXT NOT NULL);
        """)
        self._begin()
        try:
            saved = self.db.execute("SELECT * FROM policy_meta_v1 WHERE singleton=1").fetchone()
            if saved is None:
                if self.db.execute("SELECT count(*) FROM policy_versions_v1").fetchone()[0] or self.db.execute("SELECT count(*) FROM policy_migrations_v1").fetchone()[0]:
                    raise CellError("policy history lost its original envelope")
                if type(envelope) is not dict or set(envelope) != {"evaluator_digest", "qualification_profile", "max_migrations"}:
                    raise CellError("initial policy evolution requires a fixed evaluator envelope")
                _hex(envelope["evaluator_digest"])
                _hex(envelope["qualification_profile"])
                if type(envelope["max_migrations"]) is not int or not 1 <= envelope["max_migrations"] <= 16:
                    raise CellError("policy version capacity must be bounded by sixteen")
                self._envelope = json.loads(_bounded_json(envelope))
                self._policy_epoch = 0
                self.db.execute("INSERT INTO policy_meta_v1 VALUES(1,0,?)", (_bounded_json(self._envelope),))
                self.db.execute("INSERT INTO policy_versions_v1 VALUES(0,?,?)", (self.population_plan.digest, _bounded_json(self.population_plan.record())))
            else:
                self._envelope, self._policy_epoch = json.loads(saved["envelope"]), saved["epoch"]
                if envelope is not None and envelope != self._envelope:
                    raise CellError("the policy evaluator envelope is immutable")
                current = self.db.execute("SELECT * FROM policy_versions_v1 WHERE epoch=?", (self._policy_epoch,)).fetchone()
                if current is None or current["plan_digest"] != self.population_plan.digest or json.loads(current["plan"]) != self.population_plan.record():
                    raise CellError("active plan differs from its retained immutable policy version")
                if self.db.execute("SELECT count(*) FROM policy_versions_v1").fetchone()[0] != self._policy_epoch + 1:
                    raise CellError("policy version history is incomplete")
            self.db.commit()
            self._policy_ready = True
        except BaseException:
            self.db.rollback()
            self.close()
            raise

    def _begin(self):
        super()._begin()
        if self._policy_ready:
            row = self.db.execute("SELECT m.epoch,p.digest FROM policy_meta_v1 m CROSS JOIN population_plan p WHERE m.singleton=1 AND p.singleton=1").fetchone()
            if row is None or row["epoch"] != self._policy_epoch or row["digest"] != self.population_plan.digest:
                self.db.rollback()
                raise CellError("policy changed in another owner; reopen before new work")

    def _policy_snapshot(self):
        models = [{"cell_id": r["cell_id"], "identity": json.loads(r["identity"]), "logical_epoch": r["epoch"]}
                  for r in self.db.execute("SELECT * FROM population_current ORDER BY cell_id")]
        groups = [self._snapshot(r["group_id"]) for r in self.db.execute("SELECT group_id FROM joint_groups ORDER BY group_id")]
        epoch = self.db.execute("SELECT epoch FROM policy_meta_v1 WHERE singleton=1").fetchone()[0]
        return {"schema": "hepta.policy-owner-snapshot.v1", "policy_epoch": epoch,
                "population_plan_digest": self.population_plan.digest, "population_plan": self.population_plan.record(),
                "envelope_digest": digest(self._envelope), "owner_limits": asdict(self.limits),
                "current_models": models, "groups": groups}

    def policy_snapshot(self):
        self._begin()
        try:
            result = self._policy_snapshot()
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def policy_receipt(self, operation_id):
        """Read an already committed decision; readback grants no new authority."""
        _token(operation_id)
        row = self.db.execute("SELECT receipt FROM policy_migrations_v1 WHERE operation_id=?", (operation_id,)).fetchone()
        return json.loads(row["receipt"]) if row else None

    def _owned_rows_digest(self):
        checksum = hashlib.sha256()
        names = ("cells", "intents", "attempts", "history", "checkpoints", "owner_settings",
                 "population_plan", "population_current", "population_partitions", "population_consumed",
                 "joint_groups", "joint_members", "joint_transitions", "joint_consumers",
                 "policy_meta_v1", "policy_versions_v1", "policy_migrations_v1")
        for name in names:
            checksum.update(name.encode() + b"\0")
            for row in self.db.execute('SELECT * FROM "' + name + '" ORDER BY rowid'):
                raw = json.dumps(list(row), separators=(",", ":"), allow_nan=False).encode()
                checksum.update(len(raw).to_bytes(8, "big") + raw)
        return checksum.hexdigest()

    def migrate_policy(self, operation_id, source, target, rule_contract, evaluation_digest, *, transition_state, transition_state_digest):
        _token(operation_id)
        _hex(evaluation_digest)
        if not callable(transition_state):
            raise CellError("policy cutover requires an explicit auxiliary-state decision")
        source = json.loads(_bounded_json(source, 262144))
        bound = migration_proposal(source, target, rule_contract, transition_state_digest)
        request_digest = digest({"proposal": bound, "evaluation_digest": evaluation_digest})
        prior = self.db.execute("SELECT * FROM policy_migrations_v1 WHERE operation_id=?", (operation_id,)).fetchone()
        if prior:
            if prior["request_digest"] != request_digest:
                raise RequestConflict("policy operation ID already binds another request")
            return json.loads(prior["receipt"])
        qualification = PolicyQualification(bound["source_digest"], bound["migration_digest"], evaluation_digest, self._envelope["evaluator_digest"])
        frozen = asdict(qualification)
        if self.policy_qualify is None or self.policy_qualify(qualification) is not True or asdict(qualification) != frozen:
            raise CellError("host evaluator did not qualify this exact policy migration")
        if migration_proposal(source, target, rule_contract, transition_state_digest) != bound:
            raise CellError("policy proposal changed during qualification")
        old_plan = self.population_plan
        self._begin()
        try:
            if self._policy_snapshot() != source:
                raise CellError("policy predecessor or dependent cohort is stale")
            if self._policy_epoch >= self._envelope["max_migrations"]:
                raise CellError("fixed policy migration capacity exhausted")
            if self.db.execute("SELECT 1 FROM intents WHERE status='pending' LIMIT 1").fetchone() or self.db.execute("SELECT 1 FROM joint_consumers WHERE status='pending' LIMIT 1").fetchone():
                raise CellError("unresolved original work or a consumer blocks policy cutover")
            epoch = self._policy_epoch + 1
            self.db.execute("UPDATE population_plan SET digest=?,record=? WHERE singleton=1", (target.digest, _bounded_json(target.record())))
            self._population.plan = target
            for before in source["groups"]:
                group = self._group(before["group_id"])
                if group["epoch"] >= 2**63 - 1:
                    raise CellError("joint group epoch exhausted")
                definition = json.loads(group["definition"])
                definition["population_plan_digest"] = target.digest
                self.db.execute("UPDATE joint_groups SET definition=?,epoch=epoch+1 WHERE group_id=?", (_bounded_json(definition), before["group_id"]))
                accepted_group = self._snapshot(before["group_id"], check_saved=False)
                self.db.execute("UPDATE joint_groups SET snapshot_digest=? WHERE group_id=?", (digest(accepted_group), before["group_id"]))
            self.db.execute("INSERT INTO policy_versions_v1 VALUES(?,?,?)", (epoch, target.digest, _bounded_json(target.record())))
            self.db.execute("UPDATE policy_meta_v1 SET epoch=? WHERE singleton=1", (epoch,))
            accepted = self._policy_snapshot()
            protected_rows = self._owned_rows_digest()
            state_receipt = json.loads(_bounded_json(transition_state(self.db, source, accepted, operation_id)))
            if not self.db.in_transaction or self._policy_snapshot() != accepted or self._owned_rows_digest() != protected_rows:
                raise CellError("state transition changed the policy transaction, cohort or protected owner rows")
            receipt = {"schema": "hepta.policy-migration-receipt.v1", "operation_id": operation_id,
                "request_digest": request_digest, "qualification": frozen, "proposal": bound,
                "predecessor": source, "accepted": accepted, "state_receipt": state_receipt,
                "objectives_evaluator_and_limits_unchanged": True}
            self.db.execute("INSERT INTO policy_migrations_v1 VALUES(?,?,?)", (operation_id, request_digest, _bounded_json(receipt, 1048576)))
            self.db.commit()
            self._policy_epoch = epoch
            return receipt
        except BaseException:
            self.db.rollback()
            self._population.plan = old_plan
            raise
