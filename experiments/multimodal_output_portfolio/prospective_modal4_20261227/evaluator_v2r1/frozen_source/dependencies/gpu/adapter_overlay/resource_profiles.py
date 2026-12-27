"""Closed resource profiles for newly provisioned Colab research jobs.

This is a semantic request contract, not a caller-controlled limit override.
Old records without a resource selector retain the original default contract.
"""
import hashlib
import json

LEGACY = "legacy-600s-32m-v1"
RESEARCH = "research-3600s-128m-v1"
PUBLIC_ML = "public-ml-600s-work1g-art32m-v1"
PRIVATE_CPU600 = "private-ml-cpu600-as16g-art96m-v1"
PRIVATE_CPU600_SCHEMA = "hepta-colab-private-inputs-cpu600-v1"
PRIVATE_OWNED_ENCODER = "private-owned-encoder-cpu1560-as16g-art96m-v1"
PRIVATE_OWNED_ENCODER_SCHEMA = "hepta-colab-private-inputs-owned-encoder-v1"
NAMES = (LEGACY, RESEARCH, PUBLIC_ML, PRIVATE_CPU600, PRIVATE_OWNED_ENCODER)
LIMITS = {
    LEGACY: (600, 32 << 20, 8 << 20),
    RESEARCH: (3600, 128 << 20, 8 << 20),
    PUBLIC_ML: (600, 32 << 20, 8 << 20),
    PRIVATE_CPU600: (600, 96 << 20, 8 << 20),
    PRIVATE_OWNED_ENCODER: (1560, 96 << 20, 2 << 20),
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
    value = {"schema": "hepta-colab-resource-v1", "name": name,
             "limits": dict(zip(FIELDS, LIMITS[name]))}
    if name == PUBLIC_ML:
        value["schema"] = "hepta-colab-resource-v2"
        value["limits"]["max_work_file_bytes"] = 1 << 30
    elif name == PRIVATE_CPU600:
        value["schema"] = "hepta-colab-resource-private-v1"
        value["limits"]["max_work_file_bytes"] = 4 << 20
    if name == PRIVATE_OWNED_ENCODER:
        value["schema"] = "hepta-colab-resource-private-prepared-v1"
        value["limits"]["max_work_file_bytes"] = 4 << 20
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
    actual = {name: getattr(profile, name) for name in FIELDS}
    if any(type(value) is not int for value in actual.values()) or actual != {name: expected["limits"][name] for name in FIELDS}:
        raise ResourceProfileError("BOUND_RESOURCE_LIMITS_MISMATCH")
    explicit = getattr(profile, "resource_contract", None)
    if expected["name"] in (PUBLIC_ML, PRIVATE_CPU600, PRIVATE_OWNED_ENCODER):
        if canonical(explicit) != canonical(expected):
            raise ResourceProfileError("BOUND_PUBLIC_RESOURCE_CONTRACT_MISMATCH")
    elif explicit is not None:
        raise ResourceProfileError("LEGACY_PROFILE_HAS_PUBLIC_RESOURCE_CONTRACT")
    if bound and expected["name"] != LEGACY and record.get(
            "bound_resource_contract_sha256") != expected["sha256"]:
        raise ResourceProfileError("BOUND_RESOURCE_CONTRACT_MISSING")
    return expected


def public_contract(value):
    """The one explicit public-ML contract; not a caller-chosen numeric limit."""
    expected = contract(PUBLIC_ML)
    if not isinstance(value, dict) or canonical(value) != canonical(expected):
        raise ResourceProfileError("PUBLIC_RESOURCE_CONTRACT_MISMATCH")
    return expected


def profile_values(record):
    expected = from_record(record)
    values = {name: expected["limits"][name] for name in FIELDS}
    if expected["name"] in (PUBLIC_ML, PRIVATE_CPU600, PRIVATE_OWNED_ENCODER):
        values["resource_contract"] = expected
    return values


def profile_public_contract(profile):
    value = getattr(profile, "resource_contract", None)
    if value is None:
        return None
    expected = public_contract(value)
    if any(type(getattr(profile, name)) is not int
           or getattr(profile, name) != expected["limits"][name] for name in FIELDS):
        raise ResourceProfileError("PUBLIC_RESOURCE_LIMITS_MISMATCH")
    return expected


def private600_contract(value):
    expected = contract(PRIVATE_CPU600)
    if not isinstance(value, dict) or canonical(value) != canonical(expected):
        raise ResourceProfileError("PRIVATE600_RESOURCE_CONTRACT_MISMATCH")
    return expected


def owned_encoder_contract(value):
    expected = contract(PRIVATE_OWNED_ENCODER)
    if not isinstance(value, dict) or canonical(value) != canonical(expected):
        raise ResourceProfileError("OWNED_ENCODER_RESOURCE_CONTRACT_MISMATCH")
    return expected


def profile_resource_contract(profile):
    value = getattr(profile, "resource_contract", None)
    if isinstance(value, dict) and value.get("name") == PRIVATE_OWNED_ENCODER:
        expected = owned_encoder_contract(value)
        if any(type(getattr(profile, name)) is not int
               or getattr(profile, name) != expected["limits"][name] for name in FIELDS):
            raise ResourceProfileError("OWNED_ENCODER_RESOURCE_LIMITS_MISMATCH")
        return expected
    if isinstance(value, dict) and value.get("name") == PRIVATE_CPU600:
        expected = private600_contract(value)
        if any(type(getattr(profile, name)) is not int
               or getattr(profile, name) != expected["limits"][name] for name in FIELDS):
            raise ResourceProfileError("PRIVATE600_RESOURCE_LIMITS_MISMATCH")
        return expected
    return profile_public_contract(profile)


def require_private_profile(profile, declaration):
    """Closed private schema/profile pairs; never mix public and private."""
    if not isinstance(declaration, dict):
        raise ResourceProfileError("PRIVATE_RESOURCE_DECLARATION_INVALID")
    if declaration.get('schema') == 'hepta-colab-private-inputs-owned-gpu-v1':
        import colab_private_owned_gpu as gpu
        gpu.validate_bound_profile(profile, declaration)
    elif declaration.get('schema') == PRIVATE_OWNED_ENCODER_SCHEMA:
        if profile_resource_contract(profile) != contract(PRIVATE_OWNED_ENCODER):
            raise ResourceProfileError("OWNED_ENCODER_EXPLICIT_PROFILE_REQUIRED")
    elif declaration.get("schema") == PRIVATE_CPU600_SCHEMA:
        expected = profile_resource_contract(profile)
        if expected != contract(PRIVATE_CPU600):
            raise ResourceProfileError("PRIVATE600_EXPLICIT_PROFILE_REQUIRED")
    elif declaration.get("schema") == "hepta-colab-private-inputs-v1":
        if profile.resource_contract is not None:
            raise ResourceProfileError("PUBLIC_RESOURCE_PRIVATE_INPUTS_FORBIDDEN")
    else:
        raise ResourceProfileError("PRIVATE_RESOURCE_SCHEMA_UNSUPPORTED")


def payload_fields(profile):
    expected = profile_resource_contract(profile)
    if expected is None:
        return {}
    return {"resource_contract": expected,
            "max_work_file_bytes": expected["limits"]["max_work_file_bytes"]}


def receipt_fields(profile_record):
    value = profile_record.get("resource_contract")
    if value is None:
        return {}
    expected = (owned_encoder_contract(value) if isinstance(value, dict)
                and value.get("name") == PRIVATE_OWNED_ENCODER else
                private600_contract(value) if isinstance(value, dict)
                and value.get("name") == PRIVATE_CPU600 else public_contract(value))
    if any(type(profile_record.get(name)) is not int
           or profile_record[name] != expected["limits"][name] for name in FIELDS):
        raise ResourceProfileError("PUBLIC_RESOURCE_LIMITS_MISMATCH")
    return {"resource_contract": expected}


def router_fields(selector):
    # Absent selector means byte-identical old intents; explicit legacy/research
    # are not new router APIs and must not silently gain different semantics.
    if selector is None:
        return {}
    if type(selector) is not str or selector not in (PUBLIC_ML, PRIVATE_CPU600, PRIVATE_OWNED_ENCODER):
        raise ResourceProfileError("COLAB_RESOURCE_PROFILE_UNSUPPORTED")
    return {"colab_resource_profile": selector,
            "colab_resource_contract": contract(selector)}


def validate_router_request(selector, provider, private_manifest, private_protocol,
                            private600_protocol=False, owned_encoder_protocol=False):
    if any(type(v) is not bool for v in (private_protocol, private600_protocol, owned_encoder_protocol)):
        raise ResourceProfileError("PRIVATE_PROTOCOL_FLAG_INVALID")
    if sum((private_protocol, private600_protocol, owned_encoder_protocol)) > 1:
        raise ResourceProfileError("PRIVATE_PROTOCOL_FLAGS_CONFLICT")
    fields = router_fields(selector)
    if owned_encoder_protocol:
        if selector != PRIVATE_OWNED_ENCODER or provider != "colab" or private_manifest is None:
            raise ResourceProfileError("OWNED_ENCODER_EXPLICIT_PROFILE_AND_INPUTS_REQUIRED")
    elif selector == PRIVATE_OWNED_ENCODER:
        raise ResourceProfileError("OWNED_ENCODER_EXPLICIT_PROTOCOL_REQUIRED")
    if private600_protocol:
        if (selector != PRIVATE_CPU600 or provider != "colab"
                or private_manifest is None):
            raise ResourceProfileError("PRIVATE600_EXPLICIT_PROFILE_AND_INPUTS_REQUIRED")
    elif selector == PRIVATE_CPU600:
        raise ResourceProfileError("PRIVATE600_EXPLICIT_PROTOCOL_REQUIRED")
    if fields and selector not in (PRIVATE_CPU600, PRIVATE_OWNED_ENCODER):
        if provider != "colab":
            raise ResourceProfileError("PUBLIC_RESOURCE_REQUIRES_EXPLICIT_COLAB")
        if private_manifest is not None or private_protocol or private600_protocol or owned_encoder_protocol:
            raise ResourceProfileError("PUBLIC_RESOURCE_PRIVATE_INPUTS_FORBIDDEN")
    return fields


def router_contract(intent, *, provider=None):
    keys = {"colab_resource_profile", "colab_resource_contract"}
    if not keys.intersection(intent):
        return None
    if not keys <= intent.keys():
        raise ResourceProfileError("COLAB_RESOURCE_CONTRACT_MISSING")
    expected = router_fields(intent["colab_resource_profile"])
    if (not expected or canonical(intent["colab_resource_contract"]) !=
            canonical(expected["colab_resource_contract"])):
        raise ResourceProfileError("COLAB_RESOURCE_CONTRACT_MISMATCH")
    if intent.get("requested_provider") != "colab" or provider not in (None, "colab"):
        raise ResourceProfileError("PUBLIC_RESOURCE_REQUIRES_EXPLICIT_COLAB")
    if expected["colab_resource_profile"] == PRIVATE_OWNED_ENCODER:
        protocol = intent.get("colab_private_input_protocol")
        if (intent.get("accelerator") != "cpu" or type(intent.get("timeout")) is not int
                or intent["timeout"] != 1560
                or not {"private_input_manifest_sha256", "private_input_files",
                        "private_input_total_bytes", "colab_private_input_protocol"} <= intent.keys()
                or not isinstance(protocol, dict)
                or protocol.get("schema") != PRIVATE_OWNED_ENCODER_SCHEMA):
            raise ResourceProfileError("OWNED_ENCODER_ROUTER_CONTRACT_REQUIRED")
        return expected["colab_resource_contract"]
    if expected["colab_resource_profile"] == PRIVATE_CPU600:
        protocol = intent.get("colab_private_input_protocol")
        if (intent.get("accelerator") != "cpu" or type(intent.get("timeout")) is not int
                or intent["timeout"] != 600
                or not {"private_input_manifest_sha256", "private_input_files",
                        "private_input_total_bytes", "colab_private_input_protocol"} <= intent.keys()
                or not isinstance(protocol, dict)
                or protocol.get("schema") != PRIVATE_CPU600_SCHEMA):
            raise ResourceProfileError("PRIVATE600_ROUTER_CONTRACT_REQUIRED")
        return expected["colab_resource_contract"]
    if any(name in intent for name in ("private_input_manifest_sha256",
            "private_input_files", "private_input_total_bytes", "colab_private_input_protocol")):
        raise ResourceProfileError("PUBLIC_RESOURCE_PRIVATE_INPUTS_FORBIDDEN")
    timeout = intent.get("timeout")
    if type(timeout) is not int or not 1 <= timeout <= 600:
        raise ResourceProfileError("PUBLIC_RESOURCE_WALL_LIMIT")
    return expected["colab_resource_contract"]


def allocation_arguments(intent):
    expected = router_contract(intent, provider="colab")
    return [] if expected is None else ["--resource-profile", expected["name"]]


def verify_router_receipt(intent, receipt, *, stage):
    expected = router_contract(intent)
    if expected is None:
        return
    if not isinstance(receipt, dict) or canonical(receipt.get("resource_contract")) != canonical(expected):
        raise ResourceProfileError("COLAB_RESOURCE_RECEIPT_MISMATCH")
    if stage == "bind" or receipt.get("phase") == "bound":
        if receipt.get("bound_resource_contract_sha256") != expected["sha256"]:
            raise ResourceProfileError("COLAB_BOUND_RESOURCE_RECEIPT_MISMATCH")


def safe_receipt_fields(data):
    # Retain a bounded rejected observation too; never let diagnostic
    # serialization mask the original resource-mismatch rejection.
    value = data.get("resource_contract")
    if not isinstance(value, dict) or (value.get("name") not in (PUBLIC_ML, PRIVATE_CPU600, PRIVATE_OWNED_ENCODER)
            and value.get("schema") not in ("hepta-colab-resource-v2", "hepta-colab-resource-private-v1",
                                             "hepta-colab-resource-private-prepared-v1")):
        return {}
    def scalar(value):
        if type(value) is int and -(1 << 63) <= value < (1 << 63):
            return value
        if type(value) is str and len(value) <= 128:
            return value
        return "INVALID"
    safe = {name: scalar(value.get(name)) for name in ("schema", "name", "sha256")}
    limits = value.get("limits")
    safe["limits"] = ({name: scalar(limits.get(name)) for name in
                      (*FIELDS, "max_work_file_bytes")} if isinstance(limits, dict) else "INVALID")
    result = {"resource_contract": safe}
    if "bound_resource_contract_sha256" in data:
        result["bound_resource_contract_sha256"] = scalar(data["bound_resource_contract_sha256"])
    return result
