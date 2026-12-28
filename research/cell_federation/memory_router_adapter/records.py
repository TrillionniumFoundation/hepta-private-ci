"""Immutable records for the finite, separately versioned Memory router owner."""
from dataclasses import asdict, dataclass, field, replace
from fractions import Fraction as F
import hashlib
import json

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.state_router_session import HybridContract
from tools.hcsn.direct_stem_20261227.hia_renewal.native_renewal import Q

MAX_ARTIFACT_BYTES = 24+2*((512+1)*1024+(1024+1)*32)
API_SOURCE_COMMIT = "02690b6b74aa445ff540759b8cbbbbdf504adf5b"
QUERY_PROFILE = (b"hepta.memory-router.identity-i16le-q12.v1:raw=encoded;order=little;"
                 b"range=[-4096,4096];dimension=artifact")
PROJECTION_PROFILE = (b"hepta.memory-router.drive.v1:real-heads=[0,1,2,3];"
                      b"clip-raw=[-16777216,16777216];u=word/16777216;"
                      b"bias=[u/8,-u/8];temperature=1")
MODES = ("uniform_same_query", "fixed_drive_pair")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def is_digest(value):
    return (type(value) is str and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))


def encoded(value):
    def default(item):
        if type(item) is F:
            return str(item)
        return asdict(item)
    return json.dumps(value, default=default, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def identity(value):
    return digest(encoded(value))


def decoded(raw, limit=1_048_576):
    require(type(raw) is bytes and len(raw) <= limit, "bounded_json_bytes")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate_json_key")
            result[key] = value
        return result
    def forbidden(value):
        raise ValueError("non_integer_json_number:"+value)
    return json.loads(raw, object_pairs_hook=unique,
                      parse_float=forbidden, parse_constant=forbidden)


@dataclass(frozen=True, order=True)
class AuthorityKey:
    source_set: str
    runtime: str
    device: str
    build: str

    def __post_init__(self):
        require(all(is_digest(x) for x in (self.source_set, self.runtime,
                                          self.device, self.build)), "authority_key")


@dataclass(frozen=True)
class Endpoint:
    artifact: bytes
    manifest: bytes
    selected_json: bytes
    query: bytes

    def __post_init__(self):
        require(type(self.artifact) is bytes and 24 <= len(self.artifact) <= MAX_ARTIFACT_BYTES,
                "artifact_attachment_budget")
        manifest = decoded(self.manifest, 32768)
        selected = decoded(self.selected_json, 16384)
        require(type(manifest) is dict and type(selected) is dict, "endpoint_object")
        require(is_digest(manifest.get("source_set_sha256")), "manifest_source_set")
        require(is_digest(selected.get("runtime_digest")) and is_digest(selected.get("device_digest")),
                "selected_runtime_device_identity")
        require(type(self.query) is bytes and 0 < len(self.query) <= 1024 and len(self.query) % 2 == 0,
                "query_byte_domain")

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-router.endpoint.v1",
            artifact=digest(self.artifact), manifest=digest(self.manifest),
            selected=digest(self.selected_json), query=digest(self.query),
            lengths=(len(self.artifact), len(self.manifest), len(self.query))))

    def authority_key(self, build):
        manifest, selected = decoded(self.manifest), decoded(self.selected_json)
        return AuthorityKey(manifest["source_set_sha256"], selected["runtime_digest"],
                            selected["device_digest"], build)

    def wire(self, artifact_path, manifest_path):
        return dict(artifact_path=str(artifact_path), manifest_path=str(manifest_path),
                    selected=decoded(self.selected_json), query_bytes=list(self.query))


@dataclass(frozen=True)
class MemoryOrigin:
    identity: str
    endpoint: Endpoint
    drive_q24: tuple
    raw_logits_q24: tuple
    rust_identity: str
    rust_body_json: bytes
    build_identity: str
    result_digest: str
    journal_digest: str
    execution_id: str
    readout_call_id: int
    issuer: object = field(repr=False, compare=False)

    @property
    def authority_key(self):
        return self.endpoint.authority_key(self.build_identity)


@dataclass(frozen=True)
class Proposal:
    active_version: str
    active_origin: str
    origin: MemoryOrigin
    mode: str
    mode_bound: F
    head_bound_json: bytes
    result_digest: str
    issuer: object = field(repr=False, compare=False)

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-router.proposal.v1",
            active_version=self.active_version, active_origin=self.active_origin,
            origin=self.origin.identity, mode=self.mode, mode_bound=self.mode_bound,
            head_bound=digest(self.head_bound_json), result_digest=self.result_digest))


@dataclass(frozen=True)
class BoundContract:
    scheduler: str
    build_identity: str
    math: HybridContract = field(init=False)
    max_origins: int = field(init=False, default=16)
    max_transitions: int = field(init=False, default=16)

    def __post_init__(self):
        require(is_digest(self.build_identity), "bound_build_identity")
        object.__setattr__(self, "math", HybridContract(self.scheduler))

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-router.bound-contract.v1",
            math_contract=self.math.identity, build=self.build_identity,
            max_origins=self.max_origins, max_transitions=self.max_transitions,
            owner="independent-sequential-batch-v1", authority="local-guard-v1",
            alias_policy="active-first-pending-preserving-v1"))


def project(base, drive):
    require(type(drive) is tuple and len(drive) == 4
            and all(type(x) is int and -Q <= x <= Q for x in drive), "four_real_drive_words")
    rows = tuple(replace(row, biases=(F(word, 8*Q), F(-word, 8*Q)))
                 for row, word in zip(base.rows, drive))
    result = router.Version(base.coefficients, rows)
    router.gain_bound(result)
    return result


def canonical(parameters):
    router.gain_bound(parameters)
    return tuple(((row.biases[0]-row.biases[1])/row.temperature,
                  tuple((a-b)/row.temperature for a, b in zip(*row.features)))
                 for row in parameters.rows)


@dataclass(frozen=True)
class BoundVersion:
    contract: str
    generation: int
    parent: object
    origin: MemoryOrigin
    parameters: router.Version

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-router.bound-version.v1",
            contract=self.contract, generation=self.generation, parent=self.parent,
            origin=self.origin.identity, parameters=self.parameters))


@dataclass(frozen=True)
class BoundSnapshot:
    owner_label: str
    transition: int
    active: BoundVersion
    staged: object
    state: tuple
    poisoned: bool


@dataclass(frozen=True)
class Verdict:
    accepted: bool
    reason: str
    source_identity: str
    candidate_identity: object
    nu_pair: object
    nu_max: F


@dataclass(frozen=True)
class Live:
    snapshot: BoundSnapshot
    states: tuple
    maps: tuple
    origins: tuple
    used_origins: tuple
    staged_proposal: object
