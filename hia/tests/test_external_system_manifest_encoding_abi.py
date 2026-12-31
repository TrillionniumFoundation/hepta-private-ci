#!/usr/bin/env python3
"""Compare real HIA manifest encoding with the complete original proposal owner."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import threading
import time
import unittest

if sys.flags.optimize:
    raise RuntimeError("HIA qualification requires enabled Python assertions")

import external_system_manifest_encoding_cases as cases
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
TOOL = ROOT / "tools/hepta-engineering-control"
MODULE = "external_system_manifest_encoding"
ORIGINAL_SHA256 = "db8c740910b62f52469d6fe903d3a04ac30bd97932f045a7288b9247cbb33975"
ORIGINAL_TEST_SHA256 = "6ac80c6dea065f48b7e24fddbe498734b829b3c68cd9f4636d299a71b5edfacc"
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def capture(path, report, expected=None, size=None):
    path = path.resolve(strict=True)
    raw = path.read_bytes()
    identity = digest(raw)
    assert expected is None or identity == expected, str(path)
    assert size is None or len(raw) == size, str(path)
    previous = report["inputs"].setdefault(str(path), identity)
    assert previous == identity, "source capture cannot overwrite native admission"
    return raw


class Guard:
    def __init__(self, data):
        self.data = bytes(data)
        self.raw = ctypes.create_string_buffer(
            b"\xa5" * 33 + self.data + b"\xa5" * 49, 33 + len(self.data) + 49
        )
        self.pointer = ctypes.cast(ctypes.byref(self.raw, 33), ctypes.c_void_p)
        self.before = self.raw.raw

    def verify(self, expected):
        assert self.raw.raw == self.before[:33] + expected + self.before[33 + len(self.data):]


class Probe:
    def __init__(self, library, symbol, stream):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.stream, self.lock, self.counts = stream, threading.Lock(), Counter()

    def call(self, raw, expected, label, capacity=None, code=None, workspace=b""):
        wanted = len(expected) if code is None else code
        capacity = len(expected) + 17 if capacity is None else capacity
        source, output, work = Guard(raw), Guard(b"\x6d" * capacity), Guard(workspace)
        record = {"label": label, "source_bytes": len(raw), "source_sha256": digest(raw),
                  "capacity": capacity, "workspace_bytes": len(workspace),
                  "expected_code": wanted, "passed": False}
        try:
            actual = self.function(source.pointer, len(raw), output.pointer, capacity,
                                   work.pointer, len(workspace))
            body = output.raw.raw[33:33 + capacity]
            record.update(code=actual, complete_output_sha256=digest(body))
            assert actual == wanted, record
            source.verify(raw)
            work.verify(workspace)
            output.verify(output.data if expected is None
                          else expected + output.data[len(expected):])
            record["passed"] = True
            return body[:len(expected)] if expected is not None else None
        except BaseException as error:
            record["error"] = f"{type(error).__name__}: {error}"
            record["actual_full_output_hex"] = output.raw.raw.hex()
            raise
        finally:
            with self.lock:
                self.stream.write(json.dumps(record, sort_keys=True) + "\n")
                self.counts[label.split("/")[0]] += 1

    def encoder(self, value, label, wire):
        oracle = cases.Expected(value)

        def invoke(raw):
            expected = oracle.step(raw)
            return self.call(raw, expected, f"{label}/{len(oracle.plan)}")
        actual = wire.encode_manifest(value, invoke)
        assert actual == cases.dumps(value).encode("ascii")
        assert oracle.phase == 2
        return actual, oracle.plan


def replace_word(raw, offset, value):
    changed = bytearray(raw)
    struct.pack_into("<Q", changed, offset, value)
    return bytes(changed)


def malformed_packets(plan, projection_plan):
    begin, first_feed, finish = plan[0][0], plan[1][0], plan[-1][0]
    for length in (0, 1, 8, 16, 31):
        yield f"header-short-{length}", begin[:length]
    for offset, value in ((0, 0), (0, 2), (8, 3), (16, 2), (24, 11)):
        yield f"begin-word-{offset}-{value}", replace_word(begin, offset, value)
    yield "begin-extra", begin + b"x"
    yield "begin-truncated", begin[:-1]
    yield "begin-empty-key", replace_word(begin, 32, 0)
    yield "begin-oversized-key", replace_word(begin, 32, 25)
    wrong = bytearray(begin)
    wrong[48] = 120
    yield "begin-unknown-key", bytes(wrong)
    for offset, value in ((24, 1), (16, 4097), (32, 2), (40, 1),
                          (48, 2), (56, 11), (64, 12), (72, cases.U64),
                          (80, 1), (88, 1), (96 + 8, struct.unpack_from("<Q", first_feed, 96)[0])):
        yield f"feed-word-{offset}-{value}", replace_word(first_feed, offset, value)
    yield "feed-zero-progress", replace_word(first_feed[:288], 16, 0)
    yield "feed-truncated", first_feed[:-1]
    yield "feed-extra", first_feed + b"x"
    for value in (0x110000, 0xFFFFFFFF):
        wrong = bytearray(first_feed)
        struct.pack_into("<I", wrong, 288, value)
        yield f"feed-invalid-codepoint-{value}", bytes(wrong)
    yield "finish-before-feed", struct.pack("<4Q", 1, 2, 0, 0) + plan[0][1][64:320]
    yield "finish-repeated", struct.pack("<4Q", 1, 2, 0, 0) + plan[-1][1][64:320]
    yield "finish-extra", finish + b"x"
    yield "finish-argument", replace_word(finish, 16, 1)
    projected_feed = projection_plan[1][0]
    yield "projection-unused-row", replace_word(projected_feed, 32 + 64 + 11 * 8, 0)
    yield "projection-unused-length", replace_word(projected_feed, 32 + 160 + 11 * 8, 1)


def capacity_and_rejection(probe, plan, projection_plan):
    for label, raw in malformed_packets(plan, projection_plan):
        for capacity in (0, 319, 640, 65_536):
            probe.call(raw, None, f"invalid/{label}/{capacity}", capacity, INVALID)
    for index, (raw, expected) in enumerate(plan):
        for capacity in range(len(expected)):
            probe.call(raw, None, f"short/{index}/{capacity}", capacity, SHORT)
        for capacity in (len(expected), len(expected) + 1, len(expected) + 37):
            probe.call(raw, expected, f"tail/{index}/{capacity}", capacity)
        for size in (1, 8, 33):
            probe.call(raw, expected, f"workspace-ignored/{index}/{size}",
                       len(expected) + 17, workspace=b"W" * size)


def public_owner_checks(directory, probe_rows, answers, options, candidate, report, work):
    """Observe the real admitted public route; faults follow actual native calls."""
    from unittest.mock import patch
    from assimilation.contracts import proposal
    from assimilation.contracts import _manifest_native as backend
    original_invoke = backend._Library.invoke
    calls, attempts, begins, fault_manifest, injected = 0, 0, 0, None, False
    transcript = work / "public-native-owner.jsonl"
    faults, passed = [], False
    try:
        with transcript.open("x") as stream:
            def observed(library, raw):
                nonlocal calls, attempts, begins, injected
                operation = struct.unpack_from("<Q", raw, 8)[0]
                if operation == 0:
                    begins += 1
                attempts += 1
                record = {"attempt": attempts, "operation": operation,
                          "input_sha256": digest(raw), "native_return_observed": False,
                          "fault_injected_after_native": False}
                try:
                    result = original_invoke(library, raw)
                    calls += 1
                    record.update(call=calls, reply_sha256=digest(result),
                                  native_return_observed=True)
                    if fault_manifest == begins and operation == 1 and not injected:
                        result = replace_word(result, 0, 2)
                        record["fault_injected_after_native"] = True
                        injected = True
                    return result
                except BaseException as error:
                    record["error"] = f"{type(error).__name__}: {error}"
                    raise
                finally:
                    stream.write(json.dumps(record, sort_keys=True) + "\n")

            with patch.object(backend._Library, "invoke", observed):
                for (label, value, kwargs), expected in zip(probe_rows, answers):
                    actual = cases.answer(
                        lambda candidate, **kw: proposal.build_assimilation_proposal_native(
                            candidate, native_package=directory, **kw
                        ), value, kwargs,
                    )
                    assert actual == expected, {"public_case": label,
                                                "expected": expected, "actual": actual}
                for target in (1, 2):
                    begins, fault_manifest, injected = 0, target, False
                    before = calls
                    actual = cases.answer(
                        lambda candidate, **kw: proposal.build_assimilation_proposal_native(
                            candidate, native_package=directory, **kw
                        ), candidate, options,
                    )
                    assert actual == {"status": "exception", "type": "ProposalError",
                                      "message": "native_manifest_boundary"}
                    assert injected and begins == target and calls > before
                    faults.append({"manifest": target, "actual_native_calls": calls - before,
                                   "fault": "protocol version corrupted after actual guarded native return",
                                   "returned_partial_proposal": False})
        passed = True
    finally:
        report["public_native_calls"] = calls
        report["public_native_invoke_attempts"] = attempts
        report["public_native_cases"] = len(answers) if passed else None
        report["public_boundary_faults"] = faults
        if transcript.exists():
            report["public_native_transcript_sha256"] = digest(transcript.read_bytes())
        report["production_exact_artifact_selection_qualified"] = passed
        report["public_native_success_qualified"] = passed


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True, exist_ok=False)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    admitted = (directory / (MODULE + ".so"), directory / ("libcodex_hia_" + MODULE + ".so"),
                HERE.parent / (MODULE + ".hepta"))
    for path in admitted:
        key = str(path.resolve(strict=True))
        if key not in report["inputs"]:
            raise RuntimeError("manifest input absent from native admission: " + str(path))
        capture(path, report, report["inputs"][key])
    contract_path = HERE.parent / (MODULE + ".buffer_contract.json")
    contract = json.loads(capture(contract_path, report))
    for binding in contract["current_sources"]:
        capture(ROOT / binding["path"], report, binding["sha256"], binding["bytes"])
    selection = json.loads(capture(HERE.parent / (MODULE + ".selection.json"), report))
    if selection.get("status") != "selected-exact-native-artifacts":
        raise RuntimeError("the production manifest artifact selector remains pending")
    original_path = HERE.parent / "fixtures" / MODULE / "proposal_original.py"
    capture(original_path, report, ORIGINAL_SHA256, 11914)
    capture(TOOL / "test_assimilation_contracts.py", report, ORIGINAL_TEST_SHA256, 2205)
    capture(Path(__file__), report)
    capture(HERE / "external_system_manifest_encoding_cases.py", report)
    sys.path.insert(0, str(TOOL))
    from assimilation.contracts import proposal
    from assimilation.contracts import _manifest_wire as wire
    import test_assimilation_contracts
    import test_assimilation_discovery
    import test_assimilation_manifest_native

    original = cases.original_module(original_path)
    test_log = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_assimilation_contracts)
    result = unittest.TextTestRunner(stream=test_log, verbosity=2).run(suite)
    (work / "original-two-tests.stderr").write_text(test_log.getvalue())
    assert result.wasSuccessful() and result.testsRun == 2 and not result.skipped
    report["original_tests"] = {"run": result.testsRun, "failures": 0, "errors": 0, "skipped": 0}
    host_log = io.StringIO()
    host_suite = unittest.defaultTestLoader.loadTestsFromModule(test_assimilation_manifest_native)
    host_result = unittest.TextTestRunner(stream=host_log, verbosity=2).run(host_suite)
    (work / "host-boundary-tests.stderr").write_text(host_log.getvalue())
    assert host_result.wasSuccessful() and host_result.testsRun == 13 and not host_result.skipped
    report["host_boundary_tests"] = {
        "run": host_result.testsRun, "failures": 0, "errors": 0, "skipped": 0,
        "empty_native_cli_cases": 4,
    }
    fixture = test_assimilation_discovery.DiscoveryTests()
    fixture.setUp()
    try:
        candidate = fixture.run_discovery()
        options = {
            "system_id": "3" * 32, "proposal_id": "4" * 32,
            "objective_digest": "5" * 64, "owner_identity": "fixture-owner",
            "observed_at": "1970-01-01T00:00:00.000009Z",
            "evidence": {name: name.encode() for name in original.EVIDENCE_FIELDS},
        }
        inputs = list(cases.proposal_cases(candidate, options))
        answers = [cases.answer(original.build_assimilation_proposal, value, kwargs)
                   for _, value, kwargs in inputs]
        original_output = work / "complete-original-proposals.jsonl"
        original_output.write_text("".join(json.dumps({"case": row[0], **answer}) + "\n"
                                           for row, answer in zip(inputs, answers)))
        report["original_cases"] = len(answers)
        report["original_complete_output_sha256"] = digest(original_output.read_bytes())
        report["native_symbols"] = []
        raw_cases = list(cases.manifest_cases())
        for filename, symbol in ((MODULE + ".so", "f0"),
                                 ("libcodex_hia_" + MODULE + ".so", "codex_hia_" + MODULE)):
            transcript = work / (symbol + ".jsonl")
            item = {"filename": filename, "symbol": symbol, "transcript": str(transcript)}
            report["native_symbols"].append(item)
            probe = None
            try:
                with transcript.open("x") as stream:
                    probe = Probe(directory / filename, symbol, stream)
                    for (label, value, kwargs), expected in zip(inputs, answers):
                        def encode(manifest, label=label):
                            return probe.encoder(manifest, "proposal/" + label, wire)[0]

                        def owner(candidate, **kwargs):
                            return proposal._build_assimilation_proposal(
                                candidate, **kwargs, _encode_manifest=encode
                            )
                        actual = cases.answer(owner, value, kwargs)
                        assert actual == expected, {"case": label, "expected": expected, "actual": actual}
                    plans = []
                    for label, value in raw_cases:
                        _, plan = probe.encoder(value, label, wire)
                        plans.append(plan)
                    sample = next(plan for (label, _), plan in zip(raw_cases, plans)
                                  if label == "manifest-0-1")
                    projection = next(plan for (label, _), plan in zip(raw_cases, plans)
                                      if label == "manifest-1-1")
                    capacity_and_rejection(probe, sample, projection)

                    def concurrent(index):
                        label, value = raw_cases[index % len(raw_cases)]
                        probe.encoder(value, f"concurrent/{index}/{label}", wire)
                    with ThreadPoolExecutor(max_workers=8) as pool:
                        list(pool.map(concurrent, range(64)))
            finally:
                item["counts"] = dict(probe.counts) if probe is not None else {}
                if transcript.exists():
                    item["transcript_bytes"] = transcript.stat().st_size
                    item["transcript_sha256"] = digest(transcript.read_bytes())
        public_owner_checks(directory, inputs, answers, options, candidate, report, work)
        report["actual_proposal_body_executed"] = True
        report["original_fixture_and_owner_types_used"] = True
        report["native_calls"] = (sum(sum(item["counts"].values()) for item in report["native_symbols"])
                                  + report["public_native_calls"])
        report["passed"] = True
    finally:
        fixture.tearDown()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    assert not args.report.exists(), "reports are immutable"
    report = {"schema": "codex.hia.external-system-manifest-encoding-abi.v1",
              "passed": False, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_manifest_validation_complete": False,
              "production_exact_artifact_selection_qualified": False,
              "public_native_success_qualified": False,
              "proof_limit": "Both admitted native symbols execute the actual proposal body and exact original Python oracle. The public native route independently admits its pinned artifacts. Fault injections modify replies only after real guarded native returns; they are not spontaneous kernel failures."}
    started = time.monotonic()
    try:
        run(args, report)
    except BaseException as error:
        report["passed"] = False
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        report["native_calls"] = (sum(sum(item.get("counts", {}).values())
                                     for item in report.get("native_symbols", []))
                                  + report.get("public_native_calls", 0))
        report["elapsed_seconds"] = time.monotonic() - started
        report["inputs_unchanged"] = bool(report.get("inputs")) and recheck_inputs(report)
        if not report["inputs_unchanged"]:
            report["passed"] = False
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        if not report["inputs_unchanged"] and sys.exc_info()[0] is None:
            raise RuntimeError("manifest inputs changed before gate completion")
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}))


if __name__ == "__main__":
    main()
