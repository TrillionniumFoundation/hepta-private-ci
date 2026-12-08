"""Private owner-side journal join; none of this module enters the public child copy."""

import json

from experiments.stateful_tool_cas_v2 import store
from .common import PROFILE, canonical, fields, sha
from .exposure import SCHEMA, parse


def public_body(raw_request, public_ids, observation):
    fields(public_ids, ("context", "world_id", "episode_id", "source_id"))
    request = store.decode(raw_request)
    public = dict(schema=SCHEMA, **public_ids, request={key: request[key] for key in
        ("profile", "request_id", "deployment_id", "revision", "operation", "arguments")},
        observation=observation, origin="content-bound-external-unanchored")
    encoded = (canonical(public)+"\n").encode()
    parse(encoded)
    return encoded


def admit(path, expected_world_commitment, raw_request, response, public_ids):
    """Join actual immutable SQL exposure bytes before releasing the public body."""
    fields(response, ("schema", "profile", "exposure", "resolution", "receipt", "current_world_sha256",
        "object_state_changed_this_call", "prior_receipt_sha256"))
    if response["schema"] != "hepta.sqlite-tool-response.v2" or response["profile"] != store.PROFILE:
        raise ValueError("actual stage-CAS v2 response required")
    store.integer(response["exposure"], 1, store.I64_MAX)
    request = store.decode(raw_request)
    context = public_ids["context"]
    with store.connect(path, "ro") as db:
        hidden, commitment = store.config(db)
        if commitment != expected_world_commitment:
            raise ValueError("actual current owner world differs from the pre-frozen private binding")
        if (context["profile"] != PROFILE or context["tokens"] != sorted(hidden["mapping"])
                or any(context[k] != hidden[k] for k in ("deployment_id", "revision"))):
            raise ValueError("public context differs from actual owner metadata")
        row = db.execute("SELECT request_id,raw_utf8,raw_sha256,response FROM exposures_v2 WHERE sequence=?",
            (response["exposure"],)).fetchone()
    expected = (request["request_id"], raw_request.decode(), sha(raw_request), canonical(response))
    if row != expected:
        raise ValueError("original attempt/response do not join the actual immutable journal exposure")
    encoded = public_body(raw_request, public_ids, dict(resolution=response["resolution"],
        outcome=response["receipt"]["outcome"]))
    audit = dict(schema="hepta.private-tool-public-admission-audit.v2", exposure=response["exposure"],
        environment_commitment=commitment, raw_request_sha256=sha(raw_request),
        original_response_sha256=sha(canonical(response).encode()), public_body_sha256=sha(encoded),
        source_id=json.loads(encoded)["source_id"], journal_join="exact_complete_record",
        native_authority=False, independent_science_n=0)
    return encoded, audit


def unresolved(raw_request, public_ids, reason):
    """An actual missing/unjoined response remains exposure, never a functional label."""
    return public_body(raw_request, public_ids, dict(resolution="unresolved", outcome=dict(status="UNKNOWN", reason=reason)))
