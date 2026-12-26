"""Local, trusted participants only. The sole effect is a numerical admission record."""

from dataclasses import asdict, dataclass
from pathlib import Path
import secrets
import sqlite3
from time import monotonic_ns

from prefix import root

MAX_NS = 2_000_000_000


class Refused(ValueError):
    pass


def check(ok, reason):
    if not ok:
        raise Refused(reason)


@dataclass(frozen=True)
class Answer:
    heads: str
    rows: int
    action: int


@dataclass(frozen=True)
class Plan:
    domain: str
    probe: str
    epochs: tuple
    # One row per epoch, indexed by the mask of withdrawn sources.
    table: tuple

    @property
    def digest(self):
        return root(asdict(self))


@dataclass(frozen=True)
class View:
    issuer: str
    plan: str
    revision: int
    generation: int
    removed: int
    commitment: str | None


@dataclass(frozen=True)
class Lease:
    node: int
    session: str
    serial: int
    view: View
    issued: int
    expires: int
    answer: Answer


def check_request(node, nonce):
    check(type(node) is int and 0 <= node < 8 and type(nonce) is int and 0 <= nonce < 2**63,
          "request")


def connect(path, initialize):
    # Opening a lost journal must not automatically re-initialize its counters.
    if initialize:
        Path(path).touch(exist_ok=False)
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True, isolation_level=None)
    db.execute("PRAGMA synchronous=FULL")
    return db


class Service:
    """A trusted caller controls creation and admin operations on a serialized store."""

    def __init__(self, path, plan, *, initialize=False, expected=None, clock=monotonic_ns):
        self.plan = plan
        self.identity = plan.digest
        self.clock = clock
        self.db = connect(path, initialize)
        try:
            if initialize:
                with self.db as db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("CREATE TABLE current (issuer, plan, revision, generation, removed, serial)")
                    db.execute("INSERT INTO current VALUES (?,?,0,0,0,0)",
                               (secrets.token_hex(32), self.identity))
                    db.execute("CREATE TABLE admissions (node, nonce, revision, answer, PRIMARY KEY(node,nonce))")
            self.issuer = self.db.execute("SELECT issuer FROM current").fetchone()[0]
            check(initialize or self.issuer == expected, "wrong issuer")
            self.view()
        except Exception:
            self.close()
            raise

    def close(self):
        self.db.close()

    def view(self):
        [(issuer, plan, rev, generation, removed, serial)] = self.db.execute("SELECT * FROM current")
        check(issuer == self.issuer and plan == self.identity, "identity")
        check(type(generation) is int and 0 <= generation < len(self.plan.epochs)
              and type(removed) is int and 0 <= removed <= 3 and type(rev) is int
              and rev == generation + removed.bit_count() and type(serial) is int and serial >= 0,
              "invalid frontier")
        answer = self.plan.table[generation][removed]
        commitment = root(asdict(answer)) if answer is not None else None
        return View(issuer, plan, rev, generation, removed, commitment)

    def update(self, expected, operation):
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            view = self.view()
            check(view == expected and root(asdict(view)) == root(asdict(expected)), "stale view")
            mask, generation = view.removed, view.generation
            if operation == "advance":
                check(generation + 1 < len(self.plan.epochs), "unregistered epoch")
                generation += 1
            else:
                check(operation in ("gpt", "claude"), "unknown operation")
                bit = 1 if operation == "gpt" else 2
                check(not (mask & bit), "already withdrawn")
                mask |= bit
            db.execute("UPDATE current SET revision=revision+1, generation=?, removed=?", (generation, mask))
            return self.view()

    def commit(self, node, nonce, proposed):
        check_request(node, nonce)
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            view = self.view()
            check(view == proposed and view.commitment is not None
                  and root(asdict(view)) == root(asdict(proposed)),
                  "stale or empty")
            result = db.execute("INSERT INTO admissions VALUES (?,?,?,?) ON CONFLICT DO NOTHING",
                                (node, nonce, view.revision, view.commitment))
            check(result.rowcount == 1, "replay")
            answer = self.plan.table[view.generation][view.removed]
        return answer

    def issue(self, node, duration, expected, session):
        check_request(node, 0)
        check(type(session) is str and len(session) == 64, "host session")
        check(type(duration) is int and 0 < duration <= MAX_NS, "bad duration")
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            view = self.view()
            check(view == expected and view.commitment is not None
                  and root(asdict(view)) == root(asdict(expected)),
                  "stale or empty")
            serial = db.execute("UPDATE current SET serial=serial+1 RETURNING serial").fetchone()[0]
            now = self.clock()
            check(type(now) is int and 0 <= now < 2**63 - MAX_NS, "clock")
            answer = self.plan.table[view.generation][view.removed]
        return Lease(node, session, serial, view, now, now + duration, answer)


class Host:
    """A trusted host. Only the trusted IPC receiver supplies issued leases and views."""

    def __init__(self, path, node, issuer, plan_digest, *, initialize=False, clock=monotonic_ns):
        check_request(node, 0)
        self.scope = (node, issuer, plan_digest)
        self.session = secrets.token_hex(32)
        self.clock = clock
        self.active = None  # A restart always needs a new lease.
        self.last_clock = 0
        self.db = connect(path, initialize)
        try:
            with self.db as db:
                db.execute("BEGIN IMMEDIATE")
                if initialize:
                    db.execute("CREATE TABLE floor (node, issuer, plan, revision, serial, observed, session)")
                    db.execute("INSERT INTO floor VALUES (?,?,?,0,0,0,?)", (*self.scope, self.session))
                    db.execute("CREATE TABLE spent (nonce INTEGER PRIMARY KEY, revision INTEGER)")
                else:
                    # Starting a replacement fences the previous owner of the same durable journal.
                    db.execute("UPDATE floor SET session=?", (self.session,))
                self._floor()
        except Exception:
            self.close()
            raise

    def close(self):
        self.active = None
        self.db.close()

    def _floor(self):
        [(node, issuer, plan, revision, serial, observed, session)] = self.db.execute("SELECT * FROM floor")
        check(session == self.session, "retired host")
        check((node, issuer, plan) == self.scope and all(type(v) is int and v >= 0
              for v in (revision, serial, observed)), "host identity")
        return revision, serial, observed

    def _now(self, previous):
        now = self.clock()
        if type(now) is not int or not max(self.last_clock, previous) <= now < 2**63:
            self.active = None
            raise Refused("clock")
        self.last_clock = now
        return now

    def observe(self, view):
        check((view.issuer, view.plan) == self.scope[1:], "wrong scope")
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            rev, _, _ = self._floor()
            check(view.revision >= rev, "regressed view")
            db.execute("UPDATE floor SET revision=?", (view.revision,))
        if self.active and self.active.view != view:
            self.active = None

    def install(self, issued):
        check(type(issued) is Lease and issued.session == self.session
              and (issued.node, issued.view.issuer, issued.view.plan) == self.scope,
              "wrong lease")
        check(type(issued.answer) is Answer and root(asdict(issued.answer)) == issued.view.commitment
              and type(issued.serial) is int
              and type(issued.issued) is int and type(issued.expires) is int
              and 0 < issued.expires - issued.issued <= MAX_NS, "invalid lease")
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            rev, serial, last = self._floor()
            check(issued.serial > serial and issued.view.revision >= rev, "old lease")
            now = self._now(last)
            check(issued.issued <= now < issued.expires, "outside window")
            db.execute("UPDATE floor SET revision=?, serial=?, observed=?",
                       (issued.view.revision, issued.serial, now))
        self.active = issued

    def use(self, nonce):
        """Reserve once, then check the host clock again after the durable write."""
        check_request(self.scope[0], nonce)
        active = self.active
        check(active is not None, "no lease")
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            rev, serial, prior = self._floor()
            check(rev == active.view.revision and serial == active.serial, "superseded")
            start = self._now(prior)
            check(start < active.expires, "expired")
            result = db.execute("INSERT INTO spent VALUES (?,?) ON CONFLICT DO NOTHING", (nonce, rev))
            check(result.rowcount == 1, "replay")
            db.execute("UPDATE floor SET observed=?", (start,))
        checked = self._now(start)
        check(checked < active.expires, "expired after reservation")
        return active.answer, checked
