"""The complete permitted learning input, not a view over a private source body."""

import json
import re

from .store import canonical, fields, integer, name


SCHEMA = "hepta.policy-eligible-tool-exposure.v1"
PROFILE = "hepta.closed-eight-integer-transforms.v1"
REJECTIONS = {"unknown_object", "stale_version", "unknown_token", "input_outside_registered_domain",
    "no_current_staged_value", "environment_identity_mismatch", "request_id_conflict", "request_id_quarantined"}


def nonce(value):
    if type(value) is not str or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError("opaque 256-bit public identifier required")


def validate(value):
    fields(value, ("schema", "source_id", "context", "world_id", "episode_id", "request", "observation", "origin"))
    if value["schema"] != SCHEMA or value["origin"] != "content-bound-external-unanchored":
        raise ValueError("public exposure profile without authority required")
    for key in ("source_id", "world_id", "episode_id"):
        nonce(value[key])
    context = value["context"]
    fields(context, ("deployment_id", "revision", "context_id", "tokens", "profile"))
    name(context["deployment_id"])
    name(context["revision"])
    nonce(context["context_id"])
    tokens = context["tokens"]
    if (context["profile"] != PROFILE or type(tokens) is not list or len(tokens) != 8
            or any(type(t) is not str for t in tokens) or len(set(tokens)) != 8 or tokens != sorted(tokens)):
        raise ValueError("exact public eight-token hypothesis profile required")
    for token in tokens:
        name(token)
    request = value["request"]
    fields(request, ("request_id", "deployment_id", "revision", "operation", "arguments"))
    for key in ("request_id", "deployment_id", "revision"):
        name(request[key])
    operation, args = request["operation"], request["arguments"]
    wanted = {"read": ("object_key",), "stage": ("object_key", "token", "expected_version"),
        "commit": ("object_key", "expected_version"), "discard": ("object_key", "expected_version"), "probe": ("token", "input")}
    if type(operation) is not str or operation not in wanted:
        raise ValueError("registered public operation required")
    fields(args, wanted[operation])
    for key in ("object_key", "token"):
        if key in args:
            name(args[key])
    if "expected_version" in args:
        integer(args["expected_version"], 0, 1000000)
    if "input" in args:
        integer(args["input"])
    observation = value["observation"]
    fields(observation, ("resolution", "outcome"))
    resolution, outcome = observation["resolution"], observation["outcome"]
    if resolution not in ("new", "replayed", "conflicted", "quarantined", "unresolved") or type(outcome) is not dict:
        raise ValueError("explicit observed or unresolved exposure required")
    status = outcome.get("status")
    if resolution == "unresolved":
        fields(outcome, ("status", "reason"))
        if status != "UNKNOWN" or outcome["reason"] not in ("missing_response", "process_failure", "unjoined_response"):
            raise ValueError("missing result cannot become an invented success")
    elif status == "REJECTED":
        fields(outcome, ("status", "reason"))
        if outcome["reason"] not in REJECTIONS:
            raise ValueError("registered public rejection required")
    elif status == "ACCEPTED" and operation in ("stage", "commit", "discard"):
        fields(outcome, ("status", "version"))
        integer(outcome["version"], 0, 1000001)
    elif status == "OBSERVED" and operation == "probe":
        fields(outcome, ("status", "input", "staged_value"))
        integer(outcome["input"])
        integer(outcome["staged_value"], -10**12, 10**12)
        if outcome["input"] != args["input"] or args["token"] not in tokens:
            raise ValueError("actual probe must bind its public input and token")
    elif status == "OBSERVED" and operation == "read":
        fields(outcome, ("status", "value", "version", "staged_value", "staged_base"))
        integer(outcome["value"], -10**12, 10**12)
        integer(outcome["version"], 0, 1000001)
        if (outcome["staged_value"] is None) != (outcome["staged_base"] is None):
            raise ValueError("complete optional stage pair required")
        if outcome["staged_value"] is not None:
            integer(outcome["staged_value"], -10**12, 10**12)
            integer(outcome["staged_base"], 0, 1000000)
    else:
        raise ValueError("outcome does not belong to the actual public tool")
    if resolution in ("conflicted", "quarantined"):
        reason = "request_id_conflict" if resolution == "conflicted" else "request_id_quarantined"
        if outcome != dict(status="REJECTED", reason=reason):
            raise ValueError("request identity failure cannot grant a functional fact")
    if status in ("OBSERVED", "ACCEPTED") and any(request[k] != context[k] for k in ("deployment_id", "revision")):
        raise ValueError("observed value cannot cross the declared context")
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
