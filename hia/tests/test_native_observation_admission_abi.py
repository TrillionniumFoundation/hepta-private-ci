#!/usr/bin/env python3
"""Compare ordered bounded HIA windows with the complete original b585 Rust effect."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import threading
import time

from automation_interval_math_oracle import command, identity
from native_observation_admission_cases import (
    Case, FIXED_BYTES, MAX_OUTPUT, REPLY_EXTRA, WINDOW_BYTES,
    cases, malformed_sources, raw_supplements, window_boundary_cases,
)
from native_observation_admission_oracle import (
    MANIFEST, compile_originals, projected_record, read_records,
)
from test_automation_interval_math_abi import Guard
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
CODES = {0, 1, 2, 3, 4, 5, 6, 7, 256, 512, 768, 1024}


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report["inputs"][str(path)] = row["sha256"]
    return row


def word(raw, offset):
    return struct.unpack_from("<Q", raw, offset)[0]


def widths(source):
    offset = word(source, 9928)
    assert offset in (0, WINDOW_BYTES, 2 * WINDOW_BYTES)
    current = min(word(source, 208), MAX_OUTPUT)
    previous = min(word(source, 216), MAX_OUTPUT)
    cw = min(WINDOW_BYTES, max(current - offset, 0))
    pw = min(WINDOW_BYTES, max(previous - offset, 0))
    assert word(source, 9920) == int(offset != 0)
    assert word(source, 9936) == cw and word(source, 9944) == pw
    assert len(source) == FIXED_BYTES + cw + pw
    end = offset + max(cw, pw)
    assert offset == 0 or end > offset
    return offset, end, end == max(current, previous)


def reply(source, decision, state=2, next_offset=0):
    return (struct.pack("<6Q", 2, decision, len(source), state, next_offset, 0)
            + source + bytes(16))


class ByteStore:
    """One exact byte stream with hash-bound offsets; repeated guards are stored once."""
    def __init__(self, path):
        self.path = path
        self.file = path.open("xb")
        self.lock = threading.Lock()
        self.rows = {}

    def put_locked(self, raw):
        digest = hashlib.sha256(raw).hexdigest()
        key = (len(raw), digest)
        if key not in self.rows:
            self.rows[key] = {"offset": self.file.tell(), "bytes": len(raw), "sha256": digest}
            self.file.write(raw)
        return self.rows[key]

    def close(self):
        self.file.flush()
        self.file.close()


class Probe:
    def __init__(self, path, symbol, output, store):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.symbol, self.output, self.store = symbol, output, store
        self.counts, self.verified = Counter(), Counter()

    def invoke(self, raw, capacity, workspace, label):
        assert len(raw) <= MAX_OUTPUT and capacity <= MAX_OUTPUT and len(workspace) <= MAX_OUTPUT
        source, output, work = Guard(raw), Guard(bytes([0x6D]) * capacity), Guard(workspace)
        started = time.monotonic()
        code = self.function(source.pointer, len(raw), output.pointer, capacity,
                             work.pointer, len(workspace))
        elapsed = time.monotonic() - started
        with self.store.lock:
            record = {"symbol": self.symbol, "label": label,
                      "request_bytes": len(raw), "capacity": capacity, "workspace_bytes": len(workspace),
                      "actual_code": code, "elapsed_seconds": elapsed,
                      "guards": {"prefix_bytes": 33, "suffix_bytes": 49, "byte": 165},
                      "source_buffer": self.store.put_locked(bytes(source.raw)),
                      "output_buffer": self.store.put_locked(bytes(output.raw)),
                      "workspace_buffer": self.store.put_locked(bytes(work.raw))}
            self.store.file.flush()
            self.output.write(json.dumps(record, sort_keys=True) + "\n")
            self.output.flush()
            self.counts[label.split("/", 1)[0]] += 1
        source.verify(raw)
        work.verify(workspace)
        return code, output

    def verified_call(self, label):
        with self.store.lock:
            self.verified[label.split("/", 1)[0]] += 1

    def expect(self, raw, code, body, label, capacity, workspace=b""):
        actual, output = self.invoke(raw, capacity, workspace, label)
        assert actual == code, (label, actual, code)
        expected = output.data if body is None else body + output.data[len(body):]
        output.verify(expected)
        self.verified_call(label)

    def frame(self, source, label):
        required = len(source) + REPLY_EXTRA
        code, output = self.invoke(source, required, b"", label)
        assert code == required, (label, code, required)
        body = bytes(output.raw)[33:33 + required]
        decision, state, next_offset = word(body, 8), word(body, 24), word(body, 32)
        assert decision in CODES
        offset, end, complete = widths(source)
        if decision == 1024:
            assert state == 1 and not complete and next_offset == end
            assert end > offset and end in (WINDOW_BYTES, 2 * WINDOW_BYTES)
        else:
            assert state == 2 and next_offset == 0
            if decision in (0, 256, 512, 768):
                assert complete, "success preceded complete output coverage"
            if decision == 512:
                assert word(source, 136) == 0
            if decision == 768:
                assert word(source, 136) == 1
        output.verify(reply(source, decision, state, next_offset))
        self.verified_call(label)
        return decision, next_offset


def check_case(probe, labelled, expected, label, chain_output):
    case_name, case = labelled
    row, original = expected
    offset = 0
    offsets = []
    initial = case.source()
    while True:
        source = case.source(offset)
        assert source[:9920] == initial[:9920], "metadata changed within a sequence"
        offsets.append(offset)
        assert len(offsets) <= 3
        decision, next_offset = probe.frame(source, f"{label}/window-{offset}")
        if decision != 1024:
            break
        assert next_offset > offset
        offset = next_offset
    assert decision == row["decision"], (case_name, decision, row["decision"])
    actual_record = projected_record(case, decision)
    assert actual_record == original, (case_name, "full original record differs")
    if case_name.startswith("window-mismatch-"):
        position = int(case_name.rsplit("-", 1)[1])
        assert offsets == list(range(0, position + 1, WINDOW_BYTES))
    elif case_name.startswith(("window-equal-", "last-window-", "window-utf8-",
                               "window-current-")):
        length = max(min(len(case.current_output.encode("utf-8")), MAX_OUTPUT),
                     min(len(case.previous_output.encode("utf-8")), MAX_OUTPUT)
                     if case.previous_present else 0)
        assert offsets == list(range(0, max(1, length), WINDOW_BYTES))
    with probe.store.lock:
        result = {"label": label, "original_case": case_name, "offsets": offsets,
                  "decision": decision, "complete_record": probe.store.put_locked(actual_record),
                  "original_output_start": row["output_start"],
                  "original_output_bytes": row["output_bytes"],
                  "original_output_sha256": row["output_sha256"]}
        probe.store.file.flush()
        chain_output.write(json.dumps(result, sort_keys=True) + "\n")
        chain_output.flush()
    return offsets


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert "native_observation_admission" in build["modules"]
    contract_path = hia / "native_observation_admission.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.native-observation-admission-buffer-contract.v2"
    kernel = track(report, hia / "native_observation_admission.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["fixed_bytes"] == FIXED_BYTES
    assert contract["request"]["maximum_bytes"] == MAX_OUTPUT - REPLY_EXTRA
    assert contract["reply"]["maximum_bytes"] == MAX_OUTPUT
    assert contract["borrowed_buffer_capacity"] == MAX_OUTPUT
    assert json.loads((hia / "toolchain.json").read_bytes())["borrowed_buffer_capacity"] == MAX_OUTPUT
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "native_observation_admission_cases.py",
             HERE / "native_observation_admission_oracle.py", MANIFEST, contract_path,
             hia / "toolchain.json", HERE / "automation_interval_math_oracle.py",
             HERE / "test_automation_interval_math_abi.py", HERE / "automation_interval_math_cases.py",
             HERE / "test_network_host_abi.py"]
    paths += [hia.parent / row["path"] for row in manifest["blocks"].values()]
    paths += [hia.parent / manifest[key]["path"] for key in (
        "derived_helpers", "derived_types", "standalone_reference", "oracle_main", "commit_raw")]
    for path in paths:
        track(report, path)
    for row in contract["qualification_inputs"]:
        actual = track(report, hia.parent / row["path"])
        assert all(actual[key] == row[key] for key in ("bytes", "sha256"))
    base = cases()
    extra = window_boundary_cases()
    assert len(base) == 7186 and len(extra) == 20
    base_bytes = b"".join(case.original_input() for _, case in base)
    assert hashlib.sha256(base_bytes).hexdigest() == "f1bc44377bc8fe0c53a58fc69683b6018bd3047bc3b8947581189b9b31ef25a3"
    assert len({case.original_input() for _, case in base}) == len(base)
    labelled = base + extra
    input_path = work / "original-input.bin"
    input_rows = []
    with input_path.open("xb") as stream:
        for index, (label, case) in enumerate(labelled):
            raw = case.original_input()
            input_rows.append({"index": index, "label": label, "offset": stream.tell(),
                               "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            stream.write(raw)
    report["original_input"] = track(report, input_path)
    binaries = compile_originals(work, args.rustc, report)
    answers = {}
    for name, oracle in binaries.items():
        path = command([oracle], work, f"execute-{name}", report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
    assert answers["checked"] == answers["optimized"], "complete original streams differ"
    expected = read_records(answers["checked"], labelled)
    statuses = Counter(row["status"] for row, _ in expected)
    assert set(statuses) == set(range(8))
    with (work / "original-cases.json").open("x", encoding="utf-8") as stream:
        json.dump([dict(row, original_input=inp) for (row, _), inp in zip(expected, input_rows)],
                  stream, sort_keys=True, indent=2)
        stream.write("\n")
    report["original_case_inventory"] = track(report, work / "original-cases.json")
    valid_case = Case(current_output="")
    valid_frame = valid_case.source()
    required = FIXED_BYTES + REPLY_EXTRA
    assert len(valid_frame) == FIXED_BYTES
    valid_index = next(i for i, (_, value) in enumerate(labelled) if value == valid_case)
    assert expected[valid_index][0]["decision"] == 0
    valid_body = reply(valid_frame, 0)
    supplementary = raw_supplements()
    malformed = malformed_sources()
    assert len(supplementary) == 10 and len(malformed) == 62
    report.update(original_cases=len(labelled), original_base_cases=len(base),
                  window_boundary_cases=len(extra), original_status_counts=dict(statuses),
                  original_profiles_equal=True, original_full_records_checked=True, native_full_records_equal=False,
                  supplemental_numeric_cases=len(supplementary),
                  supplemental_scope="Full-width raw oversize lengths and ignored metadata, not allocated as original Rust strings.",
                  native_symbols=[], borrowed_buffer_capacity=MAX_OUTPUT,
                  capacity_sweep_source_bytes=FIXED_BYTES,
                  original_command_timeout_seconds=60,
                  whole_product_qualified=False, writer_qualification_by_this_gate=False)
    store = ByteStore(work / "native-buffers.bin")
    try:
        for filename, symbol in [("native_observation_admission.so", "f0"),
                                 ("libcodex_hia_native_observation_admission.so",
                                  "codex_hia_native_observation_admission")]:
            library = directory / filename
            track(report, library)
            transcript = work / f"{symbol}.jsonl"
            chains = work / f"{symbol}.chains.jsonl"
            entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {},
                     "original_cases_verified": 0}
            report["native_symbols"].append(entry)
            with transcript.open("x", encoding="utf-8") as stream, chains.open("x", encoding="utf-8") as chain_output:
                probe = Probe(library, symbol, stream, store)
                try:
                    for index, (labelled_case, original) in enumerate(zip(labelled, expected)):
                        check_case(probe, labelled_case, original, f"oracle/{index}", chain_output)
                        entry["original_cases_verified"] += 1
                    for label, source, decision in supplementary:
                        probe.expect(source, len(source) + REPLY_EXTRA, reply(source, decision),
                                     f"numeric/{label}", capacity=len(source) + REPLY_EXTRA)

                    # Sweep every output capacity only on the minimum structural
                    # frame. Large frames get a few explicit boundary capacities.
                    for capacity in range(required):
                        probe.expect(valid_frame, SHORT, None, f"capacity/{capacity}", capacity)
                    for capacity in (required, required + 1, required + 17, required + 97):
                        probe.expect(valid_frame, required, valid_body, f"capacity/{capacity}", capacity)
                    for selected in ("window-equal-1048576", "window-current-full-previous-empty"):
                        case = next(value for label, value in extra if label == selected)
                        for offset in (0, WINDOW_BYTES, 2 * WINDOW_BYTES):
                            source = case.source(offset)
                            size = len(source) + REPLY_EXTRA
                            _, end, complete = widths(source)
                            body = reply(source, 0 if complete else 1024,
                                         2 if complete else 1, 0 if complete else end)
                            for capacity in (0, size - 1):
                                probe.expect(source, SHORT, None,
                                             f"large-capacity/{selected}-{offset}-{capacity}", capacity)
                            for capacity in sorted({size, min(MAX_OUTPUT, size + 17)}):
                                probe.expect(source, size, body,
                                             f"large-capacity/{selected}-{offset}-{capacity}", capacity)

                    truncated = [(f"short-source-{n}", valid_frame[:n])
                                 for n in (0, 1, 7, 8, 223, 224, 9919, 9920, FIXED_BYTES - 1)]
                    trailing = [(f"long-source-{n}", valid_frame + bytes(n)) for n in (1, 32, 97)]
                    for label, source in malformed + truncated + trailing:
                        for capacity in (0, required - 1, required, required + 97):
                            probe.expect(source, INVALID, None, f"malformed/{label}-{capacity}", capacity)
                    for length in (1, 8, 33):
                        for capacity in (0, required - 1, required, required + 97):
                            probe.expect(valid_frame, INVALID, None, f"workspace/{length}-{capacity}",
                                         capacity, workspace=b"W" * length)

                    def concurrent(index):
                        chosen = (index * 71) % len(labelled)
                        return check_case(probe, labelled[chosen], expected[chosen],
                                          f"concurrent/{index}", chain_output)

                    with ThreadPoolExecutor(max_workers=8) as pool:
                        list(pool.map(concurrent, range(256)))
                finally:
                    stream.flush()
                    chain_output.flush()
                    entry.update(attempted=dict(probe.counts), verified=dict(probe.verified),
                                 transcript=identity(transcript), chains=identity(chains))
            assert entry["attempted"] == entry["verified"]
            assert entry["original_cases_verified"] == len(labelled)
    finally:
        store.close()
        report["guarded_buffer_store"] = identity(store.path)
        report["guarded_buffer_store_unique_records"] = len(store.rows)
        report["guarded_buffer_storage"] = (
            "Each transcript binds exact source/output/workspace buffers by byte offset, size and SHA256 "
            "in native-buffers.bin. Prefix 33 and suffix 49 bytes remain outside every borrowed loan. "
            "Repeated identical buffers are stored once; original bytes are never replaced by hashes.")
    report["native_full_records_equal"] = True
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    report = {"schema": "codex.hia.native-observation-admission-abi.v2", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_product_qualified": False, "writer_qualification_by_this_gate": False,
              "semantic_reference": (
                  "Complete unchanged b585 apply_observation on full UTF-8 strings in checked/optimized Rust. "
                  "Both actual HIA entries execute ordered immutable windows, every loan <=1MiB. "
                  "Each final decision projects its explicit normalization action into the complete "
                  "original record/output serialization, compared byte-for-byte. Real writer/append/replay "
                  "qualification remains in the original Rust caller tests; this raw ABI gate claims none.")}
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(row["verified"].values()) for row in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(row["attempted"].values())
                                                for row in report.get("native_symbols", []))
        try:
            report["inputs_unchanged"] = recheck_inputs(report)
            assert report["inputs_unchanged"], "raw qualification input changed"
        except BaseException as error:
            report.update(passed=False, input_recheck_error=f"{type(error).__name__}: {error}")
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    if failure is not None:
        raise failure
    print(json.dumps({"passed": report["passed"], "original_cases": report["original_cases"],
                      "native_calls": report["native_calls"]}, sort_keys=True))


if __name__ == "__main__":
    main()
