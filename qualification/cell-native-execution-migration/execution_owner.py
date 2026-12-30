"""One narrowly authorized execution cutover in the original SQLite owner.

This trusted research extension neither changes ordinary learned-head admission
nor calls its update validator with relaxed or spoofed bundle fields.
"""

from dataclasses import asdict
import json

from hepta_cells.component_types import Budget, CellError, Partition, RequestConflict, _bounded_json, _hex, _token, digest
from hepta_cells.semantic import SharedSemanticPool
from hepta_cells.semantic_component import SemanticComponent
from policy_owner import PolicyCellOwner
from owner_data import GROUP
from cutover import binding
from hia_state import read_state, reset_in_transaction
from native_provider import NativeQ24SemanticPool, contract, make_target, parameters, require
from pins import HERE, sha


def next_group(source, target):
    result = json.loads(_bounded_json(source))
    result["group_epoch"] += 1
    member = next(item for item in result["members"] if item["partition"]["cell_id"] == "mem")
    member["identity"] = asdict(target.identity)
    member["owner_generation"] += 1
    member["logical_epoch"] += 1
    return result


def proposal(source, previous, target, state_plan):
    require(type(previous) is type(target) is SemanticComponent, "execution migration requires original exact SemanticComponent")
    require(type(previous._pool) is SharedSemanticPool and type(target._pool) is NativeQ24SemanticPool, "only host to native provider is admitted")
    parameters(previous)
    parameters(target)
    expected = make_target(previous, target._pool.kernel)
    require(target.bundle.record() == expected.bundle.record() and target.identity == expected.identity,
            "target numeric/composition contract or bundle differs")
    require(target._cell.objective == previous._cell.objective and target._cell.budget == previous._cell.budget,
            "execution migration changed objective or local budget")
    changed = {name for name in previous.bundle.components if previous.bundle.components[name] != target.bundle.components[name]}
    require(changed == {"composition", "numeric_profile"}, "execution migration changed frozen component fields")
    require(target.bundle.training_lineage == previous.bundle.training_lineage
            and target.bundle.rollback_predecessor == previous.bundle.rollback_predecessor,
            "execution migration changed parameter training provenance")
    require(source["execution_epoch"] == 0 and source["execution_version"]["identity"] == asdict(previous.identity), "execution predecessor is not original host")
    policy = source["policy"]
    require(len(policy["groups"]) == 1 and policy["groups"][0]["group_id"] == GROUP, "execution migration requires the fixed original cohort")
    current = next(item for item in policy["current_models"] if item["cell_id"] == "mem")
    require(current["identity"] == asdict(previous.identity), "execution source is not accepted MEM")
    spec = next(item for item in policy["population_plan"]["cells"] if item["cell_id"] == "mem")
    require(spec["family"] == "shared_semantic" and spec["kernel"] == "shared_head" and spec["trainable"] == "heads"
            and spec["update_rule"] == previous.bundle.training_lineage["update_rule"]
            and spec["evaluation_profile"] == previous.bundle.training_lineage["evaluation_profile"], "source policy contract differs")
    record = {"schema": "hepta.execution-migration-proposal.v1", "source_digest": digest(source),
        "source_bundle": previous.bundle.record(), "target_bundle": target.bundle.record(),
        "target_identity": asdict(target.identity), "native_contract": contract(target._pool.kernel),
        "changed_component_fields": sorted(changed), "state_plan": state_plan,
        "expected_group": next_group(policy["groups"][0], target),
        "owner_implementation_sha256": sha(HERE / "execution_owner.py"),
        "parameter_training_lineage_preserved": True, "new_training": False}
    return {**record, "migration_digest": digest(record)}


class ExecutionCellOwner(PolicyCellOwner):
    def __init__(self, database, *, execution_qualify=None, execution_envelope=None, initial_source=None):
        self._execution_ready = False
        self.execution_qualify = execution_qualify
        super().__init__(database)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS execution_meta_v1(singleton INTEGER PRIMARY KEY CHECK(singleton=1),epoch INTEGER NOT NULL,envelope TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS execution_versions_v1(epoch INTEGER PRIMARY KEY,record_digest TEXT NOT NULL,record TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS execution_migrations_v1(operation_id TEXT PRIMARY KEY,request_digest TEXT NOT NULL,receipt TEXT NOT NULL);
        """)
        self._begin()
        try:
            saved = self.db.execute("SELECT * FROM execution_meta_v1 WHERE singleton=1").fetchone()
            if saved is None:
                require(not self.db.execute("SELECT 1 FROM execution_versions_v1 UNION ALL SELECT 1 FROM execution_migrations_v1 LIMIT 1").fetchone(), "execution history lost its envelope")
                require(initial_source is not None and type(initial_source) is SemanticComponent
                        and type(initial_source._pool) is SharedSemanticPool, "explicit original host initialization required")
                parameters(initial_source)
                fields = {"source_identity", "target_identity", "native_contract_digest", "evaluator_digest", "protocol_digest", "population_plan_digest", "max_migrations"}
                require(type(execution_envelope) is dict and set(execution_envelope) == fields
                        and execution_envelope["max_migrations"] == 1, "fixed execution evaluator envelope required")
                for key in fields - {"max_migrations"}:
                    _hex(execution_envelope[key])
                require(execution_envelope["source_identity"] == initial_source.identity.digest
                        and execution_envelope["population_plan_digest"] == self.population_plan.digest, "initial execution envelope differs")
                version = {"identity": asdict(initial_source.identity), "bundle": initial_source.bundle.record(),
                           "provider": "original hosted SharedSemanticPool", "execution_predecessor": None}
                self.db.execute("INSERT INTO execution_meta_v1 VALUES(1,0,?)", (_bounded_json(execution_envelope),))
                self.db.execute("INSERT INTO execution_versions_v1 VALUES(0,?,?)", (digest(version), _bounded_json(version)))
                self._execution_epoch, self._execution_envelope = 0, execution_envelope
            else:
                self._execution_epoch, self._execution_envelope = saved["epoch"], json.loads(saved["envelope"])
                require(execution_envelope is None or execution_envelope == self._execution_envelope, "execution evaluator envelope is immutable")
            self._validate_execution()
            self.db.commit()
            self._execution_ready = True
        except BaseException:
            self.db.rollback()
            self.close()
            raise

    def _validate_execution(self):
        meta = self.db.execute("SELECT * FROM execution_meta_v1 WHERE singleton=1").fetchone()
        require(meta is not None and meta["epoch"] == self._execution_epoch
                and json.loads(meta["envelope"]) == self._execution_envelope, "execution changed in another owner; reopen")
        row = self.db.execute("SELECT * FROM execution_versions_v1 WHERE epoch=?", (meta["epoch"],)).fetchone()
        require(row is not None, "execution version missing")
        version = json.loads(row["record"])
        current = self.db.execute("SELECT * FROM population_current WHERE cell_id='mem'").fetchone()
        require(digest(version) == row["record_digest"] and version["identity"] == json.loads(current["identity"])
                and version["bundle"] == json.loads(current["bundle"]), "execution ledger differs from original owner truth")
        require(self.population_plan.digest == self._execution_envelope["population_plan_digest"]
                and self.db.execute("SELECT count(*) FROM execution_versions_v1").fetchone()[0] == meta["epoch"] + 1
                and self.db.execute("SELECT count(*) FROM execution_migrations_v1").fetchone()[0] == meta["epoch"], "execution history or policy differs")
        return version

    def _begin(self):
        super()._begin()
        if self._execution_ready:
            try:
                self._validate_execution()
            except BaseException:
                self.db.rollback()
                raise

    def _execution_snapshot(self):
        return {"schema": "hepta.execution-owner-snapshot.v1", "policy": self._policy_snapshot(),
                "execution_epoch": self._execution_epoch, "execution_version": self._validate_execution(),
                "envelope_digest": digest(self._execution_envelope)}

    def execution_snapshot(self):
        self._begin()
        try:
            result = self._execution_snapshot()
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def _change_joint(self, group_id, operation_id, *args, **kwargs):
        require(self.transition_receipt(operation_id) is not None, "new model transitions require a separate later study; execution contract is frozen")
        return super()._change_joint(group_id, operation_id, *args, **kwargs)

    def migrate_policy(self, operation_id, *args, **kwargs):
        require(self.policy_receipt(operation_id) is not None, "new policy transitions are outside this fixed execution contract")
        return super().migrate_policy(operation_id, *args, **kwargs)

    def step(self, partition, component, request_id, payload):
        prior = self.db.execute("SELECT 1 FROM intents WHERE partition=? AND request=?", (partition.digest, request_id)).fetchone()
        if partition.cell_id == "mem" and not prior:
            current = self.db.execute("SELECT identity FROM population_current WHERE cell_id='mem'").fetchone()
            require(asdict(component.identity) == json.loads(current[0]), "new work cannot use a stale execution identity")
        return super().step(partition, component, request_id, payload)

    def migrate_execution(self, operation_id, source, previous, target, state_plan, evaluation_digest, trace_kernel):
        _token(operation_id)
        _hex(evaluation_digest)
        bound = proposal(source, previous, target, state_plan)
        request_digest = digest({"proposal": bound, "evaluation_digest": evaluation_digest})
        prior = self.db.execute("SELECT * FROM execution_migrations_v1 WHERE operation_id=?", (operation_id,)).fetchone()
        if prior:
            if prior["request_digest"] != request_digest:
                raise RequestConflict("execution operation ID has different arguments")
            return json.loads(prior["receipt"])
        envelope = self._execution_envelope
        require(previous.identity.digest == envelope["source_identity"] and target.identity.digest == envelope["target_identity"]
                and digest(bound["native_contract"]) == envelope["native_contract_digest"], "execution exceeds its fixed evaluator envelope")
        decision = {"source_digest": bound["source_digest"], "migration_digest": bound["migration_digest"],
                    "evaluation_digest": evaluation_digest, "evaluator_digest": envelope["evaluator_digest"]}
        frozen = json.loads(_bounded_json(decision))
        require(self.execution_qualify is not None and self.execution_qualify(decision) is True and decision == frozen,
                "host did not qualify this exact execution migration")
        require(proposal(source, previous, target, state_plan) == bound, "execution proposal changed during evaluation")
        old_epoch = self._execution_epoch
        self._begin()
        try:
            require(self._execution_snapshot() == source, "execution predecessor snapshot is stale")
            require(old_epoch == 0, "fixed execution migration capacity exhausted")
            require(not self.db.execute("SELECT 1 FROM intents WHERE status='pending' UNION ALL SELECT 1 FROM joint_consumers WHERE status='pending' LIMIT 1").fetchone(), "pending original work blocks execution cutover")
            group = source["policy"]["groups"][0]
            member = next(item for item in group["members"] if item["partition"]["cell_id"] == "mem")
            part = Partition(**member["partition"])
            require(group["group_epoch"] < 2**63 - 1 and member["logical_epoch"] < 2**63 - 1, "execution epoch exhausted")
            spec, identity, bundle = self._population.describe(part, target)
            self._idle(part)
            self._capacity("epochs", part)
            self._capacity("checkpoints", part)
            cell = self._cell(part)
            old_binding, new_binding = binding(group, trace_kernel), binding(bound["expected_group"], trace_kernel)
            state = read_state(self.db, old_binding)
            require(state_plan == {"old_binding": old_binding, "new_binding": new_binding,
                    "old_state_digest": state["state_digest"], "cursor": state["cursor"], "decision": "explicit zero reset"}, "trace reset plan differs")
            require(any(state["eligibility"]), "execution cutover requires a nonzero predecessor trace")
            # This dedicated backend transition retains the PopulationPlan and
            # consumed observations. It is not an ordinary learned-head update.
            self.db.execute("UPDATE population_current SET identity=?,bundle=?,epoch=epoch+1 WHERE cell_id='mem'",
                            (_bounded_json(asdict(identity)), _bounded_json(bundle.record())))
            self.db.execute("UPDATE population_partitions SET epoch=? WHERE partition=?", (member["logical_epoch"] + 1, part.digest))
            initial = _bounded_json(self._initial(target, identity), Budget(**json.loads(cell["budget"])).max_state_bytes)
            self.db.execute("UPDATE cells SET identity=?,generation=generation+1,sequence=sequence+1,state=? WHERE partition=?",
                            (_bounded_json(asdict(identity)), initial, part.digest))
            self.db.execute("INSERT INTO history VALUES(?,?,?)", (part.digest, cell["generation"] + 1, identity.digest))
            checkpoint = self._checkpoint(part, self._cell(part))
            self.db.execute("UPDATE joint_groups SET epoch=epoch+1 WHERE group_id=?", (GROUP,))
            accepted_group = self._snapshot(GROUP, check_saved=False)
            require(accepted_group == bound["expected_group"], "execution cohort changed beyond the declared MEM transition")
            self.db.execute("UPDATE joint_groups SET snapshot_digest=? WHERE group_id=?", (digest(accepted_group), GROUP))
            protected = self._owned_rows_digest()
            reset = reset_in_transaction(self.db, old_binding, new_binding, operation_id, state["state_digest"], "explicit native-execution reset; no derivative transfer")
            require(self.db.in_transaction and protected == self._owned_rows_digest(), "trace reset changed protected owner rows")
            version = {"identity": asdict(identity), "bundle": bundle.record(), "provider": bound["native_contract"],
                       "execution_predecessor": {"identity": asdict(previous.identity), "bundle_digest": previous.bundle.digest()}}
            self.db.execute("INSERT INTO execution_versions_v1 VALUES(1,?,?)", (digest(version), _bounded_json(version)))
            self.db.execute("UPDATE execution_meta_v1 SET epoch=1 WHERE singleton=1")
            receipt = {"schema": "hepta.execution-migration-receipt.v1", "operation_id": operation_id,
                "request_digest": request_digest, "decision": frozen, "proposal": bound,
                "accepted_group": accepted_group, "checkpoint": checkpoint, "state_reset": reset,
                "source_owner_state": json.loads(cell["state"]), "target_owner_state": json.loads(initial),
                "training_lineage_preserved": True, "population_policy_unchanged": True}
            self.db.execute("INSERT INTO execution_migrations_v1 VALUES(?,?,?)", (operation_id, request_digest, _bounded_json(receipt)))
            self._execution_epoch = 1
            self._validate_execution()
            require(proposal(source, previous, target, state_plan) == bound, "execution identity changed during transaction")
            self.db.commit()
            return receipt
        except BaseException:
            self.db.rollback()
            self._execution_epoch = old_epoch
            raise
