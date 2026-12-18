"""Process-local shared path accounting; checkpoints never carry budget authority."""
from dataclasses import dataclass
import os
import re
import sys
import threading


def _process():
    if os.getpid() != _PID:
        raise RuntimeError("An inherited process-local registry cannot be used after fork")


def _hash(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("A full lowercase SHA256 identity is required")


@dataclass(frozen=True)
class Checkpoint:
    path_id: str
    revision: int
    binding_sha256: str
    state_sha256: str


_REGISTRY = sys.__dict__.setdefault("_hepta_process_path_budget_owner_v1", {"pid": os.getpid(), "lock": threading.RLock(), "paths": {}})
_PID, _LOCK, _PATHS = _REGISTRY["pid"], _REGISTRY["lock"], _REGISTRY["paths"]
_process()
with _LOCK:
    Checkpoint = _REGISTRY.setdefault("checkpoint_type", Checkpoint)


def register_path(path_id, *, cap, terminal_reserve, state_sha256, binding_sha256, verified_prefix_calls=0):
    """The trusted allocation/admission layer creates each path identity exactly once."""
    _process()
    if not isinstance(path_id, str) or not re.fullmatch("[A-Za-z0-9_.:/-]{1,128}", path_id):
        raise ValueError("A bounded explicit path identity is required")
    if any(type(n) is not int or n < 0 for n in (cap, terminal_reserve, verified_prefix_calls)) or cap > 1000000 or verified_prefix_calls + terminal_reserve > cap:
        raise ValueError("Verified prefix and terminal reserve must fit the integer cap")
    _hash(state_sha256)
    _hash(binding_sha256)
    with _LOCK:
        if path_id in _PATHS:
            raise RuntimeError("Path identity already allocated; attach to its existing owner")
        entry = {"path_id": path_id, "cap": cap, "terminal_reserve": terminal_reserve, "binding_sha256": binding_sha256, "state_sha256": state_sha256, "revision": 0, "status": "open", "inherited_calls": verified_prefix_calls, "entered": verified_prefix_calls, "completed": verified_prefix_calls, "active": None, "operations": []}
        _PATHS[path_id] = entry
        return PathBudget(entry)


def attach_path(path_id, binding_sha256):
    _process()
    with _LOCK:
        entry = _PATHS.get(path_id)
        if entry is None or entry["binding_sha256"] != binding_sha256:
            raise RuntimeError("No matching live process-local path owner")
        return PathBudget(entry)


def restore_checkpoint(checkpoint, observed_state_sha256):
    """Reattach to a current live owner; never reconstruct counters from serialized state."""
    if type(checkpoint) is not Checkpoint:
        raise ValueError("A Checkpoint is required")
    owner = attach_path(checkpoint.path_id, checkpoint.binding_sha256)
    with _LOCK:
        owner._check_token(checkpoint, observed_state_sha256)
    return owner


class PathBudget:
    def __init__(self, entry):
        self._entry = entry

    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self

    def __reduce__(self):
        raise TypeError("Budget owners are process-local; serialize only a checkpoint")

    def _check(self):
        _process()
        if _PATHS.get(self._entry["path_id"]) is not self._entry:
            raise RuntimeError("Detached ledger is not an authoritative owner")

    def _check_token(self, token, observed):
        self._check()
        e = self._entry
        if e["status"] != "open" or e["active"] is not None:
            raise RuntimeError("The shared path is busy, terminal, or failed")
        if type(token) is not Checkpoint or type(token.revision) is not int or token != Checkpoint(e["path_id"], e["revision"], e["binding_sha256"], e["state_sha256"]) or observed != e["state_sha256"]:
            raise ValueError("Stale revision, binding, or observed state identity")

    def checkpoint(self):
        self._check()
        with _LOCK:
            e = self._entry
            if e["status"] != "open" or e["active"] is not None:
                raise RuntimeError("Only a quiescent open path can produce a checkpoint")
            return Checkpoint(e["path_id"], e["revision"], e["binding_sha256"], e["state_sha256"])

    def receipt(self):
        self._check()
        with _LOCK:
            e = self._entry
            return {**{k: v for k, v in e.items() if k not in ("active", "operations")}, "remaining_unentered_calls": e["cap"] - e["entered"], "new_entered_calls": e["entered"] - e["inherited_calls"], "new_completed_calls": e["completed"] - e["inherited_calls"], "operations": [dict(r) for r in e["operations"]]}

    def begin(self, checkpoint, observed_state_sha256, *, kind, allowance):
        """Reserve a whole action before its first actual callable entry."""
        self._check()
        if kind not in ("continue", "terminal") or type(allowance) is not int or allowance < (1 if kind == "continue" else 0):
            raise ValueError("An explicit action kind and valid integer allowance are required")
        with _LOCK:
            self._check_token(checkpoint, observed_state_sha256)
            e = self._entry
            needed = allowance + (e["terminal_reserve"] if kind == "continue" else 0)
            if needed > e["cap"] - e["entered"] or (kind == "terminal" and allowance < e["terminal_reserve"]):
                raise ValueError("Action allowance or terminal reserve is unavailable")
            e["revision"] += 1
            record = {"revision_started": e["revision"], "kind": kind, "allowance": allowance, "entered": 0, "completed": 0, "complete": False, "failure": None}
            attempt = Attempt(self, record)
            e["operations"].append(record)
            e["active"], e["status"] = attempt, "running"
            return attempt


class Attempt:
    """Thread-affine action. Context exit seals success only after validation and commit."""
    def __init__(self, owner, record):
        self._owner, self._record = owner, record
        self._thread, self._started, self._in_call, self._pending = threading.get_ident(), False, False, None

    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self

    def __reduce__(self):
        raise TypeError("An active attempt cannot be serialized")

    def _check(self):
        self._owner._check()
        if threading.get_ident() != self._thread:
            raise RuntimeError("An action attempt belongs to its creating thread")
        e = self._owner._entry
        if e["active"] is not self or e["status"] != "running":
            raise RuntimeError("The shared attempt has already closed")

    def _fail(self, reason):
        e = self._owner._entry
        e["status"], e["active"] = "failed", None
        e["revision"] += 1
        self._record["failure"] = reason[:512]
        self._record["revision_closed"] = e["revision"]

    def __enter__(self):
        _process()
        with _LOCK:
            self._check()
            if self._started:
                raise RuntimeError("An action context can only be entered once")
            self._started = True
            return self

    def call(self, function, *args, **kwargs):
        _process()
        with _LOCK:
            self._check()
            if not self._started or self._pending is not None or self._in_call or not callable(function):
                raise RuntimeError("A fresh serial callable entry is required")
            if self._record["entered"] >= self._record["allowance"]:
                raise ValueError("The actual call would exceed this action's reserved allowance")
            self._in_call = True
            self._record["entered"] += 1
            self._owner._entry["entered"] += 1
        try:
            result = function(*args, **kwargs)
        except BaseException as exc:
            with _LOCK:
                self._in_call = False
                self._fail(type(exc).__name__ + ": " + str(exc))
            raise
        with _LOCK:
            self._in_call = False
            self._record["completed"] += 1
            self._owner._entry["completed"] += 1
        return result

    def commit(self, new_state_sha256):
        _process()
        _hash(new_state_sha256)
        with _LOCK:
            self._check()
            if not self._started or self._in_call or self._pending is not None or self._record["entered"] != self._record["allowance"] or self._record["completed"] != self._record["allowance"]:
                raise RuntimeError("Commit requires all reserved calls to enter and complete exactly once")
            self._pending = new_state_sha256

    def __exit__(self, exc_type, exc, traceback):
        _process()
        if threading.get_ident() != self._thread:
            raise RuntimeError("An action must close in its creating thread")
        with _LOCK:
            e = self._owner._entry
            if e["active"] is not self:
                if exc_type is None:
                    raise RuntimeError("The action failed before context closure")
                return False
            if exc_type is not None or self._pending is None:
                self._fail("uncommitted exit" if exc_type is None else exc_type.__name__ + ": " + str(exc))
                if exc_type is None:
                    raise RuntimeError("An uncommitted action closes the shared path as failed")
                return False
            e["state_sha256"], e["active"] = self._pending, None
            e["status"] = "closed" if self._record["kind"] == "terminal" else "open"
            e["revision"] += 1
            self._record.update(complete=True, revision_closed=e["revision"], state_sha256=self._pending)
        return False
