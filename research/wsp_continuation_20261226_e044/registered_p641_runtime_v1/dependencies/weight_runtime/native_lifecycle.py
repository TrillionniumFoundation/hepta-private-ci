"""Typed native lifecycle slice; no Torch compatibility or 159 quality claim.

The administrator supplies the profile and already selected service handles.
The Runtime dispatcher supplies request identity separately from parameters.
Cleanup status is read-only. Safe release is an explicit bounded continuation
of the original close intent. Quality-only v2 uses administrator-bound adapters.
"""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import stat
import threading
import uuid

from .artifacts import atomic_create
from .errors import canonical, digest, identifier, integer, loads, need, WeightError

SCHEMA = "hepta.weight.native-owned-lifecycle.v1"
QUALITY_SCHEMA = "hepta.weight.native-owned-quality.v2"
TRANSACTION_SCHEMA = "hepta.weight.native-owned-transaction.v3"
ROLES = {"patch", "quality", "affine"}
RECORD_LIMIT = 262144


class NativeOwnedSession:
    """One boot's admission and recovery identity, with three fresh role leases.

    A fresh instance may inspect or safely close an earlier boot but may not
    execute its leases. New executable admission uses a new Runtime session in
    this slice. Parameter staging, 159 arithmetic/quality and root composition
    are separate adapters and are not implemented by these lifecycle methods.
    """

    def __init__(self, session_id, directory, *, profile, services, create=False):
        self.session_id = identifier(session_id, "session_id")
        self.profile = loads(canonical(profile))
        self.schema = self.profile.get("schema")
        need(self.schema in (SCHEMA, QUALITY_SCHEMA, TRANSACTION_SCHEMA), "NATIVE_PROFILE", "Unsupported lifecycle profile")
        fields = {"schema", "worker_package_sha256", "program_manifest_sha256",
                  "control_profile_sha256", "evidence_sha256", "parameter_sha256",
                  "services", "roles", "max_native_invocations", "max_cleanup_attempts"}
        self.role_names = (ROLES if self.schema == SCHEMA else
                           {"quality"} if self.schema == QUALITY_SCHEMA else {"patch", "quality"})
        if self.schema in (QUALITY_SCHEMA, TRANSACTION_SCHEMA):
            fields.add("quality_contract_sha256")
        if self.schema == TRANSACTION_SCHEMA:
            fields.add("transaction_contract_sha256")
        need(set(self.profile) == fields, "NATIVE_PROFILE", "Unexpected native lifecycle profile fields")
        for field in ("worker_package_sha256", "program_manifest_sha256", "control_profile_sha256",
                      "evidence_sha256", "parameter_sha256"):
            value = self.profile[field]
            need(type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value),
                 "NATIVE_PROFILE", "Expected a complete fixed identity", field=field)
        if self.schema in (QUALITY_SCHEMA, TRANSACTION_SCHEMA):
            value = self.profile["quality_contract_sha256"]
            need(type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value),
                 "NATIVE_PROFILE", "Quality-only profiles require an administrator contract digest")
        if self.schema == TRANSACTION_SCHEMA:
            value = self.profile["transaction_contract_sha256"]
            need(type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value),
                 "NATIVE_PROFILE", "Transactions require an administrator contract digest")
        need(type(self.profile["roles"]) is dict and set(self.profile["roles"]) == self.role_names,
             "NATIVE_PROFILE", "Role set differs from the explicit lifecycle schema")
        need(type(self.profile["services"]) is dict and 1 <= len(self.profile["services"]) <= 3,
             "NATIVE_PROFILE", "Expected bounded administrator-selected services")
        used = set()
        for name, role in self.profile["roles"].items():
            need(type(role) is dict and set(role) == {"service", "target_slot", "expected_generation",
                                                   "expected_artifact", "functions"},
                 "NATIVE_PROFILE", "Invalid native role", role=name)
            used.add(role["service"])
            need(role["service"] in self.profile["services"], "NATIVE_PROFILE", "Unknown role service")
            need(type(role["functions"]) is list and 1 <= len(role["functions"]) <= 8
                 and all(type(f) is str and f for f in role["functions"]),
                 "NATIVE_PROFILE", "Role functions must be explicitly allowlisted")
        need(used == set(self.profile["services"]), "NATIVE_PROFILE", "Unused service bindings are forbidden")
        for alias, binding in self.profile["services"].items():
            identifier(alias, "service alias")
            need(type(binding) is dict and set(binding) == {"state_root", "implementation"}
                 and type(binding["state_root"]) is str and Path(binding["state_root"]).is_absolute()
                 and type(binding["implementation"]) is dict and binding["implementation"],
                 "NATIVE_PROFILE", "Service binding needs a fixed root and implementation")
        integer(self.profile["max_native_invocations"], "max_native_invocations", 1, 256)
        integer(self.profile["max_cleanup_attempts"], "max_cleanup_attempts", 1, 3)
        self.profile_sha256 = digest(self.profile)
        self.services = dict(services)
        self._admitted_owners = {}
        need(set(self.services) <= set(self.profile["services"]), "NATIVE_PROFILE", "Unexpected service handle")
        path = Path(directory)
        need(path.is_absolute() and not path.is_symlink(), "NATIVE_PATH", "Private absolute directory required")
        if create:
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        need(path.is_dir(), "NATIVE_PATH", "Recovery directory is missing")
        self.root = path.resolve(strict=True)
        info = self.root.stat()
        need(info.st_uid == os.geteuid() and not info.st_mode & 0o077,
             "NATIVE_PATH", "Session directory must be private and owned")
        flags = os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW
        if create:
            flags |= os.O_CREAT
        self._lock_fd = os.open(self.root / "lifecycle.lock", flags, 0o600)
        info = os.fstat(self._lock_fd)
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and not info.st_mode & 0o077,
             "NATIVE_PATH", "Session lock must be a private ordinary file")
        self.boot_id, self.process_id = uuid.uuid4().hex, os.getpid()
        self._thread_lock = threading.Lock()
        self._lock_owner = None
        self._lock_readonly = False
        self.provider = None
        self.store, self.policy = self.root, None
        self.closed = False
        self.forward_examples = self.patch_candidates = self.native_invocations = 0
        self.open_spec_id = self.model_id = self.backend_id = None

    @contextmanager
    def _locked(self, *, readonly=False):
        need(self._thread_lock.acquire(blocking=False), "NATIVE_SESSION_BUSY", "A local lifecycle operation is active")
        try:
            try:
                fcntl.flock(self._lock_fd, (fcntl.LOCK_SH if readonly else fcntl.LOCK_EX) | fcntl.LOCK_NB)
            except BlockingIOError:
                raise WeightError("NATIVE_SESSION_BUSY", "Original operation still owns its lifecycle lock")
            try:
                self._lock_owner = threading.get_ident()
                self._lock_readonly = readonly
                yield
            finally:
                self._lock_owner = None
                self._lock_readonly = False
                fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
        finally:
            self._thread_lock.release()

    def _read(self, name, *, optional=False):
        try:
            fd = os.open(self.root / name, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        except FileNotFoundError:
            if optional:
                return None
            raise WeightError("NATIVE_RECORD_MISSING", "Required lifecycle evidence is missing", {"name": name})
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                 and not info.st_mode & 0o077 and info.st_size <= RECORD_LIMIT,
                 "NATIVE_RECORD", "Invalid private lifecycle record")
            raw = stream.read(RECORD_LIMIT + 1)
        need(len(raw) <= RECORD_LIMIT, "NATIVE_RECORD", "Lifecycle record grew beyond its bound")
        value = loads(raw)
        need(type(value) is dict and set(value) == {"sha256", "payload"}
             and value["sha256"] == digest(value["payload"]), "NATIVE_RECORD", "Lifecycle record identity differs")
        return value["payload"]

    def _write(self, name, value):
        raw = canonical({"sha256": digest(value), "payload": value}) + b"\n"
        need(len(raw) <= RECORD_LIMIT, "NATIVE_RECORD", "Lifecycle record exceeds its bound")
        atomic_create(self.root / name, raw)

    def _plan(self):
        plan = self._read("role-plan.json")
        need(set(plan) == {"schema", "session_id", "boot_id", "process_id_at_admission", "profile_sha256",
                           "profile", "owners", "acquisition_keys"}
             and plan["schema"] == self.schema and plan["session_id"] == self.session_id
             and plan["profile_sha256"] == self.profile_sha256 == digest(self.profile)
             and plan["profile"] == self.profile,
             "NATIVE_IDENTITY", "Original role plan belongs to a different session/profile")
        boot = plan["boot_id"]
        need(type(boot) is str and len(boot) == 32 and all(c in "0123456789abcdef" for c in boot)
             and type(plan["process_id_at_admission"]) is int and plan["process_id_at_admission"] > 0,
             "NATIVE_IDENTITY", "Invalid original boot identity")
        need(plan["acquisition_keys"] == {name: "acquire/" + name for name in sorted(self.role_names)}
             and plan["owners"] == self._planned_owners(boot),
             "NATIVE_IDENTITY", "Original owner/role recovery mapping differs")
        return plan

    def _service(self, alias):
        need(alias in self.services, "NATIVE_SERVICE_UNKNOWN", "Original service is unavailable", service=alias)
        service = self.services[alias]
        expected = self.profile["services"][alias]
        need(str(service.store.root) == expected["state_root"] and service.identities == expected["implementation"],
             "NATIVE_SERVICE_IDENTITY", "Selected service differs from the original plan", service=alias)
        return service

    def _owner(self, plan, alias):
        binding = plan["owners"][alias]
        return self._service(alias).owned_slot_leases(binding["owner"], binding["binding"])

    def _planned_owners(self, boot_id):
        owners = {}
        for alias in sorted(self.profile["services"]):
            owners[alias] = {"owner": self.session_id + "/" + boot_id + "/" + alias,
                             "binding": {"runtime_session": self.session_id, "boot_id": boot_id,
                                         "profile_sha256": self.profile_sha256,
                                         "roles": sorted(n for n, r in self.profile["roles"].items()
                                                         if r["service"] == alias)}}
        return owners

    def _fresh_plan(self):
        return {"schema": self.schema, "session_id": self.session_id, "boot_id": self.boot_id,
                "process_id_at_admission": self.process_id, "profile_sha256": self.profile_sha256,
                "profile": self.profile, "owners": self._planned_owners(self.boot_id),
                "acquisition_keys": {name: "acquire/" + name for name in sorted(self.role_names)}}

    def open(self, params):
        need(set(params) == {"expected_profile_sha256"} and params["expected_profile_sha256"] == self.profile_sha256,
             "NATIVE_IDENTITY", "Open must name the administrator-bound profile")
        with self._locked():
            previous = self._read("role-plan.json", optional=True)
            if previous is not None:
                plan = self._plan()
                if plan["boot_id"] != self.boot_id or plan["process_id_at_admission"] != os.getpid():
                    self.provider = self
                    return {"session_id": self.session_id, "opened": False, "recovery_only": True,
                            "profile_sha256": self.profile_sha256, "fresh_admission_required": True,
                            "supported_ops": ["inspect", "close", "cleanup_status", "resume_original_close"]}
                completed = self._read("open.done.json", optional=True)
                need(completed is not None, "NATIVE_OPEN_UNKNOWN", "Original open is incomplete; only cleanup is allowed")
                return completed
            plan = self._fresh_plan()
            self._write("role-plan.json", plan)
            self.provider = self
            try:
                for alias, descriptor in sorted(plan["owners"].items()):
                    self._write("owner-" + alias + ".intent.json", {"plan_sha256": digest(plan), **descriptor})
                    owner = self._owner(plan, alias)
                    if self.schema in (QUALITY_SCHEMA, TRANSACTION_SCHEMA):
                        self._admitted_owners[alias] = owner
                    self._write("owner-" + alias + ".done.json", {"plan_sha256": digest(plan), **descriptor})
                for name in sorted(self.role_names):
                    role = self.profile["roles"][name]
                    request = {"plan_sha256": digest(plan), "role": name,
                               "acquisition_key": plan["acquisition_keys"][name], "request": role}
                    self._write("role-" + name + ".intent.json", request)
                    owner = (self._admitted_owners[role["service"]] if self.schema in (QUALITY_SCHEMA, TRANSACTION_SCHEMA)
                             else self._owner(plan, role["service"]))
                    lease = owner.acquire(plan["acquisition_keys"][name], role["target_slot"],
                                          expected_generation=role["expected_generation"],
                                          expected_artifact=role["expected_artifact"])
                    self._write("role-" + name + ".done.json", {"request_sha256": digest(request), "lease": lease})
                self.open_spec_id = digest(params)
                self.model_id = digest({"profile_sha256": self.profile_sha256})
                self.backend_id = digest({"services": self.profile["services"],
                                          "worker_package_sha256": self.profile["worker_package_sha256"]})
                result = {"session_id": self.session_id, "opened": True, "recovery_only": False,
                          "model_id": self.model_id, "backend_id": self.backend_id,
                          "open_spec_id": self.open_spec_id, "plan_sha256": digest(plan),
                          "profile_sha256": self.profile_sha256, "boot_id": self.boot_id,
                          "fresh_official_leases": len(self.role_names), "training_allowed": False,
                          "supported_ops": ["inspect", "probe" if self.schema == SCHEMA else "analyze",
                                            "close", "cleanup_status", "resume_original_close"],
                          "full_159_provider": False, "production_activation_allowed": False}
                self._write("open.done.json", result)
                return result
            except BaseException as primary:
                try:
                    cleanup = self._close_locked(plan)
                    self._write("open.failure.json", {"exception_type": type(primary).__name__,
                                                      "cleanup": cleanup, "recovery_identity_retained": True})
                except BaseException as cleanup_error:
                    if hasattr(primary, "add_note"):
                        primary.add_note("native open cleanup remains unresolved: " + type(cleanup_error).__name__)
                raise

    def _execution_plan_locked(self):
        need(self._lock_owner == threading.get_ident() and not self._lock_readonly,
             "NATIVE_SESSION_BUSY", "Execution requires the exclusive lifecycle lock")
        plan = self._plan()
        need(plan["boot_id"] == self.boot_id and self.process_id == os.getpid(),
             "NATIVE_OLD_BOOT", "Recovered descriptors cannot execute on a new boot")
        need(self._read("open.done.json", optional=True) is not None,
             "NATIVE_OPEN_UNKNOWN", "Admission is incomplete")
        need(self._read("close.intent.json", optional=True) is None,
             "NATIVE_SESSION_CLOSING", "Original close fences new execution")
        return plan

    def _available_calls_locked(self):
        self._execution_plan_locked()
        reserved = list(self.root.glob("call-*.intent.json"))
        need(all(self._read(path.name.replace(".intent.json", ".done.json"), optional=True) is not None
                 for path in reserved), "UNKNOWN_OPERATION_STATE", "An earlier native attempt fences new computation")
        return self.profile["max_native_invocations"] - len(reserved)

    def _invoke_locked(self, params, *, request_id):
        """One immutable native call. Caller must hold this session's exclusive lock."""
        params = loads(canonical(params))
        identifier(request_id, "request_id")
        need(set(params) == {"role", "function", "arguments"}, "NATIVE_ARGUMENT", "Expected a typed native call")
        name = params["role"]
        need(name in self.role_names and params["function"] in self.profile["roles"][name]["functions"],
             "NATIVE_CAPABILITY", "Function is not admitted for this fixed role")
        plan = self._execution_plan_locked()
        key = digest(request_id)
        request = {"request_id": request_id, "session_id": self.session_id,
                   "plan_sha256": digest(plan), "params": params}
        intent = self._read("call-" + key + ".intent.json", optional=True)
        done = self._read("call-" + key + ".done.json", optional=True)
        if intent is not None:
            need(intent == request, "IDEMPOTENCY_CONFLICT", "Request identity has different native content")
            need(done is not None, "UNKNOWN_OPERATION_STATE", "Original native attempt will not be rerun")
            need(done["request_sha256"] == digest(request), "NATIVE_RECORD", "Native result identity differs")
            return done["result"]
        need(done is None, "NATIVE_RECORD", "Native result has no original intent")
        reserved = list(self.root.glob("call-*.intent.json"))
        need(all(self._read(path.name.replace(".intent.json", ".done.json"), optional=True) is not None
                 for path in reserved), "UNKNOWN_OPERATION_STATE", "An earlier native attempt fences new computation")
        consumed = len(reserved)
        need(consumed < self.profile["max_native_invocations"], "NATIVE_BUDGET", "Native call budget exhausted")
        self._write("call-" + key + ".intent.json", request)
        self.native_invocations = consumed + 1
        alias = self.profile["roles"][name]["service"]
        if self.schema in (QUALITY_SCHEMA, TRANSACTION_SCHEMA):
            need(alias in self._admitted_owners, "UNKNOWN_OPERATION_STATE",
                 "Original quality owner handle is unavailable")
            # Reuse the admitted handle. Never create an owner to recover a call.
            owner = self._admitted_owners[alias]
        else:
            owner = self._owner(plan, alias)
        result = owner.invoke(plan["acquisition_keys"][name], "runtime/" + key,
                              params["function"], params["arguments"])
        self._write("call-" + key + ".done.json", {"request_sha256": digest(request), "result": result})
        return result

    def probe(self, params, *, request_id):
        need(self.schema == SCHEMA, "UNSUPPORTED_OPERATION",
             "Quality-only sessions accept administrator-bound analyze requests")
        params = loads(canonical(params))
        identifier(request_id, "request_id")
        need(set(params) == {"role", "function", "arguments"}, "NATIVE_ARGUMENT", "Expected a typed native call")
        name = params["role"]
        need(name in ROLES and params["function"] in self.profile["roles"][name]["functions"],
             "NATIVE_CAPABILITY", "Function is not admitted for this fixed role")
        with self._locked():
            return self._invoke_locked(params, request_id=request_id)

    def _close_intent(self, plan):
        return {"schema": self.schema + "/close", "session_id": self.session_id,
                "request_id": "close", "plan_sha256": digest(plan), "profile_sha256": self.profile_sha256}

    def _status_locked(self, plan, close_intent):
        from hepta.hia_owned_leases import OwnedSlotLeases
        need(close_intent == self._close_intent(plan), "NATIVE_IDENTITY", "Close intent differs from the original plan")
        owners, errors = {}, []
        for alias, descriptor in sorted(plan["owners"].items()):
            try:
                snapshot = OwnedSlotLeases.observe(self._service(alias), descriptor["owner"], descriptor["binding"])
                expected = {plan["acquisition_keys"][name]: role
                            for name, role in self.profile["roles"].items() if role["service"] == alias}
                for row in snapshot["leases"]:
                    need(row["request_id"] in expected, "NATIVE_IDENTITY", "Owner contains an unplanned acquisition")
                    role = expected[row["request_id"]]
                    need(row["request"] == {"target_slot": role["target_slot"],
                                             "expected_generation": role["expected_generation"],
                                             "expected_artifact": role["expected_artifact"]},
                         "NATIVE_IDENTITY", "Original acquisition differs from its role plan")
                    need(row["lease"]["slot"] == role["target_slot"]
                         and row["lease"]["generation"] == role["expected_generation"]
                         and row["lease"]["artifact"] == role["expected_artifact"],
                         "NATIVE_IDENTITY", "Lease descriptor differs from its pinned role")
                owners[alias] = snapshot
            except Exception as error:
                errors.append({"service": alias, "code": getattr(error, "code", type(error).__name__)})
        confirmed = not errors and len(owners) == len(plan["owners"]) and all(
            owner["exists"] is True and owner["closed"] is True for owner in owners.values())
        return {"schema": self.schema + "/cleanup-status", "session_id": self.session_id,
                "close_intent_sha256": digest(close_intent), "plan_sha256": digest(plan),
                "profile_sha256": self.profile_sha256, "closed_to_new_calls": True,
                "closed": confirmed, "cleanup_confirmed": confirmed,
                "state": "cleanup_confirmed" if confirmed else "UNKNOWN",
                "owners": owners, "errors": errors, "read_only": True,
                "native_execution_performed": False, "lease_release_performed": False,
                "worker_termination_confirmed": False, "production_eligible": False}

    def _cleanup_attempt_locked(self, plan, close_intent, attempt):
        from hepta.hia_owned_leases import OwnedSlotLeases
        request = {"close_intent_sha256": digest(close_intent), "attempt": attempt}
        stem = "cleanup-attempt-" + str(attempt)
        prior = self._read(stem + ".intent.json", optional=True)
        done = self._read(stem + ".done.json", optional=True)
        if prior is not None:
            need(prior == request, "IDEMPOTENCY_CONFLICT", "Cleanup attempt has changed content")
            need(done is not None, "UNKNOWN_CLEANUP_ATTEMPT", "Observe the original cleanup; this attempt is not replayed")
            return done
        need(done is None, "NATIVE_RECORD", "Cleanup result has no original intent")
        self._write(stem + ".intent.json", request)
        outcomes = {}
        for alias in sorted(plan["owners"]):
            try:
                descriptor = plan["owners"][alias]
                expected = {plan["acquisition_keys"][name]: {
                    "target_slot": role["target_slot"], "expected_generation": role["expected_generation"],
                    "expected_artifact": role["expected_artifact"]}
                    for name, role in self.profile["roles"].items() if role["service"] == alias}
                outcomes[alias] = OwnedSlotLeases.close_existing(
                    self._service(alias), descriptor["owner"], descriptor["binding"],
                    expected_acquisitions=expected)
            except Exception as error:
                outcomes[alias] = {"closed": False, "code": getattr(error, "code", type(error).__name__)}
        status = self._status_locked(plan, close_intent)
        result = {"schema": self.schema + "/cleanup-attempt", **request, "owners": outcomes,
                  "status": status, "closed": status["cleanup_confirmed"], "native_execution_performed": False}
        self._write(stem + ".done.json", result)
        return result

    def _close_locked(self, plan):
        close_intent = self._close_intent(plan)
        self._write("close.intent.json", close_intent)
        ack = self._read("close.ack.json", optional=True)
        if ack is None:
            result = self._cleanup_attempt_locked(plan, close_intent, 0)
            ack = {"schema": self.schema + "/close-ack", "session_id": self.session_id,
                   "close_intent_sha256": digest(close_intent), "closed": result["closed"],
                   "closed_to_new_calls": True, "cleanup_confirmed": result["closed"],
                   "state": "closed" if result["closed"] else "UNKNOWN", "attempt": 0,
                   "recovery_identity_retained": True, "artifacts_retained": True}
            self._write("close.ack.json", ack)
        need(ack["close_intent_sha256"] == digest(close_intent), "NATIVE_IDENTITY", "Close ACK binding differs")
        self.closed = ack["closed"]
        if self.closed:
            self.provider = None
        return ack

    def close(self, params):
        need(set(params) <= {"timeout_ms"}, "NATIVE_ARGUMENT", "Close identity is fixed by the session owner")
        with self._locked():
            return self._close_locked(self._plan())

    def cleanup_status(self, params):
        need(set(params) == {"close_intent_sha256"}, "NATIVE_ARGUMENT", "Status must bind the original close intent")
        with self._locked(readonly=True):
            plan = self._plan()
            intent = self._read("close.intent.json")
            need(params["close_intent_sha256"] == digest(intent), "NATIVE_IDENTITY", "Status names another close intent")
            # No publishing, acquiring, invoking, releasing, closing or counter update.
            return self._status_locked(plan, intent)

    def resume_original_close(self, params):
        need(set(params) == {"close_intent_sha256", "attempt"}, "NATIVE_ARGUMENT", "Explicit cleanup continuation required")
        attempt = integer(params["attempt"], "attempt", 1, self.profile["max_cleanup_attempts"] - 1)
        with self._locked():
            plan = self._plan()
            intent = self._read("close.intent.json")
            need(params["close_intent_sha256"] == digest(intent), "NATIVE_IDENTITY", "Continuation names another close intent")
            predecessor = self._read("cleanup-attempt-" + str(attempt - 1) + ".intent.json")
            need(predecessor == {"close_intent_sha256": digest(intent), "attempt": attempt - 1},
                 "NATIVE_IDENTITY", "Prior cleanup does not belong to this close intent")
            # This explicit new cleanup attempt may follow a missing earlier ACK.
            # Owned close is atomic/idempotent per lease and refuses pending native
            # calls. It does not infer or replay any unknown invocation or signal.
            return self._cleanup_attempt_locked(plan, intent, attempt)

    def inspect(self, params):
        need(not params, "NATIVE_ARGUMENT", "This slice exposes bounded lifecycle inspection only")
        with self._locked(readonly=True):
            plan = self._plan()
            return {"session_id": self.session_id, "profile_sha256": self.profile_sha256,
                    "plan_sha256": digest(plan), "original_boot_id": plan["boot_id"],
                    "current_boot_id": self.boot_id,
                    "execution_admitted_this_boot": (plan["boot_id"] == self.boot_id and self.process_id == os.getpid()
                        and self._read("open.done.json", optional=True) is not None
                        and self._read("close.intent.json", optional=True) is None),
                    "native_invocations_reserved": len(list(self.root.glob("call-*.intent.json"))),
                    "close_ack": self._read("close.ack.json", optional=True),
                    "closed_to_new_calls": self._read("close.intent.json", optional=True) is not None,
                    "full_159_provider": False, "read_only": True}

    def dispatch(self, op, params, *, request_id):
        if op == "probe":
            return self.probe(params, request_id=request_id)
        handlers = {"open": self.open, "inspect": self.inspect, "close": self.close,
                    "cleanup_status": self.cleanup_status, "resume_original_close": self.resume_original_close}
        need(op in handlers, "UNSUPPORTED_OPERATION", "Operation is not implemented by this native lifecycle slice")
        if op == "close":
            need(request_id == "close", "NATIVE_IDENTITY", "Close uses the reserved original request identity")
        return handlers[op](params)

    def detach(self):
        """Close only this Python lock descriptor; never imply native cleanup."""
        if self._lock_fd is not None:
            os.close(self._lock_fd)
            self._lock_fd = None
