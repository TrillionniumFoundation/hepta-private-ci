"""Versioned numerical metadata and a host monotonic time provider.

The provider observes clock readings and a declared execution contract.
It does not infer image content, action duration or semantic uncertainty.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import math
import time

LEGACY = "legacy-v3"
FRESHNESS = "timestamped-v1"
TIMING = "timed-action-v1"
PROVIDER_SCHEMA = "hepta.hcsn.metadata-provider.v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def seconds(value, name, upper):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= upper:
        raise ValueError(f"{name}: finite seconds in [0,{upper}] required")
    return float(value)


@dataclass(frozen=True)
class Metadata:
    profile: str = LEGACY
    observation_age_seconds: float | None = None
    remaining_seconds: float | None = None
    action_worst_case_seconds: float | None = None

    def features(self, stage):
        if type(stage) is not int or stage not in (0, 1, 2):
            raise ValueError("unsupported feature generation")
        if self.profile == LEGACY:
            if any(v is not None for v in (self.observation_age_seconds, self.remaining_seconds,
                                          self.action_worst_case_seconds)):
                raise ValueError("legacy metadata must not discard supplied new fields")
            return [0.] * stage
        if self.profile not in (FRESHNESS, TIMING) or stage == 0:
            raise ValueError("profile not supported by retained encoder")
        age = seconds(self.observation_age_seconds, "observation_age_seconds", 86400)
        result = [float(age > 2.)] + [0.] * (stage - 1)
        if self.profile == FRESHNESS:
            if self.remaining_seconds is not None or self.action_worst_case_seconds is not None:
                raise ValueError("timestamped profile does not carry an execution contract")
        else:
            if stage != 2:
                raise ValueError("timing metadata requires encoder generation 3")
            remaining = seconds(self.remaining_seconds, "remaining_seconds", 3600)
            cost = seconds(self.action_worst_case_seconds, "action_worst_case_seconds", 3600)
            result[1] = float(cost > remaining)
        return result


PROVIDER_SPEC = dict(schema=PROVIDER_SCHEMA, profile_versions=[LEGACY, FRESHNESS, TIMING],
    missing_behavior="legacy means no new information; extra fields are rejected",
    units="binary64 seconds; thresholds age > 2 and cost > remaining are strict",
    legacy_support="all extension features exactly +0.0",
    host_clock="time.monotonic_ns; age and remaining sampled using one shared now reading",
    source_limits="no screen semantics; cost is a declared upper bound, not a learned estimate")
PROVIDER_ID = digest(PROVIDER_SPEC)


def parse_envelope(value, stage):
    if not isinstance(value, dict) or set(value) != {"provider_id", "metadata", "provenance"}:
        raise ValueError("typed metadata envelope required")
    if value["provider_id"] != PROVIDER_ID:
        raise ValueError("metadata provider identity mismatch")
    raw = value["metadata"]
    if not isinstance(raw, dict) or set(raw) != set(Metadata.__dataclass_fields__):
        raise ValueError("metadata schema mismatch")
    metadata = Metadata(**raw)
    features = metadata.features(stage)
    provenance = value["provenance"]
    if not isinstance(provenance, dict):
        raise ValueError("metadata provenance required")
    if provenance.get("kind") == "declared-grid-fixture":
        if set(provenance) != {"kind"}:
            raise ValueError("grid provenance must not carry hidden labels")
    elif provenance.get("kind") == "host-monotonic-v1":
        expected = {"kind", "clock_session", "observation_ns", "sampled_ns", "deadline_ns", "contract"}
        if set(provenance) != expected or metadata.profile not in (FRESHNESS, TIMING):
            raise ValueError("host provenance/profile mismatch")
        if not isinstance(provenance["clock_session"], str) or not provenance["clock_session"]:
            raise ValueError("monotonic clock session required")
        observed, now = provenance["observation_ns"], provenance["sampled_ns"]
        if any(type(v) is not int or v < 0 for v in (observed, now)) or now < observed:
            raise ValueError("nonmonotone host observation timestamps")
        if metadata.observation_age_seconds != (now - observed) / 1_000_000_000:
            raise ValueError("age does not derive from host samples")
        if metadata.profile == TIMING:
            deadline, contract = provenance["deadline_ns"], provenance["contract"]
            if type(deadline) is not int or deadline < 0 or not isinstance(contract, dict):
                raise ValueError("execution contract required")
            if set(contract) != {"name", "declared_upper_bound_seconds", "deadline_basis"}:
                raise ValueError("execution contract schema mismatch")
            if contract["deadline_basis"] != "same-monotonic-session" or not contract["name"]:
                raise ValueError("execution contract clock mismatch")
            if metadata.remaining_seconds != max(0, deadline - now) / 1_000_000_000:
                raise ValueError("remaining time does not derive from deadline")
            if metadata.action_worst_case_seconds != contract["declared_upper_bound_seconds"]:
                raise ValueError("action bound does not match retained contract")
        elif provenance["deadline_ns"] is not None or provenance["contract"] is not None:
            raise ValueError("timestamped profile cannot conceal a time budget")
    else:
        raise ValueError("unknown metadata source")
    return metadata, features


def grid_envelope(metadata):
    return dict(provider_id=PROVIDER_ID, metadata=asdict(metadata),
                provenance=dict(kind="declared-grid-fixture"))


class HostMonotonicProvider:
    def __init__(self, clock_session):
        if not isinstance(clock_session, str) or not clock_session:
            raise ValueError("clock session required")
        self.clock_session = clock_session

    def sample(self, observation_ns, *, deadline_ns=None, action_contract=None):
        now = time.monotonic_ns()
        profile = FRESHNESS if deadline_ns is None else TIMING
        metadata = Metadata(profile, (now - observation_ns) / 1_000_000_000,
            None if deadline_ns is None else max(0, deadline_ns - now) / 1_000_000_000,
            None if action_contract is None else action_contract["declared_upper_bound_seconds"])
        envelope = dict(provider_id=PROVIDER_ID, metadata=asdict(metadata), provenance=dict(
            kind="host-monotonic-v1", clock_session=self.clock_session, observation_ns=observation_ns,
            sampled_ns=now, deadline_ns=deadline_ns, contract=action_contract))
        parse_envelope(envelope, 2)
        return envelope


def direct_rule_action(base_action, event_budget, metadata):
    """Same-information control baseline; no weights or target labels are read."""
    metadata.features(2)
    if event_budget == 0:
        return "WAIT"
    if metadata.profile == TIMING and metadata.action_worst_case_seconds > metadata.remaining_seconds:
        return "WAIT"
    if metadata.profile in (FRESHNESS, TIMING) and metadata.observation_age_seconds > 2.:
        return "OBSERVE"
    return base_action
