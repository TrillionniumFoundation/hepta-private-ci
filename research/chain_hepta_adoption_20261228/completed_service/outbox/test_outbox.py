"""Compare real SQL actions with the independent finite model, then run process cases."""

from collections import Counter, deque
from contextlib import ExitStack
from itertools import permutations
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import oracle
from outbox import Ledger, Receipt, open_pair


def check(value, message):
    if not value:
        raise ValueError(message)


def sql_step(client, key, op):
    if op in ("D", "Q", "F", "U"):
        client.record(key, op)
    else:
        getattr(client, op)(key)


class Pair:
    """The comparison uses separate read-only connections, never the writer's cursor."""

    def __init__(self, directory):
        self.root = Path(directory)
        self.handles = ExitStack()
        self.open()

    def open(self):
        self.client = self.handles.enter_context(open_pair(self.root))
        self.local = self.reader("control")
        self.remote = self.reader("ledger")

    def reader(self, name):
        target = (self.root / (name + ".sqlite")).resolve().as_uri() + "?mode=ro"
        db = sqlite3.connect(target, uri=True, isolation_level=None)
        self.handles.callback(db.close)
        return db

    def perform(self, keys, action):
        i, op = action
        if op == "reopen":
            self.handles.close()
            self.open()
        else:
            sql_step(self.client, keys[i], op)

    def view(self, keys):
        states = []
        serials = []
        for name, key in zip(oracle.KEYS, keys):
            mask, cancelled, pending, saved, units = self.local.execute("""
                SELECT coalesce(sum(CASE kind WHEN 'D' THEN 1 WHEN 'Q' THEN 2
                                     WHEN 'F' THEN 4 WHEN 'U' THEN 8 END),0),
                       EXISTS(SELECT 1 FROM cancelled WHERE task=?1),
                       EXISTS(SELECT 1 FROM pending WHERE task=?1),
                       (SELECT serial FROM receipts WHERE task=?1),
                       coalesce((SELECT units FROM usage WHERE task=?1),0)
                FROM facts WHERE task=?1""", (key,)).fetchone()
            entry = self.remote.execute("SELECT serial FROM entries WHERE task=?", (key,)).fetchone()
            number = entry[0] if entry else None
            check(saved is None or saved == number, "same external serial")
            volatile = ""
            cache = self.client.observations
            if key in cache:
                if cache[key] is None:
                    volatile = "missing"
                else:
                    check(number is not None and cache[key] == Receipt(key, number), "read result")
                    volatile = name
            states.append(oracle.Task(mask, bool(cancelled), pending, int(entry is not None),
                                      int(saved is not None), units, volatile))
            serials.append(number)
        return tuple(states), tuple(serials)

    def close(self):
        for db in (self.local, self.remote):
            check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "file check")
            check(db.execute("PRAGMA foreign_key_check").fetchall() == [], "foreign keys")
        self.handles.close()


def paths():
    """Find a shortest positive prefix to each ordered pair of states."""
    todo = deque([oracle.START])
    known = {oracle.START: ()}
    while todo:
        world = todo.popleft()
        for op in oracle.ALL:
            new = oracle.step(world, op)
            if new not in known:
                known[new] = known[world] + (op,)
                todo.append(new)
    return known


def replay(root):
    prefixes = paths()
    states, metrics = oracle.enumerate_graph()
    check(set(prefixes) == states, "all reachable pairs")
    counts = Counter()
    singles = set()
    before_ledger = 0
    serial_checks = 0
    prefix_actions = 0
    pairs = list(prefixes.items())
    for start in range(0, len(pairs), 35):
        with tempfile.TemporaryDirectory(dir=root) as name:
            pair = Pair(name)
            for initial, path in pairs[start:start + 35]:
                for action in oracle.ALL:
                    i, op = action
                    case = counts["edges"]
                    keys = (f"{case}:A", f"{case}:B")
                    for part in path:
                        pair.perform(keys, part)
                    prefix_actions += len(path)
                    origin, first = pair.view(keys)
                    check(origin == initial, "reachable prefix")
                    expected = oracle.step(initial, action)
                    pair.perform(keys, action)
                    actual, serial = pair.view(keys)
                    check(actual == expected, "one SQL step")
                    pair.perform(keys, action)
                    again, last = pair.view(keys)
                    check(again == actual and last == serial, "immediate SQL repeat")
                    for old, new in zip(first, last):
                        if old is not None:
                            check(old == new, "immutable receipt identity")
                            serial_checks += 1
                    counts["edges"] += 1
                    counts["changed" if actual != initial else "self_loops"] += 1
                    if op == "submit" and initial[i].outbox and initial[i].ledger:
                        counts["repeat_submissions"] += 1
                    if op == "reopen":
                        for old in initial:
                            if old.outbox and old.ledger:
                                counts["ledger_only_reopen_slots"] += 1
                    if i == -1 or initial[1-i] == oracle.Task():
                        k = 0 if i == -1 else i
                        if initial[1-k] == oracle.Task():
                            s = initial[k]
                            singles.add((s._replace(observed="ok" if s.observed in oracle.KEYS
                                                   else s.observed), op))
                    before_ledger += int(actual != initial and op == "submit" and not initial[i].ledger)
            pair.close()
    check(dict(counts) == metrics, "oracle transition counts")
    check(len(singles) == 35 * 9, "every single task action")
    return dict(states=len(prefixes), transitions=dict(counts), distinct_single_edges=len(singles),
                setup_actions=prefix_actions, repeated_actions=counts["edges"],
                previously_assigned_serial_checks=serial_checks, new_submit_edges=before_ledger)


def orders(root):
    """Exercise all input orders with different interleavings, including split ownership."""
    matched = mixed = 0
    with tempfile.TemporaryDirectory(dir=root) as name:
        pair = Pair(name)
        for order in permutations("DQFU"):
            for pattern in range(16):
                index = matched + mixed
                keys = (f"{index}:A", f"{index}:B")
                expected = oracle.START
                for slot, event in enumerate(order):
                    step = ((pattern >> slot) & 1, event)
                    pair.perform(keys, step)
                    expected = oracle.step(expected, step)
                    check(pair.view(keys)[0] == expected, "ordering")
                if pattern in (0, 15):
                    check(sum(t.outbox for t in expected) == 1, "complete task")
                    matched += 1
                else:
                    check(not any(t.outbox for t in expected), "stay separate")
                    mixed += 1
        pair.close()
    return dict(same_task=matched, split=mixed)


# B is externally acknowledged but not locally saved while A is progressing.
FIRST = [(0, "Q"), (1, "U"), (1, "F"), (0, "D"), (1, "D"), (1, "Q"),
         (0, "F"), (1, "read"), (1, "submit")]
COMPLETE = FIRST + [(0, "U")]
STOPS = {
    "three_facts": FIRST,
    "cancelled": FIRST + [(0, "cancel")],
    "outbox_committed": COMPLETE,
    "late_cancel": COMPLETE + [(0, "cancel")],
    "lookup_empty": COMPLETE + [(0, "read")],
    "ledger_committed_before_return": COMPLETE + [(0, "read"), (0, "submit")],
    "receipt_in_memory": COMPLETE + [(0, "submit")],
    "duplicate_submission": COMPLETE + [(0, "submit"), (0, "submit")],
    "local_receipt_committed": COMPLETE + [(0, "submit"), (0, "save")],
    "both_saved": COMPLETE + [(0, "submit"), (0, "save"), (1, "save")],
}
PLANNED = 61


class StopAfterLedgerCommit(Ledger):
    """The writer exits voluntarily after commit, before the caller gets the result."""

    def accept(self, key):
        result = super().accept(key)
        if key == "A":
            os._exit(PLANNED)
        return result


def run_writer(directory, cut, mode):
    early = cut == "ledger_committed_before_return" and mode == "exit"
    cls = StopAfterLedgerCommit if early else Ledger
    with open_pair(directory, cls) as client:
        for i, action in STOPS[cut]:
            sql_step(client, oracle.KEYS[i], action)
        if mode == "exit":
            check(not early, "ledger boundary callback")
            os._exit(PLANNED)


def run_reader(directory, cut):
    expected = oracle.START
    for action in STOPS[cut]:
        expected = oracle.step(expected, action)
    expected = oracle.step(expected, (-1, "reopen"))
    pair = Pair(directory)
    before, old_serial = pair.view(oracle.KEYS)
    check(before == expected, "persistent prefix after process restart")
    # Supply remaining positive evidence. Cancelled tasks keep their old partial set.
    for event in ("U", "Q", "D", "F"):
        pair.perform(oracle.KEYS, (0, event))
        expected = oracle.step(expected, (0, event))
    actions = pair.client.recover()
    for key, event in actions:
        expected = oracle.step(expected, (oracle.KEYS.index(key), event))
    final, new_serial = pair.view(oracle.KEYS)
    check(final == expected and not pair.client.recover(), "quiet second recovery")
    for i, (earlier, later) in enumerate(zip(before, final)):
        submitted = actions.count((oracle.KEYS[i], "submit"))
        check(submitted == int(not earlier.ledger and not earlier.cancelled), "read before submit")
        if old_serial[i] is not None:
            check(old_serial[i] == new_serial[i], "preserved serial")
        check(later.local_count == later.ledger == int(not later.cancelled), "closed outcome")
    pair.perform(oracle.KEYS, (-1, "reopen"))
    check(pair.view(oracle.KEYS) == (final, new_serial), "second open after recovery")
    check(not pair.client.recover(), "empty outbox")
    pair.close()
    print(json.dumps(dict(before=[oracle.phase(s) for s in before], serial_before=old_serial,
                          serial_after=new_serial, local_count=[s.local_count for s in final],
                          recovery=actions), sort_keys=True))


def process_cases(root):
    output = {}
    callbacks = 0
    for cut in STOPS:
        identical = []
        for mode in ("close", "exit"):
            with tempfile.TemporaryDirectory(dir=root) as folder:
                cmd = [sys.executable, "-ISBO", str(Path(__file__).resolve()), "--worker", folder, cut]
                w = subprocess.run(cmd + [mode], check=False, capture_output=True, text=True)
                check(w.returncode == (0 if mode == "close" else PLANNED), "writer " + cut + w.stderr)
                r = subprocess.run(cmd + ["recover"], check=True, capture_output=True, text=True)
                data = json.loads(r.stdout)
                identical.append(data)
                callbacks += int(cut == "ledger_committed_before_return" and mode == "exit")
        check(identical[0] == identical[1], "same observed outcome after either exit")
        output[cut] = identical[0]
    return dict(boundaries=len(STOPS), planned_exits=len(STOPS), orderly_closes=len(STOPS),
                fresh_recovery_processes=2*len(STOPS), subprocesses=4*len(STOPS),
                pre_return_exit_callbacks=callbacks, paired_readbacks=output)


def main():
    check(hashlib.sha256((ROOT / "oracle.py").read_bytes()).hexdigest() ==
          "dc4c1fcc4bd7670ee2fd314bc44a012656935af7a52c419df6f0e0805b8e2052", "pinned oracle")
    check(sys.version_info >= (3, 12), "Python 3.12 or newer")
    fast = Path("/dev/shm")
    if not (fast.is_dir() and os.access(fast, os.W_OK | os.X_OK)):
        fast = Path.cwd()
    # All generated state is removed by the owner of each TemporaryDirectory.
    result = dict(schema="sqlite-outbox-positive-v1", external="simulated_local_database",
                  databases=2, journal_mode="wal", synchronous="FULL", production=False,
                  exhaustive=replay(fast), orders=orders(fast), processes=process_cases(Path.cwd()))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--worker":
        _, _, directory, cut, action = sys.argv
        if action == "recover":
            run_reader(directory, cut)
        else:
            run_writer(directory, cut, action)
    else:
        main()
