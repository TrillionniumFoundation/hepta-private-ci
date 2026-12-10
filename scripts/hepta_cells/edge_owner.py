"""Receipt-derived messages in a trusted, single-connection Python Cell owner.

This separate stage preserves the original CellOwner implementation. A prepare
hook adds input admission inside its intent transaction. Persistent SQL guards
also reject fresh raw calls through the base owner. historical_receipt provides
read-only replay, including pre-installation records with no admission. No
authentication of arbitrary host observations or effect grant is
provided. Do not share this SQLite connection across threads or reentrant steps.
"""

from dataclasses import asdict
import json

from .cell_edges import (
    CellEdgeEnvelope,
    CellEdgePlan,
    check_value,
    schema_digest,
    selected_output,
)
from .component_types import (
    Budget,
    CellError,
    ComponentIdentity,
    Partition,
    PendingExecution,
    RequestConflict,
    _bounded_json,
    _token,
    digest,
)
from .lifecycle import CellOwner


_TABLES = (
    "CREATE TABLE cell_edge_policy(singleton INTEGER PRIMARY KEY CHECK(singleton=1), record TEXT NOT NULL, digest TEXT NOT NULL, owner_instance TEXT NOT NULL)",
    "CREATE TABLE cell_edge_inputs(partition TEXT NOT NULL, request TEXT NOT NULL, fingerprint TEXT NOT NULL, identity TEXT NOT NULL, generation INTEGER NOT NULL, payload TEXT NOT NULL, request_digest TEXT NOT NULL, record TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(partition,request))",
)
_GUARDS = {
    "cell_edge_intent_guard": "CREATE TRIGGER cell_edge_intent_guard BEFORE INSERT ON intents BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM cell_edge_inputs WHERE partition=NEW.partition AND request=NEW.request AND fingerprint=NEW.fingerprint AND identity=NEW.identity AND generation=NEW.generation AND payload=NEW.payload) THEN RAISE(ABORT,'new intent requires owner edge admission') END; END",
    "cell_edge_intent_delete": "CREATE TRIGGER cell_edge_intent_delete BEFORE DELETE ON intents WHEN EXISTS(SELECT 1 FROM cell_edge_inputs WHERE partition=OLD.partition AND request=OLD.request) BEGIN SELECT RAISE(ABORT,'edge intent evidence is immutable'); END",
    "cell_edge_intent_immutable": "CREATE TRIGGER cell_edge_intent_immutable BEFORE UPDATE ON intents WHEN EXISTS(SELECT 1 FROM cell_edge_inputs WHERE partition=OLD.partition AND request=OLD.request) AND (NEW.partition!=OLD.partition OR NEW.request!=OLD.request OR NEW.fingerprint!=OLD.fingerprint OR NEW.identity!=OLD.identity OR NEW.generation!=OLD.generation OR NEW.payload!=OLD.payload OR NEW.view!=OLD.view OR NEW.budget!=OLD.budget OR (OLD.status='committed' AND (NEW.status!=OLD.status OR NEW.receipt IS NOT OLD.receipt))) BEGIN SELECT RAISE(ABORT,'edge intent evidence is immutable'); END",
}
for _table in ("cell_edge_policy", "cell_edge_inputs"):
    for _operation in ("UPDATE", "DELETE"):
        _name = _table + "_" + _operation.lower()
        _GUARDS[_name] = (
            f"CREATE TRIGGER {_name} BEFORE {_operation} ON {_table} BEGIN SELECT RAISE(ABORT,'edge evidence is immutable'); END"
        )


class CellEdgeOwner(CellOwner):
    """Explicit external inputs and owner-mediated internal receipt ports."""

    def __init__(self, *args, **kwargs):
        self._edge_context, self._edge_busy = None, False
        super().__init__(*args, **kwargs)
        try:
            self._begin()
            existing = {
                row[0]
                for row in self.db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('cell_edge_policy','cell_edge_inputs')"
                )
            }
            anchors = self._edge_anchors()
            if len(existing) == 1 or (not existing and anchors):
                raise CellError("retained edge metadata is missing")
            if not existing:
                for statement in _TABLES:
                    self.db.execute(statement)
            row = self.db.execute("SELECT * FROM cell_edge_policy").fetchone()
            if row is not None:
                self._edge_plan()
                if not anchors or any(
                    anchor
                    != {
                        "plan_digest": row["digest"],
                        "owner_instance": row["owner_instance"],
                    }
                    for anchor in anchors
                ):
                    raise CellError(
                        "edge policy checkpoint anchor is missing or inconsistent"
                    )
                for name, expected in _GUARDS.items():
                    saved = self.db.execute(
                        "SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?",
                        (name,),
                    ).fetchone()
                    if saved is None or saved[0] != expected:
                        raise CellError("retained edge guard is missing or changed")
            elif (
                anchors or self.db.execute("SELECT 1 FROM cell_edge_inputs").fetchone()
            ):
                raise CellError("retained input evidence has lost its edge policy")
            self.db.commit()
        except BaseException:
            try:
                self.db.rollback()
            finally:
                self.db.close()
            raise

    def _edge_anchors(self):
        result = []
        for row in self.db.execute("SELECT digest,snapshot FROM checkpoints"):
            value = json.loads(row["snapshot"])
            if "cell_edge_policy" in value:
                if digest(value) != row["digest"]:
                    raise CellError("edge policy checkpoint integrity failed")
                result.append(value["cell_edge_policy"])
        return result

    def _edge_plan(self):
        row = self.db.execute(
            "SELECT * FROM cell_edge_policy WHERE singleton=1"
        ).fetchone()
        if row is None:
            raise CellError("owner has no installed edge plan")
        plan = CellEdgePlan(row["record"])
        active = self._combination._active()
        if (
            plan.digest != row["digest"]
            or active is None
            or active["owner_instance"] != row["owner_instance"]
            or active["circuit_digest"] != plan.digest
            or plan.record()["population_digest"] != active["plan_digest"]
        ):
            raise CellError("edge plan differs from its retained composition binding")
        return plan, active

    def manage_edges(self, plan):
        if type(plan) is not CellEdgePlan:
            raise CellError("expected a canonical edge plan")
        checked = CellEdgePlan(plan.body)
        self._begin()
        try:
            saved = self.db.execute("SELECT record FROM cell_edge_policy").fetchone()
            if saved:
                current, _ = self._edge_plan()
                if current.body != checked.body:
                    raise CellError("installed edge plan cannot be replaced")
                self.db.commit()
                return current.digest
            active = self._combination._active()
            value = checked.record()
            if (
                active is None
                or active["circuit_digest"] != checked.digest
                or active["plan_digest"] != value["population_digest"]
                or set(value["external_ports"])
                != {s.cell_id for s in self.population_plan.cells}
            ):
                raise CellError(
                    "edge plan must bind the entire managed population and circuit"
                )
            if self.db.execute(
                "SELECT 1 FROM intents WHERE status='pending'"
            ).fetchone():
                raise PendingExecution("pending intent prevents edge management")
            self.db.execute(
                "INSERT INTO cell_edge_policy VALUES(1,?,?,?)",
                (
                    checked.body,
                    checked.digest,
                    active["owner_instance"],
                ),
            )
            partition, _ = next(self._combination._initial_partitions())
            anchor = self._checkpoint(partition, self._cell(partition))
            anchor.pop("digest")
            anchor["cell_edge_policy"] = {
                "plan_digest": checked.digest,
                "owner_instance": active["owner_instance"],
            }
            self._capacity("checkpoints", partition)
            self.db.execute(
                "INSERT INTO checkpoints VALUES(?,?,?)",
                (
                    digest(anchor),
                    partition.digest,
                    _bounded_json(anchor),
                ),
            )
            for statement in _GUARDS.values():
                self.db.execute(statement)
            self.db.commit()
            return checked.digest
        except BaseException:
            self.db.rollback()
            raise

    def _begin(self):
        context, self._edge_context = self._edge_context, None
        super()._begin()
        if context is not None:
            try:
                self._admit_edge_input(*context)
            except BaseException:
                self.db.rollback()
                raise

    def _input_record(self, partition, request):
        if type(partition) is not Partition:
            raise CellError("edge input requires an exact Partition")
        row = self.db.execute(
            "SELECT * FROM cell_edge_inputs WHERE partition=? AND request=?",
            (partition.digest, request),
        ).fetchone()
        intent = self.db.execute(
            "SELECT * FROM intents WHERE partition=? AND request=?",
            (partition.digest, request),
        ).fetchone()
        if row is None or intent is None:
            raise CellError("source lacks retained owner input admission")
        record = json.loads(row["record"])
        if (
            digest(record) != row["digest"]
            or record["partition"] != asdict(partition)
            or record["request_id"] != request
            or record["request_digest"] != row["request_digest"]
            or record["request_digest"]
            != digest(
                {"external": record["external"], "envelopes": record["envelopes"]}
            )
            or _bounded_json(record["identity"]) != row["identity"]
            or record["local_epoch"] != row["generation"]
            or any(
                row[k] != intent[k]
                for k in ("fingerprint", "identity", "generation", "payload")
            )
            or record["intent_fingerprint"] != row["fingerprint"]
            or record["payload_digest"] != digest(json.loads(row["payload"]))
            or row["fingerprint"]
            != digest(
                [
                    ComponentIdentity(**json.loads(intent["identity"])).digest,
                    intent["generation"],
                    intent["payload"],
                    intent["view"],
                    intent["budget"],
                ]
            )
        ):
            raise CellError("retained edge input and original intent disagree")
        return record, intent

    def input_record(self, partition, request_id):
        """Historical evidence, without a claim that its composition is current."""
        _token(request_id)
        self._begin()
        try:
            record, _ = self._input_record(partition, request_id)
            self.db.commit()
            return record
        except BaseException:
            self.db.rollback()
            raise

    def historical_receipt(self, partition, component, request_id, payload):
        """Read an exact terminal request; never invoke or manufacture admission.

        Legacy records remain readable but are not upgraded to internal sources.
        A returned receipt describes its recorded composition, not currentness.
        """
        _token(request_id)
        if type(partition) is not Partition:
            raise CellError("historical receipt requires an exact Partition")
        if self.population_plan is None:
            raise CellError("historical Cell edge read requires a retained population")
        _, identity, _ = self._population.describe(partition, component)
        self._begin()
        try:
            row = self.db.execute(
                "SELECT * FROM intents WHERE partition=? AND request=?",
                (partition.digest, request_id),
            ).fetchone()
            if row is None:
                raise CellError("no historical request; this API never executes")
            policy = Budget(**json.loads(row["budget"]))
            payload_json = _bounded_json(payload, policy.max_input_bytes)
            if row["fingerprint"] != digest(
                [
                    identity.digest,
                    row["generation"],
                    payload_json,
                    row["view"],
                    row["budget"],
                ]
            ):
                raise RequestConflict(
                    "historical request has different arguments or identity"
                )
            if row["status"] != "committed":
                raise PendingExecution(
                    "historical request is pending; explicit reconciliation is required"
                )
            result = json.loads(row["receipt"])
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def _envelope(self, source, source_request, target, target_request, port):
        if type(source) is not Partition or type(target) is not Partition:
            raise CellError("edge endpoints require exact Partitions")
        for token in (source_request, target_request, port):
            _token(token)
        plan, active = self._edge_plan()
        routes = [
            r
            for r in plan.record()["edges"]
            if r["target_cell"] == target.cell_id and r["target_port"] == port
        ]
        if (
            len(routes) != 1
            or routes[0]["source_cell"] != source.cell_id
            or source.run_id != target.run_id
        ):
            raise CellError("internal edge has the wrong source, target port or run")
        route = routes[0]
        cells, identities, members = {}, {}, {}
        for name, partition in (("source", source), ("target", target)):
            cell = self._cell(partition)
            identity = ComponentIdentity(**json.loads(cell["identity"]))
            self._combination.require_current(partition, identity)
            cells[name], identities[name] = cell, identity
            members[name] = next(
                m for m in active["members"] if m["cell_id"] == partition.cell_id
            )
        source_input, intent = self._input_record(source, source_request)
        receipt = json.loads(intent["receipt"]) if intent["receipt"] else None
        if (
            intent["status"] != "committed"
            or receipt is None
            or receipt["status"] != "committed"
            or receipt["state_applied"] is not True
            or receipt["requires_recovery"] is not False
            or intent["identity"] != cells["source"]["identity"]
            or intent["generation"] != cells["source"]["generation"]
            or receipt["epoch"] != intent["generation"]
            or receipt["identity_digest"] != identities["source"].digest
            or receipt["partition_digest"] != source.digest
            or receipt["request_id"] != source_request
            or receipt["bundle_digest"] != identities["source"].bundle_digest
            or receipt.get("population", {}).get("logical_epoch")
            != members["source"]["logical_epoch"]
            or receipt.get("composition")
            != {
                "recorded_composition_digest": active["digest"],
                "run_pin": active["digest"],
                "pin_matched_at_record": True,
            }
            or source_input["composition_digest"] != active["digest"]
            or source_input["edge_plan_digest"] != plan.digest
        ):
            raise CellError(
                "internal source must be a successful receipt of this run and composition"
            )
        payload = selected_output(receipt["output"], route["selector"], route["schema"])

        def endpoint(name, partition, request):
            return dict(
                partition=asdict(partition),
                partition_digest=partition.digest,
                identity=asdict(identities[name]),
                identity_digest=identities[name].digest,
                local_epoch=cells[name]["generation"],
                logical_epoch=members[name]["logical_epoch"],
                request_id=request,
            )

        source_record = endpoint("source", source, source_request)
        source_record.update(
            intent_fingerprint=intent["fingerprint"],
            receipt_digest=digest(receipt),
            input_digest=digest(source_input),
        )
        return CellEdgeEnvelope.from_record(
            dict(
                schema="hepta.cell-edge-envelope.v1",
                edge_plan_digest=plan.digest,
                owner_instance=active["owner_instance"],
                composition_digest=active["digest"],
                circuit_digest=active["circuit_digest"],
                representation_digest=active["representation_digest"],
                run_id=source.run_id,
                source=source_record,
                target=endpoint("target", target, target_request),
                route=route,
                schema_digest=schema_digest(route["schema"]),
                payload=payload,
                payload_digest=digest(payload),
            )
        )

    def edge_envelope(
        self, source, source_request, target, target_request, target_port
    ):
        """Issue a read-only snapshot, revalidated again at target prepare."""
        self._begin()
        try:
            result = self._envelope(
                source, source_request, target, target_request, target_port
            )
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def _admit_edge_input(self, partition, identity, request, call, payload_json):
        request_digest = digest(call)
        prior = self.db.execute(
            "SELECT * FROM intents WHERE partition=? AND request=?",
            (partition.digest, request),
        ).fetchone()
        if prior:
            record, _ = self._input_record(partition, request)
            if record["request_digest"] != request_digest:
                raise RequestConflict(
                    "target request already binds different edge or external inputs"
                )
            return
        plan, active = self._edge_plan()
        self._combination.require_current(partition, identity)
        definition = plan.record()
        expected_external = definition["external_ports"][partition.cell_id]
        routes = {
            r["target_port"]: r
            for r in definition["edges"]
            if r["target_cell"] == partition.cell_id
        }
        if set(call["external"]) != set(expected_external) or len(
            call["envelopes"]
        ) != len(routes):
            raise CellError(
                "input must exactly cover declared external and internal ports"
            )
        assembled = dict(call["external"])
        for name, value in assembled.items():
            check_value(expected_external[name], value)
        seen = set()
        for value in call["envelopes"]:
            try:
                source = Partition(**value["source"]["partition"])
                port = value["route"]["target_port"]
                checked = self._envelope(
                    source, value["source"]["request_id"], partition, request, port
                )
            except (KeyError, TypeError) as error:
                raise CellError("malformed edge envelope") from error
            if (
                _bounded_json(value) != checked.body
                or port not in routes
                or port in seen
            ):
                raise CellError(
                    "edge envelope differs from owner evidence or repeats a port"
                )
            seen.add(port)
            assembled[port] = checked.record()["payload"]
        if seen != set(routes) or _bounded_json(assembled) != payload_json:
            raise CellError("target payload differs from its owner-assembled inputs")
        cell = self._cell(partition)
        fingerprint = digest(
            [
                identity.digest,
                cell["generation"],
                payload_json,
                cell["view"],
                cell["budget"],
            ]
        )
        record = dict(
            schema="hepta.cell-input-admission.v1",
            partition=asdict(partition),
            request_id=request,
            request_digest=request_digest,
            edge_plan_digest=plan.digest,
            owner_instance=active["owner_instance"],
            composition_digest=active["digest"],
            circuit_digest=active["circuit_digest"],
            identity=asdict(identity),
            local_epoch=cell["generation"],
            intent_fingerprint=fingerprint,
            external=call["external"],
            envelopes=call["envelopes"],
            payload_digest=digest(assembled),
            effect_authority_granted=False,
        )
        self.db.execute(
            "INSERT INTO cell_edge_inputs VALUES(?,?,?,?,?,?,?,?,?)",
            (
                partition.digest,
                request,
                fingerprint,
                _bounded_json(asdict(identity)),
                cell["generation"],
                payload_json,
                request_digest,
                _bounded_json(record),
                digest(record),
            ),
        )

    def _edge_step(self, partition, component, request_id, external, envelopes):
        if self._edge_busy:
            raise CellError("reentrant use of one edge owner is not supported")
        self._edge_busy = True
        try:
            _token(request_id)
            if type(partition) is not Partition:
                raise CellError("edge step requires an exact Partition")
            if (
                type(external) is not dict
                or type(envelopes) not in (list, tuple)
                or len(envelopes) > 32
            ):
                raise CellError("expected bounded external ports and edge envelopes")
            values = []
            for envelope in envelopes:
                if type(envelope) is not CellEdgeEnvelope:
                    raise CellError("internal input requires CellEdgeEnvelope")
                values.append(CellEdgeEnvelope(envelope.body).record())
            values.sort(key=lambda value: _bounded_json(value))
            call = json.loads(_bounded_json(dict(external=external, envelopes=values)))
            payload = dict(call["external"])
            for value in call["envelopes"]:
                try:
                    port = value["route"]["target_port"]
                    if port in payload:
                        raise CellError("duplicate target input port")
                    payload[port] = value["payload"]
                except (KeyError, TypeError) as error:
                    raise CellError("malformed edge envelope") from error
            if self.population_plan is None:
                raise CellError("edge step requires a retained population")
            # Reject unregistered getters before staging. The base step reads
            # identity before _begin; an arbitrary getter must not consume this
            # context by reentering an unrelated public transaction.
            _, identity, _ = self._population.describe(partition, component)
            self._edge_context = (
                partition,
                identity,
                request_id,
                call,
                _bounded_json(payload),
            )
            return super().step(partition, component, request_id, payload)
        finally:
            self._edge_context, self._edge_busy = None, False

    def step(self, partition, component, request_id, payload):
        """External ports and their retries; legacy readback uses historical_receipt."""
        return self._edge_step(partition, component, request_id, payload, [])

    def step_edges(self, partition, component, request_id, envelopes, external=None):
        return self._edge_step(
            partition,
            component,
            request_id,
            {} if external is None else external,
            envelopes,
        )
