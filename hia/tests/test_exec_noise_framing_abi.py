#!/usr/bin/env python3
"""Repeat the 202 exact native ABI controls; original-Rust equivalence is a separate required gate."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import traceback

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_SOURCE = "5b6fd44e956b82bcf311f80222abf434b7a25114a9edbcc3b463c75fe7b25583"

def require(value, message):
    if not value:
        raise AssertionError(message)

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return {"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def exercise_controls(library, work, report):
    """Execute ABI controls only; these are not original Rust answers."""
    library = ctypes.CDLL(str(library))
    function = library.codex_hia_exec_noise_framing
    function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    function.restype = ctypes.c_uint64
    guard = bytes(range(1, 34))
    rows = []

    def reply(operation, status=0, consumed=0, descriptors=(), prefix=b''):
        data = bytearray(struct.pack('<6Q', 1, operation, status, consumed, len(descriptors), 0))
        data[40:40 + len(prefix)] = prefix
        for start, length in descriptors:
            data.extend(struct.pack('<2Q', start, length))
        return bytes(data)

    def call(label, source, workspace, capacity, returned, prefix):
        buffers = [bytearray(guard + body + guard)
                   for body in (source, b'\xa5' * capacity, workspace)]
        before = [bytes(body) for body in buffers]
        arrays = [(ctypes.c_ubyte * len(body)).from_buffer(body) for body in buffers]
        pointers = [ctypes.cast(ctypes.byref(body, len(guard)), ctypes.c_void_p) for body in arrays]
        actual = function(pointers[0], len(source), pointers[1], capacity, pointers[2], len(workspace))
        wanted = bytearray(before[1]); wanted[len(guard):len(guard) + len(prefix)] = prefix
        row = dict(label=label, actual=actual, expected=returned,
                   source_bytes=len(source), source_sha256=hashlib.sha256(source).hexdigest(),
                   control_hex=workspace.hex(), output_capacity=capacity,
                   expected_prefix_hex=prefix.hex(), actual_output_sha256=hashlib.sha256(buffers[1]).hexdigest(),
                   source_unchanged=buffers[0] == before[0], workspace_unchanged=buffers[2] == before[2])
        rows.append(row)
        require(actual == returned and buffers[0] == before[0]
                and buffers[1] == wanted and buffers[2] == before[2], 'ABI smoke mismatch: ' + repr(row))

    control = lambda operation, length: struct.pack('<4Q', 1, operation, length, 0)
    cases = [
        ('prefix-one', b'', control(0, 1), 80, 48, reply(0, prefix=b'\0\0\0\1')),
        ('prefix-maximum', b'', control(0, 67108864), 80, 48, reply(0, prefix=b'\4\0\0\0')),
        ('prefix-zero', b'', control(0, 0), 80, 48, reply(0, 1)),
        ('prefix-u64-max', b'', control(0, (1 << 64) - 1), 80, 48, reply(0, 1)),
        ('record-exact-limit', b'', control(1, 61440), 80, 48, reply(1)),
        ('record-over-limit', b'', control(1, 61441), 80, 48, reply(1, 2)),
        ('empty-buffer', b'', control(2, 0), 80, 48, reply(2)),
        ('short-prefix', b'\0\0\0', control(2, 3), 80, 48, reply(2)),
        ('incomplete-payload', b'\0\0\0\5ab', control(2, 6), 80, 48, reply(2)),
        ('one-message', b'\0\0\0\1Z', control(2, 5), 80, 64, reply(2, consumed=5, descriptors=((4, 1),))),
        ('bad-later-prefix', b'\0\0\0\1Z\0\0\0\0', control(2, 9), 80, 64,
         reply(2, 3, 5, ((4, 1),))),
        ('positive-batch-progress', b'\0\0\0\1A\0\0\0\1B', control(2, 10), 64, 64,
         reply(2, 5, 5, ((4, 1),))),
        ('prefix-rejected-before-payload', b'\xff\xff\xff\xff', control(2, 4), 80, 48, reply(2, 3)),
    ]
    large = struct.pack('>I', 1048577) + b'x' * 1048577
    cases.append(('opaque-payload-crosses-view', large[:1048576], control(2, len(large)),
                  80, 64, reply(2, consumed=len(large), descriptors=((4, 1048577),))))
    try:
        for case in cases:
            call(*case)
        for operation, raw, length, minimum in ((0, b'', 1, 48), (1, b'', 0, 48), (2, b'abc', 3, 64)):
            for capacity in range(minimum):
                call('short-output-no-write', raw, control(operation, length), capacity, 0xfffffffe, b'')
        for raw, workspace in ((b'', b''), (b'', bytes(31)),
                               (b'', struct.pack('<4Q', 0, 0, 1, 0)),
                               (b'', struct.pack('<4Q', 1, 3, 1, 0)),
                               (b'', struct.pack('<4Q', 1, 0, 1, 1)),
                               (b'x', control(0, 1)), (b'ab', control(2, 3))):
            for capacity in (0, 47, 64, 128):
                call('invalid-before-capacity-no-write', raw, workspace, capacity, 0xffffffff, b'')
    finally:
        report['native_calls'] = len(rows)
        save(work / 'abi-controls.original.json', dict(schema='hepta.exec-noise-framing.abi-smoke.v1',
             oracle='explicit ABI controls and boundary examples; original Rust differential not executed',
             actual_native_calls=len(rows), original_rust_calls=0, product_tests=0, rows=rows))
    return len(rows)


def verify(args, report):
    from test_network_host_abi import native_inputs, recheck_inputs
    source = ROOT / "hia/exec_noise_framing.hepta"
    contract_path = ROOT / "hia/exec_noise_framing.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.exec-noise-framing-buffer-contract.v1"
            and contract["source_sha256"] == digest(source) == EXPECTED_SOURCE
            and contract["source_bytes"] == source.stat().st_size == 9608
            and contract["entry_profile"] == "borrowed-buffers-u32-v1"
            and contract["symbol"] == "codex_hia_exec_noise_framing", "exact source/contract identity")
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    library = directory / "libcodex_hia_exec_noise_framing.so"
    require(str(library) in report["inputs"], "current full build did not admit Noise library")
    for path in (Path(__file__).resolve(), source, contract_path):
        report["inputs"][str(path)] = digest(path)
    before = dict(report["inputs"])
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    try:
        require(all(digest(path) == expected for path, expected in before.items()), "input changed before calls")
        count = exercise_controls(library, work, report)
        require(count == 202, "the complete original ABI control set was not executed")
        report["abi_controls_passed"] = True
    finally:
        report["inputs_unchanged"] = all(digest(path) == expected for path, expected in before.items())
        report["native_build_recheck"] = recheck_inputs(report)
    require(report["inputs_unchanged"] and report["native_build_recheck"], "input changed during calls")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents and not args.report.exists(), "fresh external report required")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema":"codex.hia.exec-noise-framing-abi-controls.v1", "passed":False,
              "abi_controls_passed":False, "native_calls":0, "original_rust_calls":0,
              "domain_equivalence_qualified":False, "whole_exec_server_migrated":False,
              "product_tests":0, "skipped":0, "retries":0,
              "scope":"The original 202 explicit ABI boundary/no-write controls only. "
                      "Full original Rust framing/state/error equivalence remains separate."}
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        save(args.report, report)
    print(json.dumps({key:report[key] for key in ("passed","native_calls","original_rust_calls")}))
    return 0 if report["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
