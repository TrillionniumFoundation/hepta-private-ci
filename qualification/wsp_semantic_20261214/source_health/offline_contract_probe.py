"""Exercise exact pinned pure parser / health / admission definitions offline.

Only the selected AST definitions are executed. The collector, native client,
service wrapper, broker, and file-writing code are never imported or invoked.
Calendar availability is a declared synthetic input, never market authority.
"""
from __future__ import annotations
import argparse
import ast
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import os
from pathlib import Path

PINS = {
    "shadow_source.py": "d129a9520bbd9779e51d1174668e9dc949aa4ee4f48cd2e724c926596c3621c6",
    "feed_health.py": "32d9f7d9908128a928fac7cfa613d48e50c8fc8ad9a58ee338a208a1bfdc7392",
    "resident_resource_guard.py": "ea7975279de41cbdbfe796844f0637322283437581d56b278a255deca4d797c5",
}
SELECT = {
    "shadow_source.py": ("strict", "valid_quote", "_native_error_reason",
                         "native_quote_diagnostic", "parse_native_quote_reply"),
    "feed_health.py": ("CaptureHealth", "feed_status"),
    "resident_resource_guard.py": ("assess_resources", "assess", "preflight_source_health_hold"),
}


class EvidenceError(ValueError):
    pass


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_pure(root):
    ns = dict(Decimal=Decimal, InvalidOperation=InvalidOperation, json=json,
              hashlib=hashlib, math=math, Path=Path, datetime=datetime,
              timezone=timezone, os=os, EvidenceError=EvidenceError,
              SCHEMA="heptatrader.laya-feed-data-health.v1", STALE_PROGRESS_MS=15000,
              GIB=1024**3,
              SOURCE_RULE={"input_probes": 24, "minimum_usable": 20,
                           "maximum_missing": 4, "source_ttl_ms": 5000,
                           "endpoint_tolerance_ms": 5000, "path_gap_max_ms": 30000},
              RESOURCE_RULE={"profile": "ROLE_MEMORY_PSI_V2",
                             "min_available_bytes": 8*1024**3,
                             "registration_min_available_bytes": 2*1024**3,
                             "swap_free_policy": "DIAGNOSTIC_ONLY",
                             "max_full_psi_avg10": 1., "max_full_psi_avg60": .1},
              session_clock=lambda _: {"calendar_regular_session_open": True,
                                       "synthetic_calendar_only": True})
    extracted = {}
    for filename, wanted in SELECT.items():
        raw = (root / filename).read_bytes()
        assert sha(raw) == PINS[filename], (filename, "source changed")
        tree = ast.parse(raw, filename=filename)
        nodes = [node for node in tree.body
                 if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in wanted]
        assert set(node.name for node in nodes) == set(wanted)
        # Assignment constants are checked against the pinned source AST, not
        # trusted simply because the test's explicit fixture has the same name.
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if name in ("SCHEMA", "STALE_PROGRESS_MS", "GIB", "SOURCE_RULE", "RESOURCE_RULE"):
                    value = eval(compile(ast.Expression(node.value), filename, "eval"), ns)
                    if filename != "shadow_source.py":
                        assert ns[name] == value, (filename, name)
        extracted[filename] = {
            "sha256": sha(raw),
            "definitions": {node.name: [node.lineno, node.end_lineno] for node in nodes},
        }
        exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, "exec"), ns)
    return ns, extracted


def run(source_root, observed_status):
    ns, extracted = load_pure(source_root)
    tests = []

    def require(name, condition, detail=None):
        assert condition, (name, detail)
        tests.append({"name": name, "passed": True, **({"detail": detail} if detail is not None else {})})

    def rejected(name, reason, fn):
        try:
            fn()
        except ValueError as error:
            require(name, str(error) == reason, {"reason": str(error)})
        else:
            raise AssertionError((name, "unexpected acceptance"))

    now = 1797261300000
    quote = {"instrument": "EUR.USD", "source": "IB", "authoritative": True,
             "stale": False, "bid": "1.0000", "ask": "1.0001",
             "observed_at_ms": now - 100, "stale_after_ms": now + 4900,
             "subscription_id": "synthetic-offline", "subscription_state": "active"}
    pack = lambda q: json.dumps({"status": "ok", "payload": q})
    parse = ns["parse_native_quote_reply"]
    diag = ns["native_quote_diagnostic"](4, "", "SOCKET_CONNECT_FAILED\n")
    require("observed_exit4_stderr_fingerprint", diag["stderr_text_sha256"] ==
            "24e3dd7eaa4e1a1261ecb380ff2f334f68d082855a28dd9948f8858176d6edda",
            {k: diag[k] for k in ("exit_code", "reason_code", "reason_origin", "stdout_chars", "stderr_chars")})
    rejected("observed_exit4_empty_stdout_preserves_socket_reason", "SOCKET_CONNECT_FAILED",
             lambda: parse(4, "", now, "EUR.USD", stderr="SOCKET_CONNECT_FAILED\n"))
    rejected("quote_shaped_stdout_cannot_override_failure_exit", "SOCKET_CONNECT_FAILED",
             lambda: parse(4, pack(quote), now, "EUR.USD", stderr="SOCKET_CONNECT_FAILED\n"))
    rejected("zero_exit_without_json_is_not_quote", "QUOTE_TOOL_JSON_INVALID",
             lambda: parse(0, "", now, "EUR.USD"))
    require("synthetic_fresh_authoritative_quote_accepted", parse(0, pack(quote), now, "EUR.USD") == quote)
    for name, patch, reason in [
        ("expiry_equality_rejected", {"stale_after_ms": now}, "QUOTE_STALE_OR_FUTURE"),
        ("future_observation_rejected", {"observed_at_ms": now+1}, "QUOTE_STALE_OR_FUTURE"),
        ("5000ms_old_quote_rejected", {"observed_at_ms": now-5000}, "QUOTE_STALE_OR_FUTURE"),
        ("inactive_subscription_rejected", {"subscription_state": "inactive"}, "QUOTE_SUBSCRIPTION_NOT_ACTIVE"),
        ("non_authoritative_rejected", {"authoritative": False}, "QUOTE_AUTHORITY"),
        ("wrong_source_rejected", {"source": "SYNTHETIC"}, "QUOTE_AUTHORITY"),
        ("wrong_instrument_rejected", {"instrument": "BTC.USD"}, "QUOTE_AUTHORITY"),
        ("stale_flag_rejected", {"stale": True}, "QUOTE_AUTHORITY"),
        ("crossed_prices_rejected", {"ask": "0.9"}, "QUOTE_NUMERIC"),
        ("boolean_price_rejected", {"bid": True}, "QUOTE_NUMERIC"),
        ("nonfinite_price_rejected", {"bid": "NaN"}, "QUOTE_NUMERIC"),
    ]:
        rejected(name, reason, lambda patch=patch: parse(0, pack({**quote, **patch}), now, "EUR.USD"))
    rejected("duplicate_status_json_rejected", "QUOTE_TOOL_JSON_INVALID",
             lambda: parse(0, '{"status":"ok","status":"ok"}', now, "EUR.USD"))
    rejected("zero_exit_error_envelope_preserves_reason", "EXECUTION_EVENT_SERVICE_NOT_READY",
             lambda: parse(0, '{"status":"error","reason_code":"EXECUTION_EVENT_SERVICE_NOT_READY"}', now, "EUR.USD"))

    health = ns["CaptureHealth"](Path("synthetic/segment/quotes.jsonl"), "1"*64, now-1000)
    health.observe("FAILURE", {"reason": "SOCKET_CONNECT_FAILED"}, now)
    progress = health.snapshot(now)
    status = ns["feed_status"](progress, None, False, now)
    require("current_process_progress_does_not_establish_quote", status["data_state"] == "CAPTURE_UNAVAILABLE" and not status["quote_fresh_now"])
    require("calendar_open_does_not_establish_quote", status["calendar"]["calendar_regular_session_open"] and status["data_ready_from_calendar"] is False)
    old = {"observed_at_ms": now-10000, "received_at_ms": now-9999, "stale_after_ms": now-5000}
    old_status = ns["feed_status"](progress, old, False, now)
    require("fresh_heartbeat_cannot_refresh_historical_quote", old_status["quote_age_ms"] == 10000 and old_status["quote_fresh_now"] is False)
    stale_progress = ns["feed_status"](progress, None, False, now+15001)
    require("stale_progress_is_explicit", stale_progress["data_state"] == "PROGRESS_STALE")
    health.observe("QUOTE", quote, now)
    live = ns["feed_status"](health.snapshot(now), None, False, now)
    require("actual_synthetic_quote_event_changes_health", live["data_state"] == "QUOTE_CAPTURE_OBSERVED" and live["quote_fresh_now"])
    expired = ns["feed_status"](health.snapshot(now), None, False, now+4900)
    require("quote_expiry_not_bypassed_by_recent_progress", expired["data_state"] == "QUOTE_CAPTURE_EXPIRED" and not expired["quote_fresh_now"])

    memory = {"MemAvailable": 16*1024**3, "MemTotal": 32*1024**3, "SwapFree": 0, "SwapTotal": 0}
    pressure = {"avg10": 0., "avg60": 0.}
    ready = {"schema": "heptatrader.quote-readiness-status.v1", "period_sha256": "2"*64,
             "at_ms": now, "latest_source_quote_ms": now-100, "usable": 24, "unusable": 0,
             "state": "READY_FOR_REVIEW_NOT_AUTHORIZATION", "rule": dict(ns["SOURCE_RULE"])}
    assess = lambda source: ns["assess"](memory, pressure, source, now, "2"*64, False)
    require("synthetic_resources_and_fresh_source_satisfy_original_gate", assess(ready)["admit_new_worker"])
    for name, patch, reason in [
        ("old_quote_blocks_even_with_current_status", {"latest_source_quote_ms": now-5001}, "LATEST_SOURCE_QUOTE_NOT_FRESH"),
        ("old_status_blocks_even_with_fresh_quote", {"at_ms": now-120001}, "SOURCE_STATUS_STALE_OR_FUTURE"),
        ("insufficient_probe_coverage_blocks", {"usable": 19, "unusable": 5}, "SOURCE_CONTINUITY_NOT_READY"),
        ("hold_state_blocks", {"state": "HOLD_NEW_FUSION_WINDOW"}, "SOURCE_CONTINUITY_NOT_READY"),
        ("changed_period_blocks", {"period_sha256": "3"*64}, "SOURCE_PERIOD_OR_SCHEMA_UNBOUND"),
    ]:
        report = assess({**ready, **patch})
        require(name, not report["admit_new_worker"] and reason in report["reasons"], report["reasons"])

    raw = observed_status.read_bytes()
    observed = json.loads(raw)
    at = observed["at_ms"]
    report = ns["assess"](memory, pressure, observed, at, observed["period_sha256"], False)
    require("observed_source_denied_even_with_ample_memory", not report["admit_new_worker"] and
            "LATEST_SOURCE_QUOTE_NOT_FRESH" in report["reasons"] and "SOURCE_CONTINUITY_NOT_READY" in report["reasons"], report["reasons"])
    preflight = ns["preflight_source_health_hold"](observed)
    require("observed_hold_does_not_grant_live_proof", preflight["fresh_original_live_source_proven"] is False
            and preflight["broker_queries_sent"] == 0 and preflight["orders_sent"] == 0)
    return {"schema": "hepta.wsp.source-offline-contract-probe.v1", "passed": True,
            "tests": tests, "test_count": len(tests), "source_definitions": extracted,
            "observed_source_status_sha256": sha(raw),
            "scope": "Pinned pure functions and actual recorded failure/status plus explicitly synthetic quotes. No service or broker recovery performed.",
            "network_requests": 0, "native_calls": 0, "production_writes": 0,
            "calendar_is_synthetic_and_not_authority": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--observed-status", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.source_root, args.observed_status)
    raw = (json.dumps(result, indent=2, ensure_ascii=False)+"\n").encode()
    args.output.write_bytes(raw)
    print(json.dumps({"passed": result["passed"], "test_count": result["test_count"], "sha256": sha(raw)}))
