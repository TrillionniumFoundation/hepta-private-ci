"""Qualify HIA ELF windows against real GNU ld, process limits and loader calls."""
import argparse
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys

from execute import CAPACITY, MAX_ARTIFACT, MAX_OBJECT, invoke, sha, unique

HERE = Path(__file__).resolve().parent
HIA = HERE.parents[1]
FLAGS = ["-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
         "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=gnu"]
MAGIC = int.from_bytes(b"HIAELF01", "little")
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE


def snapshot(hepta, receipt, expected):
    raw = receipt.read_bytes()
    assert sha(raw) == expected
    value = json.loads(raw, object_pairs_hook=unique)
    wanted = {
        "schema": "codex.hia.experimental-native-elf-shared-stream-kernel.v1",
        "status": "built", "revision": "ef784f65c50bcc3c72ffffbb715caadcf0f96b44",
        "compiler_sha256": "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a",
        "source_sha256": sha((HERE / "link_shared_stream.hepta").read_bytes()),
        "contract_sha256": sha((HERE / "contract.json").read_bytes()),
        "build_driver_sha256": sha((HERE / "build_kernel.py").read_bytes()),
        "compiler_fixed_point": True, "source_unchanged": True, "image_object_text_equal": True,
    }
    assert all(type(value.get(key)) is type(wanted_value) and value[key] == wanted_value
               for key, wanted_value in wanted.items())
    assert len(value["bootstrap_generations"]) == 3
    assert all(row["produced_sha256"] == wanted["compiler_sha256"] for row in value["bootstrap_generations"])
    image = receipt.parent / value["image_path"]
    obj = receipt.parent / value["object_path"]
    assert sha(image.read_bytes()) == value["image_sha256"]
    assert sha(obj.read_bytes()) == value["object_sha256"]
    assert sha(Path(value["compiler_path"]).read_bytes()) == wanted["compiler_sha256"]
    return value, image, obj


class RawCalls:
    def __init__(self, entry, output):
        self.entry, self.output, self.calls = entry, output, []
        (output / "calls").mkdir()

    def call(self, label, raw, expected, capacity=31, offset=0, total=0,
             status=None, workspace_size=None, controls=None, prefix_size=None):
        prefix_size = min(len(raw), CAPACITY) if prefix_size is None else prefix_size
        prefix, tail = raw[:prefix_size], raw[prefix_size:]
        workspace_size = 256 + len(tail) if workspace_size is None else workspace_size
        initial = bytearray(b"\xB6" * workspace_size)
        header = struct.pack("<QQQQQQQQ", MAGIC, len(raw), offset, total, 0, 0, 0, 0)
        initial[:min(64, workspace_size)] = header[:min(64, workspace_size)]
        if workspace_size > 256:
            amount = min(workspace_size - 256, len(tail))
            initial[256:256 + amount] = tail[:amount]
        for at, value in (controls or {}).items():
            assert at + 8 <= workspace_size
            struct.pack_into("<Q", initial, at, value)
        source_before = b"\x91" * 32 + prefix + b"\x92" * 32
        target_before = b"\xD3" * 32 + b"\xA5" * capacity + b"\xD4" * 32
        scratch_before = b"\xE7" * 32 + bytes(initial) + b"\xE8" * 32
        source = ctypes.create_string_buffer(source_before, len(source_before))
        target = ctypes.create_string_buffer(target_before, len(target_before))
        scratch = ctypes.create_string_buffer(scratch_before, len(scratch_before))
        directory = self.output / "calls" / str(len(self.calls)).zfill(4)
        directory.mkdir()
        (directory / "input.o").write_bytes(raw)
        row = {"label": label, "input_sha256": sha(raw), "input_bytes": len(raw),
               "prefix_bytes": len(prefix), "workspace_bytes": workspace_size, "capacity": capacity,
               "offset": offset, "expected_total": total, "status": "running"}
        self.calls.append(row)
        (self.output / "active-case.json").write_text(json.dumps(row, sort_keys=True) + "\n")
        returned = self.entry(ctypes.byref(source, 32), len(prefix), ctypes.byref(target, 32),
                              capacity, ctypes.byref(scratch, 32), workspace_size)
        row["returned"] = returned
        actual_workspace = scratch.raw[32:-32]
        assert source.raw == source_before, (label, "source or source guard")
        assert scratch.raw[:32] == b"\xE7" * 32 and scratch.raw[-32:] == b"\xE8" * 32, (label, "workspace guard")
        assert actual_workspace[:min(32, workspace_size)] == initial[:min(32, workspace_size)], (label, "request")
        assert actual_workspace[48:64] == initial[48:64], (label, "reserved request")
        assert actual_workspace[256:] == initial[256:], (label, "input tail")
        if status is not None:
            assert returned == status, (label, returned, status)
            assert target.raw == target_before, (label, "refusal wrote output")
        else:
            wanted = expected[offset:offset + capacity]
            assert returned == len(wanted), (label, returned, len(wanted))
            assert struct.unpack_from("<QQ", actual_workspace, 32) == (len(expected), len(wanted))
            assert target.raw == b"\xD3" * 32 + wanted + b"\xA5" * (capacity - len(wanted)) + b"\xD4" * 32, (label, "window bytes or guards")
        row.update(status="passed", output_sha256=sha(target.raw),
                   request_source_tail_guards_unchanged=True)
        (directory / "receipt.json").write_text(json.dumps(row, indent=2, sort_keys=True) + "\n")
        return target.raw[32:32 + returned] if status is None else None


def limited_raw(args, manifest):
    sys.path.insert(0, str(args.hepta_root))
    from hepta.hia_json_preflight_native import NativeHiaJsonImage
    sys.path.insert(0, str(HERE.parent / "native_elf_shared"))
    from validate_kernel import invalid_inputs, process_limits
    limits = process_limits()
    value, image, obj = snapshot(args.hepta_root, args.kernel_build, args.kernel_build_sha256)
    handle = NativeHiaJsonImage(image.read_bytes(), value["image_sha256"])
    entry = handle._entry
    entry.restype = ctypes.c_uint64
    output = args.output / "raw"
    output.mkdir()
    probe = RawCalls(entry, output)
    report = {"schema": "codex.hia.shared-stream-raw.v1", "status": "running",
              "limits": limits, "dumpable": 0, "kernel_build_sha256": args.kernel_build_sha256}
    try:
        examples = {}
        for row in manifest:
            raw, expected = (args.output / row["input"]).read_bytes(), (args.output / row["expected"]).read_bytes()
            assert sha(raw) == row["input_sha256"] and sha(expected) == row["output_sha256"]
            named = struct.unpack_from("<H", raw, 62)[0] == 5
            count = struct.unpack_from("<H", raw, 60)[0]
            examples.setdefault((named, count), (raw, expected))
            if row.get("boundary"):
                for offset in sorted({0, min(len(expected), 4095), min(len(expected), CAPACITY - 1),
                                      min(len(expected), CAPACITY), len(expected) - 1, len(expected)}):
                    probe.call(row["label"] + "-window-" + str(offset), raw, expected, 31, offset, len(expected))
                probe.call(row["label"] + "-end-empty", raw, expected, 0, len(expected), len(expected))
                probe.call(row["label"] + "-wrong-total", raw, expected, 31, 0, len(expected) + 1, INVALID)
                probe.call(row["label"] + "-offset-overflow", raw, expected, 31, (1 << 64) - 1, 0, INVALID)
        for profile, (raw, expected) in examples.items():
            for label, invalid in invalid_inputs(raw):
                probe.call("invalid-" + str(profile) + "-" + label, invalid, expected, status=INVALID)
            for capacity in (0, 1, 7, 8, 31, 4095, 4096):
                probe.call("capacity-" + str(profile) + "-" + str(capacity), raw, expected, capacity,
                           status=SHORT if capacity == 0 else None)
            for size in (0, 255):
                probe.call("short-workspace-" + str(profile) + "-" + str(size), raw, expected,
                           workspace_size=size, status=SHORT)
            for controls in ({0: 0}, {8: 0}, {8: 63}, {8: MAX_OBJECT + 1}, {24: (1 << 64) - 1}, {48: 1}, {56: 1}):
                probe.call("control-" + str(profile) + "-" + str(controls), raw, expected, controls=controls, status=INVALID)
        raw, expected = next(iter(examples.values()))
        probe.call("workspace-over-limit", raw, expected, workspace_size=CAPACITY + 1, status=INVALID)
        probe.call("output-over-limit", raw, expected, capacity=CAPACITY + 1, status=INVALID)
        probe.call("input-prefix-over-limit", b"\0" * (CAPACITY + 1), expected,
                   prefix_size=CAPACITY + 1, status=INVALID)
        probe.call("total-object-over-limit", b"\0" * (MAX_OBJECT + 1), expected, status=INVALID)
        for row in manifest:
            if row.get("boundary") and row["input_bytes"] > CAPACITY:
                raw, expected = (args.output / row["input"]).read_bytes(), (args.output / row["expected"]).read_bytes()
                probe.call("missing-tail-" + row["label"], raw, expected,
                           workspace_size=255 + len(raw) - CAPACITY, status=SHORT)
                break
        report.update(status="passed", native_calls=len(probe.calls), skipped=0)
    finally:
        report["calls"] = probe.calls
        (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "calls"}), flush=True)



def qualify(args):
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    for name in ("inputs", "whole", "linked"):
        (output / name).mkdir()
    value, image, obj = snapshot(args.hepta_root, args.kernel_build, args.kernel_build_sha256)
    summary_raw = (args.oracle / "summary.json").read_bytes()
    assert sha(summary_raw) == args.oracle_summary_sha256
    summary = json.loads(summary_raw, object_pairs_hook=unique)
    assert summary["status"] == "passed"
    original_raw = (args.oracle / "manifest.json").read_bytes()
    assert sha(original_raw) == summary["manifest_sha256"]
    original = json.loads(original_raw)
    lock = json.loads((HIA / "toolchain.json").read_bytes())
    assert sha((HIA / "toolchain.json").read_bytes()) == summary["lock_sha256"]
    assert {(row["module"], row["kind"]) for row in original} == {
        (name, kind) for name in lock["modules"] for kind in ("raw", "namespaced")}
    ld = Path(summary["tool"]["path"])
    assert sha(ld.read_bytes()) == summary["tool"]["sha256"]
    naming_path = HERE.parent / "native_elf_naming"
    sys.path.insert(0, str(naming_path))
    spec = importlib.util.spec_from_file_location("original_naming_input_fixtures", naming_path / "fixtures.py")
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    sys.path.insert(0, str(args.hepta_root))
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    manifest, operations, loads, oracles = [], [], [], []
    report = {"schema": "codex.hia.shared-stream-qualification.v1", "status": "running",
              "kernel_build_sha256": args.kernel_build_sha256,
              "source_sha256": sha((HERE / "link_shared_stream.hepta").read_bytes()),
              "observer_sha256": sha((HERE / "child.py").read_bytes()),
              "driver_sha256": sha((HERE / "execute.py").read_bytes()),
              "validator_sha256": sha(Path(__file__).read_bytes()),
              "original_oracle_summary_sha256": args.oracle_summary_sha256,
              "production_integrated": False, "whole_host_exit": False,
              "whole_operations": operations, "loader_checks": loads, "oracles": oracles}
    def save():
        (output / "validation.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")

    def add(label, raw, expected, symbol, *, boundary=False, zero=False, origin=None):
        directory = output / "inputs" / str(len(manifest)).zfill(4)
        directory.mkdir()
        (directory / "input.o").write_bytes(raw)
        (directory / "expected.so").write_bytes(expected)
        manifest.append({"label": label, "input": str((directory / "input.o").relative_to(output)),
                         "expected": str((directory / "expected.so").relative_to(output)),
                         "input_sha256": sha(raw), "output_sha256": sha(expected),
                         "input_bytes": len(raw), "output_bytes": len(expected),
                         "symbol": symbol, "boundary": boundary, "zero_fixture": zero, "origin": origin})
        result, actual = invoke(image, value["image_sha256"], directory / "input.o",
                                output / "whole" / str(len(operations)).zfill(4))
        assert actual == expected, (label, "whole operation differs from GNU ld")
        operations.append({"label": label, "result": result, "input_sha256": sha(raw),
                           "output_sha256": sha(actual), "output_bytes": len(actual)})
        assert inspect_owned_shared_elf(actual, (symbol,))["unresolved_imports"] == []
        library = output / "linked" / (str(len(loads)).zfill(4) + ".so")
        library.write_bytes(actual)
        handle = ctypes.CDLL(str(library), mode=os.RTLD_NOW | os.RTLD_LOCAL)
        function = getattr(handle, symbol)
        if zero:
            function.argtypes, function.restype = [], ctypes.c_uint64
            assert function() == 0, label
        loads.append({"label": label, "path": str(library.relative_to(output)),
                      "symbol": symbol, "sha256": sha(actual), "zero_fixture_called": zero})
        save()

    def oracle(label, raw, symbol, profile):
        directory = output / "gnu" / str(len(oracles)).zfill(4)
        directory.mkdir(parents=True)
        source = directory / "input.o"
        source.write_bytes(raw)
        commands = []
        if symbol is not None:
            named = directory / "named.o"
            command = ["/usr/bin/objcopy", *(["--remove-section=.rela.text"] if profile == 2 else []),
                       "--redefine-sym=f0=" + symbol, str(source), str(named)]
            result = subprocess.run(command, capture_output=True, timeout=60)
            commands.append({"argv": command, "returncode": result.returncode, "stderr_sha256": sha(result.stderr)})
            assert result.returncode == 0, result.stderr
            source, raw = named, named.read_bytes()
        library = directory / "expected.so"
        command = [str(ld), *FLAGS, str(source), "-o", str(library)]
        result = subprocess.run(command, capture_output=True, timeout=60)
        commands.append({"argv": command, "returncode": result.returncode, "stderr_sha256": sha(result.stderr)})
        assert result.returncode == 0, result.stderr
        expected = library.read_bytes()
        oracles.append({"label": label, "directory": str(directory.relative_to(output)),
                        "input_sha256": sha(raw), "output_sha256": sha(expected), "commands": commands})
        return raw, expected


    try:
        save()
        for row in original:
            raw = (args.oracle / row["directory"] / "input.o").read_bytes()
            expected = (args.oracle / row["directory"] / "expected.so").read_bytes()
            assert sha(raw) == row["input_sha256"] and sha(expected) == row["output_sha256"]
            symbol = "f0" if row["kind"] == "raw" else "codex_hia_" + row["module"]
            add("original-" + row["module"] + "-" + row["kind"], raw, expected, symbol,
                origin={"kind": "frozen-original", "row": row})
        if args.supplemental is not None:
            encoded = (args.supplemental / "manifest.json").read_bytes()
            assert sha(encoded) == args.supplemental_manifest_sha256
            supplementary = json.loads(encoded, object_pairs_hook=unique)
            for row in supplementary:
                raw = (args.supplemental / row["directory"] / "input.o").read_bytes()
                expected = (args.supplemental / row["directory"] / "expected.so").read_bytes()
                assert sha(raw) == row["input_sha256"] and sha(expected) == row["output_sha256"]
                symbol = "f0" if row["kind"] == "raw" else "codex_hia_" + row["module"]
                add("supplemental-" + row["module"] + "-" + row["kind"], raw, expected, symbol,
                    origin={"kind": "additional-86-objects-only", "row": row})
            report["supplemental_manifest_sha256"] = args.supplemental_manifest_sha256
        symbols = [None, "codex_hia_a", "codex_hia_0", "codex_hia__",
                   "codex_hia_" + "z" * 117, "codex_hia_" + "z" * 118,
                   "codex_hia_" + "z" * 239, "codex_hia_" + "z" * 245]
        for profile in (1, 2):
            maximum = CAPACITY - (576 if profile == 1 else 648)
            for length in (3, 4095, 4096, 4097, maximum):
                text = b"\x31\xc0" + b"\x90" * (length - 3) + b"\xc3"
                raw = fixtures.source_object(text, profile)
                if length == maximum:
                    assert len(raw) == CAPACITY
                for number, symbol in enumerate(symbols):
                    label = "boundary-" + str(profile) + "-" + str(length) + "-" + str(number)
                    admitted, expected = oracle(label, raw, symbol, profile)
                    add(label, admitted, expected, symbol or "f0", boundary=True, zero=True,
                        origin={"kind": "GNU-boundary-oracle", "profile": profile,
                                "text_bytes": length, "public_symbol_bytes": len(symbol or "f0")})
        raw, expected = oracle("stream-kernel-self-link", obj.read_bytes(), None, 1)
        add("stream-kernel-self-link", raw, expected, "f0",
            origin={"kind": "actual-HIA-kernel-object", "kernel_build_sha256": args.kernel_build_sha256})
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        command = [sys.executable, "-B", str(Path(__file__).resolve()),
                   "--hepta-root", str(args.hepta_root), "--kernel-build", str(args.kernel_build),
                   "--kernel-build-sha256", args.kernel_build_sha256, "--output", str(output), "--raw"]
        with (output / "raw.stdout").open("xb") as stdout, (output / "raw.stderr").open("xb") as stderr:
            result = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=20)
        report["raw_command"] = {"argv": command, "returncode": result.returncode, "wall_budget_seconds": 20,
                                 "stdout_sha256": sha((output / "raw.stdout").read_bytes()),
                                 "stderr_sha256": sha((output / "raw.stderr").read_bytes())}
        assert result.returncode == 0, (output / "raw.stderr").read_text()
        raw_report = json.loads((output / "raw" / "report.json").read_bytes(), object_pairs_hook=unique)
        assert raw_report["status"] == "passed" and raw_report["native_calls"] > 0 and raw_report["skipped"] == 0
        assert sha(ld.read_bytes()) == summary["tool"]["sha256"]
        snapshot(args.hepta_root, args.kernel_build, args.kernel_build_sha256)
        large = [row for row in operations if row["output_bytes"] > CAPACITY]
        tails = [row for row in manifest if row["input_bytes"] > CAPACITY]
        assert large and tails and all(row["result"]["chunks"] == 2 for row in large)
        assert any(row["origin"].get("public_symbol_bytes") == 249 and row["input_bytes"] > CAPACITY
                   for row in manifest if row.get("boundary"))
        report.update(status="passed", whole_invocations=len(operations),
                      whole_native_calls=sum(row["result"]["chunks"] for row in operations),
                      raw_native_calls=raw_report["native_calls"], dynamic_loads=len(loads),
                      zero_fixture_calls=sum(bool(row["zero_fixture_called"]) for row in loads),
                      multiwindow_operations=len(large), source_tail_operations=len(tails),
                      fresh_gnu_oracles=len(oracles), skipped=0,
                      source_unchanged=True, raw_report_sha256=sha((output / "raw" / "report.json").read_bytes()))
    except BaseException as error:
        report.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        save()
    print(json.dumps({key: value for key, value in report.items()
                      if key not in ("whole_operations", "loader_checks", "oracles")}, sort_keys=True), flush=True)



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--kernel-build-sha256", required=True)
    parser.add_argument("--oracle", type=Path)
    parser.add_argument("--oracle-summary-sha256")
    parser.add_argument("--supplemental", type=Path)
    parser.add_argument("--supplemental-manifest-sha256")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--raw", action="store_true")
    args = parser.parse_args()
    args.hepta_root = args.hepta_root.resolve(strict=True)
    args.kernel_build = args.kernel_build.resolve(strict=True)
    args.output = args.output.resolve()
    assert not args.output.is_relative_to(HIA.parent) and not args.output.is_relative_to(args.hepta_root)
    if args.raw:
        manifest = json.loads((args.output / "manifest.json").read_bytes(), object_pairs_hook=unique)
        limited_raw(args, manifest)
    else:
        assert args.oracle is not None and args.oracle_summary_sha256 is not None
        args.oracle = args.oracle.resolve(strict=True)
        if args.supplemental is not None:
            assert args.supplemental_manifest_sha256 is not None
            args.supplemental = args.supplemental.resolve(strict=True)
        qualify(args)


if __name__ == "__main__":
    main()
