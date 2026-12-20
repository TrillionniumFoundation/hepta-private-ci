"""Exact committed-observation references for native parameter adoption.

These references bind original owner bytes to a separately supplied dataset.
They do not authenticate external state targets or prove that fitting improved
anything. Validation and consumption must share the existing owner transaction.
"""

import hashlib
import json
from dataclasses import asdict, dataclass, fields

from .component_types import (
    CellError,
    ComponentIdentity,
    Partition,
    _bounded_json,
    _hex,
    _token,
    digest,
)
from .native_temporal_parameters import (
    KERNEL,
    NativeTemporalParameters,
    validate_parameter_update,
)
from .parameterized_native_temporal import ParameterizedNativeTemporalComponent

SCHEMA = "hepta.native-temporal-observations.v1"
MAX_OBSERVATIONS = 512


def _fields(record, names):
    if (
        type(record) is not dict
        or any(type(key) is not str for key in record)
        or set(record) != set(names)
    ):
        raise CellError("native observation fields differ from their schema")


@dataclass(frozen=True)
class NativeObservationReference:
    partition: str
    request: str
    payload_sha256: str
    receipt_sha256: str

    def __post_init__(self):
        if type(self) is not NativeObservationReference:
            raise CellError("observation references require their exact type")
        _hex(self.partition)
        _token(self.request)
        _hex(self.payload_sha256)
        _hex(self.receipt_sha256)

    def record(self):
        self.__post_init__()
        return asdict(self)

    @classmethod
    def from_record(cls, record):
        _fields(record, (field.name for field in fields(cls)))
        return cls(**record)


@dataclass(frozen=True)
class NativeObservationManifest:
    population_digest: str
    cell_id: str
    source_artifact: str
    source_identity: str
    logical_epoch: int
    dataset: str
    rows: tuple[NativeObservationReference, ...]

    def __post_init__(self):
        if type(self) is not NativeObservationManifest:
            raise CellError("native observation manifest requires its exact type")
        for value in (
            self.population_digest,
            self.source_artifact,
            self.source_identity,
            self.dataset,
        ):
            _hex(value)
        _token(self.cell_id)
        if (
            type(self.logical_epoch) is not int
            or not 0 <= self.logical_epoch < 2**63
            or type(self.rows) is not tuple
            or not 1 <= len(self.rows) <= MAX_OBSERVATIONS
            or any(type(row) is not NativeObservationReference for row in self.rows)
        ):
            raise CellError("native observation manifest exceeds its fixed profile")
        for row in self.rows:
            row.record()
        keys = [(row.partition, row.request) for row in self.rows]
        if keys != sorted(set(keys)):
            raise CellError("native observations must be sorted and unique")

    def record(self):
        self.__post_init__()
        return {
            "schema": SCHEMA,
            "population_digest": self.population_digest,
            "cell_id": self.cell_id,
            "source_artifact": self.source_artifact,
            "source_identity": self.source_identity,
            "logical_epoch": self.logical_epoch,
            "dataset": self.dataset,
            "rows": [row.record() for row in self.rows],
        }

    def digest(self):
        return digest(self.record())

    @classmethod
    def from_record(cls, record):
        names = {field.name for field in fields(cls)}
        _fields(record, names | {"schema"})
        if (
            type(record["schema"]) is not str
            or record["schema"] != SCHEMA
            or type(record["rows"]) is not list
            or not 1 <= len(record["rows"]) <= MAX_OBSERVATIONS
        ):
            raise CellError("native observation schema or row count differs")
        values = {name: record[name] for name in names}
        values["rows"] = tuple(
            NativeObservationReference.from_record(row) for row in record["rows"]
        )
        return cls(**values)


def validate_manifest_binding(parameters, manifest):
    if (
        type(parameters) is not NativeTemporalParameters
        or type(manifest) is not NativeObservationManifest
        or parameters.lineage is None
    ):
        raise CellError("candidate requires a typed observation manifest")
    parameters.record()
    manifest.record()
    lineage = parameters.lineage
    if (
        lineage.source_artifact != manifest.source_artifact
        or lineage.source_identity != manifest.source_identity
        or lineage.dataset != manifest.dataset
        or lineage.observations != manifest.digest()
    ):
        raise CellError("candidate lineage differs from its observation manifest")


class NativeParameterCandidate(ParameterizedNativeTemporalComponent):
    """The same numerical component with additional typed admission evidence."""

    def __init__(
        self,
        runtime,
        cell_id,
        parameters,
        episode_id,
        contract,
        start_us,
        *,
        observation_manifest,
    ):
        validate_manifest_binding(parameters, observation_manifest)
        super().__init__(runtime, cell_id, parameters, episode_id, contract, start_us)
        self.observation_manifest = observation_manifest


def _reference(db, partition, request):
    row = db.execute(
        "SELECT status,payload,receipt FROM intents WHERE partition=? AND request=?",
        (partition, request),
    ).fetchone()
    if row is None or row["status"] != "committed" or row["receipt"] is None:
        raise CellError("original committed observation is unavailable")
    for key in ("payload", "receipt"):
        if _bounded_json(json.loads(row[key])) != row[key]:
            raise CellError("original owner observation is not canonical JSON")
    return NativeObservationReference(
        partition,
        request,
        hashlib.sha256(row["payload"].encode()).hexdigest(),
        hashlib.sha256(row["receipt"].encode()).hexdigest(),
    )


def validate_native_observations(
    policy, spec, current, epoch, source, candidate, manifest
):
    """Return the exact set to consume, while the caller holds its transaction."""
    if not policy.db.in_transaction:
        raise CellError("native observation validation requires the owner transaction")
    if (
        spec.kernel != KERNEL
        or spec.trainable != "coefficients_q8"
        or type(current) is not ComponentIdentity
        or type(epoch) is not int
        or type(source) is not NativeTemporalParameters
        or type(candidate) is not NativeTemporalParameters
        or source.component_identity != current
    ):
        raise CellError("native source differs from its current population binding")
    validate_parameter_update(
        source, candidate, spec.update_rule, spec.evaluation_profile
    )
    validate_manifest_binding(candidate, manifest)
    if (
        manifest.population_digest != policy.plan.digest
        or manifest.cell_id != spec.cell_id
        or manifest.logical_epoch != epoch
    ):
        raise CellError("native observation manifest belongs to another owner frontier")
    observed = sorted(policy.observations(spec.cell_id, current, epoch))
    if not spec.min_observations <= len(observed) <= MAX_OBSERVATIONS:
        raise CellError("native update has too few or too many unused observations")
    actual = tuple(_reference(policy.db, part, request) for part, request in observed)
    if manifest.rows != actual:
        raise CellError("native dataset does not bind the exact unused observation set")
    return observed


def capture_native_observations(owner, partition, dataset):
    """Read a bounded owner frontier; this does not consume or label its events."""
    if type(partition) is not Partition or owner.population_plan is None:
        raise CellError("native observation capture requires a planned partition")
    _hex(dataset)
    if owner.db.in_transaction:
        raise CellError("observation capture must own its read transaction")
    owner._begin()
    try:
        policy = owner._population
        spec = policy.plan.spec(partition)
        if spec.kernel != KERNEL or spec.trainable != "coefficients_q8":
            raise CellError("this logical cell does not admit native parameter updates")
        latest = owner.db.execute(
            "SELECT * FROM population_current WHERE cell_id=?", (spec.cell_id,)
        ).fetchone()
        active = owner.db.execute(
            "SELECT epoch FROM population_partitions WHERE partition=?",
            (partition.digest,),
        ).fetchone()
        if latest is None or active is None or latest["bundle"] is None:
            raise CellError("native parameter source is not retained by this owner")
        source = NativeTemporalParameters.from_record(json.loads(latest["bundle"]))
        identity = ComponentIdentity(**json.loads(latest["identity"]))
        if (
            source.component_identity != identity
            or active["epoch"] != latest["epoch"]
            or json.loads(owner._cell(partition)["identity"]) != asdict(identity)
        ):
            raise CellError("observation capture belongs to a stale training partition")
        observed = sorted(policy.observations(spec.cell_id, identity, latest["epoch"]))
        if not spec.min_observations <= len(observed) <= MAX_OBSERVATIONS:
            raise CellError("native observation capture exceeds its admission interval")
        result = NativeObservationManifest(
            policy.plan.digest,
            spec.cell_id,
            source.digest(),
            identity.digest,
            latest["epoch"],
            dataset,
            tuple(_reference(owner.db, part, request) for part, request in observed),
        )
        result.digest()
        owner.db.commit()
        return result
    except BaseException:
        # Any interruption must roll back the transaction opened above.
        owner.db.rollback()
        raise
