"""Compare the HIA normalizer with frozen and freshly executed GNU objcopy.

All GNU calls are independent validation oracles. The kernel and loader never
invoke objcopy or implement an alternate normalization algorithm in Python.
"""
import argparse
import ctypes
import json
from pathlib import Path
import resource
import struct
import subprocess

from fixtures import invalid_objects, invalid_packets, replace, source_object
from naming import INVALID, Kernel, LIMIT, SHORT, packet, sha, unique

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def process_limits():
    wanted = {
        resource.RLIMIT_CPU: (10, 10), resource.RLIMIT_AS: (256 << 20, 256 << 20),
        resource.RLIMIT_STACK: (8 << 20, 8 << 20), resource.RLIMIT_FSIZE: (16 << 20, 16 << 20),
        resource.RLIMIT_NOFILE: (32, 32), resource.RLIMIT_CORE: (0, 0),
    }
    for limit, value in wanted.items():
        resource.setrlimit(limit, value)
    libc = ctypes.CDLL(None)
    libc.prctl.restype = ctypes.c_int
    assert libc.prctl(4, 0, 0, 0, 0) == 0
    assert libc.prctl(3, 0, 0, 0, 0) == 0
    assert all(resource.getrlimit(key) == value for key, value in wanted.items())
    return {str(key): list(value) for key, value in wanted.items()}


class Validation:
    def __init__(self, kernel, output, objcopy):
        self.kernel, self.output, self.objcopy = kernel, output, objcopy
        self.calls, self.commands, self.originals = [], [], []
        (output / "calls").mkdir()
        (output / "oracle").mkdir()

    def call(self, label, wire, capacity, expected, workspace_length=0):
        directory = self.output / "calls" / str(len(self.calls)).zfill(4)
        directory.mkdir()
        (directory / "input.bin").write_bytes(wire)
        row = {"label": label, "input_sha256": sha(wire), "input_bytes": len(wire),
               "capacity": capacity, "workspace_length": workspace_length,
               "expected": "exact GNU bytes" if isinstance(expected, bytes) else expected,
               "evidence": str(directory.relative_to(self.output)), "status": "running"}
        (self.output / "active-case.json").write_text(json.dumps(row, sort_keys=True) + "\n")
        self.calls.append(row)
        guard = 32
        source_before = b"\x91" * guard + wire + b"\x92" * guard
        output_before = b"\xD3" * guard + b"\xA5" * capacity + b"\xD4" * guard
        workspace_before = b"\xE7" * (2 * guard + workspace_length)
        source = ctypes.create_string_buffer(source_before, len(source_before))
        output = ctypes.create_string_buffer(output_before, len(output_before))
        workspace = ctypes.create_string_buffer(workspace_before, len(workspace_before))
        result = self.kernel.function(
            ctypes.byref(source, guard), len(wire), ctypes.byref(output, guard), capacity,
            ctypes.byref(workspace, guard), workspace_length)
        (directory / "output-with-guards.bin").write_bytes(output.raw)
        row.update(returned=result, output_sha256=sha(output.raw))
        assert source.raw == source_before, (label, "source changed")
        assert workspace.raw == workspace_before, (label, "workspace changed")
        if isinstance(expected, bytes):
            assert result == len(expected), (label, "length", result, len(expected))
            wanted = b"\xD3" * guard + expected + b"\xA5" * (capacity - result) + b"\xD4" * guard
            assert output.raw == wanted, (label, "GNU bytes or output guard differ")
            row["oracle_sha256"] = sha(expected)
        else:
            assert result == expected, (label, "return", result, expected)
            assert output.raw == output_before, (label, "rejection changed output")
        row.update(status="passed", source_unchanged=True, workspace_unchanged=True, guards_unchanged=True)
        (directory / "receipt.json").write_text(json.dumps(row, indent=2, sort_keys=True) + "\n")
        return result

    def oracle(self, label, obj, name, profile):
        directory = self.output / "oracle" / str(len(self.commands)).zfill(4)
        directory.mkdir()
        source, target = directory / "input.o", directory / "expected.o"
        source.write_bytes(obj)
        command = [str(self.objcopy)]
        if profile == 2:
            command.append("--remove-section=.rela.text")
        command += ["--redefine-sym=f0=" + name.decode("ascii"), str(source), str(target)]
        result = subprocess.run(command, capture_output=True, timeout=20)
        (directory / "stdout").write_bytes(result.stdout)
        (directory / "stderr").write_bytes(result.stderr)
        row = {"label": label, "command": command, "returncode": result.returncode,
               "input_sha256": sha(obj), "evidence": str(directory.relative_to(self.output))}
        self.commands.append(row)
        assert result.returncode == 0, (label, result.stderr)
        expected = target.read_bytes()
        row["output_sha256"] = sha(expected)
        (directory / "receipt.json").write_text(json.dumps(row, indent=2, sort_keys=True) + "\n")
        return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--kernel-build-sha256", required=True)
    parser.add_argument("--oracle", type=Path, required=True)
    parser.add_argument("--oracle-summary-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(ROOT):
        parser.error("evidence output must be outside the source tree")
    output.mkdir(parents=True, exist_ok=False)
    oracle = args.oracle.resolve(strict=True)
    raw = (oracle / "summary.json").read_bytes()
    assert sha(raw) == args.oracle_summary_sha256
    frozen = json.loads(raw, object_pairs_hook=unique)
    assert frozen["status"] == "passed" and frozen["replayed_commands"] == 83
    manifest = json.loads((oracle / "manifest.json").read_bytes(), object_pairs_hook=unique)
    for row in manifest["files"]:
        relative = Path(row["path"])
        assert not relative.is_absolute() and ".." not in relative.parts
        path = oracle / relative
        assert not path.is_symlink() and path.stat().st_size == row["bytes"]
        assert sha(path.read_bytes()) == row["sha256"], row["path"]
    objcopy = Path(frozen["tool"]["path"])
    assert sha(objcopy.read_bytes()) == frozen["tool"]["sha256"]
    kernel = Kernel(args.kernel_build, args.kernel_build_sha256)
    observed_limits = process_limits()
    (output / "observed-proc-limits.txt").write_bytes(Path("/proc/self/limits").read_bytes())
    validation = Validation(kernel, output, objcopy)
    report = {"schema": "codex.hia.experimental-elf-naming-validation.v1", "status": "running",
              "kernel_build_sha256": args.kernel_build_sha256,
              "oracle_summary_sha256": args.oracle_summary_sha256,
              "source_sha256": kernel.record["source_sha256"], "library_sha256": kernel.record["library_sha256"],
              "observed_process_limits": observed_limits, "dumpable": 0,
              "production_integrated": False, "whole_host_exit": False}
    try:

        rows = [r for r in frozen["rows"] if r["kind"] in
                ("single-f0-rename", "scalar-empty-relocation-removal")]
        lock_bytes = (ROOT / "hia/toolchain.json").read_bytes()
        lock = json.loads(lock_bytes, object_pairs_hook=unique)
        wanted = {name + ".namespaced.o" for name in lock["modules"]} | {"fd_transfer.namespaced.o"}
        assert len(rows) == 81 and {row["label"] for row in rows} == wanted
        report["toolchain_sha256"] = sha(lock_bytes)
        selected = {}
        for row in rows:
            folder = oracle / row["directory"]
            obj, expected = (folder / "input.o").read_bytes(), (folder / "expected.o").read_bytes()
            assert sha(obj) == row["input_sha256"] and sha(expected) == row["output_sha256"]
            names = [part.split("=", 2)[2] for part in row["original_command"]
                     if part.startswith("--redefine-sym=f0=")]
            assert len(names) == 1
            name = names[0].encode("ascii")
            profile = 2 if row["kind"] == "scalar-empty-relocation-removal" else 1
            current = validation.oracle("original-" + row["label"], obj, name, profile)
            assert current == expected, (row["label"], "fresh GNU differs from frozen output")
            wire = packet(obj, name, profile)
            validation.call("original-" + row["label"], wire, len(expected) + 17, expected)
            validation.originals.append({"label": row["label"], "input_sha256": sha(obj),
                                         "output_sha256": sha(expected), "profile": profile})
            selected.setdefault(profile, (wire, expected))
        print("ORIGINALS", len(validation.originals), flush=True)

        for profile, (wire, expected) in selected.items():
            for capacity, result, label in [
                (0, SHORT, "zero"), (len(expected) - 1, SHORT, "one-short"),
                (len(expected), expected, "exact"),
            ]:
                validation.call(f"capacity-{profile}-{label}", wire, capacity, result)

        boundary_oracles = 0
        for profile in (1, 2):
            for length in range(1, 9):
                text = b"\x90" * (length - 1) + b"\xc3"
                value = length - 1 if length % 2 else 0
                obj = source_object(text, profile, value, length - value)
                for name in (b"codex_hia_0", b"codex_hia_a_09a0", b"codex_hia_" + b"z" * 117):
                    label = f"alignment-{profile}-{length}-name-{len(name)}"
                    expected = validation.oracle(label, obj, name, profile)
                    validation.call(label, packet(obj, name, profile), len(expected) + 23, expected)
                    boundary_oracles += 1

        maximum_text = b"\x90" * (LIMIT - 625) + b"\xc3"
        maximum_obj = source_object(maximum_text, 1)
        maximum_name = b"codex_hia_a00000"
        maximum_wire = packet(maximum_obj, maximum_name, 1)
        assert len(maximum_wire) == LIMIT
        maximum_expected = validation.oracle("maximum-production-packet", maximum_obj, maximum_name, 1)
        validation.call("maximum-production-packet", maximum_wire, LIMIT, maximum_expected)
        (output / "maximum-packet.bin").write_bytes(maximum_wire)
        (output / "maximum-expected.o").write_bytes(maximum_expected)
        report["maximum_packet"] = {"input_bytes": len(maximum_wire),
                                    "output_bytes": len(maximum_expected),
                                    "input_sha256": sha(maximum_wire),
                                    "output_sha256": sha(maximum_expected)}

        negatives = 0
        for profile in (1, 2):
            obj, name = source_object(b"\xc3", profile), b"codex_hia_boundary"
            for label, bad_object in invalid_objects(obj):
                validation.call(f"invalid-object-{profile}-{label}",
                                packet(bad_object, name, profile), 257, INVALID)
                negatives += 1
            for label, bad_packet in invalid_packets(obj, name, profile):
                validation.call(f"invalid-packet-{profile}-{label}", bad_packet, 257, INVALID)
                negatives += 1
        valid, expected = selected[1]
        validation.call("nonempty-workspace", valid, len(expected), INVALID, workspace_length=1)
        validation.call("output-over-production-limit", valid, LIMIT + 1, INVALID)
        validation.call("input-over-production-limit", maximum_wire + b"\0", 257, INVALID)
        validation.call("invalid-priority-over-short", replace(valid, 0, "<Q", 0), 0, INVALID)
        negatives += 4
        assert sha((HERE / "normalize.hepta").read_bytes()) == kernel.record["source_sha256"]
        assert sha(kernel.library.read_bytes()) == kernel.record["library_sha256"]
        assert sha(objcopy.read_bytes()) == frozen["tool"]["sha256"]
        report.update(status="passed", original_objects=len(validation.originals),
                      inventory_complete=True, boundary_oracles=boundary_oracles,
                      negative_calls=negatives, native_calls=len(validation.calls),
                      fresh_gnu_oracles=len(validation.commands), skipped=0)
    except BaseException as error:
        report.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        report.update(calls=validation.calls, oracle_commands=validation.commands,
                      originals=validation.originals,
                      validator_sha256=sha(Path(__file__).read_bytes()),
                      fixture_sha256=sha((HERE / "fixtures.py").read_bytes()),
                      loader_sha256=sha((HERE / "naming.py").read_bytes()))
        (output / "validation.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in report.items()
                      if key not in ("calls", "oracle_commands", "originals")}), flush=True)


if __name__ == "__main__":
    main()
