#!/usr/bin/env python3
"""Safe, noninteractive bootstrap for a fixed Hepta Colab runtime and kernel.

The public REST API is used only for account eligibility reads. Runtime
allocation uses the pinned official SDK, once per durable request key. A
dedicated Jupyter session path gives a read-only way to reconcile an uncertain
kernel creation; no existing user kernel is adopted, restarted, or deleted.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from dataclasses import asdict
from datetime import datetime, timezone
import fcntl
import hashlib
import io
import json
import logging
import math
import os
from pathlib import Path
import re
import stat
import sys
import sqlite3
import time
from contextlib import nullcontext
import stale_bound_contract as stale_bound
import stage_absence_contract as stage_absence
from stage_failure_evidence import ContinuationError
import uuid
from urllib.parse import quote, urlsplit

from hepta_colab import (Profile, Ledger, ACTIVE, canonical, cached_credentials, cached_account,
                         read_only_ledger, AuthRequired, IntegrityError)
from authorize_colab import AuthFailure, authorize, _open_status_parent
import resource_profiles as resources
from provision_history_scan import scan_kernel_unknown_locked

REST_BASE = "https://colaboratory.googleapis.com/v1beta/"
VALID_ACCELERATORS = frozenset({"NONE", "T4", "L4", "A100", "H100", "G4"})
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,255}$")
SAFE_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
TIERS = frozenset({"SUBSCRIPTION_TIER_FREE", "SUBSCRIPTION_TIER_PRO",
                  "SUBSCRIPTION_TIER_PRO_PLUS", "SUBSCRIPTION_TIER_UNSPECIFIED"})


class BootstrapError(Exception):
    def __init__(self, code):
        self.code = code


class AllocationRefused(BootstrapError):
    """The official SDK confirmed HTTP 412 with no assignment returned."""


def now():
    return datetime.now(timezone.utc).isoformat()


def identifier(value, code="INVALID_REMOTE_IDENTIFIER"):
    if not isinstance(value, str) or not SAFE_ID.fullmatch(value):
        raise BootstrapError(code)
    return value


def enum_name(value):
    return getattr(value, "name", str(value))


def private_write(path, value, *, no_clobber=False):
    """Atomic, fsynced 0600 write through a validated pinned parent fd."""
    data = canonical(value) + b"\n"
    if len(data) > 1048576:
        raise BootstrapError("STATE_TOO_LARGE")
    fd, name = _open_status_parent(str(path))
    temp_name = ".bootstrap-" + uuid.uuid4().hex
    try:
        outfd = os.open(temp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                        os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=fd)
        with os.fdopen(outfd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if no_clobber:
            try:
                os.link(temp_name, name, src_dir_fd=fd, dst_dir_fd=fd,
                        follow_symlinks=False)
            except FileExistsError:
                previous = private_read(path)
                if canonical(previous) != canonical(value):
                    raise BootstrapError("STATE_DESTINATION_CONFLICT") from None
        else:
            os.replace(temp_name, name, src_dir_fd=fd, dst_dir_fd=fd)
        os.fsync(fd)
    finally:
        try:
            os.unlink(temp_name, dir_fd=fd)
        except FileNotFoundError:
            pass
        os.close(fd)


def private_read(path):
    fd, name = _open_status_parent(str(path))
    try:
        source = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
                         dir_fd=fd)
        with os.fdopen(source, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or info.st_nlink != 1 or info.st_mode & 0o077):
                raise BootstrapError("STATE_FILE_NOT_PRIVATE")
            data = stream.read(1048577)
        if len(data) > 1048576:
            raise BootstrapError("STATE_TOO_LARGE")
        return json.loads(data)
    finally:
        os.close(fd)


class Journal:
    def __init__(self, root):
        self.root = Path(root)
        if not self.root.is_absolute():
            raise BootstrapError("STATE_DIRECTORY_MUST_BE_ABSOLUTE")
        # Validate ancestors before mkdir; never follow a symlink through an
        # attacker-writable parent. Parent must already exist.
        probe = self.root / (".validate-" + uuid.uuid4().hex) if self.root.exists() else self.root
        fd, _ = _open_status_parent(str(probe))
        os.close(fd)
        self.root.mkdir(mode=0o700, exist_ok=True)
        if self.root.is_symlink():
            raise BootstrapError("STATE_DIRECTORY_UNSAFE")
        info = self.root.stat()
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise BootstrapError("STATE_DIRECTORY_NOT_PRIVATE")
        self.provision = self.root / "provisioning"
        self.credentials = self.root / "credentials"
        for path in (self.provision, self.credentials):
            path.mkdir(mode=0o700, exist_ok=True)
            if path.is_symlink() or path.stat().st_uid != os.geteuid() or path.stat().st_mode & 0o077:
                raise BootstrapError("STATE_DIRECTORY_NOT_PRIVATE")
        self.state_file = self.credentials / "sessions.json"

    @contextmanager
    def locked(self):
        lock_path = self.root / "bootstrap.lock"
        parent, name = _open_status_parent(str(lock_path))
        try:
            fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW |
                         os.O_CLOEXEC, 0o600, dir_fd=parent)
        finally:
            os.close(parent)
        try:
            info = os.fstat(fd)
            if info.st_uid != os.geteuid() or info.st_nlink != 1 or info.st_mode & 0o077:
                raise BootstrapError("STATE_LOCK_UNSAFE")
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)

    def path(self, key):
        if not isinstance(key, str) or not SAFE_KEY.fullmatch(key):
            raise BootstrapError("INVALID_REQUEST_KEY")
        return self.provision / (hashlib.sha256(key.encode()).hexdigest() + ".json")

    def load(self, key):
        try:
            value = private_read(self.path(key))
        except FileNotFoundError:
            return None
        if not isinstance(value, dict) or value.get("key") != key or value.get("schema") != 1:
            raise BootstrapError("PROVISIONING_JOURNAL_INVALID")
        return value

    def save(self, value):
        value["updated_at"] = now()
        private_write(self.path(value["key"]), value)

    def records(self):
        paths = list(self.provision.glob("*.json"))
        if len(paths) > 1024:
            raise BootstrapError("TOO_MANY_PROVISIONING_RECORDS")
        records = []
        for path in paths:
            value = private_read(path)
            if not isinstance(value, dict) or value.get("schema") != 1 or self.path(value.get("key")) != path:
                raise BootstrapError("PROVISIONING_JOURNAL_INVALID")
            records.append(value)
        return records

    def save_session(self, record, assignment):
        from colab_cli.state import SessionState
        info = assignment.runtime_proxy_info
        session = SessionState(name=record["session_name"], token=info.token,
            url=info.url, endpoint=record["endpoint"],
            token_expires_at=info.expires_at(),
            variant=record["actual_spec"]["variant"],
            accelerator=record["actual_spec"]["accelerator"],
            machine_shape=record["actual_spec"]["shape"],
            kernel_id=record["kernel_id"], session_id=record["client_session_id"])
        try:
            sessions = private_read(self.state_file)
        except FileNotFoundError:
            sessions = {}
        if not isinstance(sessions, dict):
            raise BootstrapError("SESSION_STORE_INVALID")
        previous = sessions.get(session.name)
        if previous and any(previous.get(k) != getattr(session, k)
                            for k in ("endpoint", "kernel_id", "session_id")):
            raise BootstrapError("SESSION_STORE_IDENTITY_CONFLICT")
        sessions[session.name] = session.model_dump(mode="json")
        private_write(self.state_file, sessions)


class Backend:
    def __init__(self, expected_email=None, quota_project=None):
        if quota_project is not None and not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", quota_project):
            raise BootstrapError("INVALID_QUOTA_PROJECT")
        self.quota_project = quota_project
        logging.disable(logging.CRITICAL)
        self.account = authorize(argparse.Namespace(expected_account=expected_email,
            non_interactive=True, open_browser=False, status_file=None), io.StringIO(), io.StringIO())
        from colab_cli.client import Client, Prod
        from google.auth.transport.requests import AuthorizedSession
        # Explicitly disable AuthorizedSession's auth retry: a mutation must
        # never be replayed automatically after an uncertain response.
        creds = cached_credentials("oauth2")
        actual_account = cached_account(creds)
        if actual_account["email"].casefold() != self.account["account_email"].casefold():
            raise BootstrapError("AUTH_ACCOUNT_CHANGED_DURING_BOOTSTRAP")
        self.session = AuthorizedSession(creds, max_refresh_attempts=0)
        os.environ["COLAB_CLI_ASSIGN_RETRIES"] = "0"
        os.environ["COLAB_CLI_REQUEST_TIMEOUT"] = "45"
        self.client = Client(Prod(), self.session)

    def close(self):
        self.session.close()

    def read_rest(self, resource):
        try:
            headers = {}
            if self.quota_project:
                headers["x-goog-user-project"] = self.quota_project
            with self.session.get(REST_BASE + resource, timeout=(10, 25), headers=headers,
                                  allow_redirects=False, stream=True) as response:
                chunks, size = [], 0
                for chunk in response.iter_content(65536):
                    size += len(chunk)
                    if size > 1048576:
                        raise BootstrapError("PUBLIC_API_RESPONSE_TOO_LARGE")
                    chunks.append(chunk)
                raw = json.loads(b"".join(chunks))
                if response.status_code != 200:
                    code = "PUBLIC_API_HTTP_" + str(response.status_code)
                    # Only fixed Google error reasons are exposed, never raw
                    # messages, URLs, headers or arbitrary error metadata.
                    for detail in raw.get("error", {}).get("details", []):
                        if isinstance(detail, dict) and detail.get("reason") in {
                            "SERVICE_DISABLED", "USER_PROJECT_DENIED",
                            "ACCESS_TOKEN_SCOPE_INSUFFICIENT", "BILLING_DISABLED",
                        }:
                            code = "PUBLIC_API_" + detail["reason"]
                            break
                    return {"status": "unavailable", "error_code": code}
            if resource == "subscription":
                tier = raw.get("tier")
                if tier not in TIERS:
                    raise BootstrapError("PUBLIC_API_SCHEMA_INVALID")
                return {"status": "available", "tier": tier}
            specs = []
            if not isinstance(raw.get("runtimeSpecs"), list):
                raise BootstrapError("PUBLIC_API_SCHEMA_INVALID")
            for item in raw["runtimeSpecs"]:
                key = item.get("key", {})
                variant = {"VARIANT_CPU": "DEFAULT", "VARIANT_GPU": "GPU",
                           "VARIANT_TPU": "TPU"}.get(key.get("variant"))
                shape = {"SHAPE_STANDARD": "STANDARD", "SHAPE_HIGHMEM": "HIGH_RAM"}.get(key.get("shape"))
                accelerator = key.get("accelerator")
                # Google protobuf JSON omits a scalar boolean when false.
                # Absence is ineligible, never an implicit eligibility grant.
                eligible = item.get("eligible", False)
                if variant is None or shape is None or not isinstance(eligible, bool):
                    raise BootstrapError("PUBLIC_API_SCHEMA_INVALID")
                if not isinstance(accelerator, str) or not re.fullmatch(r"[A-Z0-9_-]{1,32}", accelerator):
                    raise BootstrapError("PUBLIC_API_SCHEMA_INVALID")
                specs.append({"variant": variant, "accelerator": accelerator,
                              "shape": shape, "eligible": eligible})
            return {"status": "available", "runtime_specs": specs}
        except BootstrapError as exc:
            return {"status": "unavailable", "error_code": exc.code}
        except Exception:
            return {"status": "unavailable", "error_code": "PUBLIC_API_READ_FAILED"}

    def assignments(self):
        return self.client.list_assignments()

    def inventory(self):
        try:
            usage = self.client.get_consumption_user_info()
            balance, rate = float(usage.paid_compute_units_balance), float(usage.consumption_rate_hourly)
            count = usage.assignments_count
            if (not math.isfinite(balance) or not math.isfinite(rate)
                    or type(count) is not int or count < 0):
                raise BootstrapError("CONSUMPTION_SCHEMA_INVALID")
            consumption = {"status": "available", "paid_compute_units_balance": balance,
                           "consumption_rate_hourly": rate, "assignments_count": count}
        except Exception:
            consumption = {"status": "unavailable", "error_code": "CONSUMPTION_READ_FAILED"}
        try:
            assignments = {"status": "available", "runtimes": [assignment_projection(a) for a in self.assignments()]}
        except Exception:
            assignments = {"status": "unavailable", "error_code": "ASSIGNMENTS_READ_FAILED"}
        return {"status": "observed", "account": self.account, "observed_at": now(),
                "subscription": self.read_rest("subscription"),
                "eligibility": self.read_rest("runtimespecs"),
                "consumption": consumption, "assignments": assignments}

    def assign(self, notebook_hash, spec):
        from colab_cli.client import Accelerator, Shape, Variant, TooManyAssignmentsError
        # Overwrite even if a caller changed its environment after construction.
        os.environ["COLAB_CLI_ASSIGN_RETRIES"] = "0"
        try:
            return self.client.assign(uuid.UUID(notebook_hash), Variant[spec["variant"]],
                                      Accelerator[spec["accelerator"]], Shape[spec["shape"]])
        except TooManyAssignmentsError:
            # The pinned SDK raises this only for the allocation POST's HTTP 412.
            # That is an explicit refusal, unlike a timeout or gateway failure.
            raise AllocationRefused("ALLOCATION_REFUSED_PRECONDITION") from None

    def reconcile_assignment(self, notebook_hash, spec):
        from colab_cli.client import Accelerator, Shape, Variant, Assignment
        value = self.client._get_assignment(uuid.UUID(notebook_hash), Variant[spec["variant"]],
                                            Accelerator[spec["accelerator"]], Shape[spec["shape"]])
        return value if isinstance(value, Assignment) else None

    def confirm_allocation_absence(self, key, notebook_hash, spec, resource_sha256):
        """Read scoped current absence; this never calls assign or unassign."""
        from colab_cli.client import (Accelerator, Shape, Variant, GetAssignmentResponse,
                                      uuid_to_web_safe_base64)
        if self.account.get("status") != "authorized":
            raise BootstrapError("ALLOCATION_ABSENCE_ACCOUNT_UNVERIFIED")
        scope = absence_scope(key, self.account["account_email"], notebook_hash,
                              spec, resource_sha256)
        started = now()
        notebook = uuid.UUID(notebook_hash)
        value = self.client._get_assignment(notebook, Variant[spec["variant"]],
                                            Accelerator[spec["accelerator"]], Shape[spec["shape"]])
        if (not isinstance(value, GetAssignmentResponse)
                or value.nbh != uuid_to_web_safe_base64(notebook)
                or value.acc.casefold() != spec["accelerator"].casefold()
                or value.variant.value != spec["variant"]):
            raise BootstrapError("ALLOCATION_ABSENCE_NOT_CONFIRMED")
        inventory = list(self.assignments())
        count = self.client.get_consumption_user_info().assignments_count
        if inventory or type(count) is not int or count != 0:
            raise BootstrapError("ALLOCATION_ABSENCE_INVENTORY_CONFLICT")
        # The SDK response echoes notebook/variant/accelerator, but not shape.
        # Shape is bound to the original GET arguments; empty inventory is account-wide.
        return {"schema": "colab-current-allocation-absence-v2", "scope": scope,
                "scope_sha256": hashlib.sha256(canonical(scope)).hexdigest(),
                "read_started_at": started, "observed_at": now(),
                "response_type": "GetAssignmentResponse",
                "notebook_identity_verified": True, "variant_accelerator_identity_verified": True,
                "request_spec_bound": True, "shape_echo_available": False,
                "account_identity_verified": True, "provider_read_count": 3,
                "assignment_list_count": 0, "consumption_assignment_count": 0}


    def confirm_bound_endpoint_absence(self, record):
        """New endpoint-scoped proof; old allocation absence code is unchanged."""
        stale_bound.original_manager(record)
        if (self.account.get("status") != "authorized" or
                self.account.get("account_email", "").casefold() != record["account_email"].casefold()):
            raise BootstrapError("STALE_BOUND_ACCOUNT_UNVERIFIED")
        from colab_cli.client import (Accelerator, Shape, Variant, GetAssignmentResponse,
                                      uuid_to_web_safe_base64)
        started = now()
        notebook = uuid.UUID(record["notebook_hash"])
        spec = record["requested_spec"]
        value = self.client._get_assignment(notebook, Variant[spec["variant"]],
                                            Accelerator[spec["accelerator"]], Shape[spec["shape"]])
        if (not isinstance(value, GetAssignmentResponse)
                or value.nbh != uuid_to_web_safe_base64(notebook)
                or value.acc.casefold() != spec["accelerator"].casefold()
                or value.variant.value != spec["variant"]):
            raise BootstrapError("STALE_BOUND_NOTEBOOK_ABSENCE_NOT_CONFIRMED")
        inventory = list(self.assignments())
        if len(inventory) > 64:
            raise BootstrapError("STALE_BOUND_INVENTORY_CAP")
        endpoints = [identifier(item.endpoint) for item in inventory]
        if len(endpoints) != len(set(endpoints)):
            raise BootstrapError("STALE_BOUND_DUPLICATE_ASSIGNMENTS")
        if endpoints.count(record["endpoint"]) != 0:
            raise BootstrapError("STALE_BOUND_ORIGINAL_ENDPOINT_PRESENT")
        consumption = self.client.get_consumption_user_info().assignments_count
        if type(consumption) is not int or not 0 <= consumption <= 100000:
            raise BootstrapError("STALE_BOUND_CONSUMPTION_SCHEMA")
        scope = stale_bound.scope(record)
        evidence = {"schema": stale_bound.OBS_SCHEMA, "scope": scope,
            "scope_sha256": stale_bound.digest(scope), "read_started_at": started, "observed_at": now(),
            "response_type": "GetAssignmentResponse", "notebook_identity_verified": True,
            "variant_accelerator_identity_verified": True, "request_spec_bound": True,
            "shape_echo_available": False, "account_identity_verified": True, "provider_read_count": 3,
            "original_endpoint_count": 0, "assignment_list_count": len(endpoints),
            "consumption_assignment_count": consumption, "assignment_endpoint_ids_unique": True,
            "global_account_idle_claimed": False, "new_allocation_authority": False,
            "foreign_resources_mutated": False}
        stale_bound.observation(evidence, now())
        return evidence

    def jupyter(self, assignment, method, route, body=None):
        import requests
        info = assignment.runtime_proxy_info
        parsed = urlsplit(info.url)
        host = parsed.hostname or ""
        # October 2026 Colab proxies moved to *.prod.r.colab.dev.
        # Bind that origin to the exact assignment ID before sending its token.
        assigned_prefix = "8080-" + identifier(assignment.endpoint) + "-"
        current_colab_proxy = (host.startswith(assigned_prefix)
                               and host.endswith(".prod.r.colab.dev"))
        if (parsed.scheme != "https" or parsed.username or parsed.password or parsed.query
                or parsed.fragment or parsed.port not in (None, 443)
                or not (host.endswith(".googleusercontent.com")
                        or host == "colab.research.google.com"
                        or host.endswith(".colab.google")
                        or current_colab_proxy)):
            raise BootstrapError("RUNTIME_CONNECTION_ORIGIN_UNVERIFIED")
        url = info.url.rstrip("/") + route
        # Runtime credentials go only to the API-returned HTTPS origin. No
        # Google account bearer token is sent to the Jupyter proxy.
        headers = {"X-Colab-Runtime-Proxy-Token": info.token,
                   "X-Colab-Client-Agent": "colab-cli", "Accept": "application/json"}
        with requests.request(method, url, headers=headers, params={"authuser": "0"},
                              json=body, timeout=(10, 45), allow_redirects=False,
                              stream=True) as response:
            if response.status_code not in (200, 201, 204):
                raise BootstrapError("JUPYTER_HTTP_" + str(response.status_code))
            chunks, size = [], 0
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > 1048576:
                    raise BootstrapError("JUPYTER_RESPONSE_TOO_LARGE")
                chunks.append(chunk)
            return json.loads(b"".join(chunks)) if chunks else None

    def unassign(self, endpoint):
        self.client.unassign(endpoint)


def assignment_projection(assignment):
    variant, accelerator, shape = (enum_name(getattr(assignment, name))
                                   for name in ("variant", "accelerator", "machine_shape"))
    if variant not in ("DEFAULT", "GPU", "TPU") or shape not in ("STANDARD", "HIGH_RAM"):
        raise BootstrapError("ASSIGNMENT_SCHEMA_INVALID")
    if not re.fullmatch(r"[A-Z0-9_-]{1,32}", accelerator):
        raise BootstrapError("ASSIGNMENT_SCHEMA_INVALID")
    return {"endpoint": identifier(assignment.endpoint), "variant": variant,
            "accelerator": accelerator, "shape": shape}


def inventory_capacity_evidence(inventory):
    """Compare two current readouts; this is not an atomic allocation proof."""
    evidence = {"schema": "hepta.inventory.capacity.v1", "status": "unverified",
                "list_count": None, "reported_count": None,
                "atomic_snapshot": False, "allocation_guarantee": False}
    if type(inventory) is not dict:
        return dict(evidence, reason="INVENTORY_SCHEMA_INVALID")
    assignments = inventory.get("assignments")
    consumption = inventory.get("consumption")
    if type(assignments) is not dict or assignments.get("status") != "available":
        return dict(evidence, reason="ASSIGNMENTS_UNAVAILABLE")
    runtimes = assignments.get("runtimes")
    if type(runtimes) is not list or any(type(row) is not dict for row in runtimes):
        return dict(evidence, reason="ASSIGNMENTS_SCHEMA_INVALID")
    evidence["list_count"] = len(runtimes)
    if type(consumption) is not dict or consumption.get("status") != "available":
        return dict(evidence, reason="CONSUMPTION_UNAVAILABLE")
    count = consumption.get("assignments_count")
    if type(count) is not int or count < 0:
        return dict(evidence, reason="CONSUMPTION_COUNT_INVALID")
    evidence["reported_count"] = count
    if count != len(runtimes):
        return dict(evidence, status="contradictory", reason="ASSIGNMENT_COUNT_CONFLICT")
    return dict(evidence, status="consistent", reason="TWO_READOUTS_AGREE")


def public_allocation_first_failure(value):
    """Allow only bounded stage/type facts, never exception text or repr."""
    if type(value) is not dict or set(value) != {"schema", "stage", "kind"}:
        return None
    if value.get("schema") != "hepta.allocation.first-failure.v1":
        return None
    stages = {"sdk_assign", "endpoint_identity", "ownership_record", "inventory_confirmation"}
    kinds = {"TimeoutError", "ConnectionError", "ConnectionAbortedError",
             "ConnectionRefusedError", "ConnectionResetError", "BrokenPipeError",
             "FileNotFoundError", "PermissionError", "OSError", "ValueError",
             "TypeError", "RuntimeError", "BootstrapError", "AllocationRefused",
             "other_exception"}
    if type(value.get("stage")) is not str or value["stage"] not in stages:
        return None
    if type(value.get("kind")) is not str or value["kind"] not in kinds:
        return None
    return dict(value)


def retain_allocation_first_failure(record, error, stage):
    # The original exception's message, repr, args and arbitrary class name are
    # never inspected. Existing requests are never sent through this helper.
    kinds = {TimeoutError: "TimeoutError", ConnectionError: "ConnectionError",
             ConnectionAbortedError: "ConnectionAbortedError",
             ConnectionRefusedError: "ConnectionRefusedError",
             ConnectionResetError: "ConnectionResetError", BrokenPipeError: "BrokenPipeError",
             FileNotFoundError: "FileNotFoundError", PermissionError: "PermissionError",
             OSError: "OSError", ValueError: "ValueError", TypeError: "TypeError",
             RuntimeError: "RuntimeError", BootstrapError: "BootstrapError",
             AllocationRefused: "AllocationRefused"}
    value = {"schema": "hepta.allocation.first-failure.v1", "stage": stage,
             "kind": kinds.get(type(error), "other_exception")}
    if public_allocation_first_failure(value) is None:
        raise BootstrapError("ALLOCATION_DIAGNOSTIC_INTERNAL_SCHEMA_INVALID")
    record.setdefault("allocation_first_failure", value)


def select_resource(inventory, kind, accelerator="auto", shape="standard"):
    wanted = {"variant": "DEFAULT" if kind == "cpu" else "GPU",
              "shape": "STANDARD" if shape == "standard" else "HIGH_RAM"}
    if accelerator != "auto":
        wanted["accelerator"] = accelerator
    elif kind == "cpu":
        wanted["accelerator"] = "NONE"
    if kind == "cpu" and wanted.get("accelerator") != "NONE":
        raise BootstrapError("CPU_ACCELERATOR_MUST_BE_NONE")
    capacity = inventory_capacity_evidence(inventory)
    if capacity["status"] != "consistent":
        raise BootstrapError("INVENTORY_CAPACITY_CONFLICT" if capacity["status"] == "contradictory"
                             else "INVENTORY_CAPACITY_UNVERIFIED")
    rank = {"NONE": 0, "T4": 1, "L4": 2, "G4": 3, "A100": 4, "H100": 5}
    def matches(s):
        return s.get("accelerator") in VALID_ACCELERATORS and all(s.get(k) == v for k, v in wanted.items())
    existing = sorted((s for s in inventory["assignments"].get("runtimes", []) if matches(s)),
                      key=lambda s: (rank[s["accelerator"]], s["endpoint"]))
    if inventory["assignments"].get("status") != "available":
        raise BootstrapError("EXISTING_RUNTIME_INVENTORY_REQUIRED")
    if existing:
        return {"source": "existing_assignment", "endpoint": existing[0]["endpoint"],
                "spec": {k: existing[0][k] for k in ("variant", "accelerator", "shape")},
                "eligibility_evidence": "currently_assigned_to_verified_account"}
    if capacity["reported_count"] != 0:
        # A current nonmatching runtime is not authority to allocate another.
        raise BootstrapError("EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING")
    if inventory["eligibility"].get("status") != "available":
        raise BootstrapError("ELIGIBILITY_API_UNAVAILABLE")
    eligible = sorted((s for s in inventory["eligibility"]["runtime_specs"]
                       if s.get("eligible") is True and matches(s)),
                      key=lambda s: rank[s["accelerator"]])
    if not eligible:
        raise BootstrapError("NO_ELIGIBLE_MATCHING_SPEC")
    return {"source": "eligible_new_runtime", "spec": {k: eligible[0][k]
            for k in ("variant", "accelerator", "shape")},
            "eligibility_evidence": "public_runtime_specs_eligible_true"}


def absence_scope(key, account_email, notebook_hash, spec, resource_sha256):
    """Bind current absence to one original request, account and resource intent."""
    if (type(key) is not str or not SAFE_KEY.fullmatch(key)
            or type(account_email) is not str or not account_email.strip()
            or type(notebook_hash) is not str
            or str(uuid.UUID(notebook_hash)) != notebook_hash
            or type(spec) is not dict or set(spec) != {"variant", "accelerator", "shape"}
            or any(type(spec[k]) is not str for k in spec)
            or spec["variant"] not in ("DEFAULT", "GPU", "TPU")
            or spec["accelerator"] not in VALID_ACCELERATORS
            or spec["shape"] not in ("STANDARD", "HIGH_RAM")
            or type(resource_sha256) is not str
            or not re.fullmatch(r"[0-9a-f]{64}", resource_sha256)):
        raise BootstrapError("ALLOCATION_ABSENCE_SCOPE_INVALID")
    return {"key": key, "notebook_hash": notebook_hash, "requested_spec": dict(spec),
            "account_identity_sha256": hashlib.sha256(
                ("colab:" + account_email.strip().casefold()).encode()).hexdigest(),
            "resource_contract_sha256": resource_sha256}


def absence_time(value):
    if type(value) is not str:
        raise BootstrapError("ALLOCATION_ABSENCE_TIME_INVALID")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None or result.utcoffset() is None:
        raise BootstrapError("ALLOCATION_ABSENCE_TIME_INVALID")
    return result.astimezone(timezone.utc)


def validate_absence(evidence, scope, checked_at, maximum_age):
    """The three reads are sequential observations, not an atomic provider snapshot."""
    expected = {"schema", "scope", "scope_sha256", "read_started_at", "observed_at",
                "response_type", "notebook_identity_verified",
                "variant_accelerator_identity_verified", "request_spec_bound",
                "shape_echo_available", "account_identity_verified",
                "provider_read_count", "assignment_list_count",
                "consumption_assignment_count"}
    if (type(evidence) is not dict or set(evidence) != expected
            or evidence["schema"] != "colab-current-allocation-absence-v2"
            or canonical(evidence["scope"]) != canonical(scope)
            or evidence["scope_sha256"] != hashlib.sha256(canonical(scope)).hexdigest()
            or evidence["response_type"] != "GetAssignmentResponse"
            or any(evidence[k] is not True for k in (
                "notebook_identity_verified", "variant_accelerator_identity_verified",
                "request_spec_bound", "account_identity_verified"))
            or evidence["shape_echo_available"] is not False
            or any(type(evidence[k]) is not int or evidence[k] != value for k, value in (
                ("provider_read_count", 3), ("assignment_list_count", 0),
                ("consumption_assignment_count", 0)))):
        raise BootstrapError("ALLOCATION_ABSENCE_NOT_CONFIRMED")
    started, observed = (absence_time(evidence[k]) for k in ("read_started_at", "observed_at"))
    if not 0 <= (observed - started).total_seconds() <= 60:
        raise BootstrapError("ALLOCATION_ABSENCE_READ_WINDOW_INVALID")
    if not 0 <= (checked_at - observed).total_seconds() <= maximum_age:
        raise BootstrapError("ALLOCATION_ABSENCE_EVIDENCE_STALE")
    return started, observed


def absence_record_eligible(record, phase):
    return (record.get("phase") == phase
            and record.get("owned_runtime") is False and record.get("owned_kernel") is False
            and all(record.get(k) is None for k in (
                "endpoint", "kernel_id", "server_session_id", "profile_path", "profile_hash"))
            and type(record.get("runtime_submit_attempts")) is int
            and record["runtime_submit_attempts"] == 1
            and type(record.get("kernel_submit_attempts")) is int
            and record["kernel_submit_attempts"] == 0
            and type(record.get("release_submit_attempts", 0)) is int
            and record.get("release_submit_attempts", 0) == 0)


def validate_absence_retirement(record):
    """A terminal label alone is insufficient; reread the full scoped proof."""
    try:
        if not absence_record_eligible(record, "allocation_absent"):
            raise ValueError()
        proof = record["allocation_reconciliation"]
        proof_keys = {"schema", "reason", "original_phase", "original_error_code", "scope_sha256",
                      "at", "historical_allocation_outcome", "current_allocation_absence_verified",
                      "original_request_must_not_be_replayed", "atomic_provider_snapshot",
                      "future_allocation_impossibility_proven", "age_gate_role"}
        if (type(proof) is not dict or set(proof) != proof_keys
                or proof["schema"] != "colab-current-absence-retirement-v2"
                or proof["reason"] != "two_scoped_typed_absence_and_empty_account_inventory_observations"
                or proof["original_phase"] != "allocation_unknown"
                or proof["historical_allocation_outcome"] != "unknown"
                or proof["current_allocation_absence_verified"] is not True
                or proof["original_request_must_not_be_replayed"] is not True
                or proof["atomic_provider_snapshot"] is not False
                or proof["future_allocation_impossibility_proven"] is not False
                or proof["age_gate_role"] != "stability_only"):
            raise ValueError()
        scope = absence_scope(record["key"], record["account_email"], record["notebook_hash"],
                              record["requested_spec"], resources.from_record(record)["sha256"])
        digest = hashlib.sha256(canonical(scope)).hexdigest()
        checked_at = absence_time(proof["at"])
        if not 300 <= (checked_at - absence_time(record["created_at"])).total_seconds() <= 366 * 86400:
            raise ValueError()
        saved = record["allocation_absence_observations"]
        if (type(saved) is not dict or set(saved) != {"scope_sha256", "observations"}
                or saved["scope_sha256"] != digest or proof["scope_sha256"] != digest
                or type(saved["observations"]) is not list or len(saved["observations"]) != 2):
            raise ValueError()
        _, first = validate_absence(saved["observations"][0], scope, checked_at, 600)
        started, second = validate_absence(saved["observations"][1], scope, checked_at, 60)
        if not 2 <= (second - first).total_seconds() <= 600 or started < first:
            raise ValueError()
    except Exception:
        raise BootstrapError("ALLOCATION_ABSENCE_RETIREMENT_INVALID") from None


def public_record(record):
    if record.get("phase") == "cpu600_stage_close_current_v2":
        from cpu600_stage_current_contract_v2 import public_manager
        return public_manager(record)
    if record.get("phase") == "cpu600_stage_close_v1":
        from cpu600_stage_contract_v1 import public_manager
        return public_manager(record)
    if record.get("phase") == stage_absence.PHASE:
        return stage_absence.public_retirement(record)
    if record.get("phase") == stale_bound.MANAGER_PHASE:
        stale_bound.validate_manager_terminal(record)
        return json.loads(canonical(record))
    keys = ("key", "phase", "account_email", "notebook_hash", "endpoint", "requested_spec",
            "actual_spec", "owned_runtime", "owned_kernel", "kernel_id", "client_session_id",
            "server_session_id", "session_name", "profile_path", "profile_hash", "error_code",
            "created_at", "updated_at", "runtime_submit_attempts", "kernel_submit_attempts",
            "release_submit_attempts", "jobs_state_dir", "refusal_http_status", "refusal_source",
            "cleanup_reason", "never_dispatched", "cleanup_evidence",
            "jobs_ledger_initialized_before_kernel", "resource_contract",
            "bound_resource_contract_sha256", "allocation_absence_observations",
            "allocation_reconciliation", "absence_observation_error")
    result = {key: record[key] for key in keys if key in record}
    first_failure = public_allocation_first_failure(record.get("allocation_first_failure"))
    if first_failure is not None:
        result["allocation_first_failure"] = first_failure
    return result


class ReconcileDiagnostic:
    """One invocation's bounded enums; never serialize exception text or args."""
    STAGES = frozenset({"backend_construction", "journal_construction",
        "manager_construction", "journal_lock_entry", "record_validation",
        "reconcile", "allocation_observation", "preflight_failure_save",
        "journal_lock_exit", "backend_close"})

    def __init__(self):
        self.stage = "backend_construction"
        self.error = self.traceback = self.first = None
        self.secondary = []

    @staticmethod
    def item(error, stage):
        # Exact type identity, not __str__, repr, args, or an arbitrary name.
        kinds = {TimeoutError: "TimeoutError", ConnectionError: "ConnectionError",
            ConnectionAbortedError: "ConnectionAbortedError",
            ConnectionRefusedError: "ConnectionRefusedError",
            ConnectionResetError: "ConnectionResetError", BrokenPipeError: "BrokenPipeError",
            FileNotFoundError: "FileNotFoundError", PermissionError: "PermissionError",
            OSError: "OSError", ValueError: "ValueError", TypeError: "TypeError",
            RuntimeError: "RuntimeError", ImportError: "ImportError",
            ModuleNotFoundError: "ModuleNotFoundError", KeyboardInterrupt: "KeyboardInterrupt",
            SystemExit: "SystemExit", BootstrapError: "BootstrapError",
            AuthFailure: "AuthFailure", AuthRequired: "AuthRequired", IntegrityError: "IntegrityError",
            resources.ResourceProfileError: "ResourceProfileError",
            stale_bound.ContractError: "ContractError", ContinuationError: "ContinuationError"}
        return {"stage": stage if stage in ReconcileDiagnostic.STAGES else "reconcile",
                "kind": kinds.get(type(error), "other_exception")}

    def retain(self, error, stage=None):
        if self.error is None:
            self.error, self.traceback = error, error.__traceback__
            self.first = self.item(error, stage or self.stage)

    def cleanup(self, error, stage):
        # The only three secondary sites are save, lock exit, and backend close.
        if error is not self.error and len(self.secondary) < 3:
            self.secondary.append(self.item(error, stage))

    def public(self):
        return {"schema": "hepta.colab.reconcile-failure.v1",
                **self.first, "secondary": [dict(row) for row in self.secondary]}


class Manager:
    def __init__(self, journal, backend, *, reconcile_diagnostic=None):
        self.journal, self.backend = journal, backend
        self.reconcile_diagnostic = reconcile_diagnostic

    def _record(self, key):
        record = self.journal.load(key)
        if record is None:
            raise BootstrapError("PROVISIONING_REQUEST_NOT_FOUND")
        if record["account_email"].casefold() != self.backend.account["account_email"].casefold():
            raise BootstrapError("AUTH_ACCOUNT_MISMATCH")
        resources.from_record(record)
        if record.get("phase") == "cpu600_stage_close_current_v2":
            from cpu600_stage_current_contract_v2 import retained_manager
            retained_manager(record)
        if record.get("phase") == "cpu600_stage_close_v1":
            from cpu600_stage_contract_v1 import retained_manager
            retained_manager(record)
        if record.get("phase") == stage_absence.PHASE:
            stage_absence.validate_retained(record)
        if record.get("phase") == stale_bound.MANAGER_PHASE:
            stale_bound.validate_manager_terminal(record)
        if record.get("phase") == "allocation_absent":
            validate_absence_retirement(record)
        return record


    def _reconcile_absent_allocation(self, record):
        # Age is only a stability condition. Historical allocation success remains unknown.
        if (not absence_record_eligible(record, "allocation_unknown")
                or not hasattr(self.backend, "confirm_allocation_absence")):
            return False
        try:
            checked_at = absence_time(now())
            age = (checked_at - absence_time(record["created_at"])).total_seconds()
            if not 300 <= age <= 366 * 86400:
                return False
            resource_sha256 = resources.from_record(record)["sha256"]
            scope = absence_scope(record["key"], record["account_email"],
                                  record["notebook_hash"], record["requested_spec"], resource_sha256)
            evidence = self.backend.confirm_allocation_absence(
                record["key"], record["notebook_hash"], record["requested_spec"], resource_sha256)
            checked_at = absence_time(now())
            started, observed = validate_absence(evidence, scope, checked_at, 60)
        except Exception as exc:
            record.pop("allocation_absence_observations", None)
            code = getattr(exc, "code", "")
            record["absence_observation_error"] = (code if type(code) is str
                and re.fullmatch(r"[A-Z0-9_]{1,96}", code) else "ALLOCATION_ABSENCE_OBSERVATION_FAILED")
            return False
        prior = record.get("allocation_absence_observations")
        observations = []
        if (type(prior) is dict and set(prior) == {"scope_sha256", "observations"}
                and prior["scope_sha256"] == evidence["scope_sha256"]
                and type(prior["observations"]) is list and len(prior["observations"]) == 1):
            first = prior["observations"][0]
            try:
                _, first_at = validate_absence(first, scope, checked_at, 600)
                separation = (observed - first_at).total_seconds()
                if not 0 <= separation <= 600 or started < first_at:
                    raise BootstrapError("ALLOCATION_ABSENCE_OBSERVATIONS_NOT_ORDERED")
                observations = [first] if separation < 2 else [first, evidence]
            except (BootstrapError, ValueError, KeyError, TypeError):
                pass
        if not observations:
            observations = [evidence]
        record["allocation_absence_observations"] = {
            "scope_sha256": evidence["scope_sha256"], "observations": observations}
        record.pop("absence_observation_error", None)
        if len(observations) != 2:
            return False
        record["allocation_reconciliation"] = {
            "schema": "colab-current-absence-retirement-v2",
            "reason": "two_scoped_typed_absence_and_empty_account_inventory_observations",
            "original_phase": record["phase"], "original_error_code": record.get("error_code"),
            "scope_sha256": evidence["scope_sha256"], "at": now(),
            "historical_allocation_outcome": "unknown", "current_allocation_absence_verified": True,
            "original_request_must_not_be_replayed": True, "atomic_provider_snapshot": False,
            "future_allocation_impossibility_proven": False, "age_gate_role": "stability_only"}
        record["phase"] = "allocation_absent"
        record.pop("error_code", None)
        validate_absence_retirement(record)
        return True

    def readiness(self):
        """Describe the authenticated adapter, not unrelated request history."""
        return {"status": "ready", "authorized": True, "can_create": True,
                "job_profile_supported": True, "allocation_blockers": [],
                "resource_profiles": list(resources.NAMES)}

    def _assignment(self, record):
        found = [a for a in self.backend.assignments() if a.endpoint == record.get("endpoint")]
        if len(found) != 1:
            raise BootstrapError("FIXED_RUNTIME_NOT_FOUND")
        actual = assignment_projection(found[0])
        actual.pop("endpoint")
        if actual != record["requested_spec"]:
            record["actual_spec"] = actual
            record["phase"] = "allocation_mismatch"
            record["error_code"] = "ALLOCATED_SPEC_MISMATCH"
            self.journal.save(record)
            raise BootstrapError("ALLOCATED_SPEC_MISMATCH")
        record["actual_spec"] = actual
        return found[0]

    def create(self, key, kind, accelerator="auto", shape="standard", resource_profile=resources.LEGACY):
        resource_contract = resources.contract(resource_profile)
        with self.journal.locked():
            existing = self.journal.load(key)
            intent = {"kind": kind, "accelerator": accelerator, "shape": shape}
            if resource_profile != resources.LEGACY:
                intent["resource_profile"] = resource_profile
            if existing:
                record = self._record(key)
                if resources.normalized_intent(record["intent"]) != intent:
                    raise BootstrapError("REQUEST_KEY_INTENT_CONFLICT")
                # Repeating create is never another allocation or kernel POST.
                return self._reconcile(record)
            selection = select_resource(self.backend.inventory(), kind, accelerator, shape)
            record = {"schema": 1, "key": key, "intent": intent,
                "resource_contract": resource_contract,
                "account_email": self.backend.account["account_email"],
                "notebook_hash": str(uuid.uuid4()), "client_session_id": str(uuid.uuid4()),
                "kernel_path": "hepta_" + uuid.uuid4().hex + ".ipynb",
                "session_name": "hepta-" + uuid.uuid4().hex,
                "requested_spec": selection["spec"], "selection": selection,
                "owned_runtime": False, "owned_kernel": False,
                "runtime_submit_attempts": 0, "kernel_submit_attempts": 0,
                "created_at": now(), "phase": "admitted"}
            self.journal.save(record)
            if selection["source"] == "existing_assignment":
                record["endpoint"] = selection["endpoint"]
                self._assignment(record)
                record["phase"] = "runtime_ready"
                self.journal.save(record)
                return public_record(record)
            record["runtime_submit_attempts"] = 1
            record["phase"] = "allocation_unknown"
            self.journal.save(record)  # fsync before the only allocation call
            allocation_stage = "sdk_assign"
            try:
                allocated = self.backend.assign(record["notebook_hash"], record["requested_spec"])
                allocation_stage = "endpoint_identity"
                record["endpoint"] = identifier(allocated.endpoint)
                record["owned_runtime"] = True
                allocation_stage = "ownership_record"
                self.journal.save(record)  # retain ownership before inventory verification
                allocation_stage = "inventory_confirmation"
                self._assignment(record)
                record["phase"] = "runtime_ready"
                record.pop("error_code", None)
            except AllocationRefused as exc:
                retain_allocation_first_failure(record, exc, allocation_stage)
                if record.get("endpoint") or record.get("owned_runtime"):
                    # Never downgrade already observed ownership to a refusal.
                    record["error_code"] = "ALLOCATION_UNCONFIRMED"
                else:
                    record.update(phase="allocation_refused", error_code=exc.code,
                                  refusal_http_status=412, refusal_source="official_sdk_http_412")
            except Exception as exc:
                retain_allocation_first_failure(record, exc, allocation_stage)
                record["error_code"] = "ALLOCATION_UNCONFIRMED"
            self.journal.save(record)
            return public_record(record)

    def reconcile(self, key):
        diagnostic = self.reconcile_diagnostic
        try:
            if diagnostic is not None:
                diagnostic.stage = "journal_lock_entry"
            with self.journal.locked():
                try:
                    if diagnostic is not None:
                        diagnostic.stage = "record_validation"
                    record = self._record(key)
                    if record.get("phase") == stale_bound.MANAGER_PHASE:
                        # Original ownership/retirement guard is unchanged.
                        raise BootstrapError("STALE_BOUND_USE_SCOPED_INSPECT")
                    if diagnostic is not None:
                        diagnostic.stage = "reconcile"
                    result = self._reconcile(record)
                except BaseException as exc:
                    if diagnostic is not None:
                        diagnostic.retain(exc)
                    raise
                if diagnostic is not None:
                    diagnostic.stage = "journal_lock_exit"
                return result
        except BaseException as exc:
            if diagnostic is not None:
                if diagnostic.error is not None and exc is not diagnostic.error:
                    diagnostic.cleanup(exc, "journal_lock_exit")
                    raise diagnostic.error.with_traceback(diagnostic.traceback)
                diagnostic.retain(exc)
            raise

    def _reconcile(self, record):
        if record.get("phase") == "cpu600_stage_close_current_v2":
            return public_record(record)
        if record.get("phase") == "cpu600_stage_close_v1":
            return public_record(record)
        if record.get("phase") == stage_absence.PHASE:
            return stage_absence.public_retirement(record)
        if record.get("phase") == stale_bound.MANAGER_PHASE:
            stale_bound.validate_manager_terminal(record)
            return public_record(record)
        if record["phase"] in ("allocation_refused", "allocation_absent"):
            # Same-key retries preserve the explicit refusal and never reassign.
            # Historical allocation_unknown records have no such evidence and
            # intentionally continue through the original read-only reconcile.
            return public_record(record)
        if record["phase"] in ("release_unknown", "released"):
            present = any(a.endpoint == record.get("endpoint") for a in self.backend.assignments())
            if not present:
                record["phase"] = "released"
                record.pop("error_code", None)
                self.journal.save(record)
            return public_record(record)
        if not record.get("endpoint") and record["runtime_submit_attempts"]:
            if self.reconcile_diagnostic is not None:
                self.reconcile_diagnostic.stage = "allocation_observation"
            try:
                assigned = self.backend.reconcile_assignment(record["notebook_hash"], record["requested_spec"])
            except Exception as exc:
                if self.reconcile_diagnostic is not None:
                    self.reconcile_diagnostic.retain(exc)
                # An interrupted observation cannot retain a positive prior streak.
                record.pop("allocation_absence_observations", None)
                record["absence_observation_error"] = "ALLOCATION_ABSENCE_PREFLIGHT_FAILED"
                try:
                    self.journal.save(record)
                except BaseException as cleanup:
                    if self.reconcile_diagnostic is None:
                        raise  # Preserve the legacy non-instrumented caller contract.
                    self.reconcile_diagnostic.cleanup(cleanup, "preflight_failure_save")
                raise
            if self.reconcile_diagnostic is not None:
                self.reconcile_diagnostic.stage = "reconcile"
            if assigned is None:
                if self._reconcile_absent_allocation(record):
                    self.journal.save(record)
                    return public_record(record)
                record["phase"] = "allocation_unknown"
                record["error_code"] = "ALLOCATION_NOT_OBSERVED_NO_RESUBMIT"
                self.journal.save(record)
                return public_record(record)
            record["endpoint"] = identifier(assigned.endpoint)
            record["owned_runtime"] = True
            self.journal.save(record)
        if not record.get("endpoint"):
            record["error_code"] = "ADMITTED_REQUEST_REQUIRES_MANUAL_REVIEW"
            self.journal.save(record)
            return public_record(record)
        assignment = self._assignment(record)
        if record["kernel_submit_attempts"] and not record.get("kernel_id"):
            self._observe_kernel(record, assignment)
        elif record.get("kernel_id"):
            self._observe_kernel(record, assignment)
        else:
            record["phase"] = "runtime_ready"
            record.pop("error_code", None)
        self.journal.save(record)
        return public_record(record)

    def _observe_kernel(self, record, assignment):
        sessions = self.backend.jupyter(assignment, "GET", "/api/sessions")
        if not isinstance(sessions, list):
            raise BootstrapError("JUPYTER_SESSIONS_SCHEMA_INVALID")
        matching = [s for s in sessions if isinstance(s, dict) and s.get("path") == record["kernel_path"]]
        if len(matching) > 1:
            raise BootstrapError("DEDICATED_SESSION_AMBIGUOUS")
        if not matching:
            record["phase"] = "kernel_unknown"
            record["error_code"] = "KERNEL_NOT_OBSERVED_NO_RESUBMIT"
            return False
        value = matching[0]
        kernel_id = identifier(value.get("kernel", {}).get("id"))
        server_session_id = identifier(value.get("id"))
        if kernel_id in record.get("baseline_kernel_ids", []):
            raise BootstrapError("EXISTING_USER_KERNEL_WOULD_BE_ADOPTED")
        if record.get("kernel_id") and (record["kernel_id"] != kernel_id
                or record["server_session_id"] != server_session_id):
            raise BootstrapError("DEDICATED_KERNEL_IDENTITY_CHANGED")
        if not record["kernel_submit_attempts"]:
            raise BootstrapError("KERNEL_OWNERSHIP_NOT_ADMITTED")
        record.update(kernel_id=kernel_id, server_session_id=server_session_id,
                      owned_kernel=True, phase="bound" if record.get("profile_hash") else "kernel_ready")
        record.pop("error_code", None)
        return True

    def bind(self, key, profile_path, name="rog-colab", jobs_state_dir=None):
        with self.journal.locked():
            record = self._record(key)
            if record["phase"] in ("release_unknown", "released"):
                raise BootstrapError("RUNTIME_RELEASED_OR_UNCERTAIN")
            # Reconcile only; unresolved runtime creates must never allocate here.
            self._reconcile(record)
            if record["phase"] not in ("runtime_ready", "kernel_ready", "bound"):
                return public_record(record)
            path = Path(profile_path)
            fd, _ = _open_status_parent(str(path))
            os.close(fd)
            jobs_root = Path(jobs_state_dir) if jobs_state_dir else self.journal.root / "jobs"
            if not jobs_root.is_absolute():
                raise BootstrapError("JOBS_STATE_DIRECTORY_MUST_BE_ABSOLUTE")
            probe = jobs_root / (".validate-" + uuid.uuid4().hex) if jobs_root.exists() else jobs_root
            fd, _ = _open_status_parent(str(probe))
            os.close(fd)
            if record.get("jobs_state_dir") and record["jobs_state_dir"] != str(jobs_root):
                raise BootstrapError("JOBS_STATE_DIRECTORY_CONFLICT")
            if record.get("profile_path") and record["profile_path"] != str(path):
                raise BootstrapError("PROFILE_PATH_CONFLICT")
            # Establish the fixed jobs ledger before a kernel can exist or a
            # usable profile is exposed. A missing ledger after a kernel was
            # attempted is evidence loss, never permission to create an empty one.
            with read_only_ledger(jobs_root) as existing_jobs:
                missing_ledger = existing_jobs is None
            if missing_ledger:
                if (record.get("kernel_submit_attempts") != 0
                        or any(record.get(k) for k in ("owned_kernel", "kernel_id",
                                                       "profile_path", "profile_hash"))):
                    raise BootstrapError("BIND_JOBS_LEDGER_EVIDENCE_MISSING")
                Ledger(jobs_root)
            if record.get("kernel_submit_attempts") == 0:
                record["jobs_ledger_initialized_before_kernel"] = True
            record["jobs_state_dir"] = str(jobs_root)
            self.journal.save(record)
            assignment = self._assignment(record)
            if not record["kernel_submit_attempts"]:
                history = scan_kernel_unknown_locked(
                    self.journal, key, record["endpoint"],
                    open_status_parent=_open_status_parent,
                    failure_type=BootstrapError)
                if history["blocked"]:
                    raise BootstrapError("UNRESOLVED_KERNEL_BLOCKS_NEW_REQUEST")
                kernels = self.backend.jupyter(assignment, "GET", "/api/kernels")
                sessions = self.backend.jupyter(assignment, "GET", "/api/sessions")
                if not isinstance(kernels, list) or not isinstance(sessions, list):
                    raise BootstrapError("JUPYTER_INVENTORY_SCHEMA_INVALID")
                record["baseline_kernel_ids"] = [identifier(k.get("id")) for k in kernels]
                if any(s.get("path") == record["kernel_path"] for s in sessions):
                    raise BootstrapError("DEDICATED_SESSION_PATH_ALREADY_EXISTS")
                record["kernel_submit_attempts"] = 1
                record["phase"] = "kernel_unknown"
                self.journal.save(record)  # before the one new-kernel mutation
                try:
                    self.backend.jupyter(assignment, "POST", "/api/sessions", {
                        "path": record["kernel_path"], "name": record["session_name"],
                        "type": "notebook", "kernel": {"name": "python3"}})
                except Exception:
                    record["error_code"] = "KERNEL_CREATION_UNCONFIRMED"
                    self.journal.save(record)
                    return public_record(record)
            if not self._observe_kernel(record, assignment):
                self.journal.save(record)
                return public_record(record)
            self.journal.save(record)
            self.journal.save_session(record, assignment)
            profile = Profile(name=name, session_name=record["session_name"],
                state_file=str(self.journal.state_file), endpoint=record["endpoint"],
                kernel_id=record["kernel_id"], session_id=record["client_session_id"],
                expected_account_email=record["account_email"],
                **resources.profile_values(record))
            checked_resources = resources.verify_profile(record, profile, bound=False)
            private_write(path, profile.record(), no_clobber=True)
            record.update(phase="bound", profile_path=str(path), profile_hash=profile.fingerprint,
                          bound_resource_contract_sha256=checked_resources["sha256"])
            self.journal.save(record)
            return public_record(record)

    def release(self, key, jobs_state_dir):
        return self._release(key, jobs_state_dir)


    def reconcile_unstarted_absent(self, key, *, observe_only=False):
        """Only the one frozen owned/bound record; no provider mutation method."""
        if key not in stale_bound.KEYS:
            raise BootstrapError("STALE_BOUND_REQUEST_SCOPE")
        with self.journal.locked():
            record = self._record(key)
            if record.get("phase") == stale_bound.MANAGER_PHASE:
                stale_bound.validate_manager_terminal(record)
                return public_record(record)
            stale_bound.original_manager(record)
            if observe_only:
                return public_record(record)
            jobs = Path(record["jobs_state_dir"])
            # Derive the actual fixed database from the original read-only helper.
            with read_only_ledger(jobs) as prior:
                if prior is None:
                    raise BootstrapError("STALE_BOUND_ORIGINAL_LEDGER_MISSING")
                databases = prior.execute("PRAGMA database_list").fetchall()
                main = [row[2] for row in databases if row[1] == "main"]
                if len(main) != 1:
                    raise BootstrapError("STALE_BOUND_ORIGINAL_LEDGER_PATH")
                database = Path(main[0])
                if database.parent != jobs or database.resolve() != database:
                    raise BootstrapError("STALE_BOUND_ORIGINAL_LEDGER_PATH")
                before = database.stat()
                if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.geteuid()
                        or before.st_nlink != 1 or before.st_mode & 0o077):
                    raise BootstrapError("STALE_BOUND_ORIGINAL_LEDGER_PATH")
            db = sqlite3.connect(database.as_uri() + "?mode=rw", uri=True, timeout=10,
                                 isolation_level=None)
            db.row_factory = sqlite3.Row
            try:
                db.execute("BEGIN IMMEDIATE")
                after = database.stat()
                if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
                    raise BootstrapError("STALE_BOUND_ORIGINAL_LEDGER_REPLACED")
                evidence = stale_bound.ledger_evidence(db, now(), record)
                proposed = stale_bound.observe_and_prepare(record, evidence, self.backend, now, time.sleep)
                stale_bound.original_manager(self.journal.load(key))
                # No ledger row changes. The original dispatch writer lock spans
                # fresh provider reads through the single durable journal update.
                self.journal.save(proposed)
                saved = self.journal.load(key)
                stale_bound.validate_manager_terminal(saved)
                db.execute("COMMIT")
                return public_record(saved)
            finally:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                db.close()

    def close_unstarted(self, key):
        # Account wrappers always use this sibling jobs directory. An arbitrary
        # empty ledger must never substitute for the account's original scope.
        jobs_state_dir = self.journal.root.parent / "jobs"
        return self._release(key, jobs_state_dir, unstarted=True)

    def _release(self, key, jobs_state_dir, unstarted=False):
        with self.journal.locked():
            record = self._record(key)
            if record.get("phase") == "cpu600_stage_close_current_v2":
                return public_record(record)
            if record.get("phase") == "cpu600_stage_close_v1":
                return public_record(record)
            if record.get("phase") == stage_absence.PHASE:
                return stage_absence.public_retirement(record)
            if record.get("phase") == stale_bound.MANAGER_PHASE:
                stale_bound.validate_manager_terminal(record)
                return public_record(record)
            if not record["owned_runtime"] or record["runtime_submit_attempts"] != 1:
                raise BootstrapError("RELEASE_REQUIRES_TASK_OWNED_RUNTIME")
            jobs_path = str(Path(jobs_state_dir))
            never_bound = (record.get("phase") == "runtime_ready"
                           and record.get("kernel_submit_attempts") == 0
                           and not record.get("owned_kernel")
                           and not record.get("kernel_id")
                           and not record.get("profile_path")
                           and not record.get("profile_hash"))
            if record.get("jobs_state_dir"):
                if record["jobs_state_dir"] != jobs_path:
                    raise BootstrapError("RELEASE_REQUIRES_FIXED_JOBS_STATE_DIRECTORY")
            elif not (unstarted and never_bound):
                raise BootstrapError("RELEASE_REQUIRES_FIXED_JOBS_STATE_DIRECTORY")
            if record.get("release_submit_attempts"):
                if unstarted and (record.get("cleanup_reason") != "unstarted_compute"
                                  or record.get("never_dispatched") is not True):
                    raise BootstrapError("CLOSE_UNSTARTED_EVIDENCE_REQUIRED")
                return self._reconcile(record)
            if unstarted:
                if record.get("phase") not in ("runtime_ready", "kernel_ready", "bound"):
                    raise BootstrapError("CLOSE_UNSTARTED_REQUIRES_CONFIRMED_RUNTIME_AND_KERNEL")
                with read_only_ledger(jobs_state_dir) as original:
                    if original is None and not never_bound:
                        raise BootstrapError("CLOSE_UNSTARTED_LEDGER_EVIDENCE_MISSING")
            assignment = self._assignment(record)
            ledger = Ledger(jobs_state_dir)
            with ledger.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                marks = ",".join("?" for _ in ACTIVE)
                busy = db.execute(f"SELECT job_id FROM jobs WHERE endpoint=? AND state IN ({marks})",
                                  (record["endpoint"], *ACTIVE)).fetchone()
                if busy:
                    raise BootstrapError("RELEASE_BLOCKED_BY_ACTIVE_OR_UNKNOWN_JOB")
                cleanup_evidence = None
                if unstarted:
                    jobs = db.execute("""SELECT state,submit_attempts,dispatched_at,
                        worker_pid,worker_start_ticks,receipt_json,manifest_json
                        FROM jobs WHERE endpoint=?""", (record["endpoint"],)).fetchall()
                    # Only no job or a purely local pre-dispatch cancellation
                    # can support this cleanup path. Completed cloud jobs use
                    # the existing normal release after receipt/artifact checks.
                    if any(j["state"] != "cancelled" or j["submit_attempts"] != 0
                           or any(j[k] is not None for k in ("dispatched_at", "worker_pid",
                               "worker_start_ticks", "receipt_json", "manifest_json"))
                           for j in jobs):
                        raise BootstrapError("CLOSE_UNSTARTED_JOB_MAY_HAVE_DISPATCHED")
                    dispatch_event = db.execute("""SELECT 1 FROM events e JOIN jobs j
                        ON j.job_id=e.job_id WHERE j.endpoint=? AND
                        e.event IN ('dispatch_claimed','cloud_observed') LIMIT 1""",
                        (record["endpoint"],)).fetchone()
                    if dispatch_event:
                        raise BootstrapError("CLOSE_UNSTARTED_JOB_MAY_HAVE_DISPATCHED")
                    cleanup_evidence = {"jobs_state_dir": jobs_path,
                        "scope": "all_account_ledger_jobs_on_original_endpoint",
                        "matching_jobs": len(jobs), "locally_cancelled_jobs": len(jobs),
                        "submit_attempts": 0, "active_jobs": 0,
                        "dispatch_events": 0, "never_bound": never_bound,
                        "observed_at": now()}
                kernels = self.backend.jupyter(assignment, "GET", "/api/kernels")
                if not isinstance(kernels, list):
                    raise BootstrapError("JUPYTER_INVENTORY_SCHEMA_INVALID")
                # A baseline proves which kernels we must not adopt; it does
                # not prove ownership. Even an idle baseline kernel therefore
                # blocks deleting the whole runtime.
                allowed = {record.get("kernel_id")} if record.get("owned_kernel") else set()
                for kernel in kernels:
                    if kernel.get("id") not in allowed or kernel.get("execution_state") != "idle":
                        raise BootstrapError("RELEASE_BLOCKED_BY_FOREIGN_OR_BUSY_KERNEL")
                if unstarted:
                    # The SQLite write transaction remains held through the
                    # remote mutation, so no job can claim dispatch in between.
                    record.update(jobs_state_dir=jobs_path,
                                  cleanup_reason="unstarted_compute", never_dispatched=True,
                                  cleanup_evidence=cleanup_evidence)
                record["release_submit_attempts"] = 1
                record["phase"] = "release_unknown"
                self.journal.save(record)
                try:
                    self.backend.unassign(record["endpoint"])
                except Exception:
                    record["error_code"] = "RELEASE_UNCONFIRMED"
                    self.journal.save(record)
                    return public_record(record)
                return self._reconcile(record)


def safe_bootstrap_failure(exc, stage):
    """Return fixed diagnostic enums only; never exception text or credentials."""
    kinds = {
        "Timeout": "network_timeout", "TimeoutError": "network_timeout",
        "ConnectTimeout": "network_timeout", "ReadTimeout": "network_timeout",
        "ConnectionError": "network_connection", "SSLError": "tls_failure",
        "SSLCertVerificationError": "tls_certificate",
        "ImportError": "dependency_missing", "ModuleNotFoundError": "dependency_missing",
        "KeyboardInterrupt": "interrupted",
    }
    diagnostic = {"schema": "hepta.readiness.failure.v1", "provider": "colab",
                  "stage": stage if stage in {"backend_construction", "inventory", "readiness"}
                  else "backend_construction",
                  "kind": kinds.get(type(exc).__name__, "unclassified")}
    allowed_auth = {
        "AUTH_KEYRING_PLATFORM_UNVERIFIED", "AUTH_KEYRING_BACKEND_UNVERIFIED",
        "AUTH_KEYRING_PROBE_TIMEOUT", "AUTH_KEYRING_UNAVAILABLE", "AUTH_KEYRING_LOCKED",
        "AUTH_USER_INTERACTION_REQUIRED", "AUTH_REFRESH_TOKEN_REQUIRED",
        "AUTH_VALID_CACHED_CREDENTIALS_REQUIRED",
    }
    allowed_integrity = {
        "account_identity_non_success_response", "account_identity_response_too_large",
        "account_identity_request_failed", "account_identity_unavailable",
    }
    if isinstance(exc, AuthRequired):
        diagnostic["kind"] = "cached_authorization"
        allowed = allowed_auth
    elif isinstance(exc, IntegrityError):
        diagnostic["kind"] = "account_identity"
        allowed = allowed_integrity
    else:
        allowed = ()
    if len(exc.args) == 1 and type(exc.args[0]) is str and exc.args[0] in allowed:
        diagnostic["safe_code"] = exc.args[0]
    return diagnostic


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", required=True)
    parser.add_argument("--expected-email")
    parser.add_argument("--quota-project", help="Explicit Google Cloud project for public API quota")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("stage-plan-cpu600-close", "stage-close-cpu600", "stage-inspect-cpu600-close",
                 "stage-plan-cpu600-close-current-v2", "stage-close-cpu600-current-v2",
                 "stage-inspect-cpu600-close-current-v2"):
        command = commands.add_parser(name)
        command.add_argument("--key", required=True)
        command.add_argument("--job-id", required=True)
        command.add_argument("--request-id", required=True)
        if name not in ("stage-plan-cpu600-close", "stage-plan-cpu600-close-current-v2"):
            command.add_argument("--plan-sha256", required=True)
    commands.add_parser("account")
    commands.add_parser("inventory")
    commands.add_parser("readiness")
    for verb in ("select", "create"):
        command = commands.add_parser(verb)
        if verb == "create":
            command.add_argument("--key", required=True)
            command.add_argument("--resource-profile", choices=resources.NAMES, default=resources.LEGACY)
        command.add_argument("--kind", choices=["cpu", "gpu"], default="cpu")
        command.add_argument("--accelerator", choices=["auto", *sorted(VALID_ACCELERATORS)], default="auto")
        command.add_argument("--shape", choices=["standard", "highmem"], default="standard")
    stage_inspect = commands.add_parser("stage-inspect")
    stage_inspect.add_argument("--key", required=True)
    stage_inspect.add_argument("--job-id", required=True)
    continuation = commands.add_parser("stage-continue-complete")
    continuation.add_argument("--key", required=True)
    continuation.add_argument("--job-id", required=True)
    retirement = commands.add_parser("stage-retire-absent")
    retirement.add_argument("--key", required=True)
    retirement.add_argument("--job-id", required=True)
    reconcile = commands.add_parser("reconcile")
    reconcile.add_argument("--key", required=True)
    bind = commands.add_parser("bind")
    bind.add_argument("--key", required=True)
    bind.add_argument("--profile", required=True)
    bind.add_argument("--name", default="rog-colab")
    bind.add_argument("--jobs-state-dir")
    release = commands.add_parser("release")
    release.add_argument("--key", required=True)
    release.add_argument("--jobs-state-dir", required=True)
    close_unstarted = commands.add_parser("close-unstarted")
    close_unstarted.add_argument("--key", required=True)
    for verb in ("reconcile-unstarted-absent", "inspect-unstarted-absent"):
        command = commands.add_parser(verb)
        command.add_argument("--key", required=True)
    args = parser.parse_args(argv)
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    if args.command in ("stage-plan-cpu600-close-current-v2", "stage-close-cpu600-current-v2",
                        "stage-inspect-cpu600-close-current-v2"):
        from cpu600_stage_current_control_v2 import cli
        return cli(sys.modules[__name__], args)
    if args.command in ("stage-plan-cpu600-close", "stage-close-cpu600", "stage-inspect-cpu600-close"):
        from cpu600_stage_control_v1 import cli
        return cli(sys.modules[__name__], args)
    backend = None
    reconcile_diagnostic = ReconcileDiagnostic() if args.command == "reconcile" else None
    failure_stage = "backend_construction"
    result, rc = None, 0
    # Even SDK print/debug/error paths cannot write URLs or tokens to the tool.
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
            (stale_bound.readonly_authorization() if args.command in
             ("reconcile-unstarted-absent", "inspect-unstarted-absent") else nullcontext()):
        try:
            if args.command == "stage-inspect":
                import hepta_colab as stage_adapter
                from stage_control import inspect_account_stage
                result = inspect_account_stage(args.state_dir, args.expected_email,
                    args.key, args.job_id, manager=sys.modules[__name__],
                    adapter=stage_adapter)
            else:
                backend = (Backend(args.expected_email, quota_project=args.quota_project)
                           if args.quota_project else Backend(args.expected_email))
                if args.command == "account":
                    result = backend.account
                elif args.command == "inventory":
                    failure_stage = "inventory"
                    result = backend.inventory()
                elif args.command == "select":
                    result = select_resource(backend.inventory(), args.kind, args.accelerator, args.shape)
                else:
                    if args.command == "readiness":
                        failure_stage = "readiness"
                    if reconcile_diagnostic is not None:
                        reconcile_diagnostic.stage = "journal_construction"
                        journal = Journal(args.state_dir)
                        reconcile_diagnostic.stage = "manager_construction"
                        manager = Manager(journal, backend, reconcile_diagnostic=reconcile_diagnostic)
                    else:
                        manager = Manager(Journal(args.state_dir), backend)
                    if args.command == "readiness":
                        result = manager.readiness()
                    elif args.command == "create":
                        result = manager.create(args.key, args.kind, args.accelerator, args.shape, args.resource_profile)
                    elif args.command == "stage-continue-complete":
                        import hepta_colab as original_adapter
                        from stage_continuation import continue_original_stage
                        result = continue_original_stage(manager, args.key, args.job_id,
                            adapter=original_adapter, manager_api=sys.modules[__name__])
                    elif args.command == "stage-retire-absent":
                        import hepta_colab as original_adapter
                        from stage_absence_control import retire_original_stage
                        result = retire_original_stage(manager, args.key, args.job_id,
                            adapter=original_adapter, manager_api=sys.modules[__name__])
                    elif args.command == "reconcile":
                        reconcile_diagnostic.stage = "reconcile"
                        result = manager.reconcile(args.key)
                    elif args.command == "bind":
                        result = manager.bind(args.key, args.profile, args.name, args.jobs_state_dir)
                    elif args.command in ("reconcile-unstarted-absent", "inspect-unstarted-absent"):
                        result = manager.reconcile_unstarted_absent(args.key,
                            observe_only=args.command == "inspect-unstarted-absent")
                    elif args.command == "close-unstarted":
                        result = manager.close_unstarted(args.key)
                    else:
                        result = manager.release(args.key, args.jobs_state_dir)
        except AuthFailure as exc:
            if reconcile_diagnostic is not None:
                reconcile_diagnostic.retain(exc)
            result, rc = {"status": "authorization_required", "error_code": exc.code}, 3
        except (BootstrapError, resources.ResourceProfileError, stale_bound.ContractError, ContinuationError) as exc:
            if reconcile_diagnostic is not None:
                reconcile_diagnostic.retain(exc)
            result, rc = {"status": "blocked", "error_code": exc.code}, 2
        except BaseException as exc:
            if reconcile_diagnostic is not None:
                reconcile_diagnostic.retain(exc)
            result, rc = {"status": "blocked", "error_code": "BOOTSTRAP_OPERATION_FAILED"}, 2
            if args.command in ("inventory", "readiness"):
                result["failure_diagnostic"] = safe_bootstrap_failure(exc, failure_stage)
        finally:
            if backend is not None:
                if reconcile_diagnostic is None:
                    try:
                        backend.close()
                    except Exception:
                        pass
                else:
                    try:
                        backend.close()
                    except BaseException as cleanup:
                        if reconcile_diagnostic.error is None:
                            reconcile_diagnostic.retain(cleanup, "backend_close")
                            result, rc = {"status": "blocked", "error_code": "BOOTSTRAP_OPERATION_FAILED"}, 2
                        else:
                            reconcile_diagnostic.cleanup(cleanup, "backend_close")
    if reconcile_diagnostic is not None and reconcile_diagnostic.error is not None:
        result["failure_diagnostic"] = reconcile_diagnostic.public()
    print(canonical(result).decode())
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
