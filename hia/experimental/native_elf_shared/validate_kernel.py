"""Execute the closed HIA linker against independent GNU ld and loader oracles."""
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

from linker import INVALID, Kernel, LIMIT, SHORT, sha, unique

HERE = Path(__file__).resolve().parent
HIA = HERE.parents[1]
FLAGS = ["-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
         "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=gnu"]


def process_limits():
    wanted = {resource.RLIMIT_CPU: (10, 10), resource.RLIMIT_AS: (256 << 20, 256 << 20),
              resource.RLIMIT_STACK: (8 << 20, 8 << 20),
              resource.RLIMIT_FSIZE: (16 << 20, 16 << 20),
              resource.RLIMIT_NOFILE: (32, 32), resource.RLIMIT_CORE: (0, 0)}
    for number, limits in wanted.items():
        resource.setrlimit(number, limits)
    libc = ctypes.CDLL(None)
    libc.prctl.restype = ctypes.c_int
    assert libc.prctl(4, 0, 0, 0, 0) == 0 and libc.prctl(3, 0, 0, 0, 0) == 0
    assert all(resource.getrlimit(number) == value for number, value in wanted.items())
    return {str(number): list(value) for number, value in wanted.items()}


def replacement(raw, offset, fmt, value):
    changed = bytearray(raw)
    struct.pack_into(fmt, changed, offset, value)
    return bytes(changed)


class Validation:
    def __init__(self, kernel, output, linker):
        self.kernel, self.output, self.linker = kernel, output, linker
        self.calls, self.oracles, self.loaded = [], [], []
        (output / "calls").mkdir()
        (output / "oracles").mkdir()
        (output / "linked").mkdir()

    def call(self, label, raw, expected, capacity=None, workspace=144, function=None):
        if capacity is None:
            capacity = min(LIMIT, len(expected) + 31) if isinstance(expected, bytes) else 257
        source_before = b"\x91" * 32 + raw + b"\x92" * 32
        target_before = b"\xD3" * 32 + b"\xA5" * capacity + b"\xD4" * 32
        workspace_before = b"\xE7" * (workspace + 64)
        source = ctypes.create_string_buffer(source_before, len(source_before))
        target = ctypes.create_string_buffer(target_before, len(target_before))
        scratch = ctypes.create_string_buffer(workspace_before, len(workspace_before))
        directory = self.output / "calls" / str(len(self.calls)).zfill(4)
        directory.mkdir()
        (directory / "input.bin").write_bytes(raw)
        row = {"label": label, "input_sha256": sha(raw), "input_bytes": len(raw),
               "capacity": capacity, "workspace": workspace, "directory": str(directory.relative_to(self.output)),
               "expected": sha(expected) if isinstance(expected, bytes) else expected, "status": "running"}
        self.calls.append(row)
        (self.output / "active-case.json").write_text(json.dumps(row, sort_keys=True) + "\n")
        actual = (function or self.kernel.function)(
            ctypes.byref(source, 32), len(raw), ctypes.byref(target, 32), capacity,
            ctypes.byref(scratch, 32), workspace)
        (directory / "output-with-guards.bin").write_bytes(target.raw)
        row.update(returned=actual, output_sha256=sha(target.raw))
        assert source.raw == source_before, (label, "input or input guards changed")
        assert scratch.raw[:32] == scratch.raw[-32:] == b"\xE7" * 32, (label, "workspace guards")
        if isinstance(expected, bytes):
            assert actual == len(expected), (label, "length", actual, len(expected))
            wanted = b"\xD3" * 32 + expected + b"\xA5" * (capacity - actual) + b"\xD4" * 32
            if target.raw != wanted:
                at = next(i for i, (left, right) in enumerate(zip(target.raw, wanted)) if left != right)
                raise AssertionError((label, "byte mismatch", at - 32, target.raw[at], wanted[at]))
        else:
            assert actual == expected, (label, "refusal", actual, expected)
            assert target.raw == target_before, (label, "refusal changed output")
        row.update(status="passed", source_unchanged=True, guards_unchanged=True)
        (directory / "receipt.json").write_text(json.dumps(row, indent=2, sort_keys=True) + "\n")
        return target.raw[32:32 + actual] if isinstance(expected, bytes) else None

    def oracle(self, label, raw, *, rename=None, normalize_scalar=False):
        directory = self.output / "oracles" / str(len(self.oracles)).zfill(4)
        directory.mkdir()
        source = directory / "input.o"
        source.write_bytes(raw)
        commands = []
        if rename:
            named = directory / "named.o"
            command = ["/usr/bin/objcopy", *(["--remove-section=.rela.text"] if normalize_scalar else []),
                       "--redefine-sym=f0=" + rename, str(source), str(named)]
            result = subprocess.run(command, capture_output=True, timeout=20)
            commands.append({"command": command, "returncode": result.returncode,
                             "stderr_sha256": sha(result.stderr)})
            assert result.returncode == 0, result.stderr
            source, raw = named, named.read_bytes()
        library = directory / "expected.so"
        command = [str(self.linker), *FLAGS, str(source), "-o", str(library)]
        result = subprocess.run(command, capture_output=True, timeout=20)
        commands.append({"command": command, "returncode": result.returncode,
                         "stderr_sha256": sha(result.stderr)})
        assert result.returncode == 0, result.stderr
        expected = library.read_bytes()
        row = {"label": label, "input_sha256": sha(raw), "output_sha256": sha(expected),
               "commands": commands, "directory": str(directory.relative_to(self.output))}
        self.oracles.append(row)
        (directory / "receipt.json").write_text(json.dumps(row, indent=2) + "\n")
        return raw, expected

    def load(self, label, raw, symbol, *, call=False):
        path = self.output / "linked" / (label + ".so")
        path.write_bytes(raw)
        handle = ctypes.CDLL(str(path), mode=os.RTLD_NOW | os.RTLD_LOCAL)
        entry = getattr(handle, symbol)
        if call:
            entry.argtypes, entry.restype = [], ctypes.c_uint64
            assert entry() == 0, (label, "real ELF zero fixture")
        self.loaded.append({"label": label, "path": str(path), "sha256": sha(raw),
                            "symbol": symbol, "scalar_zero_called": call})
        return handle, entry


def invalid_inputs(raw):
    table = struct.unpack_from("<Q", raw, 40)[0]
    count = struct.unpack_from("<H", raw, 60)[0]
    named = struct.unpack_from("<H", raw, 62)[0] == 5
    sym_index, str_index = (3, 4) if named else (2, 3)
    symbols = struct.unpack_from("<Q", raw, table + sym_index * 64 + 24)[0]
    strings, string_size = struct.unpack_from("<QQ", raw, table + str_index * 64 + 24)
    text = struct.unpack_from("<Q", raw, table + 96)[0]
    for offset in list(range(16)) + [16, 18, 20, 24, 32, 40, 48, 52, 54, 56, 58, 60, 62]:
        yield "header-byte-" + str(offset), replacement(raw, offset, "<B", raw[offset] ^ 0x80)
    for index in range(count):
        for offset in (0, 4, 8, 16, 24, 32, 40, 44, 48, 56):
            at = table + index * 64 + offset
            yield f"section-{index}-{offset}", replacement(raw, at, "<I", struct.unpack_from("<I", raw, at)[0] ^ 0x80000000)
    for offset in range(24):
        yield "null-symbol-" + str(offset), replacement(raw, symbols + offset, "<B", 1)
    for offset in (0, 4, 5, 6, 8, 16):
        yield "local-symbol-" + str(offset), replacement(raw, symbols + 24 + offset, "<B", raw[symbols + 24 + offset] ^ 0x80)
    for offset in (0, 4, 5, 6):
        yield "export-symbol-" + str(offset), replacement(raw, symbols + 48 + offset, "<B", raw[symbols + 48 + offset] ^ 0x80)
    yield "function-value-outside", replacement(raw, symbols + 56, "<Q", text + 1)
    yield "function-size-zero", replacement(raw, symbols + 64, "<Q", 0)
    yield "function-size-outside", replacement(raw, symbols + 64, "<Q", text + 1)
    for offset, value in ((0, 1), (string_size - 1, 1), (1, 0xFF), (1, ord("/"))):
        yield f"symbol-name-{offset}-{value}", replacement(raw, strings + offset, "<B", value)
    for cut in (0, 1, 63, 64, len(raw) - 1):
        yield "truncated-" + str(cut), raw[:cut]
    yield "trailing-byte", raw + b"\0"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--kernel-build-sha256", required=True)
    parser.add_argument("--oracle", type=Path, required=True)
    parser.add_argument("--oracle-summary-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output == HIA.parent or HIA.parent in output.parents:
        parser.error("evidence output must be outside source")
    output.mkdir(parents=True, exist_ok=False)
    frozen = args.oracle.resolve(strict=True)
    summary_raw = (frozen / "summary.json").read_bytes()
    assert sha(summary_raw) == args.oracle_summary_sha256
    summary = json.loads(summary_raw, object_pairs_hook=unique)
    assert summary["status"] == "passed"
    manifest_raw = (frozen / "manifest.json").read_bytes()
    assert sha(manifest_raw) == summary["manifest_sha256"]
    rows = json.loads(manifest_raw, object_pairs_hook=unique)
    lock = json.loads((HIA / "toolchain.json").read_bytes())
    assert sha((HIA / "toolchain.json").read_bytes()) == summary["lock_sha256"]
    assert {(row["module"], row["kind"]) for row in rows} == {
        (name, kind) for name in lock["modules"] for kind in ("raw", "namespaced")}
    linker = Path(summary["tool"]["path"])
    assert sha(linker.read_bytes()) == summary["tool"]["sha256"]
    kernel = Kernel(args.hepta_root, args.kernel_build, args.kernel_build_sha256)
    # Reuse the original input constructor; expected shared bytes come only from GNU ld.
    sys.path.insert(0, str(HERE.parent / "native_elf_naming"))
    spec = importlib.util.spec_from_file_location("original_naming_fixtures", HERE.parent / "native_elf_naming/fixtures.py")
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    limits = process_limits()
    (output / "observed-proc-limits.txt").write_bytes(Path("/proc/self/limits").read_bytes())
    validation = Validation(kernel, output, linker)
    report = {"schema": "codex.hia.experimental-elf-shared-validation.v1", "status": "running",
              "kernel_build_sha256": args.kernel_build_sha256, "oracle_sha256": args.oracle_summary_sha256,
              "observed_process_limits": limits, "dumpable": 0, "originals": 0,
              "production_integrated": False, "whole_host_exit": False}
    try:
        examples = {}
        from hepta.elf_shared_abi import inspect_owned_shared_elf
        for row in rows:
            directory = frozen / row["directory"]
            raw, expected = (directory / "input.o").read_bytes(), (directory / "expected.so").read_bytes()
            assert sha(raw) == row["input_sha256"] and sha(expected) == row["output_sha256"]
            label = row["module"] + "-" + row["kind"]
            actual = validation.call("original-" + label, raw, expected)
            symbol = "f0" if row["kind"] == "raw" else "codex_hia_" + row["module"]
            inspection = inspect_owned_shared_elf(actual, (symbol,))
            assert inspection["unresolved_imports"] == []
            validation.load(label, actual, symbol)
            scalar = row["module"] in lock.get("entry_profiles", {})
            examples.setdefault((row["kind"], scalar), (raw, expected))
            report["originals"] += 1
        print("ORIGINALS", report["originals"], flush=True)
        for profile, (raw, expected) in examples.items():
            for capacity, wanted in ((0, SHORT), (len(expected) - 1, SHORT), (len(expected), expected)):
                validation.call(f"capacity-{profile}-{capacity}", raw, wanted, capacity)
            for label, invalid in invalid_inputs(raw):
                validation.call(f"invalid-{profile}-{label}", invalid, INVALID)
        raw, expected = next(iter(examples.values()))
        for workspace, wanted in ((0, SHORT), (143, SHORT), (144, expected), (LIMIT, expected), (LIMIT + 1, INVALID)):
            validation.call("workspace-" + str(workspace), raw, wanted, len(expected), workspace)
        validation.call("output-over-limit", raw, INVALID, LIMIT + 1)
        validation.call("input-over-limit", b"\0" * (LIMIT + 1), INVALID)
        validation.call("invalid-before-output-space", b"\0" * 64, INVALID, 0)
        for profile in (1, 2):
            for length in (1, 2, 7, 8, 9, 4095, 4096, 4097, 8191, 8192, 8193):
                text = b"\x90" * max(0, length - 3) + (b"\x31\xC0\xC3" if length >= 3 else b"\xC3" * length)
                obj = fixtures.source_object(text, profile)
                for symbol in (None, "codex_hia_a", "codex_hia_0", "codex_hia__",
                               "codex_hia_" + "z" * 117):
                    label = f"boundary-{profile}-{length}-{symbol or 'f0'}"
                    object_bytes, oracle = validation.oracle(label, obj, rename=symbol, normalize_scalar=profile == 2)
                    actual = validation.call(label, object_bytes, oracle)
                    validation.load(label, actual, symbol or "f0", call=length >= 3)
        for length in (LIMIT - 12288, LIMIT - 12287):
            obj = fixtures.source_object(b"\x90" * (length - 1) + b"\xC3", 1)
            raw, expected = validation.oracle("maximum-text-" + str(length), obj)
            validation.call("maximum-text-" + str(length), raw,
                            expected if len(expected) <= LIMIT else SHORT, LIMIT, LIMIT)
        own_object, own_expected = validation.oracle("self-link", kernel.object.read_bytes())
        actual = validation.call("self-link", own_object, own_expected, workspace=LIMIT)
        handle, function = validation.load("self-linked-kernel", actual, "f0")
        function.argtypes, function.restype = kernel.function.argtypes, ctypes.c_uint64
        raw, expected = next(iter(examples.values()))
        validation.call("actual-self-linked-entry", raw, expected, function=function)
        assert sha(linker.read_bytes()) == summary["tool"]["sha256"]
        assert sha((HERE / "link_shared.hepta").read_bytes()) == kernel.record["source_sha256"]
        report.update(status="passed", inventory_complete=True, native_calls=len(validation.calls),
                      fresh_boundary_oracles=len(validation.oracles), dynamic_loads=len(validation.loaded),
                      zero_fixture_calls=sum(row["scalar_zero_called"] for row in validation.loaded),
                      self_linked_entry_executed=True, skipped=0)
    except BaseException as error:
        report.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        report.update(calls=validation.calls, oracles=validation.oracles, loaded=validation.loaded,
                      validator_sha256=sha(Path(__file__).read_bytes()),
                      loader_sha256=sha((HERE / "linker.py").read_bytes()),
                      source_sha256=sha((HERE / "link_shared.hepta").read_bytes()))
        (output / "validation.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key not in ("calls", "oracles", "loaded")}))


if __name__ == "__main__":
    main()
