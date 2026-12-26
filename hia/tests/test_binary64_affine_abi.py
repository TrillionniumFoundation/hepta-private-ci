#!/usr/bin/env python3
"""Verify both canonical binary64 affine symbols against the exact original Rust fold."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from binary64_affine_cases import cases, malformed, wire
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID = 0xffffffff
CAPACITY = 0xfffffffd
NON_FINITE = 0xfffffffc
GROUPS = {
    "boundary-cross": 8192, "deterministic-full-bits": 4096,
    "ordered-affine": 512, "non-fma-witness": 1, "multiply-overflow": 1,
    "accumulation-overflow": 1, "negative-zero-affine": 1, "original-held-row": 48,
}
EXTRA_COUNTS = {"malformed": 38, "capacity": 12, "workspace-reuse": 32, "concurrent": 64}


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    previous = report["inputs"].get(str(path))
    assert previous is None or previous == row["sha256"], "input changed during the gate"
    report["inputs"][str(path)] = row["sha256"]
    return row


class Probe:
    def __init__(self, path, symbol):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    @staticmethod
    def workspace(length):
        return (ctypes.c_ubyte * (length + 64))(*([0x93] * (length + 64)))

    def call(self, label, frame, expected_status, expected_bits, output_len=8,
             workspace_len=2176, workspace=None):
        source = (ctypes.c_ubyte * (len(frame) + 64))(
            *([0xc7] * 32 + list(frame) + [0xc7] * 32))
        before = bytes(source)
        output = (ctypes.c_ubyte * (output_len + 64))(*([0xa5] * (output_len + 64)))
        work = self.workspace(workspace_len) if workspace is None else workspace
        assert len(work) == workspace_len + 64
        result = int(self.function(ctypes.byref(source, 32), len(frame),
                                   ctypes.byref(output, 32), output_len,
                                   ctypes.byref(work, 32), workspace_len))
        actual_output = bytes(output)
        actual_work = bytes(work)
        expected_payload = (struct.pack("<Q", expected_bits) + bytes([0xa5]) * (output_len - 8)
                            if expected_status == 8 else bytes([0xa5]) * output_len)
        valid = {
            "status": result == expected_status,
            "source_unchanged": bytes(source) == before,
            "output": actual_output[32:32 + output_len] == expected_payload,
            "output_guards": actual_output[:32] == bytes([0xa5]) * 32
                             and actual_output[32 + output_len:] == bytes([0xa5]) * 32,
            "workspace_guards": actual_work[:32] == bytes([0x93]) * 32
                                and actual_work[32 + workspace_len:] == bytes([0x93]) * 32,
        }
        limbs = []
        if workspace_len >= 2176:
            limbs = [struct.unpack_from("<Q", actual_work, 32 + offset)[0] for offset in (0, 1088)]
        return {
            "label": label, "input_hex": frame.hex(), "output_len": output_len,
            "workspace_len": workspace_len, "expected_status": expected_status,
            "status": result, "expected_bits": expected_bits,
            "output_hex": actual_output[32:32 + output_len].hex(),
            "workspace_sha256": hashlib.sha256(actual_work[32:32 + workspace_len]).hexdigest(),
            "workspace_limb_counts": limbs, "checks": valid, "passed": all(valid.values()),
        }


def original_answers(work, rustc, frames, authority, report):
    oracle = HERE / "binary64_affine_oracle.rs"
    raw = oracle.read_bytes()
    body = authority["original_predict"]["text"].encode()
    assert len(body) == authority["original_predict"]["bytes"]
    assert hashlib.sha256(body).hexdigest() == authority["original_predict"]["sha256"]
    assert raw.count(body) == 1, "complete exact original predict method was not retained"
    source = authority["source"]["text"].encode()
    assert len(source) == authority["source"]["bytes"]
    assert hashlib.sha256(source).hexdigest() == authority["source"]["sha256"]
    assert source.count(body) == 1
    report["original_function"] = {key: authority["original_predict"][key] for key in ("bytes", "sha256")}
    report["original_source_authority"] = {key: authority["source"][key]
                                           for key in ("path", "git_blob", "bytes", "sha256")}
    command([rustc, "--version", "--verbose"], work, "rustc-version", report)
    command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    input_path = work / "original-input.bin"
    with input_path.open("xb") as output:
        for _, frame in frames:
            output.write(struct.pack("<I", len(frame)))
            output.write(frame)
    report["original_input"] = track(report, input_path)
    answers = {}
    for profile, optimization, overflow in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / ("original-" + profile)
        command([rustc, "--edition=2024", "-C", "opt-level=" + optimization,
                 "-C", "overflow-checks=" + overflow, oracle, "-o", binary],
                work, "compile-" + profile, report)
        track(report, binary)
        output = command([binary], work, "reference-" + profile, report, stdin_path=input_path)
        answers[profile] = output.read_bytes()
        report.setdefault("original_outputs", {})[profile] = track(report, output)
        assert len(answers[profile]) == len(frames) * 16
    assert answers["checked"] == answers["optimized"], "original oracle depends on overflow/optimization profile"
    expected = list(struct.iter_unpack("<QQ", answers["checked"]))
    assert len(expected) == len(frames)
    assert all(status in (8, NON_FINITE) and (status == 8 or bits == 0) for status, bits in expected)
    report["original_profiles_equal"] = True
    report["original_rust_oracle_executed"] = True
    report["original_status_counts"] = dict(Counter(status for status, _ in expected))
    return expected


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    repo = HERE.parents[1]
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    lock = json.loads((hia / "toolchain.json").read_bytes())
    assert list(build["modules"]) == lock["modules"] and "binary64_affine" in build["modules"]
    assert len(build["modules"]) == len(set(build["modules"]))
    contract_path = hia / "binary64_affine.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.binary64-affine-buffer-contract.v1"
    assert contract["abi"] == "borrowed-buffers-u32-v1"
    assert contract["symbol"] == "codex_hia_binary64_affine"
    assert contract["hepta_revision"] == lock["revision"]
    assert contract["return_values"] == {
        "8": "finite binary64 result, eight little-endian bit-pattern bytes",
        "4294967292": "NonFinite",
        "4294967293": "insufficient output or workspace",
        "4294967295": "invalid length or opcode",
    }
    assert contract["workspace"]["minimum_bytes"] == 2176
    assert contract["raw_population"] == {
        "numeric": GROUPS, "extras_per_symbol": EXTRA_COUNTS,
        "symbols": ["f0", "codex_hia_binary64_affine"],
    }
    kernel = track(report, hia / "binary64_affine.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    required = {
        "hia/binary64_affine.hepta", "hia/toolchain.json", "hia/joint_module_roles.json",
        "hia/generate_binary64_affine.py", "hia/tests/test_binary64_affine_abi.py",
        "hia/tests/binary64_affine_cases.py", "hia/tests/binary64_affine_oracle.rs",
        "hia/tests/binary64_affine_original_source.json",
        "codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs",
        "codex-rs/hepta-neuron/src/hcsn_shadow_readout_native.rs",
        "codex-rs/hepta-neuron/tests/hcsn_shadow_readout.rs",
        "codex-rs/utils/hia-native/src/borrowed.rs",
        "codex-rs/utils/hia-native/src/binary64_affine.rs",
    }
    rows = contract["qualification_sources"]
    assert len(rows) == len({item["path"] for item in rows})
    assert required <= {item["path"] for item in rows}
    for item in rows:
        relative = Path(item["path"])
        assert not relative.is_absolute() and ".." not in relative.parts and ".git" not in relative.parts
        observed = track(report, repo / relative)
        assert (observed["bytes"], observed["sha256"]) == (item["bytes"], item["sha256"])
    for path in (contract_path, HERE / "automation_interval_math_oracle.py",
                 HERE / "test_network_host_abi.py", args.rustc):
        track(report, path)
    authority = json.loads((HERE / "binary64_affine_original_source.json").read_bytes())
    assert authority["schema"] == "codex.hia.binary64-affine-original-source.v1"
    assert authority["revision"] == "acd44322267bacebd2ca4b82e6097a455fbd18a3"
    assert (authority["source"]["bytes"], authority["source"]["sha256"], authority["source"]["git_blob"]) == (
        11766, "f580062ee509682709c399e2ccdf1b4219e2c55bbbe848a3f4c56677391e0ec6",
        "a7baf65fc51e0bf8e1920d0521c825bc3541e1a0")
    assert (authority["original_predict"]["bytes"], authority["original_predict"]["sha256"]) == (
        731, "bb7fa4eee2017c375301f802e701546d7f43bfe26b688dbfd416be733d218e38")
    assert (authority["original_test"]["bytes"], authority["original_test"]["sha256"]) == (
        9695, "36b4f6cfde19a93f5c4a3e28b8abb24a9e365e955ae06be3738ca00ee13d78c3")
    for row in [authority["original_test"], *authority["original_fixtures"]]:
        observed = track(report, repo / row["path"])
        assert (observed["bytes"], observed["sha256"]) == (row["bytes"], row["sha256"])
    assert len(authority["original_test"]["test_names"]) == 7 and authority["original_test"]["held_rows"] == 48
    report["original_consumer_tests_preserved"] = authority["original_test"]
    frames = cases(repo)
    groups = dict(Counter(label.split("/")[0] for label, _ in frames))
    assert groups == GROUPS and len(frames) == 12852
    report["original_cases"] = len(frames)
    report["case_groups"] = groups
    expected = original_answers(work, args.rustc, frames, authority, report)
    wanted = {label.split("/")[0]: pair for (label, _), pair in zip(frames, expected)
              if label.split("/")[0] in ("non-fma-witness", "multiply-overflow",
                                         "accumulation-overflow", "negative-zero-affine")}
    assert wanted == {"non-fma-witness": (8, 0), "multiply-overflow": (NON_FINITE, 0),
                      "accumulation-overflow": (NON_FINITE, 0), "negative-zero-affine": (8, 1 << 63)}
    report["native_symbols"] = []
    for filename, symbol in [("binary64_affine.so", "f0"),
                             ("libcodex_hia_binary64_affine.so", "codex_hia_binary64_affine")]:
        library = directory / filename
        track(report, library)
        probe = Probe(library, symbol)
        transcript = work / (symbol + ".jsonl")
        attempted, verified = Counter(), Counter()
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        max_limbs = 0
        with transcript.open("x", encoding="utf-8") as output:
            def record(row):
                nonlocal max_limbs
                group = row["label"].split("/")[0]
                attempted[group] += 1
                output.write(json.dumps(row, sort_keys=True) + "\n")
                if row["passed"]:
                    verified[group] += 1
                counts = [n for n in row["workspace_limb_counts"] if n <= 132]
                max_limbs = max(max_limbs, max(counts, default=0))
                assert row["passed"], row["label"]
            try:
                for (label, frame), (status, bits) in zip(frames, expected):
                    record(probe.call(label, frame, status, bits))
                assert max_limbs == 132, "maximum-exponent multiplication must exercise all 132 limbs"
                for label, frame, capacity, workspace, status in malformed():
                    record(probe.call("malformed/" + label, frame, status, 0, capacity, workspace))
                valid = wire(0, [0, 0])
                for capacity in (8, 9, 16, 31):
                    for workspace in (2176, 2177, 2304):
                        record(probe.call(f"capacity/{capacity}/{workspace}", valid, 8, 0, capacity, workspace))
                reusable = Probe.workspace(2176)
                for index in range(32):
                    chosen = (index * 317) % len(frames)
                    status, bits = expected[chosen]
                    record(probe.call(f"workspace-reuse/{index}", frames[chosen][1],
                                      status, bits, workspace=reusable))
                def concurrent(index):
                    chosen = (index * 71) % len(frames)
                    status, bits = expected[chosen]
                    return probe.call(f"concurrent/{index}", frames[chosen][1], status, bits)
                with ThreadPoolExecutor(max_workers=4) as pool:
                    concurrent_rows = list(pool.map(concurrent, range(64)))
                for row in concurrent_rows:
                    record(row)
            finally:
                output.flush()
                entry.update(attempted=dict(attempted), verified=dict(verified),
                             max_observed_limb_count=max_limbs, transcript=identity(transcript))
        assert dict(attempted) == dict(verified) == {**GROUPS, **EXTRA_COUNTS}
        assert sum(verified.values()) == 12998
    report["canonical_registered_module"] = "binary64_affine"
    report["current_module_ids"] = list(build["modules"])
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    report = {
        "schema": "codex.hia.binary64-affine-abi.v1", "passed": False, "inputs": {},
        "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
        "original_rust_oracle_executed": False, "whole_product_qualified": False,
        "product_runtime_qualification": False, "daemon_activation_qualified": False,
        "general_float_abi_qualified": False, "learning_quality_improved": False,
    }
    started, failure = time.monotonic(), None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(row["verified"].values()) for row in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(row["attempted"].values()) for row in report.get("native_symbols", []))
        try:
            report["inputs_unchanged"] = recheck_inputs(report)
            assert report["inputs_unchanged"], "raw qualification input changed"
        except BaseException as error:
            report.update(passed=False, input_recheck_error=f"{type(error).__name__}: {error}")
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    if failure is not None:
        raise failure
    print(json.dumps({"passed": report["passed"], "original_cases": report["original_cases"],
                      "native_calls": report["native_calls"]}, sort_keys=True))


if __name__ == "__main__":
    main()
