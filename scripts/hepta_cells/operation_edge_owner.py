"""Finite operation modes over the same retained Cell state and edge journal.

V2 has a distinct plan/envelope schema; no v1 policy or input row is migrated.
Inherited SQL guards, transaction preparation, recovery and history semantics
remain in force. Context and constants are bounded owner operations, not a host
transform callback. This is a trusted local research owner, not effect authority.
"""

from dataclasses import asdict
import hashlib
import json

from .cell_edges import check_value, schema_digest, selected_output
from .component_types import (
    CellError,
    ComponentIdentity,
    Partition,
    PendingExecution,
    RequestConflict,
    _bounded_json,
    _token,
    digest,
)
from .edge_owner import CellEdgeOwner, _GUARDS
from .lifecycle import CellOwner
from .operation_edges import CellOperationEnvelope, CellOperationPlan


def _contract(plan, cell, mode):
    _token(mode)
    value = plan.record()["cells"]
    if cell not in value or mode not in value[cell]:
        raise CellError("Cell operation mode is not in the frozen graph")
    return value[cell][mode]


def _call(plan_digest, mode, external, envelopes):
    return dict(
        edge_plan_digest=plan_digest, mode=mode, external=external, envelopes=envelopes
    )


def _context(partition, request, contract):
    result = {}
    for name, spec in contract["context"].items():
        result[name] = (
            request
            if spec["kind"] == "request_id"
            else Partition(
                partition.principal_id,
                partition.agent_id,
                spec["cell_id"],
                partition.run_id,
            ).digest
        )
    return result


def _payload(partition, request, contract, call):
    if set(call["external"]) != set(contract["external"]):
        raise CellError(
            "external fields must exactly match this mode; constants cannot be overridden"
        )
    result = dict(call["external"])
    for name, value in result.items():
        check_value(contract["external"][name], value)
    for envelope in call["envelopes"]:
        try:
            name = envelope["target"]["port"]
            if name in result or name not in contract["inputs"]:
                raise CellError("duplicate or undeclared internal mode port")
            result[name] = envelope["payload"]
        except (KeyError, TypeError) as error:
            raise CellError("malformed operation envelope") from error
    if set(result) != set(contract["external"]) | set(contract["inputs"]):
        raise CellError("mode is missing a required internal input")
    result.update({name: spec["value"] for name, spec in contract["constants"].items()})
    result.update(_context(partition, request, contract))
    return result


class CellOperationOwner(CellEdgeOwner):
    """Operation-specific input contracts with shared per-Cell/run state."""

    def _edge_plan(self):
        row = self.db.execute(
            "SELECT * FROM cell_edge_policy WHERE singleton=1"
        ).fetchone()
        if row is None:
            raise CellError("owner has no installed operation plan")
        plan = CellOperationPlan(row["record"])
        active = self._combination._active()
        if (
            plan.digest != row["digest"]
            or active is None
            or active["owner_instance"] != row["owner_instance"]
            or active["circuit_digest"] != plan.digest
            or plan.record()["population_digest"] != active["plan_digest"]
        ):
            raise CellError("operation plan differs from retained composition binding")
        return plan, active

    def manage_edges(self, plan):
        if type(plan) is not CellOperationPlan:
            raise CellError("expected an exact v2 operation plan; v1 is not migrated")
        checked = CellOperationPlan(plan.body)
        self._begin()
        try:
            saved = self.db.execute("SELECT record FROM cell_edge_policy").fetchone()
            if saved:
                current, _ = self._edge_plan()
                if current.body != checked.body:
                    raise CellError("installed operation plan cannot be replaced")
                self.db.commit()
                return current.digest
            active, value = self._combination._active(), checked.record()
            if (
                active is None
                or active["circuit_digest"] != checked.digest
                or active["plan_digest"] != value["population_digest"]
                or set(value["cells"])
                != {s.cell_id for s in self.population_plan.cells}
            ):
                raise CellError(
                    "operation plan must bind the complete population and circuit"
                )
            if self.db.execute(
                "SELECT 1 FROM intents WHERE status='pending'"
            ).fetchone():
                raise PendingExecution("pending intent prevents operation management")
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
                (digest(anchor), partition.digest, _bounded_json(anchor)),
            )
            for statement in _GUARDS.values():
                self.db.execute(statement)
            self.db.commit()
            return checked.digest
        except BaseException:
            self.db.rollback()
            raise

    def _input_record(self, partition, request):
        if type(partition) is not Partition:
            raise CellError("operation input requires an exact Partition")
        row = self.db.execute(
            "SELECT * FROM cell_edge_inputs WHERE partition=? AND request=?",
            (partition.digest, request),
        ).fetchone()
        intent = self.db.execute(
            "SELECT * FROM intents WHERE partition=? AND request=?",
            (partition.digest, request),
        ).fetchone()
        if row is None or intent is None:
            raise CellError("source lacks retained operation input admission")
        record = json.loads(row["record"])
        if (
            record.get("schema") != "hepta.cell-input-admission.v2"
            or digest(record) != row["digest"]
            or record["partition"] != asdict(partition)
            or record["request_id"] != request
            or record["request_digest"] != row["request_digest"]
            or record["request_digest"]
            != digest(
                _call(
                    record["edge_plan_digest"],
                    record["mode"],
                    record["external"],
                    record["envelopes"],
                )
            )
            or _bounded_json(record["identity"]) != row["identity"]
            or record["local_epoch"] != row["generation"]
            or any(
                row[key] != intent[key]
                for key in ("fingerprint", "identity", "generation", "payload")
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
            raise CellError("operation admission differs from its original intent")
        return record, intent

    def _predecessor(self, partition, cell, contract):
        if cell["sequence"] == 0:
            if None not in contract["after"]:
                raise CellError("operation requires a preceding committed mode")
            return None
        rows = self.db.execute(
            "SELECT request,receipt FROM intents WHERE partition=? AND generation=? AND status='committed'",
            (partition.digest, cell["generation"]),
        ).fetchall()
        matches = [
            (row, json.loads(row["receipt"]))
            for row in rows
            if json.loads(row["receipt"])["sequence"] == cell["sequence"]
        ]
        if len(matches) != 1:
            raise CellError(
                "operation predecessor is missing from the current state sequence"
            )
        row, receipt = matches[0]
        previous, _ = self._input_record(partition, row["request"])
        if (
            previous["mode"] not in contract["after"]
            or previous["local_epoch"] != cell["generation"]
            or _bounded_json(previous["identity"]) != cell["identity"]
            or receipt["status"] != "committed"
            or receipt["state_applied"] is not True
            or receipt["requires_recovery"] is not False
            or receipt["state_digest"]
            != hashlib.sha256(cell["state"].encode()).hexdigest()
        ):
            raise CellError(
                "operation predecessor mode/state/epoch differs from the contract"
            )
        return dict(
            mode=previous["mode"],
            request_id=row["request"],
            receipt_digest=digest(receipt),
            input_digest=digest(previous),
            sequence=receipt["sequence"],
            state_digest=receipt["state_digest"],
            local_epoch=cell["generation"],
            identity_digest=receipt["identity_digest"],
        )

    def _operation_envelope(
        self, source, source_request, target, target_request, target_mode, port
    ):
        if type(source) is not Partition or type(target) is not Partition:
            raise CellError("operation endpoints require exact Partitions")
        for token in (source_request, target_request, target_mode, port):
            _token(token)
        plan, active = self._edge_plan()
        contract = _contract(plan, target.cell_id, target_mode)
        route = contract["inputs"].get(port)
        if (
            route is None
            or route["source_cell"] != source.cell_id
            or source.run_id != target.run_id
        ):
            raise CellError("internal operation route has a wrong source, port or run")
        cells, identities, members = {}, {}, {}
        for name, partition in (("source", source), ("target", target)):
            cell = self._cell(partition)
            identity = ComponentIdentity(**json.loads(cell["identity"]))
            self._combination.require_current(partition, identity)
            cells[name], identities[name] = cell, identity
            members[name] = next(
                member
                for member in active["members"]
                if member["cell_id"] == partition.cell_id
            )
        source_input, intent = self._input_record(source, source_request)
        receipt = json.loads(intent["receipt"]) if intent["receipt"] else None
        if (
            source_input["mode"] != route["source_mode"]
            or source_input["edge_plan_digest"] != plan.digest
            or source_input["composition_digest"] != active["digest"]
            or intent["status"] != "committed"
            or receipt is None
            or receipt["status"] != "committed"
            or receipt["state_applied"] is not True
            or receipt["requires_recovery"] is not False
            or intent["identity"] != cells["source"]["identity"]
            or intent["generation"] != cells["source"]["generation"]
            or receipt["epoch"] != intent["generation"]
            or receipt["identity_digest"] != identities["source"].digest
            or receipt["bundle_digest"] != identities["source"].bundle_digest
            or receipt["partition_digest"] != source.digest
            or receipt["request_id"] != source_request
            or receipt.get("population", {}).get("logical_epoch")
            != members["source"]["logical_epoch"]
            or receipt.get("composition")
            != {
                "recorded_composition_digest": active["digest"],
                "run_pin": active["digest"],
                "pin_matched_at_record": True,
            }
        ):
            raise CellError(
                "source receipt has wrong mode, state application or composition"
            )
        value = selected_output(receipt, route["selector"], route["schema"])

        def endpoint(name, partition, request, mode):
            return dict(
                partition=asdict(partition),
                partition_digest=partition.digest,
                request_id=request,
                mode=mode,
                identity=asdict(identities[name]),
                identity_digest=identities[name].digest,
                local_epoch=cells[name]["generation"],
                logical_epoch=members[name]["logical_epoch"],
            )

        source_record = endpoint("source", source, source_request, source_input["mode"])
        source_record.update(
            intent_fingerprint=intent["fingerprint"],
            receipt_digest=digest(receipt),
            input_digest=digest(source_input),
        )
        target_record = endpoint("target", target, target_request, target_mode)
        target_record["port"] = port
        return CellOperationEnvelope.from_record(
            dict(
                schema="hepta.cell-edge-envelope.v2",
                edge_plan_digest=plan.digest,
                graph_definition_digest=plan.graph_definition_digest,
                owner_instance=active["owner_instance"],
                composition_digest=active["digest"],
                circuit_digest=active["circuit_digest"],
                representation_digest=active["representation_digest"],
                run_id=source.run_id,
                source=source_record,
                target=target_record,
                route=route,
                schema_digest=schema_digest(route["schema"]),
                payload=value,
                payload_digest=digest(value),
            )
        )

    def edge_envelope(
        self,
        source,
        source_request,
        target,
        target_request,
        target_port,
        *,
        target_mode,
    ):
        self._begin()
        try:
            result = self._operation_envelope(
                source, source_request, target, target_request, target_mode, target_port
            )
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def _admit_edge_input(self, partition, identity, request, call, payload_json):
        request_digest = digest(call)
        prior = self.db.execute(
            "SELECT 1 FROM intents WHERE partition=? AND request=?",
            (partition.digest, request),
        ).fetchone()
        if prior:
            record, _ = self._input_record(partition, request)
            if record["request_digest"] != request_digest:
                raise RequestConflict(
                    "request already binds another mode or set of source inputs"
                )
            return
        plan, active = self._edge_plan()
        if call["edge_plan_digest"] != plan.digest:
            raise CellError("operation call differs from the installed graph")
        contract = _contract(plan, partition.cell_id, call["mode"])
        self._combination.require_current(partition, identity)
        self._idle(partition)
        cell = self._cell(partition)
        predecessor = self._predecessor(partition, cell, contract)
        for context in contract["context"].values():
            if context["kind"] == "partition_digest":
                referred = Partition(
                    partition.principal_id,
                    partition.agent_id,
                    context["cell_id"],
                    partition.run_id,
                )
                self._combination.require_current(
                    referred,
                    ComponentIdentity(**json.loads(self._cell(referred)["identity"])),
                )
        groups, checked = {}, []
        for value in call["envelopes"]:
            try:
                source = Partition(**value["source"]["partition"])
                port = value["target"]["port"]
                envelope = self._operation_envelope(
                    source,
                    value["source"]["request_id"],
                    partition,
                    request,
                    call["mode"],
                    port,
                )
            except (KeyError, TypeError) as error:
                raise CellError("malformed operation envelope") from error
            if _bounded_json(value) != envelope.body:
                raise CellError(
                    "operation envelope differs from owner-retained provenance"
                )
            route = value["route"]
            key = (route["source_cell"], route["source_mode"])
            original = (source.digest, value["source"]["request_id"])
            if key in groups and groups[key] != original:
                raise CellError(
                    "one source-mode port group must use the same original receipt"
                )
            groups[key] = original
            checked.append(envelope.record())
        assembled = _payload(
            partition,
            request,
            contract,
            _call(plan.digest, call["mode"], call["external"], checked),
        )
        if _bounded_json(assembled) != payload_json:
            raise CellError("operation payload differs from its owner assembly")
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
            schema="hepta.cell-input-admission.v2",
            partition=asdict(partition),
            request_id=request,
            request_digest=request_digest,
            mode=call["mode"],
            edge_plan_digest=plan.digest,
            graph_definition_digest=plan.graph_definition_digest,
            owner_instance=active["owner_instance"],
            composition_digest=active["digest"],
            circuit_digest=active["circuit_digest"],
            identity=asdict(identity),
            local_epoch=cell["generation"],
            intent_fingerprint=fingerprint,
            external=call["external"],
            envelopes=checked,
            constants={k: v["value"] for k, v in contract["constants"].items()},
            context=_context(partition, request, contract),
            predecessor=predecessor,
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

    def step_mode(
        self, partition, component, request_id, mode, *, external=None, envelopes=()
    ):
        if self._edge_busy:
            raise CellError("reentrant use of one operation owner is not supported")
        self._edge_busy = True
        try:
            _token(request_id)
            if type(partition) is not Partition:
                raise CellError("operation step requires an exact Partition")
            external = {} if external is None else external
            if (
                type(external) is not dict
                or type(envelopes) not in (tuple, list)
                or len(envelopes) > 32
            ):
                raise CellError("invalid bounded operation inputs")
            plan, _ = self._edge_plan()
            contract = _contract(plan, partition.cell_id, mode)
            values = []
            for envelope in envelopes:
                if type(envelope) is not CellOperationEnvelope:
                    raise CellError("v2 operation requires an exact v2 envelope")
                values.append(CellOperationEnvelope(envelope.body).record())
            values.sort(key=_bounded_json)
            call = json.loads(_bounded_json(_call(plan.digest, mode, external, values)))
            payload = _payload(partition, request_id, contract, call)
            if self.population_plan is None:
                raise CellError("operation owner requires a retained population")
            # Registry preflight must happen before staging, including on replay.
            _, identity, _ = self._population.describe(partition, component)
            self._edge_context = (
                partition,
                identity,
                request_id,
                call,
                _bounded_json(payload),
            )
            return CellOwner.step(self, partition, component, request_id, payload)
        finally:
            self._edge_context, self._edge_busy = None, False

    def step(self, partition, component, request_id, payload):
        raise CellError(
            "v2 owner requires explicit step_mode; use historical_receipt for old reads"
        )

    def step_edges(self, partition, component, request_id, envelopes, external=None):
        raise CellError("v2 owner requires explicit step_mode")
