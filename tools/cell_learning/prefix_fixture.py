"""Deterministic test-only provider and real-process helpers; never a model driver."""
from contextlib import contextmanager
from dataclasses import asdict, replace
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from unittest.mock import patch

from evaluator_prefix import PrefixLedger, Refusal
import prefix_codec as wire
from risk_budget_ledger import RiskLedger, RiskPlan, contract_digest
from sequential_utility import Contract, CostAxis, PairedUnit

AXES = (CostAxis("owned-cpu", "ns", Fraction(10), Fraction(0)),
        CostAxis("owned-wall", "ns", Fraction(10), Fraction(0)))


def digest(text):
    return sha256(text.encode()).hexdigest()


def record(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def create_case(path, pins, **options):
    path.mkdir()
    plan = wire.PrefixPlan("fixture-owner", digest("prefix-fixture-protocol-v1"), pins,
                          maximum_trials=16, maximum_attempts=64, payload_budget=64 * 1024 * 1024)
    plan = replace(plan, **options)
    risk_plan = RiskPlan("fixture-risk", digest("fixture-risk-protocol-v1"), Fraction(1, 20), 16)
    ledger = RiskLedger.create(path / "risk.sqlite", risk_plan)
    owner = PrefixLedger.create(path / "prefix.sqlite", ledger, plan)
    record(path / "CONFIG.json", {"plan": asdict(plan)})
    with sqlite3.connect(path / "provider.sqlite") as connection:
        connection.execute("PRAGMA synchronous=EXTRA")
        connection.execute("CREATE TABLE fixture_calls (call_id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    return owner, ledger, plan


def reopen(path, *, timeout_ms=5000):
    value = json.loads((path / "CONFIG.json").read_text())["plan"]
    value["source_pins"] = tuple(tuple(item) for item in value["source_pins"])
    value["chain_reader_pins"] = tuple(tuple(item) for item in value["chain_reader_pins"])
    plan = wire.PrefixPlan(**value)
    ledger = RiskLedger.open(path / "risk.sqlite",
        RiskPlan("fixture-risk", digest("fixture-risk-protocol-v1"), Fraction(1, 20), 16))
    return PrefixLedger.open(path / "prefix.sqlite", ledger, plan, timeout_ms=timeout_ms), ledger, plan


def trial(path, owner, ledger, name="trial-one", maximum_units=8):
    contract = Contract(name, digest("parent"), digest("candidate"), "fixture-population",
                        "synthetic-pair-v1", "disjoint-batch", Fraction(1, 2), Fraction(0), maximum_units, AXES)
    allocation = ledger.reserve(name, contract_digest(contract))
    contract = replace(contract, alpha=allocation.alpha)
    stream = wire.Stream(name + "-stream", digest("fixture-stream-v1"), "fixture-source-owner")
    owner.register(contract, stream)
    record(path / (name + ".contract.json"), wire.contract_wire(contract))
    return contract, stream


def make_intent(owner, trial_id, tag, ordinal=None):
    current = owner.read_current(trial_id)
    identities = tuple(sorted((("cluster_id", "cluster-" + tag),
                               ("source_event_sha256", digest("source-" + tag)))))
    return wire.Intent("attempt-" + tag, "call-" + tag,
                       current.committed_units + 1 if ordinal is None else ordinal,
                       digest("request-" + tag), digest("plan-" + tag), current.prefix_sha256, identities)


def save_intent(path, intent, name="intent"):
    target = path / (name + ".json")
    record(target, wire.intent_wire(intent))
    return target


def original_provider(path, intent, *, recover=False):
    uri = (path / "provider.sqlite").as_uri() + ("?mode=ro" if recover else "?mode=rw")
    connection = sqlite3.connect(uri, uri=True, isolation_level=None)
    try:
        if recover:
            row = connection.execute("SELECT payload FROM fixture_calls WHERE call_id=?", (intent.call_id,)).fetchone()
            if row is None:
                raise Refusal("original fixture receipt unavailable")
            return row[0].encode()
        connection.execute("PRAGMA synchronous=EXTRA")
        connection.execute("BEGIN IMMEDIATE")
        raw = wire.canonical({
            "schema": "test-only-deterministic-provider-v1", "intent": wire.intent_wire(intent),
            "parent_quality": ["0", "1"], "candidate_quality": ["1", "1"],
            "parent_costs": [["1", "1"], ["2", "1"]], "candidate_costs": [["1", "1"], ["2", "1"]],
        })
        connection.execute("INSERT INTO fixture_calls VALUES (?,?)", (intent.call_id, raw.decode()))
        connection.commit()
        return raw
    except sqlite3.IntegrityError as error:
        raise Refusal("fixture consume is one-shot; recover original receipt separately") from error
    finally:
        connection.close()


def observation(contract, intent, raw):
    value = wire.decoded(raw)
    wire.require(value["intent"] == wire.intent_wire(intent), "fixture original call differs")
    receipt_pin = sha256(raw).hexdigest()
    identities = tuple(sorted((*intent.source_identities, ("outcome_receipt_sha256", receipt_pin))))
    unit = PairedUnit(intent.ordinal, "fixture-unit:" + receipt_pin, wire.identities(identities),
                      contract.parent_sha256, contract.candidate_sha256,
                      wire.fraction_read(value["parent_quality"]), wire.fraction_read(value["candidate_quality"]),
                      tuple(wire.fraction_read(item) for item in value["parent_costs"]),
                      tuple(wire.fraction_read(item) for item in value["candidate_costs"]))
    return unit, identities, receipt_pin


def seal_from_original(path, owner, contract, intent):
    values = observation(contract, intent, original_provider(path, intent, recover=True))
    return owner.seal_fixture(contract.trial_id, intent.attempt_id, *values)


def completed(path, owner, contract, tag):
    intent = make_intent(owner, contract.trial_id, tag)
    owner.prepare_next(contract.trial_id, intent)
    original_provider(path, intent)
    seal_from_original(path, owner, contract, intent)
    receipt = owner.finish(contract.trial_id, intent.attempt_id)
    return intent, receipt


def wait_file(path):
    until = time.monotonic() + 15
    while not path.exists():
        if time.monotonic() >= until:
            raise RuntimeError("finite fixture barrier timed out")
        time.sleep(0.01)


@contextmanager
def fault_commit(path, phase, witness):
    real_connect = sqlite3.connect
    class ActualConnection(sqlite3.Connection):
        def commit(self):
            database = Path(self.execute("PRAGMA database_list").fetchone()[2])
            target = database == path / "prefix.sqlite"
            if target and phase == "before":
                record(witness, {"phase": "before_actual_commit", "pid": os.getpid(), "exit": 73})
                os._exit(73)
            result = super().commit()
            if target:
                record(witness, {"phase": "after_actual_commit", "pid": os.getpid(),
                                 "exit": 74 if phase == "after" else None})
                if phase == "after":
                    os._exit(74)
                raise OSError("controlled response failure after actual SQLite commit")
            return result
    def connect(*args, **kwargs):
        kwargs["factory"] = ActualConnection
        return real_connect(*args, **kwargs)
    with patch.object(sqlite3, "connect", connect):
        yield


def worker(path, operation, intent_path, label):
    owner, _, _ = reopen(path, timeout_ms=100 if operation == "prepare-once" else 5000)
    intent = wire.intent_read(json.loads(intent_path.read_text()))
    contract = wire.contract_read(json.loads((path / "trial-one.contract.json").read_text()))
    if operation in ("prepare-race", "finish-race", "finish-stale"):
        record(path / ("ready-" + label), {"pid": os.getpid()})
        wait_file(path / "GO")
    if operation.startswith("prepare"):
        phase = "before" if operation == "prepare-before" else "after" if operation == "prepare-after" else None
        if phase:
            with fault_commit(path, phase, path / ("fault-" + label + ".json")):
                owner.prepare_next(contract.trial_id, intent)
        else:
            owner.prepare_next(contract.trial_id, intent)
    elif operation == "provider-after":
        original_provider(path, intent)
        record(path / ("fault-" + label + ".json"), {"phase": "original_provider_committed_before_seal",
                                                  "pid": os.getpid(), "exit": 75})
        os._exit(75)
    elif operation == "seal-after":
        with fault_commit(path, "after", path / ("fault-" + label + ".json")):
            seal_from_original(path, owner, contract, intent)
    elif operation == "finish-after":
        with fault_commit(path, "after", path / ("fault-" + label + ".json")):
            owner.finish(contract.trial_id, intent.attempt_id)
    elif operation in ("finish-race", "finish-stale"):
        original_receipt = PrefixLedger._receipt
        reached = False
        def barrier_receipt(*args):
            nonlocal reached
            result = original_receipt(*args)
            if not reached:
                reached = True
                record(path / ("computed-" + label), {"pid": os.getpid()})
                wait_file(path / "FINISH_GO")
            return result
        with patch.object(PrefixLedger, "_receipt", staticmethod(barrier_receipt)):
            owner.finish(contract.trial_id, intent.attempt_id)
    else:
        raise RuntimeError("unsupported fixture worker operation")


if __name__ == "__main__":
    path, operation, intent_path, label = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), sys.argv[4]
    try:
        worker(path, operation, intent_path, label)
        print(json.dumps({"pid": os.getpid(), "status": "returned", "operation": operation}))
    except Refusal as error:
        print(json.dumps({"pid": os.getpid(), "status": "refused", "operation": operation,
                          "message": str(error), "cause": str(error.__cause__)}))
        raise SystemExit(3)
