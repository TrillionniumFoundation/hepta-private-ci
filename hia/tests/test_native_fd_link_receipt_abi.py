"""Execute canonical receipt compatibility, ABI refusals and original limits."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import time

from native_fd_link_receipt_admission import admit, selected

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from native_fd_link_receipt_backend import CAPACITY, packet
from fd_admission import admit as admit_fd

INVALID, SHORT = 0xffffffff, 0xfffffffe
EXPECTED = {
    "Max cpu time": (10, 10), "Max address space": (256 << 20, 256 << 20),
    "Max stack size": (8 << 20, 8 << 20), "Max file size": (16 << 20, 16 << 20),
    "Max open files": (32, 32), "Max core file size": (0, 0),
}
INVALID_IDS = [*["header-short-" + str(n) for n in (0, 1, 7, 8, 16, 24, 31)],
    "protocol-zero", "protocol-two", "protocol-max", "version-zero", "version-seven", "version-max",
    "count-zero", "count-twentynine", "count-sixtyfive", "count-max", "reserved",
    "key-zero", "key-too-long", "key-overflow", "value-zero", "value-too-long", "value-overflow",
    "field-header-short", "key-body-short", "value-body-short", "trailing-byte", "duplicate-key",
    "key-capital", "key-digit", "key-dash", "key-nonascii", "value-nul", "value-newline", "value-del", "value-nonascii",
    "input-over-capacity", "workspace-nonempty", "output-over-capacity", "invalid-with-short-output"]
VALID_IDS = [*["version-" + str(n) for n in range(1, 7)], "maximum-key-value", "maximum-input",
             "output-zero", "output-one", "output-short", "output-exact", "output-tail"]


def case_ids(build):
    names = build["toolchain"]["platform_components"]
    return (["original-" + name for name in names]
            + [f"writer-{name}-v{version}" for name in names for version in range(1, 7)]
            + VALID_IDS + INVALID_IDS)


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def writer_fixture(build, name, version):
    """Exercise optional field formatting, never manufacture admitted build evidence."""
    value = json.loads(json.dumps(build))
    value["schema"] = f"codex.hia.native-build.v{version}"
    row = value["platform_components"][name]
    # These are string-format fixtures for the frozen writer. They are not
    # passed to build, Cargo or native-product admission as source identities.
    for key in ("native_archive_receipt_sha256", "native_elf_naming_receipt_sha256",
                "native_elf_shared_receipt_sha256"):
        value.setdefault(key, sha(("writer-fixture:" + key).encode()))
    for key in ("archive_recipe_sha256", "naming_recipe_sha256",
                "shared_raw_recipe_sha256", "shared_named_recipe_sha256"):
        row.setdefault(key, sha(("writer-fixture:" + name + ":" + key).encode()))
    if version == 3:
        value["archive_backend"] = "native-hia-ar-v1"
    if version in (5, 6):
        value["object_naming"] = "native-hia-elf-name-v2"
    return value


def limits(raw):
    rows = {}
    for line in raw.splitlines()[1:]:
        parts = re.split(r"\s{2,}", line.strip())
        if len(parts) >= 3 and parts[0] in EXPECTED and parts[1].isdigit() and parts[2].isdigit():
            rows[parts[0]] = (int(parts[1]), int(parts[2]))
    return rows


def encoded(fields, version=1):
    return struct.pack("<QQQQ", 1, version, len(fields), 0) + b"".join(
        struct.pack("<QQ", len(k), len(v)) + k + v for k, v in fields)


def canonical(fields, version=1):
    return b"codex.hia.fd-static-link.v" + str(version).encode() + b"\n" + b"".join(
        k + b"=" + v + b"\n" for k, v in fields)


def word(raw, offset, value):
    return raw[:offset] + struct.pack("<Q", value) + raw[offset + 8:]


def malformed(fields, raw):
    rows = [("header-short-" + str(n), raw[:n], CAPACITY, 0) for n in (0, 1, 7, 8, 16, 24, 31)]
    for label, offset, values in [
        ("protocol", 0, [("zero", 0), ("two", 2), ("max", (1 << 64) - 1)]),
        ("version", 8, [("zero", 0), ("seven", 7), ("max", (1 << 64) - 1)]),
        ("count", 16, [("zero", 0), ("twentynine", 29), ("sixtyfive", 65), ("max", (1 << 64) - 1)]),
    ]:
        rows += [(label + "-" + name, word(raw, offset, value), CAPACITY, 0) for name, value in values]
    rows.append(("reserved", word(raw, 24, 1), CAPACITY, 0))
    for label, offset, bound in [("key", 32, 64), ("value", 40, 1024)]:
        rows += [(label + "-" + name, word(raw, offset, value), CAPACITY, 0)
                 for name, value in [("zero", 0), ("too-long", bound + 1), ("overflow", (1 << 64) - 1)]]
    rows += [("field-header-short", raw[:47], CAPACITY, 0), ("key-body-short", raw[:49], CAPACITY, 0),
             ("value-body-short", raw[:-1], CAPACITY, 0), ("trailing-byte", raw + b"x", CAPACITY, 0),
             ("duplicate-key", encoded([fields[0], fields[0], *fields[2:]]), CAPACITY, 0)]
    for label, key in [("capital", b"A"), ("digit", b"0a"), ("dash", b"a-b"), ("nonascii", b"a\xff")]:
        rows.append(("key-" + label, encoded([(key, b"v"), *fields[1:]]), CAPACITY, 0))
    for label, value in [("nul", b"\0"), ("newline", b"\n"), ("del", b"\x7f"), ("nonascii", b"\xff")]:
        rows.append(("value-" + label, encoded([(fields[0][0], value), *fields[1:]]), CAPACITY, 0))
    rows += [("input-over-capacity", raw + b"x" * (CAPACITY + 1 - len(raw)), CAPACITY, 0),
             ("workspace-nonempty", raw, CAPACITY, 1), ("output-over-capacity", raw, CAPACITY + 1, 0),
             ("invalid-with-short-output", word(raw, 24, 1), 0, 0)]
    require([row[0] for row in rows] == INVALID_IDS, "malformed ABI population differs")
    return rows


def observed_invoke(evidence, observer, image, label, source, capacity, workspace=0, witness=False):
    source_path, output_path = evidence / (label + ".input.bin"), evidence / (label + ".output.bin")
    request_path = evidence / (label + ".request.json")
    source_path.write_bytes(source)
    request = {"format": "flat-x86-64", "image": str(image), "image_sha256": sha(image.read_bytes()),
               "source": str(source_path), "source_sha256": sha(source), "capacity": capacity,
               "workspace_size": workspace, "workspace_fill": 0, "output": str(output_path)}
    request_path.write_text(json.dumps(request, sort_keys=True) + "\n")
    command = [sys.executable, "-I", "-S", "-B", str(observer), str(request_path)]
    start, observed = time.monotonic(), None
    with (evidence / (label + ".stdout")).open("xb") as stdout, (evidence / (label + ".stderr")).open("xb") as stderr:
        child = subprocess.Popen(command, cwd=evidence, stdout=stdout, stderr=stderr)
        try:
            while child.poll() is None and time.monotonic() - start < 20:
                if witness and observed is None:
                    try:
                        raw = Path(f"/proc/{child.pid}/limits").read_text()
                        if limits(raw) == EXPECTED:
                            observed = raw
                    except (FileNotFoundError, ProcessLookupError):
                        pass
                time.sleep(0.001)
            if child.poll() is None:
                child.kill()
                child.wait()
                raise RuntimeError("owned observer exceeded the original wall budget")
            code = child.wait()
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    if witness:
        require(observed is not None, "no live exact effective resource limits observation")
        (evidence / "observed-proc-limits.txt").write_text(observed)
    result = json.loads((evidence / (label + ".stdout")).read_bytes()) if code == 0 else None
    output = output_path.read_bytes() if output_path.exists() else None
    require(source_path.read_bytes() == source, "observer changed captured source")
    return code, result, output, {"name": label, "pid": child.pid, "returncode": code,
        "elapsed_seconds": time.monotonic() - start, "request_sha256": sha(request_path.read_bytes()),
        "input_sha256": sha(source), "result": result, "observed_effective_limits": observed is not None,
        "output_sha256": sha(output) if output is not None else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    directory = args.artifacts.resolve(strict=True)
    report_path = args.report.resolve()
    require(not report_path.is_relative_to(ROOT.parent) and not report_path.is_relative_to(directory),
            "receipt evidence must be outside source and artifact directories")
    evidence = report_path.with_suffix(".d")
    evidence.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.native-fd-link-receipt-abi.v1", "passed": False,
              "skipped": 0, "native_calls": 0, "case_ids": [], "cases": [], "observer_budget_refusals": 0,
              "whole_native_delivery_qualified": False, "inputs_unchanged": False}
    captured = {}
    try:
        build = json.loads((directory / "build.json").read_bytes())
        require(selected(build), "receipt gate requires the explicitly selected native emitter")
        captured.update(admit(directory, build))
        selection = json.loads((directory / "native-fd-link-receipt/selection.json").read_bytes())
        observer = args.hepta_root.resolve(strict=True) / "tools/hia_selfhost_child.py"
        require(sha(observer.read_bytes()) == selection["observer_sha256"], "original observer changed")
        captured[observer] = selection["observer_sha256"]
        captured[Path(__file__)] = sha(Path(__file__).read_bytes())
        image = directory / "native-fd-link-receipt/kernel.image.bin"

        def run(label, raw, expected, capacity=CAPACITY, workspace=0, witness=False):
            code, result, buffer, row = observed_invoke(evidence, observer, image, label, raw, capacity, workspace, witness)
            report["cases"].append(row)
            require(code == 0 and type(result) is dict and result.get("status") == "returned"
                    and result.get("abi_status") == 0 and result.get("source_unchanged") is True,
                    "original observer failed: " + label)
            size = len(expected) if type(expected) is bytes else expected
            require(type(result.get("core_u32")) is int and type(result.get("result_u64")) is int
                    and result["core_u32"] == result["result_u64"] == size,
                    "receipt ABI extent/status differs: " + label)
            require(result.get("limits") == {"cpu_seconds": 10, "address_bytes": 256 << 20,
                    "stack_bytes": 8 << 20, "core_dumpable": False,
                    "output_capacity": capacity, "workspace_bytes": workspace}, "observer limits differ")
            wanted = expected + b"\xa5" * (capacity - size) if type(expected) is bytes else b"\xa5" * capacity
            require(buffer == wanted, "receipt output, error guard or tail differs: " + label)
            require(result.get("output_sha256") == sha(buffer), "observer output identity differs")
            row["passed"] = True
            report["case_ids"].append(label)
            report["native_calls"] += 1

        frozen = ROOT / "tests/fixtures/native_fd_link_receipt/fd_build_218.py"
        frozen_hash = "3c103a6ecb55aa6bb4da66c837a50807abe429d007bb96abe294bed9b51de93e"
        require(sha(frozen.read_bytes()) == frozen_hash, "frozen current FD writer differs")
        captured[frozen] = frozen_hash
        spec = importlib.util.spec_from_file_location("fd_receipt_original_218", frozen)
        require(spec is not None and spec.loader is not None, "frozen FD writer cannot be loaded")
        original = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(original)
        oracle = evidence / "original-python"
        oracle.mkdir()
        names = build["toolchain"]["platform_components"]
        report_hash = sha((directory / "build.json").read_bytes())
        for name in names:
            captured.update(admit_fd(directory, name))
            original._write_receipt(oracle, build, report_hash, name)
            expected = (oracle / (name + ".link")).read_bytes()
            require(expected == (directory / (name + ".link")).read_bytes(), "selected FD receipt differs from original Python writer")
            lines = expected.decode("ascii").splitlines()
            fields = [tuple(line.split("=", 1)) for line in lines[1:]]
            raw = packet(lines[0].rsplit(".", 1)[1], fields)
            run("original-" + name, raw, expected)
        for name in names:
            for version in range(1, 7):
                versioned = writer_fixture(build, name, version)
                original._write_receipt(oracle, versioned, report_hash, name)
                expected = (oracle / (name + ".link")).read_bytes()
                lines = expected.decode("ascii").splitlines()
                fields = [tuple(line.split("=", 1)) for line in lines[1:]]
                run(f"writer-{name}-v{version}", packet("v" + str(version), fields), expected)
        report["original_receipts"] = len(names)
        report["original_writer_profile_versions"] = len(names) * 6
        report["writer_profile_versions_are_format_fixtures"] = True
        report["original_writer_sha256"] = frozen_hash
        fields = [(f"f{i:03}".encode(), b"v") for i in range(30)]
        raw, expected = encoded(fields), canonical(fields)
        for version in range(1, 7):
            run("version-" + str(version), encoded(fields, version), canonical(fields, version))
        large = [(b"a" * 64, b"v" * 1024), *fields[1:]]
        run("maximum-key-value", encoded(large), canonical(large))
        maximum = [(f"f{i:03}".encode(), b"v" * (1024 if i < 9 else 1008 if i == 9 else 1000)) for i in range(64)]
        require(len(encoded(maximum)) == CAPACITY, "maximum packet construction differs")
        run("maximum-input", encoded(maximum), canonical(maximum), witness=True)
        for label, capacity in [("output-zero", 0), ("output-one", 1), ("output-short", len(expected) - 1)]:
            run(label, raw, SHORT, capacity)
        run("output-exact", raw, expected, len(expected))
        run("output-tail", raw, expected, len(expected) + 1)
        for label, data, capacity, workspace in malformed(fields, raw):
            run(label, data, INVALID, capacity, workspace)
        for label, data, capacity in [
            ("observer-output-budget", raw, (1 << 20) + 1),
            ("observer-input-budget", raw + b"x" * ((1 << 20) + 1 - len(raw)), CAPACITY),
        ]:
            code, result, buffer, row = observed_invoke(evidence, observer, image, label, data, capacity)
            report["cases"].append(row)
            require(code != 0 and result is None and buffer is None, "original observer admitted an expanded budget")
            row["passed"] = True
            report["observer_budget_refusals"] += 1
        require(report["case_ids"] == case_ids(build), "full original/ABI case inventory differs")
        report.update(passed=True, original_limits_preserved=True, observed_effective_limits=EXPECTED,
                      build_report_sha256=sha((directory / "build.json").read_bytes()),
                      selection_sha256=sha((ROOT / "native_fd_link_receipt.selection.json").read_bytes()),
                      source_sha256=sha(Path(__file__).read_bytes()))
    except BaseException as error:
        report.update(passed=False, error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        errors = []
        for path, digest in captured.items():
            try:
                require(sha(path.read_bytes()) == digest, "captured receipt input changed")
            except BaseException as error:
                errors.append({"path": str(path), "error": type(error).__name__ + ": " + str(error)})
        report["inputs_unchanged"] = not errors and bool(captured)
        report["finally_errors"] = errors
        if errors:
            report["passed"] = False
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        if errors:
            raise RuntimeError("native receipt input finally failed")
    print(json.dumps({"passed": report["passed"], "native_calls": report["native_calls"], "report": str(report_path)}))


if __name__ == "__main__":
    if sys.flags.optimize:
        raise RuntimeError("native receipt qualification requires Python assertions")
    main()
