"""Replay the one transferred prefix namespace; no second allocator or evaluator."""
from hashlib import sha256

import direct_pair_codec as wire
import evaluator_prefix as legacy
import prefix_codec as old
import risk_budget_ledger as risk
import sequential_utility as sequential

_ADDED = (
    ("table", "direct_execution_v1",
     "CREATE TABLE direct_execution_v1 (attempt_id TEXT PRIMARY KEY, request BLOB NOT NULL, "
     "claim TEXT, original BLOB, report BLOB, failure TEXT, postlude BLOB)"),
    ("table", "direct_owner_v1",
     "CREATE TABLE direct_owner_v1 (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)"),
)
SCHEMA = tuple(sorted((*legacy._SCHEMA, *_ADDED), key=lambda row: row[1]))


def registration(owner, contract, stream, allocation):
    wire.require(type(stream) is old.Stream, "actual frozen stream required")
    for value in (stream.stream_id, stream.source_owner_id):
        wire.label(value)
    wire.digest(stream.protocol_sha256)
    sequential.replay(contract, ())
    wire.require(contract.unit_kind == "disjoint-batch"
                 and contract.parent_sha256 != contract.candidate_sha256,
                 "direct evaluation needs a distinct whole-batch pair")
    wire.require(allocation.trial_id == contract.trial_id
                 and allocation.plan_binding == owner._risk_binding
                 and allocation.contract_sha256 == risk.contract_digest(contract)
                 and allocation.alpha == contract.alpha, "actual risk reservation differs")
    return wire.canonical({
        "mode": "direct-paired-v1", "contract": old.contract_wire(contract),
        "stream": {"stream_id": stream.stream_id, "protocol_sha256": stream.protocol_sha256,
                   "source_owner_id": stream.source_owner_id},
        "allocation": {"plan_binding": allocation.plan_binding, "ordinal": allocation.ordinal,
                       "trial_id": allocation.trial_id, "contract_sha256": allocation.contract_sha256,
                       "alpha": old.fraction_wire(allocation.alpha)},
    }, wire.MAX_REQUEST)


def claim_payload(owner, trial, intent, request):
    return wire.canonical({
        "schema": "hepta-direct-pair-execution-claim-v1",
        "owner_sha256": sha256(owner._payload).hexdigest(),
        "registration_sha256": trial["registration_sha256"],
        "attempt_id": intent.attempt_id, "call_id": intent.call_id,
        "intent_sha256": sha256(wire.canonical(wire.intent_wire(intent), wire.MAX_REQUEST)).hexdigest(),
        "request_sha256": sha256(request).hexdigest(),
    }, wire.MAX_REQUEST)


def sealed_value(contract, intent, original, report):
    report_value = wire.decoded(report, wire.MAX_REPORT)
    wire.require(wire.canonical(report_value, wire.MAX_REPORT) == report,
                 "original verifier report must be canonical")
    unit, identities, costs = wire.scoped_unit(contract, intent, report_value, sha256(original).hexdigest())
    raw = wire.canonical({
        "schema": "hepta-direct-pair-seal-v1", "unit": old.unit_wire(contract, unit),
        "identities": [list(row) for row in identities],
        "cost_receipt_sha256": list(costs), "original_sha256": sha256(original).hexdigest(),
        "report_sha256": sha256(report).hexdigest(),
    }, wire.MAX_REPORT)
    return raw, unit, identities, costs


def receipt(trial, intent, sealed, unit):
    diagnostic = sequential.replay(trial["contract"], tuple((*trial["units"], unit)))
    return wire.canonical({
        "schema": "hepta-direct-pair-prefix-receipt-v1",
        "registration_sha256": trial["registration_sha256"],
        "attempt_id": intent.attempt_id, "ordinal": intent.ordinal,
        "previous_prefix_sha256": trial["head"], "sealed_sha256": sha256(sealed).hexdigest(),
        "diagnostic": old.diagnostic_wire(diagnostic),
        **{name: False for name in wire.FALSE_FLAGS},
    }, wire.MAX_RECEIPT)


def _blob(value, maximum, label, *, optional=True):
    if value is None and optional:
        return
    wire.require(type(value) is bytes and 0 < len(value) <= maximum, "bounded original " + label)


def _failure(value):
    if value is None:
        return
    row = wire.decoded(value.encode(), old.MAX_FAILURE)
    wire.require(type(row) is dict and set(row) == {"phase", "reason", "evidence_sha256"},
                 "closed original failure required")
    wire.label(row["phase"])
    wire.require(type(row["reason"]) is str and 0 < len(row["reason"]) <= 2048,
                 "bounded retained failure")
    wire.digest(row["evidence_sha256"])


def _postlude(value, attempt_id, receipt):
    if value is None:
        return
    row = wire.decoded(value, wire.MAX_POSTLUDE)
    wire.require(type(row) is dict and set(row) == {
        "schema", "attempt_id", "completion_call_id", "pid", "entry", "last_phase", "phase_complete",
        "wall_ns", "current_process_cpu_ns", "cpu_scope", "end", "excludes", *wire.FALSE_FLAGS,
    }, "closed measured postlude required")
    wire.require(row["schema"] == "hepta-direct-pair-postlude-v1" and row["attempt_id"] == attempt_id
                 and type(row["pid"]) is int and row["pid"] > 0
                 and row["entry"] in ("original-response-received", "retained-original-recovery")
                 and type(row["phase_complete"]) is bool
                 and (not row["phase_complete"] or receipt is not None),
                 "actual postlude phase identity")
    wire.label(row["last_phase"])
    wire.label(row["completion_call_id"])
    wire.require(all(type(row[name]) is int and 0 <= row[name] < 2 ** 63
                     for name in ("wall_ns", "current_process_cpu_ns")), "measured postlude counters")
    wire.require(row["cpu_scope"] == "current-python-process-only-no-descendant-subtraction"
                 and row["end"] == "before-postlude-state-read-and-write"
                 and row["excludes"] == ["postlude-record-read-write", "other-process-cpu", "prior-lifecycle", "later-replays"]
                 and all(row[name] is False for name in wire.FALSE_FLAGS), "postlude scope or authority changed")


def state(owner, connection):
    schema = connection.execute("SELECT type,name,sql FROM sqlite_master "
                                "WHERE substr(name,1,7) != 'sqlite_' ORDER BY name").fetchall()
    wire.require(schema == list(SCHEMA), "changed direct/legacy namespace schema")
    wire.require(connection.execute("SELECT id,payload FROM prefix_owner_v1 LIMIT 2").fetchall()
                 == [(1, owner._legacy._payload.decode())], "original namespace owner changed")
    wire.require(connection.execute("SELECT id,payload FROM direct_owner_v1 LIMIT 2").fetchall()
                 == [(1, owner._payload.decode())], "direct owner or actual file identity changed")
    allocation_state = owner._risk.snapshot()
    wire.require(allocation_state.plan_binding == owner._risk_binding, "risk owner rebound")
    allocations = {row.trial_id: row for row in allocation_state.allocations}
    rows = connection.execute("SELECT trial_id,allocation_ordinal,registration,terminal "
                              "FROM prefix_trials_v1 ORDER BY allocation_ordinal LIMIT ?",
                              (owner._plan.maximum_trials + 1,)).fetchall()
    wire.require(len(rows) <= owner._plan.maximum_trials, "direct trial bound exceeded")
    trials, used = {}, len(owner._payload) + len(owner._legacy._payload)
    for trial_id, ordinal, raw, terminal in rows:
        parsed = wire.decoded(raw.encode(), wire.MAX_REQUEST)
        wire.require(type(parsed) is dict and set(parsed) == {"mode", "contract", "stream", "allocation"}
                     and parsed["mode"] == "direct-paired-v1", "closed direct registration")
        contract = old.contract_read(parsed["contract"])
        wire.require(contract.trial_id == trial_id and trial_id in allocations
                     and allocations[trial_id].ordinal == ordinal, "missing or changed risk reservation")
        actual = registration(owner, contract, old.Stream(**parsed["stream"]), allocations[trial_id])
        wire.require(actual == raw.encode(), "retained direct registration changed")
        terminal_value = wire.decoded(terminal.encode(), old.MAX_FAILURE)
        if terminal_value is not None:
            wire.require(type(terminal_value) is dict and set(terminal_value) == {
                "kind", "reason", "evidence_sha256"} and terminal_value["kind"] in ("FAILED", "STOPPED"),
                "closed terminal state")
            wire.label(terminal_value["reason"])
            wire.digest(terminal_value["evidence_sha256"])
        digest = sha256(actual).hexdigest()
        trials[trial_id] = {
            "contract": contract, "registration": actual, "registration_sha256": digest,
            "terminal": terminal_value, "head": digest, "units": [], "attempts": [], "receipt": None,
        }
        used += len(actual) + len(terminal)
    rows = connection.execute("SELECT attempt_id,trial_id,ordinal,call_id,intent,sealed,receipt,unit_id "
                              "FROM prefix_attempts_v1 ORDER BY trial_id,ordinal LIMIT ?",
                              (owner._plan.maximum_attempts + 1,)).fetchall()
    wire.require(len(rows) <= owner._plan.maximum_attempts, "direct attempt bound exceeded")
    execution_rows = connection.execute("SELECT attempt_id,request,claim,original,report,failure,postlude "
                                        "FROM direct_execution_v1 ORDER BY attempt_id LIMIT ?",
                                        (owner._plan.maximum_attempts + 1,)).fetchall()
    wire.require(len(execution_rows) == len(rows), "missing, extra or orphan execution record")
    executions = {row[0]: row[1:] for row in execution_rows}
    attempts, claims, units, calls = {}, {}, set(), set()
    for attempt_id, trial_id, ordinal, call_id, raw, sealed_text, receipt_text, unit_id in rows:
        wire.require(trial_id in trials and attempt_id in executions, "orphan direct attempt")
        trial = trials[trial_id]
        intent = wire.intent_read(wire.decoded(raw.encode(), wire.MAX_REQUEST))
        wire.require(intent.attempt_id == attempt_id and intent.call_id == call_id
                     and intent.ordinal == ordinal == len(trial["units"]) + 1
                     and len(trial["attempts"]) == len(trial["units"])
                     and intent.previous_prefix_sha256 == trial["head"]
                     and ordinal <= trial["contract"].maximum_units,
                     "complete direct prefix or identity differs")
        wire.require(call_id not in calls and attempt_id not in attempts, "duplicate call/attempt")
        calls.add(call_id)
        request, claim, original, report, failure, postlude = executions[attempt_id]
        _blob(request, wire.MAX_REQUEST, "request", optional=False)
        wire.require(sha256(request).hexdigest() == intent.request_sha256, "original request changed")
        _blob(original, wire.MAX_ORIGINAL, "provider result")
        _blob(report, wire.MAX_REPORT, "verifier report")
        _blob(postlude, wire.MAX_POSTLUDE, "postlude")
        _postlude(postlude, attempt_id, receipt_text)
        _failure(failure)
        if claim is None:
            wire.require(original is None and report is None and failure is None and postlude is None,
                         "unclaimed attempt has execution output")
        else:
            wire.require(claim.encode() == claim_payload(owner, trial, intent, request),
                         "execution claim changed")
        if report is not None:
            wire.require(original is not None, "report without original")
            parsed_report = wire.decoded(report, wire.MAX_REPORT)
            wire.require(type(parsed_report) is dict
                         and parsed_report.get("host_binding_sha256") == owner._plan.host_binding_sha256,
                         "actual configured host binding changed")
        sealed = None if sealed_text is None else sealed_text.encode()
        result = None if receipt_text is None else receipt_text.encode()
        unit = None
        tokens = (*old.identities(intent.source_identities, preclaim=True), *wire.call_tokens(intent))
        if sealed is None:
            wire.require(result is None and unit_id is None, "unsealed direct output")
        else:
            wire.require(claim is not None and original is not None and report is not None and failure is None,
                         "sealed direct observation lacks original successful verification")
            expected, unit, identities, cost_ids = sealed_value(trial["contract"], intent, original, report)
            wire.require(sealed == expected and unit.unit_id == unit_id and unit_id not in units,
                         "original seal or unit identity changed")
            units.add(unit_id)
            tokens = (*old.identities(identities), *wire.call_tokens(intent), *wire.cost_tokens(cost_ids))
            if result is not None:
                wire.require(result == receipt(trial, intent, sealed, unit),
                             "original complete-prefix diagnostic changed")
                trial["units"].append(unit)
                trial["head"], trial["receipt"] = sha256(result).hexdigest(), result
        for token in tokens:
            wire.require(token not in claims, "source/call/outcome/cost reused in the namespace")
            claims[token] = attempt_id
        attempts[attempt_id] = {
            "trial_id": trial_id, "intent": intent, "intent_bytes": raw.encode(), "request": request,
            "claim": claim, "original": original, "report": report, "failure": failure,
            "postlude": postlude, "sealed": sealed, "unit": unit, "receipt": result,
        }
        trial["attempts"].append(attempt_id)
        used += wire.ATTEMPT_RESERVE
    actual_claims = connection.execute("SELECT token,attempt_id FROM prefix_claims_v1 ORDER BY token LIMIT ?",
                                      (owner._plan.maximum_attempts * 1024 + 1,)).fetchall()
    wire.require(actual_claims == sorted(claims.items()), "missing/orphan/changed permanent claim")
    wire.require(used <= owner._plan.payload_budget, "joint original-result budget exhausted")
    for trial in trials.values():
        pending = len(trial["attempts"]) > len(trial["units"])
        terminal = trial["terminal"]
        if terminal is not None:
            wire.require((terminal["kind"] == "FAILED") == pending, "terminal conflicts with retained prefix")
            trial["state"] = "CLOSED_" + terminal["kind"]
        elif pending:
            attempt = attempts[trial["attempts"][-1]]
            trial["state"] = (
                "SEALED" if attempt["sealed"] else "ORIGINAL_STORED" if attempt["original"] is not None
                else "EXECUTION_CLAIMED" if attempt["claim"] is not None else "PREPARED")
        else:
            trial["state"] = "COMPLETE" if len(trial["units"]) == trial["contract"].maximum_units else "READY"
    return trials, attempts
