"""Typed current resource observations only; no provider mutation API.

Two real observations may establish current absence. Historical scientific
effects stay unknown and are never inferred from these observations.
"""
import base64
import uuid
from urllib.parse import quote
import resource_absence_contract_v1 as c


def call(budget, stage, operation):
    budget.charge("provider_calls", 1)
    row = {"stage": stage, "transition": "STARTED", "started_at": c.now()}
    budget.provider_steps.append(row)
    try:
        value = operation()
    except BaseException as exc:
        row.update(transition="RAISED", observed_at=c.now(), error=c.error_type(exc))
        raise
    row.update(transition="RETURNED", observed_at=c.now())
    return value


def account(backend, scope):
    value = backend.account
    c.need(value.get("status") == "authorized"
           and type(value.get("account_email")) is str
           and c.digest(("colab:" + value["account_email"].strip().casefold()).encode()) ==
               scope["account_identity_sha256"], "AUTHORIZED_BOUND_ACCOUNT")


def observe(backend, scope, budget, api):
    from colab_cli.client import (Accelerator, Assignment, GetAssignmentResponse,
                                  Shape, Variant, uuid_to_web_safe_base64)
    account(backend, scope)
    start = c.now()
    notebook, spec = uuid.UUID(scope["notebook_hash"]), scope["spec"]
    value = call(budget, "exact_notebook_get", lambda: backend.client._get_assignment(
        notebook, Variant[spec["variant"]], Accelerator[spec["accelerator"]],
        Shape[spec["shape"]]))
    if type(value) is GetAssignmentResponse:
        c.need(value.nbh == uuid_to_web_safe_base64(notebook)
               and value.acc.casefold() == spec["accelerator"].casefold()
               and value.variant.value == spec["variant"], "TYPED_NOTEBOOK_ECHO")
        present, assignment = False, None
    else:
        c.need(type(value) is Assignment, "TYPED_ASSIGNMENT_REQUIRED")
        projection = api.assignment_projection(value)
        c.need(projection == {"endpoint": scope["endpoint"], **spec}, "ORIGINAL_ASSIGNMENT_JOIN")
        present, assignment = True, value
    inventory = call(budget, "assignments_get", backend.assignments)
    c.need(type(inventory) is list and len(inventory) <= 64, "ASSIGNMENT_INVENTORY_CAP")
    c.need(all(type(item) is Assignment for item in inventory), "ASSIGNMENT_INVENTORY_TYPE")
    projections = [api.assignment_projection(item) for item in inventory]
    endpoints = [p["endpoint"] for p in projections]
    c.need(len(endpoints) == len(set(endpoints)), "DUPLICATE_ENDPOINT")
    count = endpoints.count(scope["endpoint"])
    c.need(count == (1 if present else 0), "NOTEBOOK_INVENTORY_CONFLICT")
    usage = call(budget, "consumption_get", backend.client.get_consumption_user_info)
    consumption = usage.assignments_count
    c.need(type(consumption) is int and 0 <= consumption <= 100000, "CONSUMPTION_SCHEMA")
    row = {"scope": c.clone(scope), "scope_sha256": c.digest(c.canonical(scope)),
           "started_at": start, "observed_at": c.now(),
           "present": present, "response_type": type(value).__name__,
           "notebook_identity_verified": not present, "request_spec_bound": True,
           "shape_echo_available": False, "account_identity_verified": True,
           "provider_read_count": 3, "original_endpoint_count": count,
           "assignment_list_count": len(endpoints), "consumption_assignment_count": consumption,
           "assignment_endpoint_ids_unique": True, "atomic_provider_snapshot": False}
    c.validate_observation(row, scope, row["observed_at"])
    budget.endpoint_observations.append(row)
    return row, assignment

