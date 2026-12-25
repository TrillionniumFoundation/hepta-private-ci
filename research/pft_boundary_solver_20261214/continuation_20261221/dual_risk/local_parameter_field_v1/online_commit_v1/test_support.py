"""Synthetic fixtures, real spawned processes, and independent state arithmetic."""
import base64
from fractions import Fraction
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import time

from contract import BINDING_KEYS, ContractError, canonical, digest, normalize_plan
from ledger import Bank


def identities():
    return {k: hashlib.sha256(k.encode()).hexdigest() for k in BINDING_KEYS}


def cell(name, center, risk="1/10", eta="1/1000"):
    raw = ("synthetic coefficient payload " + name).encode()
    return {"cell_id": name, "owner_id": "owner_" + name,
            "center": [str(center) + "/1", "0/1"], "radius2": "1/16",
            "coefficients_sha256": hashlib.sha256(raw).hexdigest(),
            "risk_bound": risk, "eta": eta}, base64.b64encode(raw).decode()


def plan(bank, operation, cells):
    head = bank.view(identities())["bank"]
    return {"operation_id": operation, "binding": identities(),
            "assessment_protocol_sha256": hashlib.sha256(b"frozen synthetic assessment").hexdigest(),
            "expected": {k: head[k] for k in ("revision", "bank_sha256", "support_sha256")},
            "cells": cells}


def plan_hash(value):
    return digest(normalize_plan(value, 2))


def admission(value, payloads, passed=True):
    return {"plan_sha256": plan_hash(value),
            "assessment_sha256": hashlib.sha256(("assessment:" + value["operation_id"]).encode()).hexdigest(),
            "passed": passed}, payloads if passed else {}


def finish(bank, value, payloads, passed=True):
    evidence, payloads = admission(value, payloads, passed)
    return bank.finish(value["operation_id"], plan_hash(value), "commit", evidence, payloads)


def persist(path, value):
    with open(path, "x") as f:
        json.dump(value, f, sort_keys=True, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def worker(db, job, ready, go, output, crash=None, pause=None, release=None):
    started, cpu = time.monotonic(), time.process_time()
    def hook(stage):
        if stage == crash:
            persist(str(output) + ".crash.json", {"reached": stage, "exit_code": 71})
            os._exit(71)
        if stage == pause:
            ready.put("paused")
            if not release.wait(10):
                raise TimeoutError("PAUSE_RELEASE_TIMEOUT")
    try:
        ready.put("ready")
        if not go.wait(10):
            raise TimeoutError("START_TIMEOUT")
        bank = Bank(db)
        value = job["plan"]
        if job["action"] == "register":
            result = bank.register(value, _test_hook=hook)
        else:
            evidence, payloads = admission(value, job["payloads"])
            result = bank.finish(value["operation_id"], plan_hash(value), "commit",
                                 evidence, payloads, _test_hook=hook)
        record = {"ok": True, "result": result}
    except BaseException as exc:
        record = {"ok": False, "error_type": type(exc).__name__, "error": str(exc)}
    record.update(wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu)
    persist(output, record)


def processes(db, jobs, directory):
    ctx = multiprocessing.get_context("spawn")
    ready, go = ctx.Queue(), ctx.Event()
    children, records = [], []
    try:
        for i, job in enumerate(jobs):
            output = Path(directory) / f"worker_{i}.json"
            p = ctx.Process(target=worker, args=(str(db), job, ready, go, str(output)))
            p.start()
            children.append((p, output))
        for _ in children:
            if ready.get(timeout=10) != "ready":
                raise AssertionError("UNEXPECTED_READY")
        go.set()
        for p, output in children:
            p.join(15)
            if p.is_alive():
                raise TimeoutError("WORKER_TIMEOUT")
            record = json.loads(output.read_text()) if output.exists() else {"missing_output": True}
            record["exit_code"] = p.exitcode
            record["pid"] = p.pid
            records.append(record)
        return records
    finally:
        for p, _ in children:
            if p.is_alive():
                p.terminate()
                p.join(5)
        ready.close()
        ready.join_thread()


class Checks:
    def __init__(self):
        self.records, self.states, self.processes = [], {}, []

    def check(self, name, passed, observed=None):
        self.records.append({"name": name, "passed": bool(passed), "observed": observed})
        if not passed:
            raise AssertionError(name)

    def raises(self, name, code, call):
        try:
            call()
        except ContractError as exc:
            return self.check(name, str(exc) == code, str(exc))
        self.check(name, False, "no exception")

    def inspect(self, name, bank):
        data = bank.export()
        self.states[name] = data
        ops, budget = data["operations"], data["budget"]
        reserved = [o for o in ops if o["reservation_revision"] is not None]
        # This arithmetic does not call ledger amount/snapshot validation helpers.
        risk = sum((Fraction(o["reserved_risk"]) for o in reserved), Fraction())
        eta = sum((Fraction(o["allocated_eta"]) for o in reserved), Fraction())
        cfg = data["configuration"]
        self.check(name+":accounting", risk == Fraction(budget["reserved_risk"])
                   and eta == Fraction(budget["allocated_eta"])
                   and 0 <= risk <= Fraction(cfg["total_budget"])
                   and 0 <= eta <= Fraction(cfg["total_eta"]))
        self.check(name+":reservation_sequence", sorted(o["reservation_revision"] for o in reserved)
                   == list(range(1, budget["reservation_revision"]+1)))
        committed = [o for o in ops if o["state"] == "COMMITTED"]
        head = data["head"]
        committed_risk = sum((Fraction(c["risk_bound"]) for c in head["cells"]), Fraction())
        committed_eta = sum((Fraction(c["eta"]) for c in head["cells"]), Fraction())
        self.check(name+":committed_subset", committed_risk == Fraction(head["spent"]) <= risk
                   and committed_eta == Fraction(head["committed_eta"]) <= eta
                   and head["revision"] == len(committed))
        self.check(name+":integrity", data["integrity_check"] == ["ok"]
                   and data["foreign_key_check"] == [])
        previous = None
        for i, revision in enumerate(data["revisions"]):
            body = dict(revision)
            got = body.pop("bank_sha256")
            actual = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                                              allow_nan=False).encode()).hexdigest()
            self.check(name+f":revision:{i}", got == actual and revision["revision"] == i
                       and revision["predecessor_sha256"] == previous)
            previous = got
        payloads = {p["sha256"] for p in data["payloads"]}
        self.check(name+":payloads", all(p["sha256"] == p["actual_sha256"]
                   for p in data["payloads"]) and payloads ==
                   {c["coefficients_sha256"] for c in head["cells"]})
        for o in ops:
            if o["reservation_revision"] is not None:
                pr = sum((Fraction(c["risk_bound"]) for c in o["plan"]["cells"]), Fraction())
                pe = sum((Fraction(c["eta"]) for c in o["plan"]["cells"]), Fraction())
                self.check(name+":reserved_plan:"+o["operation_id"],
                           pr == Fraction(o["reserved_risk"]) and pe == Fraction(o["allocated_eta"])
                           and o["plan"]["binding"] == cfg["binding"])
            raw = json.dumps(o["plan"], sort_keys=True, separators=(",", ":")).encode()
            self.check(name+":plan:"+o["operation_id"],
                       hashlib.sha256(raw).hexdigest() == o["plan_sha256"])
            if o["state"] == "COMMITTED":
                r = o["receipt"]
                rev = data["revisions"][r["revision"]]
                self.check(name+":receipt:"+o["operation_id"], r["bank_sha256"] == rev["bank_sha256"]
                           and all(c["operation_id"] == o["operation_id"]
                                   for c in rev["cells"] if c["plan_sha256"] == o["plan_sha256"]))
        return data
