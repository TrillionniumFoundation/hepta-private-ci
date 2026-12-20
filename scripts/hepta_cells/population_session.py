"""Persistent request version pins, consumed by real owner calls.

All partitions of a new request are admitted together. Later calls and recovery
load the retained identities, never the latest population. The trusted host owns
artifact availability and tool capabilities; missing artifacts fail explicitly.
This pins versions in one SQLite owner, not a transaction over external effects.
"""

from dataclasses import asdict
import json

from .component_types import (
    CellError,
    ComponentIdentity,
    Partition,
    RequestConflict,
    _bounded_json,
    _token,
    digest,
)
from .group_adoption import _population_snapshot
from .population_timed import check_retained_time, execution_binding


def _fingerprint(plan_digest, request_id, payload, views):
    return digest(
        ["hepta.population-request.v1", plan_digest, request_id, payload, views]
    )


def _load(db, request_id, plan):
    row = db.execute(
        "SELECT * FROM population_sessions WHERE request=?", (request_id,)
    ).fetchone()
    if row is None:
        raise CellError("population request is not retained")
    record = json.loads(row["record"])
    if (
        plan is None
        or record["schema"] != "hepta.population-session.v1"
        or record["request_id"] != request_id
        or record["population_digest"] != plan.digest
        or digest(record) != row["digest"]
        or _fingerprint(
            plan.digest, request_id, record["payload"], record["retrieval_views"]
        )
        != row["fingerprint"]
        or record["run_id"] != "session:" + digest([plan.digest, request_id])
        or set(record["bindings"]) != {spec.cell_id for spec in plan.cells}
    ):
        raise CellError("retained population request binding is inconsistent")
    members = {
        r["cell_id"]: r["partition"]
        for r in db.execute(
            "SELECT cell_id,partition FROM population_session_members WHERE request=?",
            (request_id,),
        )
    }
    expected, versions = {}, []
    for cell_id, binding in sorted(record["bindings"].items()):
        part = Partition(plan.principal_id, plan.agent_id, cell_id, record["run_id"])
        identity = ComponentIdentity(**binding["identity"])
        if (
            binding["partition"] != asdict(part)
            or binding["identity_digest"] != identity.digest
        ):
            raise CellError("retained request component identity is inconsistent")
        active = db.execute(
            "SELECT c.identity,c.generation,c.state,p.epoch,p.cell_id FROM cells c "
            "JOIN population_partitions p ON p.partition=c.partition WHERE c.partition=?",
            (part.digest,),
        ).fetchone()
        if (
            active is None
            or json.loads(active["identity"]) != binding["identity"]
            or active["generation"] != 0
            or active["epoch"] != binding["logical_epoch"]
            or active["cell_id"] != cell_id
        ):
            raise CellError("request partition no longer matches its pinned version")
        check_retained_time(binding, json.loads(active["state"]), record["run_id"])
        expected[cell_id] = part.digest
        versions.append(
            dict(
                cell_id=cell_id,
                identity=identity.digest,
                logical_epoch=binding["logical_epoch"],
            )
        )
    if members != expected or record["source_population_digest"] != digest(
        dict(population_digest=plan.digest, versions=versions)
    ):
        raise CellError("retained request population vector is inconsistent")
    return dict(record, session_digest=row["digest"])


def initialize_sessions(db, plan):
    """Called in every owner open transaction, including owners that only adopt."""
    db.execute(
        "CREATE TABLE IF NOT EXISTS population_sessions("
        "request TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, digest TEXT NOT NULL, record TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS population_session_members("
        "partition TEXT PRIMARY KEY, request TEXT NOT NULL, cell_id TEXT NOT NULL, UNIQUE(request,cell_id))"
    )
    if db.execute(
        "SELECT 1 FROM population_session_members m LEFT JOIN population_sessions s "
        "ON s.request=m.request WHERE s.request IS NULL LIMIT 1"
    ).fetchone():
        raise CellError("request partitions have lost their retained session")
    for row in db.execute("SELECT request FROM population_sessions"):
        _load(db, row["request"], plan)


def reject_session_transition(db, partition):
    if db.execute(
        "SELECT 1 FROM population_session_members WHERE partition=?",
        (partition.digest,),
    ).fetchone():
        raise CellError(
            "request session partitions retain their original version and state epoch"
        )


def annotate_session(db, partition, record):
    row = db.execute(
        "SELECT s.request,s.digest FROM population_session_members m "
        "JOIN population_sessions s ON s.request=m.request WHERE m.partition=?",
        (partition.digest,),
    ).fetchone()
    if row is not None:
        record["session"] = dict(
            request_id=row["request"], session_digest=row["digest"]
        )


class PopulationSessions:
    """The loader receives (Partition, fixed binding), with no latest-version lookup.

    A binding contains identity, identity_digest, bundle, logical_epoch and
    partition. Timed requests also retain execution_binding after initial load.
    The loader must resolve the exact artifact and original run clock/state.
    Admission holds the owner write transaction while loading and initializing
    bounded components. Session rows are bounded by existing partition/history
    capacities and are never evicted or reopened with a different version vector.
    """

    def __init__(self, owner, load_component):
        if owner.population_plan is None or not callable(load_component):
            raise CellError(
                "population sessions require a retained plan and artifact loader"
            )
        self.owner, self.load_component = owner, load_component

    def _component(self, binding):
        part = Partition(**binding["partition"])
        component = self.load_component(part, json.loads(_bounded_json(binding)))
        _, identity, bundle = self.owner._population.describe(part, component)
        if (
            asdict(identity) != binding["identity"]
            or (bundle.record() if bundle is not None else None) != binding["bundle"]
            or (
                "execution_binding" in binding
                and execution_binding(component) != binding["execution_binding"]
            )
        ):
            raise CellError("artifact loader returned a different pinned component")
        return component

    def open(self, request_id, payload, retrieval_views=None):
        _token(request_id)
        plan, owner = self.owner.population_plan, self.owner
        if retrieval_views is None:
            retrieval_views = {}
        if type(retrieval_views) is not dict or set(retrieval_views) - {
            s.cell_id for s in plan.cells
        }:
            raise CellError(
                "request views must name only cells in the retained population"
            )
        views = {s.cell_id: retrieval_views.get(s.cell_id) for s in plan.cells}
        payload, views = json.loads(_bounded_json([payload, views]))
        fingerprint = _fingerprint(plan.digest, request_id, payload, views)
        owner._begin()
        try:
            prior = owner.db.execute(
                "SELECT fingerprint FROM population_sessions WHERE request=?",
                (request_id,),
            ).fetchone()
            if prior is not None:
                if prior["fingerprint"] != fingerprint:
                    raise RequestConflict(
                        "population request ID is bound to different input or views"
                    )
                _load(owner.db, request_id, plan)
                owner.db.commit()
                return PopulationSession(self, request_id)
            source = _population_snapshot(owner)
            run_id = "session:" + digest([plan.digest, request_id])
            bindings = {}
            for row in owner.db.execute(
                "SELECT * FROM population_current ORDER BY cell_id"
            ):
                part = Partition(
                    plan.principal_id, plan.agent_id, row["cell_id"], run_id
                )
                identity = ComponentIdentity(**json.loads(row["identity"]))
                bindings[row["cell_id"]] = dict(
                    identity=asdict(identity),
                    identity_digest=identity.digest,
                    bundle=json.loads(row["bundle"])
                    if row["bundle"] is not None
                    else None,
                    logical_epoch=row["epoch"],
                    partition=asdict(part),
                )
            record = dict(
                schema="hepta.population-session.v1",
                request_id=request_id,
                run_id=run_id,
                population_digest=plan.digest,
                source_population_digest=source["digest"],
                payload=payload,
                retrieval_views=views,
                bindings=bindings,
            )
            components = {
                key: self._component(binding) for key, binding in bindings.items()
            }
            for key, component in components.items():
                clock = execution_binding(component)
                if clock is not None:
                    bindings[key]["execution_binding"] = clock
            encoded, session_digest = _bounded_json(record), digest(record)
            owner.db.execute(
                "INSERT INTO population_sessions VALUES(?,?,?,?)",
                (request_id, fingerprint, session_digest, encoded),
            )
            for spec in plan.cells:
                part = Partition(**bindings[spec.cell_id]["partition"])
                owner.db.execute(
                    "INSERT INTO population_session_members VALUES(?,?,?)",
                    (part.digest, request_id, spec.cell_id),
                )
                owner.create(
                    part,
                    components[spec.cell_id],
                    retrieval_view=views[spec.cell_id],
                    budget=spec.budget,
                    total_work_units=spec.total_work_units,
                    _transaction_open=True,
                )
            if _population_snapshot(owner)["digest"] != source["digest"]:
                raise CellError("population changed while opening a pinned request")
            _load(owner.db, request_id, plan)
            owner.db.commit()
            return PopulationSession(self, request_id, components)
        except BaseException:
            owner.db.rollback()
            raise

    def resume(self, request_id):
        _token(request_id)
        _load(self.owner.db, request_id, self.owner.population_plan)
        return PopulationSession(self, request_id)


class PopulationSession:
    """Invoke only the retained combination; completed steps replay via CellOwner."""

    def __init__(self, sessions, request_id, components=None):
        self._sessions, self.request_id = sessions, request_id
        self._components = {} if components is None else components

    @property
    def snapshot(self):
        owner = self._sessions.owner
        return _load(owner.db, self.request_id, owner.population_plan)

    @property
    def payload(self):
        return self.snapshot["payload"]

    def partition(self, cell_id):
        _token(cell_id)
        try:
            return Partition(**self.snapshot["bindings"][cell_id]["partition"])
        except KeyError as error:
            raise CellError("cell is absent from the request population") from error

    def _bound(self, cell_id):
        _token(cell_id)
        record = self.snapshot
        if cell_id not in record["bindings"]:
            raise CellError("cell is absent from the request population")
        binding = record["bindings"][cell_id]
        if cell_id not in self._components:
            self._components[cell_id] = self._sessions._component(binding)
        part, component = Partition(**binding["partition"]), self._components[cell_id]
        _, identity, bundle = self._sessions.owner._population.describe(part, component)
        if (
            asdict(identity) != binding["identity"]
            or (bundle.record() if bundle is not None else None) != binding["bundle"]
            or execution_binding(component) != binding.get("execution_binding")
        ):
            raise CellError("request component no longer matches its pinned binding")
        return part, component

    def step(self, cell_id, step_id, payload):
        part, component = self._bound(cell_id)
        return self._sessions.owner.step(part, component, step_id, payload)

    def reconcile(self, cell_id, step_id, readback=None):
        part, component = self._bound(cell_id)
        if readback is None:
            readback = getattr(component, "readback", None)
        if not callable(readback):
            raise CellError("pending request requires its original host readback")
        return self._sessions.owner.reconcile(part, component, step_id, readback)
