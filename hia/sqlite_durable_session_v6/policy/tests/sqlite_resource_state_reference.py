"""Independent test oracle for the bounded SQLite resource-state policy.

No SQLite or Hepta implementation is imported. Resource facts here are supplied
by the trusted future adapter; this model cannot establish those external facts.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import IntEnum
import struct

U64_MAX = (1 << 64) - 1
INVALID = (1 << 32) - 1
SHORT = (1 << 32) - 2
REQUEST_BYTES, REPLY_BYTES = 200, 160

class Event(IntEnum):
    OPEN_REQUEST = 1
    OPENED = 2
    OPEN_FAILED = 3
    BEGIN_REQUEST = 4
    BEGAN = 5
    BEGIN_FAILED = 6
    PREPARE_REQUEST = 7
    PREPARED = 8
    PREPARE_FAILED = 9
    STEP_REQUEST = 10
    ROW = 11
    DONE = 12
    STEP_FAILED = 13
    FINALIZE_REQUEST = 14
    FINALIZED = 15
    CANCEL_REQUEST = 16
    COMMIT_REQUEST = 17
    COMMITTED = 18
    COMMIT_FAILED_ACTIVE = 19
    COMMIT_FAILED_ROLLED_BACK = 20
    ROLLBACK_REQUEST = 21
    ROLLED_BACK = 22
    CLOSE_REQUEST = 23
    CLOSED = 24
    CALL_UNKNOWN = 25
    QUARANTINE_DISPOSED = 26
    RESOLVE_COMMITTED = 27
    RESOLVE_NOT_COMMITTED = 28

@dataclass(frozen=True)
class State:
    version: int = 1
    owner: int = 101
    database: int = 202
    revision: int = 0
    connection_generation: int = 0
    connection: int = 0
    transaction_generation: int = 0
    transaction: int = 0
    transaction_parent: int = 0
    statement_generation: int = 0
    statement: int = 0
    statement_connection: int = 0
    statement_transaction: int = 0
    cancelled: int = 0
    pending: int = 0
    last_result: int = 0

    def words(self):
        return tuple(getattr(self, name) for name in self.__dataclass_fields__)

def canonical(s):
    if any(type(x) is not int or not 0 <= x <= U64_MAX for x in s.words()):
        return False
    if s.version != 1 or s.owner == 0 or s.database == 0:
        return False
    if s.connection not in range(5) or s.transaction not in range(6) or s.statement not in range(9):
        return False
    if s.cancelled not in (0, 1) or s.last_result not in range(4):
        return False
    if any(x > s.revision for x in (s.connection_generation, s.transaction_generation,
                                     s.statement_generation, s.pending)):
        return False
    if s.connection_generation == 0:
        if (s.revision, s.transaction_generation, s.statement_generation,
                s.connection, s.transaction, s.statement, s.last_result) != (0, 0, 0, 0, 0, 0, 0):
            return False
    if s.transaction_generation == 0 and s.statement_generation != 0:
        return False
    if s.connection != 0 and s.connection_generation == 0:
        return False
    if s.transaction == 0:
        if s.transaction_parent != 0 or s.cancelled != 0:
            return False
    elif (s.transaction_generation == 0 or s.connection_generation == 0
            or s.transaction_parent != s.connection_generation or s.last_result != 0):
        return False
    if s.statement == 0:
        if s.statement_connection != 0 or s.statement_transaction != 0:
            return False
    elif (s.statement_generation == 0 or s.statement_connection != s.connection_generation
            or s.statement_transaction != s.transaction_generation or s.transaction not in (2, 5)):
        return False

    if s.connection == 0:
        return s.transaction in (0, 5) and s.statement == 0 and s.pending == 0 and s.cancelled == 0
    if s.connection in (1, 3):
        return s.transaction == 0 and s.statement == 0 and s.pending > 0
    if s.connection == 4:
        return s.transaction in (0, 5) and s.statement in (0, 8) and s.pending == 0
    if s.transaction == 0:
        return s.statement == 0 and s.pending == 0
    if s.transaction in (1, 3, 4):
        return s.statement == 0 and s.pending > 0
    if s.transaction != 2:
        return False
    if s.statement in (0, 2, 4, 5, 7):
        return s.pending == 0
    if s.statement in (1, 3, 6):
        return s.pending > 0
    return False

def allowed(s, event):
    if event == Event.OPEN_REQUEST:
        return s.connection == 0 and s.transaction == 0
    if event in (Event.OPENED, Event.OPEN_FAILED):
        return s.connection == 1
    if event in (Event.BEGIN_REQUEST, Event.CLOSE_REQUEST):
        return s.connection == 2 and s.transaction == 0 and s.statement == 0
    if event in (Event.BEGAN, Event.BEGIN_FAILED):
        return s.transaction == 1
    if event == Event.PREPARE_REQUEST:
        return s.transaction == 2 and s.statement == 0 and not s.cancelled
    if event in (Event.PREPARED, Event.PREPARE_FAILED):
        return s.statement == 1
    if event == Event.STEP_REQUEST:
        return s.transaction == 2 and s.statement in (2, 4) and not s.cancelled
    if event in (Event.ROW, Event.DONE, Event.STEP_FAILED):
        return s.statement == 3
    if event == Event.FINALIZE_REQUEST:
        return s.transaction == 2 and s.statement in (2, 4, 5, 7)
    if event == Event.FINALIZED:
        return s.statement == 6
    if event == Event.CANCEL_REQUEST:
        return s.transaction in (1, 2, 3, 4)
    if event == Event.COMMIT_REQUEST:
        return s.transaction == 2 and s.statement == 0 and not s.cancelled
    if event in (Event.COMMITTED, Event.COMMIT_FAILED_ACTIVE, Event.COMMIT_FAILED_ROLLED_BACK):
        return s.transaction == 3
    if event == Event.ROLLBACK_REQUEST:
        return s.transaction == 2 and s.statement == 0
    if event == Event.ROLLED_BACK:
        return s.transaction == 4
    if event == Event.CLOSED:
        return s.connection == 3
    if event == Event.CALL_UNKNOWN:
        return s.pending > 0
    if event == Event.QUARANTINE_DISPOSED:
        return s.connection == 4
    if event in (Event.RESOLVE_COMMITTED, Event.RESOLVE_NOT_COMMITTED):
        return s.connection == 0 and s.transaction == 5
    return False

def advance(s, event):
    """Apply one already admitted event; does not perform or invent an effect."""
    changes = {"revision": s.revision + 1}
    if event == Event.OPEN_REQUEST:
        changes.update(connection=1, connection_generation=s.connection_generation + 1, pending=s.revision + 1)
    elif event == Event.OPENED:
        changes.update(connection=2, pending=0)
    elif event == Event.OPEN_FAILED:
        changes.update(connection=0, pending=0)
    elif event == Event.BEGIN_REQUEST:
        changes.update(transaction=1, transaction_generation=s.transaction_generation + 1,
                       transaction_parent=s.connection_generation, cancelled=0,
                       pending=s.revision + 1, last_result=0)
    elif event == Event.BEGAN:
        changes.update(transaction=2, pending=0)
    elif event == Event.BEGIN_FAILED:
        changes.update(transaction=0, transaction_parent=0, cancelled=0, pending=0, last_result=0)
    elif event == Event.PREPARE_REQUEST:
        changes.update(statement=1, statement_generation=s.statement_generation + 1,
                       statement_connection=s.connection_generation,
                       statement_transaction=s.transaction_generation, pending=s.revision + 1)
    elif event == Event.PREPARED:
        changes.update(statement=2, pending=0)
    elif event in (Event.PREPARE_FAILED, Event.FINALIZED):
        changes.update(statement=0, statement_connection=0, statement_transaction=0, pending=0)
    elif event == Event.STEP_REQUEST:
        changes.update(statement=3, pending=s.revision + 1)
    elif event in (Event.ROW, Event.DONE, Event.STEP_FAILED):
        changes.update(statement={Event.ROW: 4, Event.DONE: 5, Event.STEP_FAILED: 7}[event], pending=0)
    elif event == Event.FINALIZE_REQUEST:
        changes.update(statement=6, pending=s.revision + 1)
    elif event == Event.CANCEL_REQUEST:
        changes["cancelled"] = 1
    elif event == Event.COMMIT_REQUEST:
        changes.update(transaction=3, pending=s.revision + 1)
    elif event in (Event.COMMITTED, Event.COMMIT_FAILED_ROLLED_BACK, Event.ROLLED_BACK,
                   Event.RESOLVE_COMMITTED, Event.RESOLVE_NOT_COMMITTED):
        last = 1 if event in (Event.COMMITTED, Event.RESOLVE_COMMITTED) else (
            3 if event == Event.RESOLVE_NOT_COMMITTED else 2)
        changes.update(transaction=0, transaction_parent=0, cancelled=0, pending=0, last_result=last)
    elif event == Event.COMMIT_FAILED_ACTIVE:
        changes.update(transaction=2, pending=0)
    elif event == Event.ROLLBACK_REQUEST:
        changes.update(transaction=4, pending=s.revision + 1)
    elif event == Event.CLOSE_REQUEST:
        changes.update(connection=3, pending=s.revision + 1)
    elif event == Event.CLOSED:
        changes.update(connection=0, pending=0)
    elif event == Event.CALL_UNKNOWN:
        changes.update(connection=4, transaction=5 if s.transaction else 0,
                       statement=8 if s.statement else 0, pending=0)
    elif event == Event.QUARANTINE_DISPOSED:
        changes.update(connection=0, statement=0, statement_connection=0,
                       statement_transaction=0, cancelled=0, pending=0)
    else:
        raise AssertionError("unknown admitted event")
    result = replace(s, **changes)
    if not canonical(result):
        raise AssertionError(("reference transition did not preserve canonical shape", s, event, result))
    return result

def cleanup_headroom(s):
    """Reserve sufficient for every in-flight result and a bounded close path.

    External disposal/readback facts can remain unavailable without consuming a
    revision. This budget does not claim those physical facts will be available.
    """
    if s.connection == 0:
        return 1 if s.transaction == 5 else 0
    if s.connection == 1:
        return 4
    if s.connection == 3:
        return 2
    if s.connection == 4:
        return 2 if s.transaction == 5 else 1
    if s.transaction == 0:
        return 3
    if s.transaction in (1, 3):
        return 6
    if s.transaction == 4:
        return 4
    if s.statement == 0:
        return 5
    if s.statement in (1, 3):
        return 8
    if s.statement == 6:
        return 6
    return 7

def cleanup_event(s):
    """A worst-case finite descent witness, not an instruction to invent ACKs."""
    if s.connection == 0:
        return Event.RESOLVE_NOT_COMMITTED if s.transaction == 5 else None
    if s.connection == 1:
        return Event.OPENED
    if s.connection == 3:
        return Event.CALL_UNKNOWN
    if s.connection == 4:
        return Event.QUARANTINE_DISPOSED
    if s.transaction == 0:
        return Event.CLOSE_REQUEST
    if s.transaction == 1:
        return Event.BEGAN
    if s.transaction == 3:
        return Event.COMMIT_FAILED_ACTIVE
    if s.transaction == 4:
        return Event.ROLLED_BACK
    if s.statement == 0:
        return Event.ROLLBACK_REQUEST
    if s.statement == 1:
        return Event.PREPARED
    if s.statement == 3:
        return Event.ROW
    if s.statement == 6:
        return Event.FINALIZED
    return Event.FINALIZE_REQUEST

def request(s, event, overrides=None):
    command = [int(event), s.owner, s.database, s.revision,
               s.connection_generation, s.transaction_generation,
               s.statement_generation, s.pending, 0]
    if overrides:
        for index, value in overrides.items():
            command[index] = value
    return struct.pack("<25Q", *(s.words() + tuple(command)))

def oracle(data, capacity=REPLY_BYTES):
    if len(data) != REQUEST_BYTES:
        return INVALID, None
    words = struct.unpack("<25Q", data)
    s = State(*words[:16])
    event = words[16]
    if not canonical(s) or event not in range(1, 29) or words[24] != 0:
        return INVALID, None
    if capacity < REPLY_BYTES:
        return SHORT, None
    code = 0
    for number, (request_index, state_index) in enumerate(
            ((17, 1), (18, 2), (19, 3), (20, 4), (21, 6), (22, 9), (23, 14)), 1):
        if words[request_index] != words[state_index]:
            code = number
            break
    if code == 0 and not allowed(s, event):
        code = 8
    generation = {Event.OPEN_REQUEST: s.connection_generation,
                  Event.BEGIN_REQUEST: s.transaction_generation,
                  Event.PREPARE_REQUEST: s.statement_generation}.get(event)
    if code == 0 and generation == U64_MAX:
        code = 9
    result = s
    if code == 0:
        if s.revision == U64_MAX:
            code = 10
        else:
            proposed = advance(s, Event(event))
            if U64_MAX - proposed.revision < cleanup_headroom(proposed):
                code = 10
            else:
                result = proposed
    return REPLY_BYTES, struct.pack("<20Q", 1, code, event, result.pending, *result.words())

def decode_reply(reply):
    values = struct.unpack("<20Q", reply)
    if values[0] != 1:
        raise ValueError("wrong reply version")
    return values[1], State(*values[4:])

def step(s, event):
    core, reply = oracle(request(s, event))
    if core != REPLY_BYTES:
        raise AssertionError(("invalid reference request", core))
    return decode_reply(reply)

def trace(events, initial=None):
    states = [State() if initial is None else initial]
    for event in events:
        code, following = step(states[-1], event)
        if code != 0:
            raise AssertionError((states[-1], event, code))
        states.append(following)
    return states

