#!/usr/bin/env python3
"""Replay the pinned pure C++ catch-up function on captured private journal rows.

No network calls, broker clients, daemon startup, orders, state writes or holds.
The C++ translation unit is unmodified. Its three POD type declarations are
extracted verbatim from the pinned headers into an isolated fixture header.
Private fixture source and binary remain under --work; output contains no IDs.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


PINS = {
    "deployed_ib_paper_fx_cash_restart_catchup.cpp": "2c25816274a91aa33021b3b5a4d39cbd92aaa503",
    "ib_paper_fx_cash_restart_catchup.h": "48a60996a3c23ea6d2d94ace2b9ef12cc35b6464",
    "ib_paper_execution_runtime_config.h": "65cde2f92ba8f140a49c5691fbb48ae6a1bc7e61",
    "oms_journal.h": "8b6b11d8084d06f0009ed00f57844076d2ce8e67",
    "ib_economic_evidence.h": "ba617963b4e2eb1cf47bd38cc891320821d345d3",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned_text(path, git_blob):
    raw = path.read_bytes()
    actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if actual != git_blob:
        raise ValueError("SOURCE_BLOB_MISMATCH:" + path.name)
    return raw.decode()


def declaration(text, name):
    start = text.index("struct " + name)
    opening = text.index("{", start)
    depth = 1
    cursor = opening + 1
    while depth:
        if text[cursor] == "{":
            depth += 1
        elif text[cursor] == "}":
            depth -= 1
        cursor += 1
    if text[cursor] != ";":
        raise ValueError("STRUCT_BOUNDARY")
    return text[start:cursor + 1]


def cpp(value):
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=True)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return value.hex()
    return str(value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = {name: pinned_text(args.source / name, pin) for name, pin in PINS.items()}
    capture_raw = args.capture.read_bytes()
    captured = json.loads(capture_raw)
    journal = captured["journal"]
    if journal["selected_truncated"] or journal["selected_count"] != 3:
        raise ValueError("UNEXPECTED_CAPTURE_POPULATION")
    if journal["sha256"] != "1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80":
        raise ValueError("JOURNAL_PIN")
    checkpoint = base64.b64decode(captured["restart_checkpoint"]["raw_base64"], validate=True)
    if sha(checkpoint) != captured["restart_checkpoint"]["sha256"]:
        raise ValueError("CHECKPOINT_PIN")
    checkpoint_lines = checkpoint.decode().splitlines()
    if checkpoint_lines[0] != "HFXR1":
        raise ValueError("CHECKPOINT_SCHEMA")
    baselines = []
    for line in checkpoint_lines[1:]:
        if not line:
            continue
        fields = line.split("|")
        if len(fields) != 9 or "sha256:" + sha(line.rsplit("|", 1)[0].encode()) != fields[8]:
            raise ValueError("CHECKPOINT_RECORD_PROOF")
        baselines.append(dict(zip(
            ("account", "instrument", "currency", "baselineCashBalance", "observedCashBalance", "campaignExecutionDelta", "observedAtMs", "proof"),
            (fields[0], fields[1], fields[2], float(fields[3]), float(fields[4]), float(fields[5]), int(fields[6]), fields[7]),
        )))
    events = []
    for record in journal["selected_original_lines"]:
        raw = base64.b64decode(record["raw_base64"], validate=True)
        if len(raw) != record["bytes"] or sha(raw) != record["sha256"]:
            raise ValueError("JOURNAL_RECORD_PIN")
        events.append(json.loads(raw))
    if [event["event"] for event in events] != ["broker_order_accepted", "place_sent", "broker_order_status"]:
        raise ValueError("EVENT_POPULATION")
    if events[2]["status"] != "PreSubmitted" or journal["post_checkpoint_counts"].get("broker_execution", 0) != 0:
        raise ValueError("OUTCOME_POPULATION")
    env = captured["catchup_context_private"]["values"]
    context = {
        "toolSource": "agent.tool:" + env["HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID"],
        "brokerSource": "agent:" + env["HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID"],
        "account": env["HEPTA_IB_PAPER_ACCOUNT"],
        "executionDomain": "PAPER",
        "maxGrossPosition": float(env["HEPTA_IB_PAPER_MAX_GROSS_POSITION"]),
        "brokerClientId": int(env["HEPTA_IB_PAPER_CLIENT_ID"]),
    }
    fields = {
        "event": "eventType", "ts_ms": "tsMs", "order_id": "orderId", "client_req_id": "clientReqId",
        "instrument": "instrument", "side": "side", "qty": "qty", "price": "price", "status": "status",
        "reason": "reason", "source": "source", "trace_id": "traceId", "req_id": "reqId", "risk_code": "riskCode",
        "venue": "venue", "strategy": "strategy", "account": "account", "event_id": "eventId",
        "execution_domain": "executionDomain", "request_hash": "requestHash", "venue_correlation_id": "venueCorrelationId",
        "broker_callback_type": "brokerCallbackType", "broker_service_epoch": "brokerServiceEpoch",
        "broker_connection_epoch": "brokerConnectionEpoch", "broker_client_id": "brokerClientId",
        "broker_request_id": "brokerRequestId", "broker_error_code": "brokerErrorCode", "broker_message": "brokerMessage",
        "broker_advanced_order_reject_json": "brokerAdvancedOrderRejectJson", "broker_why_held": "brokerWhyHeld",
        "broker_execution_id": "brokerExecutionId", "broker_remaining_quantity": "brokerRemainingQuantity",
        "broker_market_cap_price": "brokerMarketCapPrice", "schema_version": "schemaVersion",
    }
    args.work.mkdir(parents=True, exist_ok=False)
    header = '#pragma once\n#include <cstdint>\n#include <string>\n#include <map>\n#include <vector>\n#include "ib_economic_evidence.h"\n'
    header += declaration(source["ib_paper_execution_runtime_config.h"], "IbPaperFxCashBaseline") + "\n"
    header += declaration(source["oms_journal.h"], "OmsJournalEvent") + "\n"
    header += declaration(source["ib_paper_fx_cash_restart_catchup.h"], "IbPaperFxCashRestartCatchUpContext") + "\n"
    header += "bool ApplyIbPaperFxCashRestartCatchUp" + source["ib_paper_fx_cash_restart_catchup.h"].split("bool ApplyIbPaperFxCashRestartCatchUp", 1)[1]
    (args.work / "ib_paper_fx_cash_restart_catchup.h").write_text(header)
    (args.work / "ib_economic_evidence.h").write_text(source["ib_economic_evidence.h"])
    (args.work / "catchup.cpp").write_text(source["deployed_ib_paper_fx_cash_restart_catchup.cpp"])
    code = ['#include "ib_paper_fx_cash_restart_catchup.h"', '#include <iostream>', 'int main() {', 'std::vector<OmsJournalEvent> events;', 'IbPaperFxCashRestartCatchUpContext context;', 'std::map<std::string, IbPaperFxCashBaseline> baselines;']
    for key, value in context.items():
        code.append("context." + key + "=" + cpp(value) + ";")
    for baseline in baselines:
        code.append("{ IbPaperFxCashBaseline b;")
        code.extend("b." + key + "=" + cpp(value) + ";" for key, value in baseline.items())
        code.extend(["baselines[b.instrument]=b;", "}"])
    for event in events:
        code.append("{ OmsJournalEvent e;")
        code.extend("e." + member + "=" + cpp(event[key]) + ";" for key, member in fields.items() if key in event)
        code.extend(["events.push_back(e);", "}"])
    code.extend([
        'const auto before=baselines;', 'std::string reason;',
        'const bool accepted=ApplyIbPaperFxCashRestartCatchUp(events,context,baselines,reason);',
        'bool unchanged=before.size()==baselines.size();',
        'for(const auto& item:before) { const auto it=baselines.find(item.first); unchanged=unchanged && it!=baselines.end(); if(it!=baselines.end()) unchanged=unchanged && item.second.baselineCashBalance==it->second.baselineCashBalance && item.second.observedCashBalance==it->second.observedCashBalance && item.second.campaignExecutionDelta==it->second.campaignExecutionDelta && item.second.observedAtMs==it->second.observedAtMs; }',
        'std::cout << "{\\"accepted\\":" << (accepted?"true":"false") << ",\\"reason\\":\\"" << reason << "\\",\\"baseline_unchanged\\":" << (unchanged?"true":"false") << "}" << std::endl;',
        'return (!accepted && reason=="IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID" && unchanged)?0:1;', '}'])
    harness = args.work / "fixture.cpp"
    harness.write_text("\n".join(code) + "\n")
    compiler = shutil.which("g++")
    if compiler is None:
        raise RuntimeError("GXX_REQUIRED")
    command = [compiler, "-std=c++17", "-O2", "-fno-fast-math", str(args.work / "catchup.cpp"), str(harness), "-o", str(args.work / "replay")]
    compiled = subprocess.run(command, capture_output=True, text=True, timeout=30)
    if compiled.returncode:
        raise RuntimeError("COMPILATION_FAILED:" + compiled.stderr[:4000])
    replayed = subprocess.run([str(args.work / "replay")], capture_output=True, text=True, timeout=5)
    native = json.loads(replayed.stdout)
    if replayed.returncode:
        raise RuntimeError("UNEXPECTED_NATIVE_REPLAY")
    result = {
        "schema": "hepta.wsp.source-cause.offline-catchup-replay.v1",
        "scope": "PURE_FUNCTION_REPLAY_OF_CAPTURED_ROWS_NO_PRODUCTION_RUNTIME",
        "source_commit": "9682ccade08f936c1ffe48952e3036d06244a684",
        "source_git_blobs": PINS,
        "capture_file_sha256": sha(capture_raw),
        "checkpoint_sha256": captured["restart_checkpoint"]["sha256"],
        "checkpoint_at_ms": captured["checkpoint_at_ms"],
        "journal_sha256": journal["sha256"],
        "journal_bytes": journal["bytes"],
        "journal_lines": journal["complete_lines"],
        "post_checkpoint_counts": journal["post_checkpoint_counts"],
        "input_record_pins": [{k: record[k] for k in ("line", "offset", "bytes", "sha256")} for record in journal["selected_original_lines"]],
        "native_result": native,
        "identified_branch": "ACCEPTED_SUBMISSION_WITHOUT_COMPLETE_EXECUTION_OR_PROVEN_ZERO_FILL_TERMINAL",
        "fixture_header_policy": "EXACT_STRUCT_DECLARATIONS_EXTRACTED_FROM_PINNED_HEADERS; ORIGINAL_FUNCTION_UNMODIFIED",
        "compile_flags": ["-std=c++17", "-O2", "-fno-fast-math"],
        "compiler": subprocess.run([compiler, "--version"], capture_output=True, text=True, timeout=5).stdout.splitlines()[0],
        "private_fixture_sha256": sha(harness.read_bytes()),
        "private_replay_binary_sha256": sha((args.work / "replay").read_bytes()),
        "production_state_modified": False,
        "broker_requests_sent": 0,
        "orders_submitted_or_cancelled": 0,
        "does_not_establish_current_order_or_fill_status": True,
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
