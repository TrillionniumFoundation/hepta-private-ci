"""Controlled local authority boundary; this is not a production lease service."""
from contextlib import contextmanager
from dataclasses import asdict
from threading import Lock
import time

from .records import AuthorityKey, encoded, is_digest, require

MAX_EVENTS = 4096


class AuthorityError(RuntimeError):
    pass


class _Guard:
    def __init__(self, registry, keys, phase, attempt, budget):
        self._registry, self.keys = registry, keys
        self.phase, self.attempt = phase, attempt
        self.epoch = registry._epoch
        self._remaining, self._pending, self._closed = budget, {}, False

    def _event(self, event, data, *, closing=False):
        if self._closed or self._remaining < (1 if closing else 2):
            self._registry._failed = True
            raise AuthorityError("authority_event_budget")
        self._remaining -= 1
        self._registry._append(event, dict(phase=self.phase, attempt=self.attempt,
            epoch=self.epoch, **data))

    def check(self, phase):
        if self._closed or self._registry._failed or self._registry._unresolved:
            raise AuthorityError("authority_unavailable")
        if any(key not in self._registry._allowed for key in self.keys):
            self._event("denied", dict(check=phase, keys=[asdict(key) for key in self.keys]))
            raise AuthorityError("source_or_runtime_authority_denied")
        self._event("checked", dict(check=phase, keys=[asdict(key) for key in self.keys]))

    def dispatch(self, resource, identity):
        self.check("before_dispatch")
        token = (self.attempt, len(self._registry._events))
        require(type(resource) is str and type(identity) is str, "dispatch_identity")
        self._pending[token] = (resource, identity)
        self._event("dispatched", dict(token=token, resource=resource, identity=identity))
        return token

    def complete(self, token, *, status):
        if self._closed or token not in self._pending:
            raise AuthorityError("unknown_authority_dispatch")
        require(status in ("returned", "failed_confirmed_quiescent"), "completion_status")
        self._event("completed", dict(token=token, status=status))
        del self._pending[token]

    def publication(self):
        if self._pending:
            raise AuthorityError("unresolved_dispatch_before_publication")
        self.check("final_publication")

    def observation(self):
        return dict(schema="hepta.memory-router.authority-observation.v1",
            registry=self._registry.identity, epoch=self.epoch, phase=self.phase,
            attempt=self.attempt, keys=tuple(self.keys), pending=tuple(self._pending))

    def _close(self):
        if self._pending:
            self._registry._unresolved = tuple((token, *value) for token, value in self._pending.items())
        self._event("released", dict(confirmed_quiescent=not self._pending,
                    unresolved=tuple(self._pending)), closing=True)
        self._closed = True


class AuthorityRegistry:
    """Writers acquire only this lock; callers acquire owner before registry.

    Build holds this guard across actual child use and confirmed termination,
    then releases it before any later owner stage. Unknown child/backend
    completion blocks all future guards and completion claims. No reset or
    forgetting API is provided here.
    """
    def __init__(self, identity, admitted):
        require(is_digest(identity), "registry_identity")
        require(type(admitted) is tuple and all(type(key) is AuthorityKey for key in admitted),
                "authority_key_tuple")
        self.identity, self._lock = identity, Lock()
        self._allowed, self._epoch = set(admitted), 0
        self._events, self._unresolved, self._failed = [], (), False

    def _append(self, event, value):
        if len(self._events) >= MAX_EVENTS:
            self._failed = True
            raise AuthorityError("authority_event_capacity")
        self._events.append(encoded(dict(sequence=len(self._events), event=event,
            monotonic_ns=time.monotonic_ns(), data=value)))

    def events(self):
        with self._lock:
            return tuple(self._events)

    def status(self):
        with self._lock:
            return self._epoch, tuple(sorted(self._allowed)), self._unresolved, self._failed

    @contextmanager
    def guard(self, keys, *, phase, attempt, event_budget=16):
        require(type(keys) is tuple and keys and all(type(key) is AuthorityKey for key in keys),
                "authority_keys")
        require(type(phase) is str and type(attempt) is str
                and 0 < len(phase) <= 64 and 0 < len(attempt) <= 128, "authority_attempt")
        require(type(event_budget) is int and 4 <= event_budget <= 64, "authority_reservation")
        with self._lock:
            if self._failed or self._unresolved:
                raise AuthorityError("authority_unavailable")
            if len(self._events)+event_budget > MAX_EVENTS:
                raise AuthorityError("authority_event_capacity")
            guard = _Guard(self, tuple(sorted(set(keys))), phase, attempt, event_budget)
            try:
                guard.check("guard_entry")
                yield guard
            finally:
                guard._close()

    def revoke(self, key):
        require(type(key) is AuthorityKey, "authority_key")
        with self._lock:
            if self._failed or self._unresolved:
                raise AuthorityError("revocation_completion_blocked_by_unresolved_use")
            if len(self._events)+1 > MAX_EVENTS:
                raise AuthorityError("authority_event_capacity")
            self._allowed.discard(key)
            self._epoch += 1
            self._append("revoked", dict(epoch=self._epoch, key=asdict(key)))
            return self._epoch
