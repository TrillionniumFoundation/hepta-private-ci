"""Complete policy-eligible v2 bodies; private audit material is rejected at ingress."""

import json

from .common import I64_MAX, PROFILE, TOOL_PROFILE, canonical, fields, integer, name, nonce


SCHEMA = "hepta.policy-eligible-tool-exposure.v2"
REJECTIONS = {"unknown_object", "stale_version", "stale_stage_revision", "unknown_token", "stale_cas",
    "input_outside_registered_domain", "no_current_staged_value", "stage_revision_exhausted", "version_exhausted"}


def validate(value):
    fields(value, ("schema", "source_id", "context", "world_id", "episode_id", "request", "observation", "origin"))
    if value["schema"] != SCHEMA or value["origin"] != "content-bound-external-unanchored":
        raise ValueError("public stage-CAS exposure without authority required")
    for key in ("source_id", "world_id", "episode_id"):
        nonce(value[key])
    context = value["context"]
    fields(context, ("deployment_id", "revision", "context_id", "tokens", "profile"))
    for key in ("deployment_id", "revision"):
        name(context[key])
    nonce(context["context_id"])
    tokens = context["tokens"]
    if (context["profile"] != PROFILE or type(tokens) is not list or len(tokens) != 8
            or any(type(t) is not str for t in tokens) or len(set(tokens)) != 8 or tokens != sorted(tokens)):
        raise ValueError("exact eight-token stage-CAS hypothesis profile required")
    for token in tokens:
        name(token)
    request = value["request"]
    fields(request, ("profile", "request_id", "deployment_id", "revision", "operation", "arguments"))
    if request["profile"] != TOOL_PROFILE:
        raise ValueError("exact v2 tool request profile required")
    for key in ("request_id", "deployment_id", "revision"):
        name(request[key])
    operation, args = request["operation"], request["arguments"]
    wanted = {"read": ("object_key",), "probe": ("token", "input"),
        "stage": ("object_key", "token", "expected_version", "expected_stage_revision"),
        "commit": ("object_key", "expected_version", "expected_stage_revision"),
        "discard": ("object_key", "expected_version", "expected_stage_revision")}
    if type(operation) is not str or operation not in wanted:
        raise ValueError("registered v2 public operation required")
    fields(args, wanted[operation])
    for key in ("object_key", "token"):
        if key in args:
            name(args[key])
    for key in ("expected_version", "expected_stage_revision"):
        if key in args:
            integer(args[key], 0, I64_MAX)
    if "input" in args:
        integer(args["input"])
    observation = value["observation"]
    fields(observation, ("resolution", "outcome"))
    resolution, outcome = observation["resolution"], observation["outcome"]
    if type(outcome) is not dict:
        raise ValueError("typed complete observation required")
    special = {"conflicted": ("REJECTED", "request_id_conflict"),
        "quarantined": ("REJECTED", "request_id_quarantined"),
        "scope_rejected": ("REJECTED", "environment_identity_mismatch")}
    if resolution == "unresolved":
        fields(outcome, ("status", "reason"))
        if outcome["status"] != "UNKNOWN" or outcome["reason"] not in ("missing_response", "process_failure", "unjoined_response"):
            raise ValueError("unresolved execution is explicitly UNKNOWN")
    elif resolution in special:
        status, reason = special[resolution]
        if outcome != dict(status=status, reason=reason):
            raise ValueError("identity resolution cannot grant a functional fact")
    elif resolution in ("new", "replayed"):
        status = outcome.get("status")
        if status == "REJECTED":
            fields(outcome, ("status", "reason"))
            if outcome["reason"] not in REJECTIONS:
                raise ValueError("registered operation rejection required")
        elif status == "ACCEPTED" and operation in ("stage", "commit", "discard"):
            fields(outcome, ("status", "version", "stage_revision"))
            for key in ("version", "stage_revision"):
                integer(outcome[key], 0, I64_MAX)
        elif status == "OBSERVED" and operation == "probe":
            fields(outcome, ("status", "input", "staged_value"))
            integer(outcome["input"])
            integer(outcome["staged_value"], -10**12, 10**12)
            if outcome["input"] != args["input"] or args["token"] not in tokens:
                raise ValueError("probe observation must bind its original public arguments")
        elif status == "OBSERVED" and operation == "read":
            fields(outcome, ("status", "value", "version", "stage_revision", "staged_value", "staged_base"))
            integer(outcome["value"], -10**12, 10**12)
            for key in ("version", "stage_revision"):
                integer(outcome[key], 0, I64_MAX)
            if (outcome["staged_value"] is None) != (outcome["staged_base"] is None):
                raise ValueError("complete optional stage pair required")
            if outcome["staged_value"] is not None:
                integer(outcome["staged_value"], -10**12, 10**12)
                integer(outcome["staged_base"], 0, I64_MAX)
                if outcome["staged_base"] != outcome["version"]:
                    raise ValueError("observed stage must belong to its current durable version")
        else:
            raise ValueError("outcome does not belong to the declared operation")
    else:
        raise ValueError("registered resolution or explicit UNKNOWN required")
    if resolution not in ("scope_rejected", "unresolved") and any(request[k] != context[k] for k in ("deployment_id", "revision")):
        raise ValueError("admitted request cannot cross its declared owner context")
    if len(canonical(value).encode()) > 8192:
        raise ValueError("bounded complete public observation required")
    return value


def parse(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= 8193:
        raise ValueError("complete bounded public source bytes required")
    value = json.loads(raw)
    if raw != (canonical(value)+"\n").encode():
        raise ValueError("canonical original public source bytes required")
    return validate(value)
