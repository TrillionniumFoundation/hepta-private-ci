"""Durable selection for a local integer budget. No service effects or transfers."""
from contextlib import contextmanager
import json
import sqlite3

from carry_host import Balance, arguments, early, late, require


@contextmanager
def book(path):
    db = sqlite3.connect(path, timeout=15, isolation_level=None)
    try:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("""CREATE TABLE IF NOT EXISTS picks(
                  ref TEXT PRIMARY KEY NOT NULL, plan TEXT NOT NULL, carry INTEGER NOT NULL,
                  choice INTEGER, balance INTEGER,
                  CHECK(carry BETWEEN 0 AND 4294967295),
                  CHECK((choice IS NULL AND balance IS NULL) OR
                        (choice IS NOT NULL AND balance IS NOT NULL AND
                         choice BETWEEN 0 AND 3 AND balance BETWEEN 0 AND carry)))""")
        yield db
    finally:
        db.close()


@contextmanager
def write(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def key(ref):
    require(type(ref) is str and 1 <= len(ref) <= 128 and ref.isascii(), "invalid reference")
    return (ref,)


def request(budget, debits):
    require(type(debits) is tuple and len(debits) == 5 and
            all(type(line) is tuple for line in debits), "plan")
    arguments((budget, *debits[0]))
    for line in debits[1:]:
        arguments((budget-sum(debits[0]), *line))
    return json.dumps([budget, debits], separators=(",", ":"))


def read(db, ref):
    row = db.execute("SELECT plan,carry,choice,balance FROM picks WHERE ref=?",key(ref)).fetchone()
    if row is None:
        return None
    raw, carry, choice, balance = row
    budget, payments = json.loads(raw)
    debits = tuple(tuple(v) for v in payments)
    require(request(budget, debits) == raw, "plan readback")
    parent = Balance(budget, debits[0], carry)
    require(choice is None and balance is None or type(choice) is int and 0 <= choice < 4,
            "stored choice")
    child = None if choice is None else Balance(parent.returned, debits[choice+1], balance)
    return debits, parent, choice, child


def reserve(db, fn, ref, budget, debits):
    raw = request(budget, debits)
    with write(db):
        found = read(db, ref)
        if found is not None:
            old, parent, _, _ = found
            require((parent.units,old) == (budget,debits), "reference already bound")
            return parent
        parent = early(fn, budget, debits[0])
        db.execute("INSERT INTO picks(ref,plan,carry) VALUES(?,?,?)", (ref,raw,parent.returned))
        return parent


def choose(db, fn, ref, target, debit):
    require(type(target) is int and 0 <= target < 4 and type(debit) is tuple, "choice")
    with write(db):
        found = read(db, ref)
        require(found is not None, "missing")
        debits, parent, choice, child = found
        arguments((parent.returned, *debit))
        require(debit == debits[target+1], "not the frozen debit")
        if choice is not None:
            require(choice == target, "already assigned")
            return child
        result = late(fn, parent, debit)
        changed = db.execute("""UPDATE picks SET choice=?, balance=?
                             WHERE ref=? AND choice IS NULL""", (target,result.returned,ref))
        require(changed.rowcount == 1, "selection")
        return result
