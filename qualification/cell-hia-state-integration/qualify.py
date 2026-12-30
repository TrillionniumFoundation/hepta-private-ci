"""Native state persistence/replay qualification using real child processes."""

import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import platform
import random
import shutil
import sqlite3
import subprocess
import sys
import time

import hia_state as h

HERE = Path(__file__).resolve().parent


def write_json(path, value):
    Path(path).write_bytes(h.canonical(value) + b"\n")


def connection(path):
    conn = sqlite3.connect(path, isolation_level=None, timeout=20)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=FULL")
    h.install_schema(conn)
    return conn


class RecordedKernel(h.NativeKernel):
    def __init__(self, repository, cache, journal, crash_after_native=False):
        super().__init__(repository, cache)
        self.journal, self.crash_after_native = Path(journal), crash_after_native

    def transition(self, old, drive, activation, decay):
        try:
            result = super().transition(old, drive, activation, decay)
        except h.StateError as error:
            self.record({"native_call": self.native_calls, "error": error.code})
            raise
        self.record({"native_call": self.native_calls, "result": result})
        if self.crash_after_native:
            os._exit(71)
        return result

    def record(self, value):
        with self.journal.open("ab", buffering=0) as stream:
            stream.write(h.canonical(value) + b"\n")
            os.fsync(stream.fileno())


def worker(config_path):
    config = json.loads(Path(config_path).read_text())
    kernel = RecordedKernel(config["repository"], config["cache"], config["native_journal"],
                            config.get("failpoint") == "after_native")
    if "ready" in config:
        Path(config["ready"]).touch()
        deadline = time.monotonic() + 15
        while not Path(config["release"]).exists():
            if time.monotonic() > deadline:
                raise RuntimeError("race release timeout")
            time.sleep(0.01)
    conn, binding = connection(config["database"]), config["binding"]
    records = []
    try:
        conn.execute("BEGIN IMMEDIATE")
        initial = h.create_state_in_transaction(conn, binding)
        conn.commit()
        for frame in config.get("requests", config.get("frames", [])):
            conn.execute("BEGIN IMMEDIATE")
            before = h.read_state(conn, binding)
            request = frame if "invocation_id" in frame else {
                "invocation_id": "step-" + str(frame["step"]), "expected_cursor": frame["step"],
                "expected_state_digest": before["state_digest"], "decay": frame["decay"],
                "drive": frame["drive"], "activation": frame["activation"]}
            receipt = h.advance_in_transaction(conn, binding, request, kernel)
            if config.get("failpoint") == "after_staged_state":
                os._exit(72)
            conn.commit()
            if config.get("failpoint") == "after_commit":
                os._exit(73)
            records.append({"request": request, "receipt": receipt})
        result = {"status": "PASS", "pid": os.getpid(), "initial": initial,
                  "records": records, "final": h.read_state(conn, binding), "native_calls": kernel.native_calls}
    except h.StateError as error:
        conn.rollback()
        result = {"status": "REFUSED", "error": error.code, "pid": os.getpid(),
                  "records": records, "native_calls": kernel.native_calls}
    finally:
        conn.close()
    write_json(config["output"], result)
    print(json.dumps({"status": result["status"], "native_calls": kernel.native_calls, "pid": os.getpid()}))


def reference(old, frame):
    raw = [round(Fraction(frame["decay"] * e, 1 << 24))
           + round(Fraction(d * a, 1 << 24))
           for e, d, a in zip(old, frame["drive"], frame["activation"])]
    norm = sum(abs(value) for value in raw)
    return [int(Fraction(value * (4 << 24), norm)) for value in raw] if norm > 4 << 24 else raw


def frames(width, count=64):
    rng = random.Random(2026121502 + width)
    return [{"step": step, "decay": (h.Q, h.Q - 1, h.Q // 2, h.Q // 4, 0)[step % 5],
             "drive": [rng.randint(-h.H, h.H) for _ in range(width)],
             "activation": [rng.randint(0, h.H) if rng.randrange(4) == 0 else 0 for _ in range(width)]}
            for step in range(count)]


class Run:
    def __init__(self, output, repository):
        self.output, self.repository = output, repository
        self.children = []
        self.checks = []
        self.probe = h.NativeKernel(repository, output / "cache")

    def binding(self, width=5):
        return {"cell_id": "fixture-cell-" + str(width), "snapshot_digest": h.sha(b"test-owner-snapshot-v1"),
                "owner_generation": 1, "width": width, "kernel_digest": self.probe.identity_digest}

    def start(self, label, database, binding, **payload):
        directory = self.output / label
        directory.mkdir()
        config = dict(repository=str(self.repository), cache=str(self.output / "cache"),
                      native_journal=str(directory / "native.jsonl"), database=str(database),
                      binding=binding, output=str(directory / "output.json"), **payload)
        write_json(directory / "input.json", config)
        process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", str(directory / "input.json")],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return label, directory, process

    def finish(self, job, expected_exit=0):
        label, directory, process = job
        stdout, stderr = process.communicate(timeout=30)
        (directory / "stdout.txt").write_text(stdout)
        (directory / "stderr.txt").write_text(stderr)
        self.children.append({"label": label, "pid": process.pid, "exit_code": process.returncode})
        assert process.returncode == expected_exit, (label, process.returncode, stderr)
        return json.loads((directory / "output.json").read_text()) if expected_exit == 0 else None

    def check(self, name, **evidence):
        self.checks.append(dict(name=name, status="PASS", **evidence))

    def initialize(self, path, binding):
        conn = connection(path)
        conn.execute("BEGIN IMMEDIATE")
        result = h.create_state_in_transaction(conn, binding)
        conn.commit()
        conn.close()
        return result

    def request(self, state, frame, invocation_id="probe"):
        return {"invocation_id": invocation_id, "expected_cursor": state["cursor"],
                "expected_state_digest": state["state_digest"], "decay": frame["decay"],
                "drive": frame["drive"], "activation": frame["activation"]}

    def persistence(self):
        for width in (5, 7, 31, 256):
            binding, workload = self.binding(width), frames(width)
            full = self.finish(self.start(f"width-{width}-full", self.output / f"full-{width}.db", binding, frames=workload))
            database = self.output / f"resumed-{width}.db"
            first = self.finish(self.start(f"width-{width}-part-a", database, binding, frames=workload[:23]))
            second = self.finish(self.start(f"width-{width}-part-b", database, binding, frames=workload[23:]))
            assert full["status"] == first["status"] == second["status"] == "PASS"
            assert first["final"] == second["initial"] and full["final"] == second["final"]
            combined = first["records"] + second["records"]
            assert combined == full["records"]
            values = [0] * width
            for frame, record in zip(workload, full["records"]):
                values = reference(values, frame)
                assert record["receipt"]["eligibility"] == values
            replay = self.finish(self.start(f"width-{width}-historical-replay", database, binding,
                                           requests=[full["records"][7]["request"]]))
            expected = dict(full["records"][7]["receipt"], replayed=True)
            assert replay["native_calls"] == 0 and replay["records"][0]["receipt"] == expected
            assert replay["final"] == full["final"]
            self.check("restart-and-old-receipt", width=width, steps=64, restarted_at=23,
                       source_bound_state_digest=full["final"]["state_digest"], historical_receipt_cursor=8)

    def crashes(self):
        binding, frame = self.binding(), frames(5, 1)[0]
        for point, code in (("after_native", 71), ("after_staged_state", 72), ("after_commit", 73)):
            database = self.output / (point + ".db")
            initial = self.initialize(database, binding)
            request = self.request(initial, frame)
            self.finish(self.start(point + "-crash", database, binding, requests=[request], failpoint=point), code)
            conn = connection(database)
            before = h.read_state(conn, binding)
            count = conn.execute("SELECT COUNT(*) FROM hia_cell_receipts_v1").fetchone()[0]
            conn.close()
            assert (before["cursor"], count) == ((1, 1) if point == "after_commit" else (0, 0))
            replay = self.finish(self.start(point + "-resume", database, binding, requests=[request]))
            assert replay["status"] == "PASS" and replay["final"]["cursor"] == 1
            assert replay["final"]["eligibility"] == reference([0] * 5, frame)
            assert replay["native_calls"] == (0 if point == "after_commit" else 1)
            self.check("abrupt-process-exit", point=point, exit_code=code, cursor_before_resume=before["cursor"],
                       receipt_count_before_resume=count, resumed_native_calls=replay["native_calls"])

    def races(self):
        binding, frame = self.binding(), frames(5, 1)[0]
        for duplicate in (False, True):
            label = "duplicate-race" if duplicate else "stale-race"
            database = self.output / (label + ".db")
            initial = self.initialize(database, binding)
            ready = [self.output / (label + str(i) + ".ready") for i in range(2)]
            release = self.output / (label + ".release")
            jobs = [self.start(label + str(i), database, binding, ready=str(ready[i]), release=str(release),
                               requests=[self.request(initial, frame, "race" if duplicate else "race" + str(i))])
                    for i in range(2)]
            deadline = time.monotonic() + 20
            while not all(path.exists() for path in ready):
                assert time.monotonic() <= deadline, "workers did not reach race barrier"
                time.sleep(0.01)
            release.touch()
            results = [self.finish(job) for job in jobs]
            assert sum(r["native_calls"] for r in results) == 1
            assert sorted(r["status"] for r in results) == (["PASS", "PASS"] if duplicate else ["PASS", "REFUSED"])
            if duplicate:
                assert sorted(r["records"][0]["receipt"]["replayed"] for r in results) == [False, True]
            else:
                assert next(r for r in results if r["status"] == "REFUSED")["error"] == "stale_state"
            conn = connection(database)
            assert h.read_state(conn, binding)["cursor"] == 1
            assert conn.execute("SELECT COUNT(*) FROM hia_cell_receipts_v1").fetchone()[0] == 1
            conn.close()
            self.check(label, statuses=[r["status"] for r in results], committed_advances=1, native_calls=1)

    def refusals_and_reset(self):
        binding, frame = self.binding(), frames(5, 1)[0]
        conn = connection(self.output / "owner-transaction.db")
        conn.execute("CREATE TABLE fixture_owner_completion (id TEXT PRIMARY KEY)")
        conn.execute("BEGIN IMMEDIATE")
        initial = h.create_state_in_transaction(conn, binding)
        conn.commit()
        kernel = RecordedKernel(self.repository, self.output / "cache", self.output / "parent-native.jsonl")
        request = self.request(initial, frame)

        def refusal(code, action):
            try:
                action()
            except h.StateError as error:
                assert error.code == code, (code, error.code)
            else:
                raise AssertionError("expected refusal: " + code)

        refusal("owner_transaction_required", lambda: h.advance_in_transaction(conn, binding, request, kernel))
        conn.execute("BEGIN IMMEDIATE")
        h.advance_in_transaction(conn, binding, request, kernel)
        conn.execute("INSERT INTO fixture_owner_completion VALUES('consumer-1')")
        conn.rollback()
        assert h.read_state(conn, binding) == initial
        assert conn.execute("SELECT COUNT(*) FROM hia_cell_receipts_v1").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM fixture_owner_completion").fetchone()[0] == 0
        conn.execute("BEGIN IMMEDIATE")
        receipt = h.advance_in_transaction(conn, binding, request, kernel)
        conn.execute("INSERT INTO fixture_owner_completion VALUES('consumer-1')")
        conn.commit()
        current = h.read_state(conn, binding)
        assert current["cursor"] == 1 and kernel.native_calls == 2
        self.check("caller-owned-atomic-rollback", recomputations=2, committed_advances=1)
        baseline = list(conn.iterdump())
        for code, wrong in (
            ("invocation_conflict", dict(request, drive=[h.Q] * 5)),
            ("stale_state", dict(request, invocation_id="different-operation")),
            ("native_refused:1", dict(self.request(current, frame, "invalid-native-frame"), drive=[h.H + 1] * 5)),
        ):
            conn.execute("BEGIN IMMEDIATE")
            refusal(code, lambda wrong=wrong: h.advance_in_transaction(conn, binding, wrong, kernel))
            conn.rollback()
            assert list(conn.iterdump()) == baseline
            self.check("refused-state-transition", reason=code)
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE hia_cell_states_v1 SET eligibility=?", (bytes([1]) + bytes(39),))
        refusal("state_integrity", lambda: h.read_state(conn, binding))
        conn.rollback()
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE hia_cell_receipts_v1 SET payload='corrupted'")
        refusal("receipt_integrity", lambda: h.advance_in_transaction(conn, binding, request, kernel))
        conn.rollback()
        assert list(conn.iterdump()) == baseline
        self.check("state-and-receipt-corruption-refused")
        new = dict(binding, snapshot_digest=h.sha(b"test-owner-snapshot-v2"), owner_generation=2)
        refusal("binding_mismatch", lambda: h.read_state(conn, new))
        conn.execute("BEGIN IMMEDIATE")
        refusal("binding_mismatch", lambda: h.create_state_in_transaction(conn, new))
        h.reset_in_transaction(conn, binding, new, "approved-reset", current["state_digest"], "owner-approved test reset")
        conn.rollback()
        assert h.read_state(conn, binding) == current
        conn.execute("BEGIN IMMEDIATE")
        reset = h.reset_in_transaction(conn, binding, new, "approved-reset", current["state_digest"], "owner-approved test reset")
        conn.commit()
        after = h.read_state(conn, new)
        assert after["cursor"] == current["cursor"] and after["eligibility"] == [0] * 5
        refusal("binding_mismatch", lambda: h.read_state(conn, binding))
        conn.execute("BEGIN IMMEDIATE")
        repeated = h.reset_in_transaction(conn, binding, new, "approved-reset", current["state_digest"], "owner-approved test reset")
        assert repeated == dict(reset, replayed=True)
        final_receipt = h.advance_in_transaction(conn, new, self.request(after, frame, "post-reset"), kernel)
        conn.commit()
        assert final_receipt["eligibility"] == reference([0] * 5, frame)
        assert h.read_state(conn, new)["cursor"] == 2
        write_json(self.output / "owner-transaction-receipts.json", {
            "initial": initial, "before_reset": current, "accepted": receipt,
            "reset": reset, "after_reset": after, "post_reset": final_receipt})
        conn.close()
        self.check("explicit-reset-required-and-atomic", preserved_cursor=1, resumed_cursor=2)

    def artifact_admission(self):
        root = self.output / "admission-copy"
        relative = Path("qualification/cell_biomimetic_kernel")
        for part in ("vector_state_q24.hepta", "evidence/vector_state_run_01/MANIFEST.json",
                     "evidence/vector_state_run_01/native_artifacts.tar.gz"):
            destination = root / relative / part
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.repository / relative / part, destination)
        for part, expected in (("vector_state_q24.hepta", "current_source_identity"),
                               ("evidence/vector_state_run_01/MANIFEST.json", "manifest_identity"),
                               ("evidence/vector_state_run_01/native_artifacts.tar.gz", "archive_identity")):
            path = root / relative / part
            original = path.read_bytes()
            path.write_bytes(original + b"changed")
            try:
                h.NativeKernel(root, self.output / "cache")
            except h.StateError as error:
                assert error.code == expected
            else:
                raise AssertionError("changed identity loaded")
            finally:
                path.write_bytes(original)
            self.check("artifact-admission", refused_identity=expected)
        cache = self.output / "changed-cache"
        cache.mkdir()
        (cache / (h.PINS["machine_sha256"] + ".so")).write_bytes(b"not the retained machine artifact")
        try:
            h.NativeKernel(self.repository, cache)
        except h.StateError as error:
            assert error.code == "cached_machine_identity"
        else:
            raise AssertionError("changed cached machine loaded")
        self.check("artifact-admission", refused_identity="cached_machine_identity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repository", type=Path, default=HERE.parent.parent)
    args = parser.parse_args()
    if args.worker is not None:
        worker(args.worker)
        return
    if args.output is None:
        parser.error("--output is required")
    output, repository = args.output.resolve(), args.repository.resolve()
    output.mkdir(parents=True, exist_ok=False)
    run = Run(output, repository)
    started = time.monotonic()
    report = {"schema": "hepta.cell.native-state-integration.v1", "status": "RUNNING",
              "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
              "host": [platform.system(), platform.machine()], "seed": 2026121502,
              "source_sha256": {p.name: h.sha(p.read_bytes()) for p in (HERE / "hia_state.py", Path(__file__))},
              "native_identity": run.probe.identity,
              "claims": {"archived_machine_executed_again": False, "native_persistence_qualified": False,
                         "fresh_compile": False,
                         "caller_owned_transaction_interface": True, "existing_CellOwner_in_this_fixture": False,
                         "production_installed": False, "whole_sparse_tick": False,
                         "live_RX_attestation": False, "learning_improvement": False, "RSI": False}}
    write_json(output / "REPORT.json", report)
    try:
        run.persistence()
        run.crashes()
        run.races()
        run.refusals_and_reset()
        run.artifact_admission()
        report["status"] = "PASS_NATIVE_STATE_PERSISTENCE_AND_REPLAY"
    except Exception as error:
        report.update(status="FAILED", error=repr(error))
        raise
    finally:
        report.update(checks=run.checks, child_processes=run.children, wall_seconds=time.monotonic() - started)
        journals = sorted(output.glob("*/native.jsonl")) + sorted(output.glob("parent-native.jsonl"))
        report["native_calls_recorded"] = sum(len(p.read_bytes().splitlines()) for p in journals)
        report["claims"]["archived_machine_executed_again"] = report["native_calls_recorded"] > 0
        report["claims"]["native_persistence_qualified"] = report["status"] == "PASS_NATIVE_STATE_PERSISTENCE_AND_REPLAY"
        write_json(output / "REPORT.json", report)
    print(json.dumps({key: report[key] for key in ("status", "native_calls_recorded", "wall_seconds")}))


if __name__ == "__main__":
    main()
