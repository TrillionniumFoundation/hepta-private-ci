"""Single-file direct-pair admission and original recovery under a trusted host.

This is an explicit empty V1 namespace transfer, not a second prefix allocator.
The host is called only by the process that just committed a fresh execution
claim. A committed claim without a recoverable original stays pending.
"""
from contextlib import contextmanager
from dataclasses import dataclass, replace
from hashlib import sha256
import os
import sqlite3
import time

import direct_pair_codec as wire
import direct_pair_host as host_module
import direct_pair_state as records
import evaluator_prefix as legacy
import prefix_codec as old
import risk_budget_ledger as risk
import sequential_utility as sequential

Refusal = sequential.Refusal
Indeterminate = risk.Indeterminate


@dataclass(frozen=True)
class DirectReadback:
    trial_id: str
    state: str
    committed_units: int
    prefix_sha256: str
    unresolved_attempt_id: str | None
    original_receipt: bytes | None
    original_result_sha256: str | None
    retained_failure: bytes | None
    original_postlude: bytes | None
    current_checks: bytes | None
    current_complete: bool
    completion_call_id: str | None = None
    production_reward_authorized: bool = False
    full_lifecycle_net_utility_established: bool = False
    source_independence_established: bool = False


class DirectPairPrefix:
    def __init__(self, original_owner, plan, host):
        wire.require(type(original_owner) is legacy.PrefixLedger
                     and type(host) is host_module.DirectPairHost,
                     "actual original prefix and concrete direct host required")
        self._legacy, self._risk = original_owner, original_owner._risk
        self._plan, self._host, self._path = plan, host, original_owner._path
        self._risk_binding, self._pid = self._risk.snapshot().plan_binding, os.getpid()
        self._poisoned = False
        info = self._path.stat()
        self._file_identity = (info.st_dev, info.st_ino)
        wire.source_checks(plan, original_owner._plan, original_owner._reader)
        wire.require(host.binding_sha256 == plan.host_binding_sha256,
                     "configured actual host binding differs")
        self._payload = wire.owner_payload(
            plan, original_owner._payload, self._risk_binding, self._file_identity)
        self._check()

    @classmethod
    def transfer_empty(cls, original_owner, plan, host):
        owner = cls(original_owner, plan, host)
        with owner._transaction(write=True) as connection:
            # The real V1 reader is deliberately used before installing new schema.
            trials, attempts = original_owner._state(connection)
            wire.require(not trials and not attempts
                         and not connection.execute("SELECT 1 FROM prefix_claims_v1 LIMIT 1").fetchall(),
                         "nonempty V1 history cannot be migrated or reset")
            wire.require(not owner._risk.snapshot().allocations,
                         "an allocated risk ledger cannot acquire a replacement empty namespace")
            for _, _, sql in records._ADDED:
                connection.execute(sql)
            connection.execute("INSERT INTO direct_owner_v1 VALUES (1,?)", (owner._payload.decode(),))
            records.state(owner, connection)
        return owner

    @classmethod
    def open(cls, original_owner, plan, host):
        # PrefixLedger.__init__ verifies original configuration without reading
        # the upgraded schema; PrefixLedger.open correctly refuses that schema.
        owner = cls(original_owner, plan, host)
        with owner._transaction(write=True) as connection:
            records.state(owner, connection)
        # SQLite has reconciled its original journal. Re-sync the same files;
        # no statement above changes any claim or grants another execution.
        try:
            descriptor = os.open(owner._path, os.O_RDONLY)
            try:
                actual = os.fstat(descriptor)
                wire.require((actual.st_dev, actual.st_ino) == owner._file_identity,
                             "cold recovery file changed")
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            descriptor = os.open(owner._path.parent, os.O_RDONLY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        except OSError as error:
            owner._poisoned = True
            raise Indeterminate("cold resync uncertain; retain the same claim and original") from error
        return owner

    def _check(self):
        wire.require(not self._poisoned and os.getpid() == self._pid,
                     "poisoned or inherited owner cannot execute; reopen original state")
        wire.source_checks(self._plan, self._legacy._plan, self._legacy._reader)
        self._host.check_binding()
        before = self._path.stat()
        wire.require(not self._path.is_symlink() and self._path.is_file()
                     and before.st_nlink == 1 and before.st_size <= wire.MAX_DATABASE
                     and (before.st_dev, before.st_ino) == self._file_identity,
                     "same bounded authoritative prefix file required")

    @contextmanager
    def _transaction(self, *, write):
        connection = None
        try:
            self._check()
            connection = sqlite3.connect(
                self._path.as_uri() + "?mode=rw", uri=True,
                timeout=self._legacy._timeout_ms / 1000, isolation_level=None)
            connection.execute("PRAGMA synchronous = EXTRA")
            wire.require(connection.execute("PRAGMA synchronous").fetchone() == (3,)
                         and connection.execute("PRAGMA journal_mode").fetchone() == ("delete",),
                         "EXTRA/DELETE durability required")
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            self._check()
            pages = connection.execute("PRAGMA page_count").fetchone()[0]
            width = connection.execute("PRAGMA page_size").fetchone()[0]
            wire.require(pages * width <= wire.MAX_DATABASE, "physical prefix budget exceeded")
            if write:
                try:
                    self._commit(connection)
                except Exception as error:
                    self._poisoned = True
                    raise Indeterminate("commit uncertain; no fresh execution on this handle") from error
            else:
                connection.rollback()
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            if isinstance(error, Refusal):
                raise
            raise Refusal("direct local owner operation refused") from error
        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception as error:
                    self._poisoned = True
                    raise Indeterminate("close uncertain; reopen the original namespace") from error

    @staticmethod
    def _commit(connection):
        connection.commit()

    @staticmethod
    def _trial(trials, trial_id):
        wire.label(trial_id)
        wire.require(trial_id in trials, "unregistered direct trial")
        return trials[trial_id]

    def _attempt(self, trials, attempts, trial_id, attempt_id):
        trial = self._trial(trials, trial_id)
        wire.label(attempt_id)
        wire.require(attempt_id in attempts and attempts[attempt_id]["trial_id"] == trial_id,
                     "unprepared direct attempt")
        return trial, attempts[attempt_id]

    def register(self, contract, stream):
        allocation = next((row for row in self._risk.snapshot().allocations
                           if row.trial_id == contract.trial_id), None)
        wire.require(allocation is not None, "actual committed reservation required")
        raw = records.registration(self, contract, stream, allocation)
        with self._transaction(write=True) as connection:
            trials, _ = records.state(self, connection)
            if contract.trial_id in trials:
                wire.require(trials[contract.trial_id]["registration"] == raw, "changed registration retry")
                return raw
            wire.require(len(trials) < self._plan.maximum_trials, "trial count exhausted")
            connection.execute("INSERT INTO prefix_trials_v1 VALUES (?,?,?,?)",
                               (contract.trial_id, allocation.ordinal, raw.decode(), "null"))
            records.state(self, connection)
        return raw

    def prepare_next(self, trial_id, intent, request):
        raw = wire.canonical(wire.intent_wire(intent), wire.MAX_REQUEST)
        wire.require(type(request) is bytes and 0 < len(request) <= wire.MAX_REQUEST
                     and sha256(request).hexdigest() == intent.request_sha256, "exact bounded request required")
        with self._transaction(write=False) as connection:
            trials, attempts = records.state(self, connection)
            trial = self._trial(trials, trial_id)
            if intent.attempt_id in attempts:
                previous = attempts[intent.attempt_id]
                wire.require(previous["trial_id"] == trial_id and previous["intent_bytes"] == raw
                             and previous["request"] == request, "changed global attempt retry")
                return raw
            registration = trial["registration"]
        self._host.admit(request, intent, registration)
        with self._transaction(write=True) as connection:
            trials, attempts = records.state(self, connection)
            trial = self._trial(trials, trial_id)
            if intent.attempt_id in attempts:
                previous = attempts[intent.attempt_id]
                wire.require(previous["trial_id"] == trial_id and previous["intent_bytes"] == raw
                             and previous["request"] == request, "changed global attempt retry")
                return raw
            wire.require(trial["state"] == "READY" and intent.ordinal == len(trial["units"]) + 1
                         and intent.previous_prefix_sha256 == trial["head"]
                         and len(attempts) < self._plan.maximum_attempts, "next direct intent inadmissible")
            connection.execute("INSERT INTO prefix_attempts_v1 VALUES (?,?,?,?,?,NULL,NULL,NULL)",
                               (intent.attempt_id, trial_id, intent.ordinal, intent.call_id, raw.decode()))
            connection.execute("INSERT INTO direct_execution_v1 VALUES (?,?,NULL,NULL,NULL,NULL,NULL)",
                               (intent.attempt_id, request))
            for token in (*old.identities(intent.source_identities, preclaim=True), *wire.call_tokens(intent)):
                connection.execute("INSERT INTO prefix_claims_v1 VALUES (?,?)", (token, intent.attempt_id))
            records.state(self, connection)
        return raw

    def _retain(self, trial_id, attempt_id, field, value):
        wire.require(field in ("original", "report", "failure", "postlude"), "closed retained field")
        with self._transaction(write=True) as connection:
            trials, attempts = records.state(self, connection)
            trial, attempt = self._attempt(trials, attempts, trial_id, attempt_id)
            wire.require(attempt["claim"] is not None, "no output before execution claim")
            prior = attempt[field]
            compare = value.decode() if field == "failure" else value
            if prior is not None:
                wire.require(prior == compare, "changed original output refused")
                return
            wire.require(trial["terminal"] is None and attempt["receipt"] is None
                         or field in ("original", "postlude"), "closed output cannot be replaced")
            connection.execute("UPDATE direct_execution_v1 SET " + field + "=? WHERE attempt_id=?",
                               (compare, attempt_id))
            records.state(self, connection)

    def _fail(self, trial_id, attempt_id, phase, error):
        evidence = str(error).encode("utf-8", errors="replace")
        raw = wire.canonical({"phase": phase, "reason": str(error)[:2048] or type(error).__name__,
                              "evidence_sha256": sha256(evidence).hexdigest()}, old.MAX_FAILURE)
        self._retain(trial_id, attempt_id, "failure", raw)

    def execute_once(self, trial_id, attempt_id):
        with self._transaction(write=False) as connection:
            trials, attempts = records.state(self, connection)
            trial, attempt = self._attempt(trials, attempts, trial_id, attempt_id)
            request, registration = attempt["request"], trial["registration"]
        fresh = False
        if attempt["claim"] is None:
            self._host.current(request)
            with self._transaction(write=True) as connection:
                trials, attempts = records.state(self, connection)
                trial, attempt = self._attempt(trials, attempts, trial_id, attempt_id)
                if attempt["claim"] is None:
                    wire.require(trial["state"] == "PREPARED", "terminal state cannot launch")
                    claim = records.claim_payload(self, trial, attempt["intent"], request)
                    connection.execute("UPDATE direct_execution_v1 SET claim=? WHERE attempt_id=?",
                                       (claim.decode(), attempt_id))
                    records.state(self, connection)
                    fresh = True
        else:
            claim = attempt["claim"].encode()
        if fresh:
            try:
                original = self._host._execute_fresh(request, claim, registration, self)
            except Indeterminate:
                self._poisoned = True
                raise
            except Exception as error:
                self._fail(trial_id, attempt_id, "execution", error)
                raise
            # Original collection has ended. This clock does not claim earlier
            # loading/arm/Observer costs, which remain in their own real receipts.
            return self._complete(trial_id, attempt_id, original, original_received=True)
        # Losing the fresh-claim race is never a second provider invocation.
        with self._transaction(write=False) as connection:
            _, attempts = records.state(self, connection)
            attempt = attempts[attempt_id]
        if attempt["original"] is None:
            if attempt["failure"] is not None:
                return self.readback(trial_id)
            try:
                original = self._host.recover_original(request, attempt["claim"].encode(), registration)
            except Indeterminate:
                self._poisoned = True
                raise
            if original is None:
                return self.readback(trial_id)
            return self._complete(trial_id, attempt_id, original, original_received=False)
        return self._complete(trial_id, attempt_id, None, original_received=False)

    def _assert_live_execution(self, claim):
        value = wire.decoded(claim, wire.MAX_REQUEST)
        with self._transaction(write=False) as connection:
            trials, attempts = records.state(self, connection)
            attempt = attempts.get(value["attempt_id"])
            wire.require(attempt is not None and attempt["claim"] is not None
                         and attempt["claim"].encode() == claim and attempt["original"] is None
                         and trials[attempt["trial_id"]]["terminal"] is None,
                         "actual current execution owner or pending claim changed")

    def _complete(self, trial_id, attempt_id, original, *, original_received):
        start_wall, start_cpu = time.perf_counter_ns(), time.process_time_ns()
        finished, phase = False, "persist-original" if original_received else "recover-original"
        completion = self._host._begin_completion_cost(trial_id, attempt_id, phase)
        value, retained_postlude = None, None
        try:
            if original is not None:
                self._retain(trial_id, attempt_id, "original", original)
            with self._transaction(write=False) as connection:
                trials, attempts = records.state(self, connection)
                trial, attempt = self._attempt(trials, attempts, trial_id, attempt_id)
            if attempt["failure"] is not None or trial["terminal"] is not None:
                value = self.readback(trial_id)
            else:
                if attempt["receipt"] is None:
                    phase = "verify-original"
                    self._ensure_original_report(trial_id, attempt_id)
                    phase = "seal-original"
                    self._seal(trial_id, attempt_id)
                    phase = "finish-prefix"
                    self._finish(trial_id, attempt_id)
                phase = "final-current-read"
                value = self.readback(trial_id, require_current=True)
                finished = True
        except (Refusal, host_module.HostFailure) as error:
            with self._transaction(write=False) as connection:
                _, attempts = records.state(self, connection)
                saved = attempts[attempt_id]
            if saved["sealed"] is None and saved["failure"] is None:
                self._fail(trial_id, attempt_id, phase, error)
            raise
        finally:
            if not self._poisoned:
                end_wall, end_cpu = time.perf_counter_ns(), time.process_time_ns()
                current_postlude = wire.canonical({
                    "schema": "hepta-direct-pair-postlude-v1",
                    "attempt_id": attempt_id, "completion_call_id": completion.name, "pid": os.getpid(),
                    "entry": "original-response-received" if original_received else "retained-original-recovery",
                    "last_phase": phase, "phase_complete": finished,
                    "wall_ns": end_wall - start_wall, "current_process_cpu_ns": end_cpu - start_cpu,
                    "cpu_scope": "current-python-process-only-no-descendant-subtraction",
                    "end": "before-postlude-state-read-and-write",
                    "excludes": ["postlude-record-read-write", "other-process-cpu", "prior-lifecycle", "later-replays"],
                    **{name: False for name in wire.FALSE_FLAGS},
                }, wire.MAX_POSTLUDE)
                # Every completion/replay has its own actual CPU/wall record.
                # The immutable first postlude is only the original DB readback.
                self._host._finish_completion_cost(completion, current_postlude)
                with self._transaction(write=True) as connection:
                    _, attempts = records.state(self, connection)
                    saved = attempts[attempt_id]
                    retained_postlude = saved["postlude"]
                    if retained_postlude is None:
                        retained_postlude = current_postlude
                        connection.execute("UPDATE direct_execution_v1 SET postlude=? WHERE attempt_id=?",
                                           (retained_postlude, attempt_id))
                        records.state(self, connection)
        return replace(value, original_postlude=retained_postlude, completion_call_id=completion.name)

    def _ensure_original_report(self, trial_id, attempt_id):
        # Only the bounded actual Rust comparator/source readers run under this
        # writer lock. This path never invokes an arm, model, or Observer action.
        # Concurrent recoveries use the one retained report rather than replacing
        # it with different volatile current-read/process-receipt bytes.
        with self._transaction(write=True) as connection:
            trials, attempts = records.state(self, connection)
            trial, attempt = self._attempt(trials, attempts, trial_id, attempt_id)
            wire.require(attempt["original"] is not None and attempt["failure"] is None
                         and trial["terminal"] is None, "closed or missing original cannot be compared")
            if attempt["report"] is None:
                report = self._host.verify(
                    attempt["request"], attempt["claim"].encode(), trial["registration"], attempt["original"])
                connection.execute("UPDATE direct_execution_v1 SET report=? WHERE attempt_id=?",
                                   (report, attempt_id))
                records.state(self, connection)

    def _seal(self, trial_id, attempt_id):
        with self._transaction(write=True) as connection:
            trials, attempts = records.state(self, connection)
            trial, attempt = self._attempt(trials, attempts, trial_id, attempt_id)
            wire.require(attempt["original"] is not None and attempt["report"] is not None
                         and attempt["failure"] is None, "missing/failed original cannot seal")
            raw, unit, identities, costs = records.sealed_value(
                trial["contract"], attempt["intent"], attempt["original"], attempt["report"])
            if attempt["sealed"] is not None:
                wire.require(attempt["sealed"] == raw, "changed sealed original")
                return raw
            wire.require(trial["state"] == "ORIGINAL_STORED", "terminal cannot accept a new seal")
            preclaims = set(old.identities(attempt["intent"].source_identities, preclaim=True))
            for token in (*old.identities(identities), *wire.cost_tokens(costs)):
                if token not in preclaims:
                    connection.execute("INSERT INTO prefix_claims_v1 VALUES (?,?)", (token, attempt_id))
            connection.execute("UPDATE prefix_attempts_v1 SET sealed=?,unit_id=? WHERE attempt_id=?",
                               (raw.decode(), unit.unit_id, attempt_id))
            records.state(self, connection)
        return raw

    def _finish(self, trial_id, attempt_id):
        with self._transaction(write=False) as connection:
            trials, attempts = records.state(self, connection)
            trial, attempt = self._attempt(trials, attempts, trial_id, attempt_id)
            if attempt["receipt"] is not None:
                return attempt["receipt"]
            wire.require(trial["state"] == "SEALED", "complete original seal required")
            result = records.receipt(trial, attempt["intent"], attempt["sealed"], attempt["unit"])
            expected = trial["head"], attempt["sealed"]
        # Pure comparison and receipt construction have completed before this read.
        self._host.current(attempt["request"], original=attempt["original"],
                           claim=attempt["claim"].encode(), registration=trial["registration"])
        with self._transaction(write=True) as connection:
            trials, attempts = records.state(self, connection)
            trial, attempt = self._attempt(trials, attempts, trial_id, attempt_id)
            if attempt["receipt"] is not None:
                wire.require(attempt["receipt"] == result, "concurrent receipt changed")
                return result
            wire.require(trial["state"] == "SEALED" and (trial["head"], attempt["sealed"]) == expected,
                         "current prefix changed before finish")
            connection.execute("UPDATE prefix_attempts_v1 SET receipt=? WHERE attempt_id=?",
                               (result.decode(), attempt_id))
            records.state(self, connection)
        return result

    def close(self, trial_id, kind, reason, evidence_sha256):
        wire.require(kind in ("FAILED", "STOPPED"), "closed terminal kind required")
        wire.label(reason)
        wire.digest(evidence_sha256)
        raw = wire.canonical({"kind": kind, "reason": reason, "evidence_sha256": evidence_sha256}, old.MAX_FAILURE)
        with self._transaction(write=True) as connection:
            trials, _ = records.state(self, connection)
            trial = self._trial(trials, trial_id)
            if trial["terminal"] is not None:
                wire.require(wire.canonical(trial["terminal"], old.MAX_FAILURE) == raw, "changed terminal retry")
                return raw
            pending = len(trial["attempts"]) > len(trial["units"])
            wire.require((kind == "FAILED") == pending, "cannot discard pending tail by stopping")
            connection.execute("UPDATE prefix_trials_v1 SET terminal=? WHERE trial_id=?", (raw.decode(), trial_id))
            records.state(self, connection)
        return raw

    def readback(self, trial_id, *, require_current=False):
        with self._transaction(write=require_current) as connection:
            trials, attempts = records.state(self, connection)
            trial = self._trial(trials, trial_id)
            last = attempts[trial["attempts"][-1]] if trial["attempts"] else None
            pending = len(trial["units"]) < len(trial["attempts"])
            complete = (trial["terminal"] is None and len(trial["units"]) == len(trial["attempts"]))
            checks = None
            if require_current:
                wire.require(complete and last is not None and last["receipt"] is not None,
                             "pending/terminal tail cannot publish current success")
                checks = self._host.current(last["request"], original=last["original"],
                                            claim=last["claim"].encode(), registration=trial["registration"])
            return DirectReadback(
                trial_id, trial["state"], len(trial["units"]), trial["head"],
                trial["attempts"][-1] if pending else None,
                trial["receipt"], None if last is None or last["original"] is None
                else sha256(last["original"]).hexdigest(),
                None if last is None or last["failure"] is None else last["failure"].encode(),
                None if last is None else last["postlude"], checks, complete and checks is not None)
