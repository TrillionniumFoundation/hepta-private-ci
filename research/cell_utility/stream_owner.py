"""Opt-in in-process observer for local numerical experiments. No action authority."""

import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile

import numpy as np

import moments
from prefix import ACTIONS, CUES, DOMAINS, PINS, Prefix, encoded, project, read, root, split, task_root

FROZEN = "ec5b241dd7014e63ede94402e15501a33eb94ef732fc3599317bbd9d1891785d"
INPUTS = "c0049ef0c9e8fe642d6bb9201d1dec87acbecdc1a7eea4b90c934f0cdd4584da"
FIT = "local-fit-v1"
CHECK = "local-head-check-v1"
FIELDS = {"user": {"cues"}, "tool": set(), "assistant": {"action", "parallel"},
          "end": {"success"}}
MAX_ROWS = 32767


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def opaque(key):
    require(type(key) is str and re.fullmatch("[a-f0-9]{64}", key), "opaque key required")
    return root(["stream-owner-v1", key])


def accumulate(domain, events):
    """One bounded, sequenced episode. Ignore the entire update on an invalid suffix."""
    prefix, previous = Prefix(), None
    actions = ACTIONS[domain]
    width = 65 + len(actions)
    stats = np.zeros((2, 65, width), dtype=np.int64)
    receipt = hashlib.sha256()
    success = None
    for seq, event in enumerate(events):
        require(seq < 512 and success is None and type(event) is dict, "invalid stream")
        kind = event.get("kind")
        require(type(kind) is str and kind in FIELDS
                and set(event) == FIELDS[kind] | {"kind", "seq"}
                and type(event["seq"]) is int and event["seq"] == seq, "event schema or order")
        if kind == "user":
            cues = event["cues"]
            require(previous in (None, "assistant") and type(cues) is list
                    and len(cues) <= len(CUES) and all(type(c) is str and c in CUES for c in cues)
                    and sorted(set(cues)) == cues, "invalid local cues")
            prefix.observe_user(" ".join(cues))
        elif kind == "assistant":
            action, parallel = event["action"], event["parallel"]
            require(previous in (None, "user", "tool") and type(action) is str and action in actions
                    and type(parallel) is bool and not (parallel and action == "reply"), "action")
            y = actions.index(action)
            if previous is not None:
                x = np.array((*prefix.before(previous), 1), dtype=np.int64)
                part = stats[x[0]]
                part[:, :65] += np.outer(x, x)
                part[:, 65+y] += x
            prefix.observe_action(y, parallel)
        elif kind == "tool":
            require(previous in ("assistant", "tool") and prefix.last != 0, "tool order")
        else:
            require(type(event["success"]) is bool, "outcome")
            success = event["success"]
        receipt.update(encoded(event) + b"\n")
        previous = kind
    require(success is not None and (not success or stats[:, 64, 64].sum() > 0), "incomplete")
    return receipt.hexdigest(), stats if success else None


def heads(stats):
    return {name: moments.quantize(moments.solve(s[:, :65], s[:, 65:]))
            for name, s in (("reference", stats.sum(axis=0)),
                            ("after_user", stats[0]), ("after_tool", stats[1]))}


class Owner:
    """Trusted local controller. Give observers only ingest access and a fit capability."""

    def __init__(self, path, domain):
        require(domain in DOMAINS, "domain")
        self.domain = domain
        self.shape = (2, 65, 65 + len(ACTIONS[domain]))
        self.schema = root(["stream-owner-v1", moments.contract(domain),
                            hashlib.sha256(Path(moments.__file__).read_bytes()).hexdigest(),
                            hashlib.sha256(Path(__file__).read_bytes()).hexdigest()])
        self.db = sqlite3.connect(path, isolation_level=None)
        try:
            self.db.execute("PRAGMA secure_delete=ON")
            with self.db as db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE IF NOT EXISTS state (schema_id TEXT, instance TEXT, "
                           "revision INTEGER, total BLOB, checksum TEXT)")
                db.execute("CREATE TABLE IF NOT EXISTS grants (id TEXT PRIMARY KEY, purpose TEXT, "
                           "contribution BLOB)")
                db.execute("CREATE TABLE IF NOT EXISTS seen (unit TEXT PRIMARY KEY, "
                           "owner TEXT, fingerprint TEXT)")
                if not db.execute("SELECT 1 FROM state").fetchone():
                    require(not db.execute("SELECT 1 FROM grants UNION ALL SELECT 1 FROM seen").fetchone(),
                            "missing state")
                    instance = secrets.token_hex(32)
                    blob = np.zeros(self.shape, dtype="<u2").tobytes()
                    db.execute("INSERT INTO state VALUES (?,?,?,?,?)",
                               (self.schema, instance, 0, blob, self._digest(instance, 0, blob)))
                self._read()
        except Exception:
            self.close()
            raise

    def close(self):
        self.db.close()

    def _digest(self, instance, revision, blob):
        return root([self.schema, instance, revision, hashlib.sha256(blob).hexdigest()])

    def _read(self):
        [(schema, instance, revision, blob, digest)] = self.db.execute("SELECT * FROM state")
        require(schema == self.schema and digest == self._digest(instance, revision, blob),
                "state identity")
        total = np.frombuffer(blob, dtype="<u2").reshape(self.shape).astype(np.int64)
        actual = np.zeros_like(total)
        for (part,) in self.db.execute("SELECT contribution FROM grants WHERE purpose=?", (FIT,)):
            actual += np.frombuffer(part, dtype="<u2").reshape(self.shape)
        require(np.array_equal(total, actual) and total[:, 64, 64].sum() <= MAX_ROWS,
                "inconsistent contribution inventory")
        return instance, revision, total, digest

    def _replace(self, instance, revision, total):
        require(total.min() >= 0 and total.max() <= MAX_ROWS
                and total[:, 64, 64].sum() <= MAX_ROWS, "observation cap")
        blob = total.astype("<u2").tobytes()
        self.db.execute("UPDATE state SET revision=?, total=?, checksum=?",
                        (revision+1, blob, self._digest(instance, revision+1, blob)))

    def grant(self, purpose, *, approved=False):
        require(approved is True and purpose in (FIT, CHECK), "explicit scope required")
        token = secrets.token_hex(32)
        empty = np.zeros(self.shape, dtype="<u2").tobytes() if purpose == FIT else None
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            require(db.execute("SELECT count(*) FROM grants").fetchone()[0] < 128, "grant cap")
            db.execute("INSERT INTO grants VALUES (?,?,?)", (opaque(token), purpose, empty))
        return token

    def _authorize(self, token, purpose):
        active = self.db.execute("SELECT contribution FROM grants WHERE id=? AND purpose=?",
                                 (opaque(token), purpose)).fetchone()
        if active is None:
            raise PermissionError("no current permission for this purpose")
        return active[0]

    def ingest(self, token, group, trial, events):
        self._authorize(token, FIT)  # Do not start the event iterator before authorization.
        require(type(trial) is int and 0 <= trial < 4, "trial")
        unit = root([self.domain, opaque(group), trial])
        fingerprint, delta = accumulate(self.domain, events)
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            part = self._authorize(token, FIT)  # Recheck after capture, under the write lock.
            prior = db.execute("SELECT owner, fingerprint FROM seen WHERE unit=?", (unit,)).fetchone()
            if prior is not None:
                require(prior == (opaque(token), fingerprint), "conflicting or withdrawn unit")
                return "duplicate"
            require(db.execute("SELECT count(*) FROM seen").fetchone()[0] < 65536, "group cap")
            db.execute("INSERT INTO seen VALUES (?,?,?)", (unit, opaque(token), fingerprint))
            if delta is None:
                return "failed"
            instance, revision, total, _ = self._read()
            updated = np.frombuffer(part, dtype="<u2").reshape(self.shape) + delta
            self._replace(instance, revision, total + delta)
            db.execute("UPDATE grants SET contribution=? WHERE id=?",
                       (updated.astype("<u2").tobytes(), opaque(token)))
            return "learned"

    def revoke(self, token):
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT purpose, contribution FROM grants WHERE id=?",
                             (opaque(token),)).fetchone()
            if row is None:
                return False
            if row[0] == FIT:
                instance, revision, total, _ = self._read()
                removed = np.frombuffer(row[1], dtype="<u2").reshape(self.shape)
                self._replace(instance, revision, total - removed)
                db.execute("UPDATE seen SET owner=NULL, fingerprint=NULL WHERE owner=?", (opaque(token),))
            db.execute("DELETE FROM grants WHERE id=?", (opaque(token),))
            return True

    def version(self, token):
        with self.db as db:
            db.execute("BEGIN")
            self._authorize(token, CHECK)
            return self._read()[-1]

    def preview(self, token, expected):
        with self.db as db:
            db.execute("BEGIN")
            self._authorize(token, CHECK)
            _, _, total, version = self._read()
            require(version == expected, "stale model")
            require(total[:, 64, 64].sum() > 0, "empty model")
            return heads(total)


def simulation_events(episode):
    """Local adapter for pinned simulations only. Never forward free text or arguments."""
    for seq, message in enumerate(episode["messages"]):
        kind = message["role"]
        event = dict(kind=kind, seq=seq)
        if kind == "assistant":
            calls = message.get("tool_calls") or []
            event.update(action=calls[0]["name"] if calls else "reply", parallel=len(calls) > 1)
        elif kind == "user":
            prefix = Prefix()
            prefix.observe_user(message.get("content"))
            event.update(cues=sorted(prefix.cues))
        yield event
    yield dict(kind="end", seq=len(episode["messages"]), success=episode["reward_info"]["reward"] == 1)


def recompute(domain, rows):
    stats = []
    for route in (0, 1):
        selected = [s for s in rows if s.x[0] == route]
        if selected:
            x, y = moments.matrix(selected, len(ACTIONS[domain]))
            stats.append(np.column_stack((x.T @ x, x.T @ y)))
        else:
            stats.append(np.zeros((65, 65 + len(ACTIONS[domain])), dtype=np.int64))
    return np.stack(stats)


def simulate(archive, path, domain, frozen):
    counts, rows, grants = Counter(), [], []
    owner = Owner(path, domain)
    try:
        check = owner.grant(CHECK, approved=True)
        for teacher in ("gpt", "claude"):
            token = owner.grant(FIT, approved=True)
            grants.append(token)
            tasks, episodes = read(archive, domain, teacher)
            selected = set(split(tasks)[0])
            for ep in episodes:
                source = task_root(domain, ep["task_id"])
                if source not in selected:
                    continue
                group = root([teacher, source])
                outcome = owner.ingest(token, group, ep["trial"], simulation_events(ep))
                counts[outcome] += 1
                if outcome == "learned":
                    if not rows:
                        first = ep
                    rows.extend(project(domain, teacher, ep))
                if (counts["failed"] + counts["learned"]) % 32 == 0:
                    version = owner.version(check)
                    owner.close()
                    owner = Owner(path, domain)
                    actual = owner.preview(check, version)
                    batch = recompute(domain, rows)
                    require(np.array_equal(owner._read()[2], batch) and actual == heads(batch),
                            "batch divergence")
                    counts["restart_checks"] += 1
            if teacher == "gpt":
                parent = rows.copy()
                expected = owner.preview(check, owner.version(check))
                require(expected["reference"] == frozen["parent"], "parent mismatch")
        full = owner.version(check)
        actual = owner.preview(check, full)
        require(all(w == frozen[k] for k, w in actual.items()), "frozen model mismatch")
        batch = recompute(domain, rows)
        require(np.array_equal(owner._read()[2], batch) and actual == heads(batch), "final batch mismatch")
        owner.revoke(grants[1])
        owner.close()
        with closing(Owner(path, domain)) as recovered:
            try:
                recovered.preview(check, full)
            except ValueError as exc:
                require(str(exc) == "stale model", "unexpected failure")
            else:
                raise RuntimeError("accepted revoked model")
            current = recovered.version(check)
            batch = recompute(domain, parent)
            require(np.array_equal(recovered._read()[2], batch) and current != full
                    and recovered.preview(check, current) == expected == heads(batch), "withdrawal mismatch")
            again = recovered.ingest(grants[0], root(["gpt", parent[0].source]),
                                     first["trial"], simulation_events(first))
            require(again == "duplicate" and recovered.version(check) == current, "duplicate")
            recovered.revoke(grants[0])
            require(not recovered._read()[2].any(), "nonzero final state")
        return dict(counts=counts, rows=len(rows), remaining_rows=len(parent),
                    withdrawn_rows=len(rows)-len(parent), matched_frozen_heads=4,
                    stale_refused=True, restored_parent=True, duplicate_ignored=True, final_zero=True)
    finally:
        owner.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("weights", type=Path)
    args = parser.parse_args()
    freeze = json.loads(Path(__file__).with_name("freeze.json").read_bytes())
    weights = json.loads(args.weights.read_bytes())
    require(root(PINS) == INPUTS and root(freeze) == FROZEN
            and root(weights) == freeze["weights"], "freeze mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        results = {d: simulate(args.archive, Path(tmp)/d, d, weights[d]) for d in DOMAINS}
    print(json.dumps(dict(frozen=FROZEN, inputs=INPUTS, domains=results,
                          source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),
                     sort_keys=True, indent=2))
