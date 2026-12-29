"""Predeclared independent-process qualification; no model training or quality claim."""
import argparse
import hashlib
import json
import multiprocessing
import os
import platform
import resource
import sqlite3
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

from .budget_types import (Binding, BudgetError, Cost, Frontier, MAX_INTEGER,
                           action_set_digest, digest_json, ticket_from_mapping)
from .shared_budget import BudgetOwner


AXES = tuple(asdict(Cost()))
ACTIONS = ("advance", "readout", "stop")
BINDING = Binding(digest_json("model"), digest_json("objective"),
                  action_set_digest(ACTIONS), digest_json("support"), digest_json("resources"))


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def reject(function, label):
    try:
        function()
    except BudgetError:
        return
    raise AssertionError("unexpected admission: " + label)


def initial(owner, name="p"):
    return owner.register("run", name, BINDING, digest_json([name, 0]), ACTIONS)


def setup(directory, limits=Cost(100, 10, 10, 100), maximum_operations=1024):
    directory.mkdir()
    owner = BudgetOwner.create(directory / "owner.sqlite3")
    owner.create_run("run", limits, BINDING.objective_digest, maximum_operations)
    return owner


def balance(owner):
    report = owner.inspect("run")
    sums = {axis: sum(row["ticket"]["cost"][axis] for row in report["operations"]) for axis in AXES}
    expected = {axis: report["run"]["initial"][axis] - sums[axis] for axis in AXES}
    need(expected == report["run"]["remaining"], "independent budget reconstruction")
    need(all(value >= 0 for value in expected.values()), "negative shared budget")
    need(report["run"]["used_operations"] == len(report["operations"]), "operation count")
    return report


def worker(path, mode, frontier, endpoint, start):
    owner = BudgetOwner(path)
    endpoint.send({"ready": os.getpid()})
    if not start.wait(5):
        raise RuntimeError("parent start deadline")
    try:
        if mode == "restore":
            result = owner.restore(Frontier(**frontier), BINDING)
        else:
            result = owner.admit(Frontier(**frontier), "op-" + str(os.getpid()), "advance", Cost(7, 1, 1, 0))
        endpoint.send({"accepted": True, "pid": os.getpid(), "value": asdict(result)})
    except BudgetError as error:
        endpoint.send({"accepted": False, "pid": os.getpid(), "error": str(error)})
    endpoint.close()


def race(owner, frontiers, mode):
    context = multiprocessing.get_context("spawn")
    start = context.Event()
    children, pipes = [], []
    try:
        for frontier in frontiers:
            receiver, sender = context.Pipe(duplex=False)
            process = context.Process(target=worker, args=(str(owner.path), mode, asdict(frontier), sender, start))
            process.start()
            sender.close()
            children.append(process)
            pipes.append(receiver)
        for pipe in pipes:
            need(pipe.poll(5), "worker ready deadline")
            need("ready" in pipe.recv(), "worker readiness")
        start.set()
        results = []
        for pipe in pipes:
            need(pipe.poll(5), "worker result deadline")
            results.append(pipe.recv())
        for process in children:
            process.join(5)
            need(process.exitcode == 0, "worker did not exit normally")
        need(len({item["pid"] for item in results}) == len(frontiers), "workers not independent")
        return results
    finally:
        for process in children:
            if process.is_alive():
                process.terminate()
                process.join(5)
        for pipe in pipes:
            pipe.close()


def crash_worker(path, frontier, sender):
    owner = BudgetOwner(path)
    ticket = owner.admit(Frontier(**frontier), "crashed-op", "advance", Cost(7, 1, 1, 0))
    sender.send(asdict(ticket))
    sender.close()
    os._exit(23)


def successful_sequence(directory):
    owner = setup(directory)
    before = initial(owner)
    first = owner.admit(before, "a", "advance", Cost(7, 1, 1, 4))
    current = owner.complete(first, digest_json(["p", 1]))
    reject(lambda: owner.restore(before, BINDING), "stale revision")
    current = owner.restore(current, BINDING)
    need(current.epoch == 1 and current.revision == 1, "restore changed progression")
    second = owner.admit(current, "b", "stop", Cost(0, 0, 0, 3))
    stopped = owner.complete(second, digest_json(["p", "stopped"]), "stopped")
    reject(lambda: owner.restore(stopped, BINDING), "restore stopped process")
    reject(lambda: owner.admit(stopped, "c", "advance", Cost()), "advance stopped process")
    report = balance(owner)
    need(report["run"]["remaining"] == asdict(Cost(93, 9, 9, 93)), "sequence balance")
    return report


def failure_and_peer(directory):
    owner = setup(directory)
    a, b = initial(owner, "a"), initial(owner, "b")
    ticket = owner.admit(a, "failed", "advance", Cost(9, 1, 2, 0))
    failed = owner.complete(ticket, digest_json(["a", "failed"]), "failed")
    reject(lambda: owner.restore(failed, BINDING), "restore failed")
    reject(lambda: owner.admit(failed, "retry", "advance", Cost()), "retry failed")
    reject(lambda: owner.complete(ticket, digest_json("ignored")), "duplicate completion")
    peer = owner.admit(b, "peer", "advance", Cost(7, 1, 1, 0))
    owner.complete(peer, digest_json(["b", 1]))
    report = balance(owner)
    need(report["run"]["remaining"] == asdict(Cost(84, 8, 7, 100)), "failure was refunded")
    return report


def invalid_and_bindings(directory):
    owner = setup(directory)
    state = initial(owner)
    prior = owner.inspect("run")
    for value in (-1, 1.5, True, MAX_INTEGER + 1):
        reject(lambda value=value: Cost(neural_calls=value), "invalid integer")
    for field in asdict(BINDING):
        altered = replace(BINDING, **{field: digest_json([field, "different"])})
        reject(lambda altered=altered: owner.restore(state, altered), "identity " + field)
    reject(lambda: owner.restore(replace(state, state_digest=digest_json("different")), BINDING), "wrong state")
    reject(lambda: owner.admit(state, "x", "missing", Cost()), "unavailable action")
    reject(lambda: owner.admit(state, "y", "readout", Cost(output_bytes=101)), "output byte budget")
    reject(lambda: owner.create_run("run", Cost(), BINDING.objective_digest), "reset run")
    reject(lambda: initial(owner), "reregister process")
    need(owner.inspect("run") == prior, "rejected request mutated owner")
    return balance(owner)


def replay_and_tamper(directory):
    owner = setup(directory)
    a, b = initial(owner, "a"), initial(owner, "b")
    ticket = owner.admit(a, "once", "advance", Cost(7, 1, 1, 0))
    pending = owner.inspect("run")
    reject(lambda: owner.restore(ticket.frontier, BINDING), "restore pending")
    reject(lambda: owner.complete(replace(ticket, cost=Cost()), digest_json("forged")), "altered ticket")
    reject(lambda: owner.admit(a, "again", "advance", Cost()), "old admission frontier")
    need(owner.inspect("run") == pending, "pending rejection mutated ledger")
    current = owner.complete(ticket, digest_json(["a", 1]))
    reject(lambda: owner.admit(current, "once", "advance", Cost()), "replay completed id")
    reject(lambda: owner.admit(b, "once", "advance", Cost()), "run-wide operation collision")
    return balance(owner)


def zero_cost_limit(directory):
    owner = setup(directory, Cost(), 1)
    state = initial(owner)
    ticket = owner.admit(state, "zero", "readout", Cost())
    state = owner.complete(ticket, digest_json("next"))
    reject(lambda: owner.admit(state, "zero-two", "readout", Cost()), "zero-cost operation limit")
    return balance(owner)


def concurrent_spend(directory):
    owner = setup(directory, Cost(10, 2, 2, 0))
    results = race(owner, [initial(owner, "a"), initial(owner, "b")], "spend")
    need(sum(row["accepted"] for row in results) == 1, "two workers spent one shared balance")
    for row in results:
        if row["accepted"]:
            ticket = ticket_from_mapping(row["value"])
            owner.complete(ticket, digest_json([ticket.frontier.process_id, 1]))
    report = balance(owner)
    need(report["run"]["remaining"] == asdict(Cost(3, 1, 1, 0)), "race balance")
    return {"workers": results, "owner": report}


def concurrent_same_process(directory):
    owner = setup(directory)
    state = initial(owner)
    results = race(owner, [state, state], "spend")
    need(sum(row["accepted"] for row in results) == 1, "same state was admitted twice")
    return {"workers": results, "owner": balance(owner)}


def concurrent_restore(directory):
    owner = setup(directory)
    state = initial(owner)
    results = race(owner, [state, state], "restore")
    need(sum(row["accepted"] for row in results) == 1, "snapshot restored twice")
    reject(lambda: owner.admit(state, "old-worker", "advance", Cost(7, 1, 1, 0)), "old epoch worker")
    report = balance(owner)
    need(report["run"]["remaining"] == report["run"]["initial"], "restore consumed physical budget")
    return {"workers": results, "owner": report}


def crash_after_admit(directory):
    owner = setup(directory)
    state = initial(owner)
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=crash_worker, args=(str(owner.path), asdict(state), sender))
    process.start()
    sender.close()
    try:
        need(receiver.poll(5), "crash worker ticket deadline")
        ticket = ticket_from_mapping(receiver.recv())
        process.join(5)
        need(process.exitcode == 23, "injected crash not observed")
    finally:
        if process.is_alive():
            process.terminate()
            process.join(5)
        receiver.close()
    reopened = BudgetOwner(owner.path)
    reject(lambda: reopened.restore(state, BINDING), "old pre-crash snapshot")
    reject(lambda: reopened.restore(ticket.frontier, BINDING), "pending post-crash frontier")
    reject(lambda: reopened.admit(ticket.frontier, "retry", "advance", Cost()), "pending crash retry")
    report = balance(reopened)
    need(report["run"]["remaining"] == asdict(Cost(93, 9, 9, 100)), "crash reservation lost")
    need(report["operations"][0]["outcome"] == "pending", "unconfirmed action marked executed")
    return {"injected_exit_code": process.exitcode, "owner": report}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(allowed)})
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
    started = time.monotonic()
    files = ("__init__.py", "budget_types.py", "shared_budget.py", "qualify_budget.py", "BUDGET_PROTOCOL_ZH.md")
    source = Path(__file__).parent
    identities = {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in files}
    result = {"schema": "hepta.shared-budget-qualification.v1", "training_steps": 0,
              "actual_model_calls": 0, "cases": [], "sources": identities,
              "environment": {"python": sys.version, "sqlite": sqlite3.sqlite_version,
                              "platform": platform.platform(), "cpu_affinity": sorted(os.sched_getaffinity(0)),
                              "address_space_limit": resource.getrlimit(resource.RLIMIT_AS)}}
    cases = [("successful_sequence", successful_sequence), ("failure_and_peer", failure_and_peer),
             ("invalid_and_bindings", invalid_and_bindings), ("replay_and_tamper", replay_and_tamper),
             ("zero_cost_limit", zero_cost_limit), ("crash_after_admit", crash_after_admit)]
    cases += [("concurrent_spend_" + str(i), concurrent_spend) for i in range(4)]
    cases += [("same_process_" + str(i), concurrent_same_process) for i in range(2)]
    cases += [("concurrent_restore_" + str(i), concurrent_restore) for i in range(2)]
    for name, function in cases:
        try:
            details = function(args.output / name)
            row = {"name": name, "passed": True, "details": details}
        except Exception as error:
            row = {"name": name, "passed": False, "error": repr(error)}
        result["cases"].append(row)
        (args.output / "PARTIAL.json").write_text(json.dumps(result, indent=2) + "\n")
    result["source_unchanged"] = all(hashlib.sha256((source / name).read_bytes()).hexdigest() == value
                                     for name, value in identities.items())
    result["elapsed_seconds"] = time.monotonic() - started
    result["all_passed"] = len(result["cases"]) == 14 and all(row["passed"] for row in result["cases"]) and result["source_unchanged"]
    (args.output / "QUALIFICATION.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ("all_passed", "elapsed_seconds", "source_unchanged")}))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
