"""Trusted local enrollment and a strictly structural one-episode byte protocol."""
from contextlib import contextmanager
from dataclasses import dataclass
import json
import re
from secrets import token_hex
from types import MappingProxyType

from host import Controller, LEARN, SHADOW
from prefix import ACTIONS, CUES, encoded, root
from stream_owner import opaque, require


PROFILE = "local-visible-function-items-v1"
MAX_WIRE = 512
MAX_CALLS = 16


@dataclass(frozen=True, init=False, slots=True, repr=False, eq=False)
class Endpoint:
    """Owner-side only. Keep Controller, the mapping and grant tokens private."""

    host: Controller
    domain: str
    names: MappingProxyType
    allowed: frozenset
    cues: bool
    policy: str

    def __init__(self, controller, tools, *, allow_cues=False):
        require(isinstance(controller, Controller) and type(tools) is dict and
                0 < len(tools) <= 128 and type(allow_cues) is bool, "configuration")
        object.__setattr__(self, "host", controller)
        object.__setattr__(self, "domain", controller._store.domain)
        actions = ACTIONS[self.domain]
        require(all(type(alias) is str and re.fullmatch("[A-Za-z0-9_-]{1,64}", alias)
                    and type(action) is str and action in actions[1:]
                    for alias, action in tools.items()), "invalid tool registration")
        catalog = {name: actions.index(target) for name, target in tools.items()}
        object.__setattr__(self, "names", MappingProxyType(catalog))
        object.__setattr__(self, "allowed", frozenset(catalog.values()))
        object.__setattr__(self, "cues", allow_cues)
        object.__setattr__(self, "policy", root([PROFILE, self.domain, tools, allow_cues, CUES, actions]))
        with controller._transaction():
            controller._store.db.execute(
                "CREATE TABLE IF NOT EXISTS adapter_consent("
                "id TEXT PRIMARY KEY,source TEXT,purpose TEXT,issued INTEGER,until INTEGER,policy TEXT)"
            )

    def grant(self, source, purpose, *, until, approved=False, approve_cues=False):
        require(approved is True and approve_cues is self.cues, "explicit profile approval")
        db = self.host._store.db
        # Scoped to this connection and only this call. Store the profile in
        # precisely the existing Controller.grant transaction. Plain Controller
        # grants never acquire the additional consent.
        db.create_function("local_item_profile", 0, lambda: self.policy)
        try:
            db.execute("""
                CREATE TEMP TRIGGER add_adapter_consent AFTER INSERT ON main.leases
                BEGIN
                    SELECT CASE WHEN (SELECT count(*) FROM adapter_consent)>=65536
                                THEN RAISE(ABORT,'consent capacity') END;
                    INSERT INTO adapter_consent
                        SELECT NEW.id, NEW.source, NEW.purpose, last, NEW.until, local_item_profile()
                        FROM host_time;
                END""")
            try:
                return self.host.grant(source, purpose, until=until, approved=True)
            finally:
                db.execute("DROP TRIGGER temp.add_adapter_consent")
        finally:
            db.create_function("local_item_profile", 0, None)

    def ledger(self):
        """Owner-only status. Absence of a matching current lease means closed."""
        with self.host._transaction():
            return self.host._store.db.execute("""
                SELECT a.purpose,a.issued,a.until,a.policy,l.id IS NOT NULL
                FROM adapter_consent a LEFT JOIN leases l
                ON l.id=a.id AND l.source=a.source AND l.purpose=a.purpose AND l.until=a.until
                ORDER BY a.rowid""").fetchall()

    def _validate(self, source, grants, version=None):
        with self.host._transaction():
            for key, purpose in grants:
                row = self.host._store.db.execute("""
                    SELECT 1 FROM adapter_consent a JOIN leases l
                    ON l.id=a.id AND l.source=a.source AND l.purpose=a.purpose AND l.until=a.until
                    WHERE l.source=? AND l.id=? AND l.purpose=? AND a.policy=?""",
                    (source, key, purpose, self.policy)).fetchone()
                if not row:
                    raise PermissionError("missing local profile grant")
            if version is not None:
                require(self.host._store._read()[-1] == version, "stale model")

    def start(self, source, group, trial, *, learn=None, shadow=None, expected=None):
        grants = [(opaque(v), p) for v, p in ((learn, LEARN), (shadow, SHADOW)) if v is not None]
        require(grants, "no requested purpose")
        self._validate(opaque(source), grants)
        session = self.host.start(source, group, trial, learn=learn, shadow=shadow, expected=expected)
        return Channel(self, session, opaque(source), grants)


def number(n, bound):
    return type(n) is int and 0 <= n < bound


def decode(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_WIRE, "bounded frame")
    try:
        data = json.loads(raw.decode("ascii"))
        require(encoded(data) == raw, "noncanonical frame")
    except (ValueError, UnicodeError, RecursionError):
        raise ValueError("malformed frame") from None
    require(type(data) is dict and type(data.get("kind")) is str and
            data["kind"] in ("user", "reply", "calls", "result"), "frame type")
    fields = {"user": {"mask"}, "reply": set(), "calls": {"first", "count"}, "result": {"slot"}}
    require(set(data) == {"v", "run", "seq", "turn", "kind"} | fields[data["kind"]] and
            type(data["v"]) is int and data["v"] == 1 and type(data["run"]) is str and
            number(data["seq"], 511) and number(data["turn"], 511), "frame schema")
    return data


class Channel:
    """One bounded run. Keep this object inside the trusted host process."""

    def __init__(self, endpoint, session, source, grants):
        self.endpoint = endpoint
        self._session = session
        self._source = source
        self._grants = grants
        self.run = token_hex(16)
        self.seq = self.turn = 0
        self.phase = "initial"
        self.remaining = set()
        self._last = None
        self._last_value = None

    def abort(self):
        self.phase = "closed"
        self._session.cancel()
        self.remaining.clear()
        self._last = self._last_value = None

    def check(self):
        require(self.phase != "closed", "closed run")
        self.endpoint._validate(self._source, self._grants, self._session._version)

    @contextmanager
    def guarded(self):
        try:
            self.check()
            yield
        except BaseException:
            self.abort()
            raise

    def accept(self, raw):
        with self.guarded():
            data = decode(raw)
            require(data["run"] == self.run, "wrong run")
            if self._last == raw:
                self.check()
                return self._last_value
            require(data["seq"] == self.seq and data["turn"] == self.turn, "order")
            kind = data["kind"]
            event = dict(seq=self.seq)
            if kind == "user":
                require(self.phase in ("initial", "user") and number(data["mask"], 1 << len(CUES)) and
                        (self.endpoint.cues or data["mask"] == 0), "unapproved user features")
                event.update(kind="user", cues=sorted(c for i, c in enumerate(CUES)
                                                      if data["mask"] & (1 << i)))
                self.phase = "assistant"
            elif kind in ("reply", "calls"):
                require(self.phase in ("initial", "assistant"), "ambiguous assistant turn")
                if kind == "reply":
                    event.update(kind="assistant", action="reply", parallel=False)
                    self.turn += 1
                    self.phase = "user"
                else:
                    first, count = data["first"], data["count"]
                    require(number(first, 16) and first in self.endpoint.allowed and
                            number(count, MAX_CALLS+1) and count > 0, "invalid calls")
                    event.update(kind="assistant", action=ACTIONS[self.endpoint.domain][first],
                                 parallel=count > 1)
                    self.remaining = set(range(count))
                    self.phase = "outputs"
            else:
                require(self.phase == "outputs" and number(data["slot"], MAX_CALLS) and
                        data["slot"] in self.remaining, "unmatched result")
                self.remaining.remove(data["slot"])
                event.update(kind="tool")
                if not self.remaining:
                    self.phase = "assistant"
                    self.turn += 1
            value = self._session.push(event)
            # Never expose a suggestion based on a partial parallel return.
            self._last_value = None if self.remaining else value
            self._last = raw
            self.seq += 1
            return self._last_value

    def finish(self, *, success):
        # Terminal approval belongs to the host, never to the byte producer.
        try:
            with self.guarded():
                require(self.seq > 0 and not self.remaining, "unfinished invocation")
                return self._session.finish(success=success)
        finally:
            self.abort()
