"""Closed resource profiles for newly provisioned Colab research jobs.

This is a semantic request contract, not a caller-controlled limit override.
Old records without a resource selector retain the original default contract.
"""
import hashlib
import json

LEGACY = "legacy-600s-32m-v1"
RESEARCH = "research-3600s-128m-v1"
WORKING_2G = "research-3600s-128m-work2g-v1"
NAMES = (LEGACY, RESEARCH, WORKING_2G)
LIMITS = {
    LEGACY: (600, 32 << 20, 8 << 20),
    RESEARCH: (3600, 128 << 20, 8 << 20),
    WORKING_2G: (3600, 128 << 20, 8 << 20, 2 << 30, 128 << 20),
}
FIELDS = ("max_wall_seconds", "max_artifact_bytes", "max_output_bytes")


class ResourceProfileError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def contract(name=LEGACY):
    if type(name) is not str or name not in LIMITS:
        raise ResourceProfileError("RESOURCE_PROFILE_NOT_SUPPORTED")
    fields = FIELDS + ("max_working_file_bytes", "max_total_artifact_bytes") if name == WORKING_2G else FIELDS
    value = {"schema": "hepta-colab-resource-v2" if name == WORKING_2G else "hepta-colab-resource-v1", "name": name,
             "limits": dict(zip(fields, LIMITS[name]))}
    return value | {"sha256": hashlib.sha256(canonical(value)).hexdigest()}


def normalized_intent(intent):
    result = dict(intent)
    name = result.get("resource_profile", LEGACY)
    contract(name)
    if name == LEGACY:
        result.pop("resource_profile", None)
    return result


def from_record(record):
    intent = record.get("intent", {})
    if not isinstance(intent, dict):
        raise ResourceProfileError("RESOURCE_INTENT_INVALID")
    expected = contract(intent.get("resource_profile", LEGACY))
    observed = record.get("resource_contract")
    if observed is None:
        if expected["name"] != LEGACY:
            raise ResourceProfileError("RESOURCE_CONTRACT_MISSING")
    elif canonical(observed) != canonical(expected):
        raise ResourceProfileError("RESOURCE_CONTRACT_MISMATCH")
    bound = record.get("bound_resource_contract_sha256")
    if bound is not None and bound != expected["sha256"]:
        raise ResourceProfileError("BOUND_RESOURCE_CONTRACT_MISMATCH")
    return expected


def verify_profile(record, profile, *, bound=True):
    expected = from_record(record)
    actual = {name: getattr(profile, name) for name in expected["limits"]}
    if ("max_working_file_bytes" not in expected["limits"]
            and (getattr(profile, "max_working_file_bytes", None) is not None
                 or getattr(profile, "max_total_artifact_bytes", None) is not None)):
        raise ResourceProfileError("BOUND_WORKING_FILE_CONTRACT_MISMATCH")
    if any(type(value) is not int for value in actual.values()) or actual != expected["limits"]:
        raise ResourceProfileError("BOUND_RESOURCE_LIMITS_MISMATCH")
    if bound and expected["name"] != LEGACY and record.get(
            "bound_resource_contract_sha256") != expected["sha256"]:
        raise ResourceProfileError("BOUND_RESOURCE_CONTRACT_MISSING")
    return expected
