"""Existing official SDK/Jupyter ports only; no allocation or execution API.

Unassign is one authorized normal release attempt, never proof of completion.
Only two fresh typed exact-notebook/endpoint absence observations can complete
the resource closure. Account-wide runtime count alone is never sufficient.
"""
import base64
import uuid
from urllib.parse import quote
import cpu600_stage_current_contract_v2 as c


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


def present_preconditions(backend, assignment, snapshot, budget, api):
    scope, record, job = snapshot["scope"], snapshot["original_manager"], snapshot["job"]
    account(backend, scope)
    kernels = call(budget, "owned_kernel_idle_get",
                   lambda: backend.jupyter(assignment, "GET", "/api/kernels"))
    c.need(type(kernels) is list and len(kernels) == 1 and type(kernels[0]) is dict
           and kernels[0].get("id") == scope["kernel_id"]
           and kernels[0].get("execution_state") == "idle"
           and scope["kernel_id"] not in record.get("baseline_kernel_ids", []),
           "FOREIGN_OR_BUSY_KERNEL")
    sessions = call(budget, "owned_session_get",
                    lambda: backend.jupyter(assignment, "GET", "/api/sessions"))
    c.need(type(sessions) is list and len(sessions) == 1 and type(sessions[0]) is dict,
           "FOREIGN_OR_EXTRA_SESSION")
    session = sessions[0]
    c.need(session.get("id") == scope["server_session_id"]
           and session.get("path") == record["kernel_path"]
           and session.get("kernel", {}).get("id") == scope["kernel_id"],
           "OWNED_SESSION_JOIN")
    stage = job["remote_dir"] + ".private-inputs-cpu600-v1"
    target = stage + "/claim.json"
    route = "/api/contents/" + quote(target.strip("/"), safe="/")
    value = call(budget, "original_stage_claim_get",
                 lambda: backend.jupyter(assignment, "GET", route))
    c.need(type(value) is dict and value.get("type") == "file"
           and value.get("name") == "claim.json"
           and value.get("path") in (target, target.strip("/"))
           and type(value.get("content")) is str, "STAGE_CLAIM_RESPONSE")
    encoded = value["content"]
    c.need(len(encoded.encode()) <= 131072, "STAGE_CLAIM_CAP")
    if value.get("format") == "base64":
        raw = base64.b64decode(encoded, validate=True)
    else:
        c.need(value.get("format") == "text", "STAGE_CLAIM_FORMAT")
        raw = encoded.encode()
    c.need(len(raw) <= 65536, "STAGE_CLAIM_CAP")
    expected = {k: job[k] for k in ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")}
    expected.update(private_inputs=job["private_input"]["contract"], code_sha256=job["code_sha256"])
    c.need(c.exact(c.unique(raw), expected), "STAGE_CLAIM_IDENTITY")
    # Missing status is not the proof of non-dispatch. The complete source-bound
    # phase language is required first; this typed 404 is an additional live gate.
    route = "/api/contents/" + quote(job["remote_dir"].strip("/"), safe="/")
    absent = False
    try:
        call(budget, "science_namespace_get",
             lambda: backend.jupyter(assignment, "GET", route))
    except BaseException as exc:
        if type(exc) is api.BootstrapError and exc.code == "JUPYTER_HTTP_404":
            absent = True
        else:
            raise
    c.need(absent, "SCIENCE_NAMESPACE_PRESENT_OR_UNKNOWN")
    result = {"scope": c.clone(scope), "owned_kernel_idle": True,
              "only_owned_session": True, "stage_claim_bytes": len(raw),
              "stage_claim_sha256": c.digest(raw), "science_namespace_typed_404": True,
              "partial_archive_read_or_removed": False, "atomic_provider_snapshot": False,
              "checked_at": c.now()}
    budget.present_checks.append(result)
    return result


def release_once(backend, scope, budget):
    account(backend, scope)
    value = call(budget, "normal_unassign", lambda: backend.unassign(scope["endpoint"]))
    return {"effect": "unassign", "status": "returned",
            "endpoint": scope["endpoint"], "at": c.now(),
            "return_value_retained": value is None,
            "completion_proven_by_return": False}

