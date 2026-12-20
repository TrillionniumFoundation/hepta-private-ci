"""Immutable two-parameter artifacts for a single fixed HIA rotation block.

This is not CellCompatibilityBundleV1. Provenance digests bind supplied records;
they do not authenticate observations, establish improvement, or admit a model.
The population owner must separately validate the exact unused observation set
inside its adoption transaction. The original frozen HIA profile is unchanged.
"""

import hashlib
import json
from dataclasses import asdict, dataclass, fields, replace

from .component_types import CellError, ComponentIdentity, _bounded_json, _hex, _token
from .native_temporal_runtime import ABI, STATE_SCALE

SCHEMA = "hepta.native-temporal-parameters.v1"
IMPLEMENTATION = "hepta.native-temporal-param-be.v1"
STATE_SCHEMA = "hepta.cell.native-temporal-param-state.v1"
KERNEL = "hia_rot2_be_parameters"
MAX_ARTIFACT_BYTES = 16384
_PROFILE = {
    "abi": ABI,
    "layout": "one-shared-rot2-block.v1",
    "value_dim": 2,
    "coefficient_scale": 256,
    "drive_scale": 4096,
    "state_scale": STATE_SCALE,
    "state_radius": 8,
    "state_schema": STATE_SCHEMA,
    "time_encoding": "absolute-elapsed-q8-nearest-ties-positive.v1",
    "drive_encoding": "binary64-to-q12-nearest-ties-positive-missing-zero.v1",
    "forcing": "current-observation-right-endpoint",
    "rounding": "nearest-ties-positive.v1",
}


def _exact_fields(record, expected):
    if (
        type(record) is not dict
        or any(type(key) is not str for key in record)
        or set(record) != set(expected)
    ):
        raise CellError("native parameter record fields differ from its schema")


@dataclass(frozen=True)
class NativeTemporalLineage:
    source_artifact: str
    source_identity: str
    dataset: str
    observations: str
    update_rule: str
    evaluation_profile: str

    def __post_init__(self):
        if type(self) is not NativeTemporalLineage:
            raise CellError("native lineage requires its exact immutable type")
        for value in asdict(self).values():
            _hex(value)

    def record(self):
        self.__post_init__()
        return asdict(self)

    @classmethod
    def from_record(cls, record):
        _exact_fields(record, (field.name for field in fields(cls)))
        return cls(**record)


@dataclass(frozen=True)
class NativeTemporalParameters:
    artifact_id: str
    generation: int
    library_sha256: str
    lambda_q8: int
    omega_q8: int
    max_gap_us: int
    time_unit_us: int = 1_000_000
    lineage: NativeTemporalLineage | None = None

    def __post_init__(self):
        if type(self) is not NativeTemporalParameters:
            raise CellError("native parameters require their exact immutable type")
        _token(self.artifact_id)
        _hex(self.library_sha256)
        if (
            type(self.generation) is not int
            or not 1 <= self.generation < 2**64
            or type(self.lambda_q8) is not int
            or not 64 <= self.lambda_q8 <= 512
            or type(self.omega_q8) is not int
            or not -768 <= self.omega_q8 <= 768
            or type(self.time_unit_us) is not int
            or not 1 <= self.time_unit_us <= 10**12
            or type(self.max_gap_us) is not int
            or not 1 <= self.max_gap_us <= 2 * self.time_unit_us
        ):
            raise CellError("native parameter values exceed their fixed profile")
        if (self.generation == 1) != (self.lineage is None):
            raise CellError("only initial native parameters may omit lineage")
        if self.lineage is not None:
            if type(self.lineage) is not NativeTemporalLineage:
                raise CellError("native parameter lineage has the wrong type")
            self.lineage.record()

    @property
    def coefficients_q8(self):
        self.__post_init__()
        return ((self.lambda_q8, self.omega_q8),)

    def configuration_record(self):
        self.__post_init__()
        return dict(
            _PROFILE,
            schema="hepta.native-temporal-parameter-profile.v1",
            library_sha256=self.library_sha256,
            max_gap_us=self.max_gap_us,
            time_unit_us=self.time_unit_us,
        )

    @property
    def component_identity(self):
        configuration = _bounded_json(self.configuration_record()).encode()
        return ComponentIdentity(
            IMPLEMENTATION,
            self.digest(),
            configuration_digest=hashlib.sha256(configuration).hexdigest(),
        )

    def record(self):
        self.__post_init__()
        return dict(
            _PROFILE,
            schema=SCHEMA,
            artifact_id=self.artifact_id,
            generation=self.generation,
            library_sha256=self.library_sha256,
            lambda_q8=self.lambda_q8,
            omega_q8=self.omega_q8,
            max_gap_us=self.max_gap_us,
            time_unit_us=self.time_unit_us,
            lineage=self.lineage.record() if self.lineage is not None else None,
        )

    def encode(self):
        return _bounded_json(self.record(), MAX_ARTIFACT_BYTES).encode()

    def digest(self):
        return hashlib.sha256(self.encode()).hexdigest()

    @classmethod
    def from_record(cls, record):
        names = {field.name for field in fields(cls)}
        _exact_fields(record, names | set(_PROFILE) | {"schema"})
        expected = dict(_PROFILE, schema=SCHEMA)
        if any(
            type(record[name]) is not type(value) or record[name] != value
            for name, value in expected.items()
        ):
            raise CellError("native parameter record changed its fixed semantics")
        values = {name: record[name] for name in names}
        if values["lineage"] is not None:
            values["lineage"] = NativeTemporalLineage.from_record(values["lineage"])
        return cls(**values)

    @classmethod
    def decode(cls, encoded):
        if type(encoded) is not bytes or not 1 <= len(encoded) <= MAX_ARTIFACT_BYTES:
            raise CellError("native parameter bytes exceed their codec bound")

        def unique(pairs):
            record = {}
            for key, value in pairs:
                if key in record:
                    raise CellError("duplicate native parameter field")
                record[key] = value
            return record

        try:
            record = json.loads(encoded, object_pairs_hook=unique)
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
            raise CellError("native parameter JSON cannot be decoded") from error
        result = cls.from_record(record)
        if result.encode() != encoded:
            raise CellError("native parameter bytes are not the canonical encoding")
        return result

    def successor(
        self,
        artifact_id,
        lambda_q8,
        omega_q8,
        *,
        dataset,
        observations,
        update_rule,
        evaluation_profile,
    ):
        """Construct changed parameters only; callers retain no-op as NoUpdate."""
        lineage = NativeTemporalLineage(
            self.digest(),
            self.component_identity.digest,
            dataset,
            observations,
            update_rule,
            evaluation_profile,
        )
        candidate = replace(
            self,
            artifact_id=artifact_id,
            generation=self.generation + 1,
            lambda_q8=lambda_q8,
            omega_q8=omega_q8,
            lineage=lineage,
        )
        validate_parameter_update(self, candidate, update_rule, evaluation_profile)
        return candidate


def validate_parameter_update(source, candidate, update_rule, evaluation_profile):
    """Check a local delta, not EVAL, observations, or owner admission."""
    if (
        type(source) is not NativeTemporalParameters
        or type(candidate) is not NativeTemporalParameters
    ):
        raise CellError("native update requires exact parameter artifact types")
    source.record()
    candidate.record()
    _hex(update_rule)
    _hex(evaluation_profile)
    lineage = candidate.lineage
    if (
        lineage is None
        or candidate.generation != source.generation + 1
        or lineage.source_artifact != source.digest()
        or lineage.source_identity != source.component_identity.digest
        or lineage.update_rule != update_rule
        or lineage.evaluation_profile != evaluation_profile
    ):
        raise CellError("native candidate differs from its pinned predecessor or rule")
    if candidate.configuration_record() != source.configuration_record():
        raise CellError("native update changed a frozen execution dependency")
    if candidate.coefficients_q8 == source.coefficients_q8:
        raise CellError("native update contains no coefficient change; retain NoUpdate")
    return candidate.digest()
