"""One trusted local evaluator-prefix owner; no external execution or release.

Risk reservations and native archives keep their original owners. Every outcome
must follow a retained intent, and exact retries never advance the statistic.
"""
from contextlib import contextmanager
from dataclasses import asdict, fields
from hashlib import sha256
import os
from pathlib import Path
import sqlite3

import native_pair_utility as native
import prefix_codec as wire
import risk_budget_ledger as risk
import sequential_utility as sequential

Refusal = sequential.Refusal
Indeterminate = risk.Indeterminate
_NATIVE_AUTHORITY = tuple(item.name for item in fields(native.NativeUtilityReadback) if item.type is bool)
_SCHEMA = (
    ("table", "prefix_attempts_v1",
     "CREATE TABLE prefix_attempts_v1 (attempt_id TEXT PRIMARY KEY, trial_id TEXT NOT NULL, "
     "ordinal INTEGER NOT NULL, call_id TEXT NOT NULL UNIQUE, intent TEXT NOT NULL, "
     "sealed TEXT, receipt TEXT, unit_id TEXT UNIQUE, UNIQUE(trial_id, ordinal))"),
    ("table", "prefix_claims_v1",
     "CREATE TABLE prefix_claims_v1 (token TEXT PRIMARY KEY, attempt_id TEXT NOT NULL)"),
    ("table", "prefix_owner_v1",
     "CREATE TABLE prefix_owner_v1 (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)"),
    ("table", "prefix_trials_v1",
     "CREATE TABLE prefix_trials_v1 (trial_id TEXT PRIMARY KEY, allocation_ordinal INTEGER NOT NULL UNIQUE, "
     "registration TEXT NOT NULL, terminal TEXT NOT NULL)"),
)


class PrefixLedger:
    """Append-only logical history in one authoritative, non-rollback local file."""

    def __init__(self, path, ledger, plan, *, reader=None, timeout_ms=5000):
        wire.require(type(ledger) is risk.RiskLedger, "actual original RiskLedger required")
        wire.require(type(timeout_ms) is int and 0 <= timeout_ms <= 10000, "bounded lock timeout required")
        wire.verify_sources(plan, reader)
        self._path, self._risk, self._plan = Path(path).absolute(), ledger, plan
        self._reader, self._timeout_ms = reader, timeout_ms
        self._risk_binding = ledger.snapshot().plan_binding
        self._payload = wire.owner_payload(plan, self._risk_binding)

    @classmethod
    def create(cls, path, ledger, plan, *, reader=None, timeout_ms=5000):
        owner = cls(path, ledger, plan, reader=reader, timeout_ms=timeout_ms)
        try:
            descriptor = os.open(owner._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor)
        except OSError as error:
            raise Refusal("exclusive new prefix database required") from error
        with owner._transaction(write=True) as connection:
            for _, _, sql in _SCHEMA:
                connection.execute(sql)
            connection.execute("INSERT INTO prefix_owner_v1 VALUES (1, ?)", (owner._payload.decode(),))
            owner._state(connection)
        return owner

    @classmethod
    def open(cls, path, ledger, plan, *, reader=None, timeout_ms=5000):
        owner = cls(path, ledger, plan, reader=reader, timeout_ms=timeout_ms)
        with owner._transaction(write=False) as connection:
            owner._state(connection)
        return owner

    @contextmanager
    def _transaction(self, *, write):
        connection = None
        try:
            wire.verify_sources(self._plan, self._reader)
            wire.require(not self._path.is_symlink() and self._path.is_file()
                         and self._path.stat().st_size <= wire.MAX_DATABASE, "existing bounded local file required")
            connection = sqlite3.connect(self._path.as_uri() + "?mode=rw", uri=True,
                                         timeout=self._timeout_ms / 1000, isolation_level=None)
            connection.execute("PRAGMA synchronous = EXTRA")
            wire.require(connection.execute("PRAGMA synchronous").fetchone() == (3,)
                         and connection.execute("PRAGMA journal_mode").fetchone() == ("delete",),
                         "verified EXTRA/DELETE database required")
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            wire.verify_sources(self._plan, self._reader)
            pages = connection.execute("PRAGMA page_count").fetchone()[0]
            width = connection.execute("PRAGMA page_size").fetchone()[0]
            wire.require(pages * width <= wire.MAX_DATABASE, "physical database bound exceeded")
            if write:
                try:
                    connection.commit()
                except Exception as error:
                    raise Indeterminate("prefix commit uncertain; reconcile same attempt") from error
            else:
                connection.rollback()
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            if isinstance(error, Refusal):
                raise
            raise Refusal("local prefix operation refused") from error
        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception as error:
                    raise Indeterminate("prefix close uncertain; reconcile same attempt") from error

    def _registration(self, contract, stream, allocation):
        wire.require(type(stream) is wire.Stream, "exact frozen Stream required")
        wire.label(stream.stream_id)
        wire.label(stream.source_owner_id)
        wire.digest(stream.protocol_sha256)
        wire.require(contract.unit_kind == "disjoint-batch"
                     and contract.parent_sha256 != contract.candidate_sha256, "distinct whole-batch pair required")
        wire.require(allocation.trial_id == contract.trial_id
                     and allocation.plan_binding == self._risk_binding
                     and allocation.contract_sha256 == risk.contract_digest(contract)
                     and allocation.alpha == contract.alpha, "actual committed allocation differs")
        if self._plan.mode == "native-owned-batch-v1":
            native.read_prefix(contract, (), reader=self._reader,
                               reader_pins=native.ReaderPins(self._plan.chain_reader_pins))
        return wire.canonical({
            "contract": wire.contract_wire(contract), "stream": asdict(stream),
            "allocation": {"plan_binding": allocation.plan_binding, "ordinal": allocation.ordinal,
                           "trial_id": allocation.trial_id, "contract_sha256": allocation.contract_sha256,
                           "alpha": wire.fraction_wire(allocation.alpha)},
        }, wire.MAX_INTENT)

    def _seal_value(self, contract, intent, value):
        wire.require(type(value) is dict and set(value) == {"unit", "identities", "binding"},
                     "closed original outcome required")
        original_ids = tuple(tuple(item) for item in value["identities"])
        tokens = wire.identities(original_ids)
        stable = tuple(item for item in original_ids if item[0] != "outcome_receipt_sha256")
        wire.require(stable == intent.source_identities
                     and any(kind == "outcome_receipt_sha256" for kind, _ in original_ids),
                     "original source preclaims changed or outcome identity missing")
        unit = wire.unit_read(contract, value["unit"])
        wire.require(unit.ordinal == intent.ordinal and unit.source_components == tokens,
                     "unit ordinal or complete source closure differs")
        binding = value["binding"]
        wire.require(type(binding) is dict and binding.get("kind") == self._plan.mode,
                     "outcome mode differs")
        if self._plan.mode == "fixture-only-v1":
            wire.require(set(binding) == {"kind", "receipt_sha256"}, "closed fixture receipt required")
            wire.digest(binding["receipt_sha256"])
            wire.require(("outcome_receipt_sha256", binding["receipt_sha256"]) in original_ids,
                         "fixture receipt missing from original source closure")
        else:
            wire.require(set(binding) == {"kind", "archive", "components", "batch_costs", "declared_source_pair",
                                                 "native_schema", "cost_scope", "native_authority"},
                         "complete native binding required")
            wire.require(binding["native_schema"] == native.SCHEMA and binding["cost_scope"] == native.COST_SCOPE
                         and type(binding["native_authority"]) is dict
                         and set(binding["native_authority"]) == set(_NATIVE_AUTHORITY)
                         and all(value is False for value in binding["native_authority"].values()),
                         "native authority or incomplete-cost scope differs")
            archive = native.ArchiveBinding(**binding["archive"])
            wire.require(unit.unit_id == "native-pair:" + archive.completion_sha256
                         and archive.admission_sha256 == intent.request_sha256
                         and archive.pair_plan_sha256 == intent.plan_sha256,
                         "native admission, plan, or completion differs from prepared intent")
            for pin in (archive.admission_sha256, archive.pair_plan_sha256, archive.completion_sha256):
                wire.digest(pin)
        return unit, tokens

    @staticmethod
    def _receipt(trial, attempt_id, intent, sealed, unit):
        diagnostic = sequential.replay(trial["contract"], tuple((*trial["units"], unit)))
        return wire.canonical({
            "schema": "hepta-local-prefix-receipt-v1", "registration_sha256": trial["registration_sha256"],
            "attempt_id": attempt_id, "ordinal": intent.ordinal,
            "previous_prefix_sha256": trial["head"], "sealed_sha256": sha256(sealed).hexdigest(),
            "diagnostic": wire.diagnostic_wire(diagnostic),
        }, wire.MAX_RECEIPT)

    def _state(self, connection):
        schema = connection.execute("SELECT type, name, sql FROM sqlite_master "
                                    "WHERE substr(name,1,7) != 'sqlite_' ORDER BY name").fetchall()
        wire.require(schema == list(_SCHEMA), "foreign or changed prefix schema")
        wire.require(connection.execute("SELECT id,payload FROM prefix_owner_v1 LIMIT 2").fetchall()
                     == [(1, self._payload.decode())], "frozen prefix owner differs")
        allocation_state = self._risk.snapshot()
        wire.require(allocation_state.plan_binding == self._risk_binding, "risk owner rebound")
        allocations = {row.trial_id: row for row in allocation_state.allocations}
        trial_rows = connection.execute("SELECT trial_id,allocation_ordinal,registration,terminal "
                                        "FROM prefix_trials_v1 ORDER BY allocation_ordinal LIMIT ?",
                                        (self._plan.maximum_trials + 1,)).fetchall()
        wire.require(len(trial_rows) <= self._plan.maximum_trials, "trial count exceeded")
        trials, used = {}, len(self._payload)
        for trial_id, ordinal, raw, terminal_raw in trial_rows:
            registration = wire.decoded(raw, wire.MAX_INTENT)
            wire.require(type(registration) is dict and set(registration) == {"contract", "stream", "allocation"},
                         "closed registration required")
            contract = wire.contract_read(registration["contract"])
            wire.require(contract.trial_id == trial_id and trial_id in allocations
                         and allocations[trial_id].ordinal == ordinal, "registration allocation missing/changed")
            expected = self._registration(contract, wire.Stream(**registration["stream"]), allocations[trial_id])
            wire.require(expected == raw.encode(), "retained stream/contract changed")
            terminal = wire.decoded(terminal_raw, wire.MAX_FAILURE)
            if terminal is not None:
                wire.require(type(terminal) is dict and set(terminal) == {"kind", "reason", "evidence_sha256"}
                             and terminal["kind"] in ("STOPPED", "FAILED"), "closed terminal record required")
                wire.label(terminal["reason"])
                wire.digest(terminal["evidence_sha256"])
            registration_hash = sha256(expected).hexdigest()
            trials[trial_id] = {"contract": contract, "registration": expected, "terminal": terminal,
                                "registration_sha256": registration_hash, "head": registration_hash,
                                "units": [], "attempts": [], "receipt": None}
            used += len(expected) + len(terminal_raw)
        rows = connection.execute("SELECT attempt_id,trial_id,ordinal,call_id,intent,sealed,receipt,unit_id "
                                  "FROM prefix_attempts_v1 ORDER BY trial_id,ordinal LIMIT ?",
                                  (self._plan.maximum_attempts + 1,)).fetchall()
        wire.require(len(rows) <= self._plan.maximum_attempts, "attempt count exceeded")
        attempts, expected_claims, unit_ids, call_ids = {}, {}, set(), set()
        for attempt_id, trial_id, ordinal, call_id, raw_intent, raw_sealed, raw_receipt, unit_id in rows:
            wire.require(trial_id in trials, "orphan attempt")
            trial = trials[trial_id]
            intent = wire.intent_read(wire.decoded(raw_intent, wire.MAX_INTENT))
            wire.require(intent.attempt_id == attempt_id and intent.call_id == call_id
                         and intent.ordinal == ordinal == len(trial["units"]) + 1
                         and len(trial["attempts"]) == len(trial["units"])
                         and intent.previous_prefix_sha256 == trial["head"]
                         and ordinal <= trial["contract"].maximum_units, "attempt prefix differs")
            wire.require(call_id not in call_ids and attempt_id not in attempts, "duplicate global attempt/call")
            call_ids.add(call_id)
            tokens = wire.identities(intent.source_identities, preclaim=True)
            sealed = None if raw_sealed is None else raw_sealed.encode()
            receipt = None if raw_receipt is None else raw_receipt.encode()
            unit = None
            if sealed is None:
                wire.require(receipt is None and unit_id is None, "unsealed attempt has committed output")
            else:
                value = wire.decoded(sealed, wire.MAX_UNIT)
                unit, tokens = self._seal_value(trial["contract"], intent, value)
                wire.require(unit.unit_id == unit_id and unit_id not in unit_ids, "duplicate/changed global unit ID")
                unit_ids.add(unit_id)
                if receipt is not None:
                    wire.require(receipt == self._receipt(trial, attempt_id, intent, sealed, unit),
                                 "retained diagnostic differs from original complete replay")
                    trial["units"].append(unit)
                    trial["head"], trial["receipt"] = sha256(receipt).hexdigest(), receipt
            for token in tokens:
                wire.require(token not in expected_claims, "source token reused across attempts/trials")
                expected_claims[token] = attempt_id
            row = {"trial_id": trial_id, "intent": intent, "intent_bytes": raw_intent.encode(),
                   "sealed": sealed, "receipt": receipt, "unit": unit}
            attempts[attempt_id] = row
            trial["attempts"].append(attempt_id)
            used += wire.ATTEMPT_RESERVE
        claims = connection.execute("SELECT token,attempt_id FROM prefix_claims_v1 ORDER BY token LIMIT ?",
                                    (self._plan.maximum_attempts * 256 + 1,)).fetchall()
        wire.require(claims == sorted(expected_claims.items()), "missing, orphan, or changed source claim")
        wire.require(used <= self._plan.payload_budget, "joint retained-capacity bound exceeded")
        for trial in trials.values():
            pending = len(trial["attempts"]) > len(trial["units"])
            terminal = trial["terminal"]
            if terminal is not None:
                wire.require((terminal["kind"] == "FAILED") == pending, "terminal state conflicts with prefix")
                trial["state"] = "CLOSED_" + terminal["kind"]
            elif pending:
                trial["state"] = "SEALED" if attempts[trial["attempts"][-1]]["sealed"] else "PENDING"
            else:
                trial["state"] = "COMPLETE" if len(trial["units"]) == trial["contract"].maximum_units else "READY"
        return trials, attempts

    @staticmethod
    def _trial(trials, trial_id):
        wire.label(trial_id)
        wire.require(trial_id in trials, "unregistered trial")
        return trials[trial_id]

    def register(self, contract, stream):
        wire.contract_wire(contract)
        allocation = next((item for item in self._risk.snapshot().allocations
                           if item.trial_id == contract.trial_id), None)
        wire.require(allocation is not None, "actual committed reservation required")
        raw = self._registration(contract, stream, allocation)
        with self._transaction(write=True) as connection:
            trials, _ = self._state(connection)
            if contract.trial_id in trials:
                wire.require(trials[contract.trial_id]["registration"] == raw, "registration retry conflicts")
                return raw
            wire.require(len(trials) < self._plan.maximum_trials, "frozen registration count exhausted")
            connection.execute("INSERT INTO prefix_trials_v1 VALUES (?,?,?,?)",
                               (contract.trial_id, allocation.ordinal, raw.decode(), "null"))
            self._state(connection)
        return raw

    def prepare_next(self, trial_id, intent):
        raw = wire.canonical(wire.intent_wire(intent), wire.MAX_INTENT)
        with self._transaction(write=True) as connection:
            trials, attempts = self._state(connection)
            trial = self._trial(trials, trial_id)
            if intent.attempt_id in attempts:
                previous = attempts[intent.attempt_id]
                wire.require(previous["trial_id"] == trial_id and previous["intent_bytes"] == raw,
                             "global attempt identity conflicts")
                return raw
            wire.require(trial["state"] == "READY" and intent.ordinal == len(trial["units"]) + 1
                         and intent.previous_prefix_sha256 == trial["head"], "next intent is not admissible")
            wire.require(len(attempts) < self._plan.maximum_attempts, "frozen attempt count exhausted")
            connection.execute("INSERT INTO prefix_attempts_v1 VALUES (?,?,?,?,?,NULL,NULL,NULL)",
                               (intent.attempt_id, trial_id, intent.ordinal, intent.call_id, raw.decode()))
            for token in wire.identities(intent.source_identities, preclaim=True):
                connection.execute("INSERT INTO prefix_claims_v1 VALUES (?,?)", (token, intent.attempt_id))
            self._state(connection)
        return raw

    def _seal(self, trial_id, attempt_id, value):
        raw = wire.canonical(value, wire.MAX_UNIT)
        with self._transaction(write=True) as connection:
            trials, attempts = self._state(connection)
            trial = self._trial(trials, trial_id)
            wire.require(attempt_id in attempts and attempts[attempt_id]["trial_id"] == trial_id,
                         "unprepared outcome refused")
            attempt = attempts[attempt_id]
            unit, tokens = self._seal_value(trial["contract"], attempt["intent"], value)
            if attempt["sealed"] is not None:
                wire.require(attempt["sealed"] == raw, "changed original seal refused")
                return raw
            wire.require(trial["state"] == "PENDING", "terminal attempt cannot accept a new outcome")
            preclaims = set(wire.identities(attempt["intent"].source_identities, preclaim=True))
            for token in tokens:
                if token not in preclaims:
                    connection.execute("INSERT INTO prefix_claims_v1 VALUES (?,?)", (token, attempt_id))
            connection.execute("UPDATE prefix_attempts_v1 SET sealed=?,unit_id=? WHERE attempt_id=?",
                               (raw.decode(), unit.unit_id, attempt_id))
            self._state(connection)
        return raw

    def seal_fixture(self, trial_id, attempt_id, unit, source_identities, receipt_sha256):
        wire.require(self._plan.mode == "fixture-only-v1", "fixture API cannot seal a native observation")
        wire.identities(source_identities)
        wire.digest(receipt_sha256)
        with self._transaction(write=False) as connection:
            trial = self._trial(self._state(connection)[0], trial_id)
            contract = trial["contract"]
        return self._seal(trial_id, attempt_id, {
            "unit": wire.unit_wire(contract, unit), "identities": [list(item) for item in source_identities],
            "binding": {"kind": "fixture-only-v1", "receipt_sha256": receipt_sha256},
        })

    def seal_native(self, trial_id, attempt_id, bindings):
        wire.require(self._plan.mode == "native-owned-batch-v1", "native owner/profile required")
        with self._transaction(write=False) as connection:
            trials, attempts = self._state(connection)
            trial = self._trial(trials, trial_id)
            wire.require(attempt_id in attempts and attempts[attempt_id]["trial_id"] == trial_id,
                         "native result needs a prepared intent")
            ordinal = attempts[attempt_id]["intent"].ordinal
            wire.require(type(bindings) is tuple and len(bindings) == ordinal, "complete native archive prefix required")
            for index in range(ordinal - 1):
                previous = attempts[trial["attempts"][index]]
                archived = wire.decoded(previous["sealed"])["binding"]["archive"]
                wire.require(asdict(bindings[index]) == archived, "prior archive prefix changed")
        result = native.read_prefix(trial["contract"], bindings, reader=self._reader,
                                    reader_pins=native.ReaderPins(self._plan.chain_reader_pins))
        observation = result.observations[-1]
        value = {
            "unit": wire.unit_wire(trial["contract"], observation.unit),
            "identities": [list(item) for item in observation.source_identities],
            "binding": {"kind": "native-owned-batch-v1", "archive": asdict(bindings[-1]),
                        "components": native.json.loads(observation.components_json),
                        "batch_costs": native.json.loads(observation.batch_costs_json),
                        "declared_source_pair": native.json.loads(observation.declared_source_pair_json),
                        "native_schema": result.schema, "cost_scope": result.cost_scope,
                        "native_authority": {name: getattr(result, name) for name in _NATIVE_AUTHORITY}},
        }
        return self._seal(trial_id, attempt_id, value)

    def finish(self, trial_id, attempt_id):
        with self._transaction(write=False) as connection:
            trials, attempts = self._state(connection)
            trial = self._trial(trials, trial_id)
            wire.require(attempt_id in attempts and attempts[attempt_id]["trial_id"] == trial_id,
                         "prepared attempt required")
            attempt = attempts[attempt_id]
            if attempt["receipt"] is not None:
                return attempt["receipt"]
            wire.require(trial["state"] == "SEALED", "only an original sealed outcome can finish")
        receipt = self._receipt(trial, attempt_id, attempt["intent"], attempt["sealed"], attempt["unit"])
        with self._transaction(write=True) as connection:
            current_trials, current_attempts = self._state(connection)
            current = current_attempts[attempt_id]
            if current["receipt"] is not None:
                wire.require(current["receipt"] == receipt, "concurrent receipt differs")
                return current["receipt"]
            now = current_trials[trial_id]
            wire.require(now["state"] == "SEALED" and now["head"] == trial["head"]
                         and current["sealed"] == attempt["sealed"], "stale finish refused")
            changed = connection.execute("UPDATE prefix_attempts_v1 SET receipt=? WHERE attempt_id=? AND receipt IS NULL",
                                         (receipt.decode(), attempt_id)).rowcount
            wire.require(changed == 1, "finish did not advance exactly once")
            self._state(connection)
        return receipt

    def _terminal(self, trial_id, kind, reason, evidence_sha256):
        wire.label(reason)
        wire.digest(evidence_sha256)
        terminal = {"kind": kind, "reason": reason, "evidence_sha256": evidence_sha256}
        raw = wire.canonical(terminal, wire.MAX_FAILURE).decode()
        with self._transaction(write=True) as connection:
            trial = self._trial(self._state(connection)[0], trial_id)
            if trial["terminal"] is not None:
                wire.require(trial["terminal"] == terminal, "terminal retry conflicts")
                return
            allowed = trial["state"] in ("PENDING", "SEALED") if kind == "FAILED" else trial["state"] == "READY"
            wire.require(allowed, "terminal transition conflicts with current prefix")
            connection.execute("UPDATE prefix_trials_v1 SET terminal=? WHERE trial_id=?", (raw, trial_id))
            self._state(connection)

    def close_failed(self, trial_id, reason, evidence_sha256):
        self._terminal(trial_id, "FAILED", reason, evidence_sha256)

    def stop(self, trial_id, reason, evidence_sha256):
        self._terminal(trial_id, "STOPPED", reason, evidence_sha256)

    def read_current(self, trial_id):
        with self._transaction(write=False) as connection:
            trial = self._trial(self._state(connection)[0], trial_id)
            count = len(trial["units"])
            pending = trial["attempts"][-1] if len(trial["attempts"]) > count else None
            return wire.PrefixReadback(
                trial_id, trial["state"], count, trial["head"], pending, trial["receipt"],
                sequential.replay(trial["contract"], tuple(trial["units"])),
                trial["state"] in ("READY", "COMPLETE", "CLOSED_STOPPED"),
            )

    def read_attempt(self, trial_id, attempt_id):
        with self._transaction(write=False) as connection:
            trials, attempts = self._state(connection)
            self._trial(trials, trial_id)
            wire.require(attempt_id in attempts and attempts[attempt_id]["trial_id"] == trial_id,
                         "original attempt required")
            row = attempts[attempt_id]
            return wire.canonical({
                "intent": wire.decoded(row["intent_bytes"], wire.MAX_INTENT),
                "sealed": None if row["sealed"] is None else wire.decoded(row["sealed"], wire.MAX_UNIT),
                "original_receipt": None if row["receipt"] is None else wire.decoded(row["receipt"], wire.MAX_RECEIPT),
            }, wire.MAX_INTENT + wire.MAX_UNIT + wire.MAX_RECEIPT)
