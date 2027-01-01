"""Execute all original source-layout ABI cases on the actual built kernel."""
import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import time

ERRORS = {
    "requires 1..128 modules": 0xfffffff0,
    "invalid module name": 0xfffffff1,
    "source exceeds original 1 MiB bound": 0xfffffff2,
    "package exceeds original 64 MiB bound": 0xfffffff3,
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_function(path, name, namespace):
    source = path.read_bytes()
    tree = ast.parse(source, filename=str(path))
    matches = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    if len(matches) != 1:
        raise AssertionError("oracle function identity")
    exec(compile(ast.Module(body=matches, type_ignores=[]), str(path), "exec"), namespace)
    return namespace[name]


def capture(sources):
    count = len(sources)
    data = bytearray(struct.pack("<QQQQ", 1, count, 0, 0))
    if not 1 <= count <= 128:
        return bytes(data)
    for name, raw in sources.items():
        is_string, is_bytes = isinstance(name, str), type(raw) is bytes
        label = str.encode(name, "utf-8", "surrogatepass") if is_string else b""
        data += struct.pack("<QQQQ", int(is_string), int(is_bytes), len(label), len(raw) if is_bytes else 0)
        data += label[:117].ljust(128, b"\0")
    return bytes(data)


def expected_plan(wire):
    count, reserved = struct.unpack_from("<QQ", wire, 8)
    if reserved:
        raise AssertionError("original oracle header")
    plan = bytearray(wire[:24] + struct.pack("<Q", len(wire)))
    at = 24
    for _ in range(count):
        header = wire[at:at + 24]
        name_bytes, mode, size = struct.unpack("<QQQ", header)
        label = wire[at + 24:at + 24 + name_bytes]
        start = at + 24 + name_bytes
        row = struct.pack("<QQQQ", at, start, size, name_bytes) + header + label
        plan += row.ljust(192, b"\0")
        at = start + size
    if at != len(wire):
        raise AssertionError("original oracle wire coverage")
    return bytes(plan)


def transport(plan, sources):
    """Transport opaque bytes according to the returned native layout only."""
    total, = struct.unpack_from("<Q", plan, 24)
    if not 24 <= total <= 64 << 20:
        raise AssertionError("native total range")
    wire = bytearray(total)
    wire[:24] = plan[:24]
    covered = 24
    for i, raw in enumerate(sources.values()):
        row = plan[32 + i * 192:32 + (i + 1) * 192]
        at, start, size, name_bytes = struct.unpack_from("<QQQQ", row)
        if at != covered or size != len(raw) or not at < start <= start + size <= total:
            raise AssertionError("native ordered source coverage")
        header_label = row[32:56 + name_bytes]
        if len(header_label) != start - at:
            raise AssertionError("native header coverage")
        wire[at:start] = header_label
        wire[start:start + size] = raw
        covered = start + size
    if covered != total:
        raise AssertionError("native complete coverage")
    return bytes(wire)


ROOT = Path(__file__).resolve().parents[2]
ORACLE_SHA = "01411156a7210c2350630d1d57e2122a81b8b44b5498425425eb43a67a02dacb"
LABELS_SHA = "e7b88015e65a59b7ea530e356da45b6aaee6ae624f1d8f33834b488f1bc284b3"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.artifacts = args.artifacts.resolve(strict=True)
    args.compiler = args.hepta_root.resolve(strict=True)
    args.oracle, args.image_format = ROOT, "flat-x86-64"
    args.report = args.report.resolve()
    args.output = args.report.parent / (args.report.stem + "-work")
    if any(args.output.is_relative_to(path) for path in (ROOT, args.artifacts, args.compiler)):
        parser.error("qualification output must be outside source and native inputs")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(exist_ok=False)
    hia = ROOT / "hia"
    sys.path[:0] = [str(hia), str(args.compiler)]
    from hepta.hia_agent_assembly import assemble_program
    from tools.qualify_hia_selfhost import invoke
    from native_producer_admission import admit
    from native_source_layout_backend import MODE
    build_path = args.artifacts / "build.json"
    build = json.loads(build_path.read_bytes())
    if build.get("source_package_framing") != MODE:
        raise AssertionError("the actual source-layout build is required")
    captured = admit(args.artifacts, build, hia)
    captured[build_path] = sha(build_path.read_bytes())
    selection_path = hia / "native_source_layout.selection.json"
    selection = json.loads(selection_path.read_bytes())
    library = args.artifacts / "native-source-layout/kernel.image.bin"
    for name, key in (("hia_selfhost_child.py", "observer_sha256"),
                      ("qualify_hia_selfhost.py", "observer_driver_sha256")):
        path = args.compiler / "tools" / name
        if sha(path.read_bytes()) != selection[key]:
            raise AssertionError("the original bounded observer must be used")
        captured[path] = selection[key]
    if sha(library.read_bytes()) != selection["kernel_image_sha256"]:
        raise AssertionError("the exact built source-layout kernel must be executed")
    oracle_path = hia / "native_source_producer.py"
    oracle_source = oracle_path.read_text()
    function = next(node for node in ast.parse(oracle_source).body
                    if isinstance(node, ast.FunctionDef) and node.name == "package")
    if sha(ast.get_source_segment(oracle_source, function).encode()) != ORACLE_SHA:
        raise AssertionError("the retained package oracle function changed")
    package = exact_function(oracle_path, "package",
                             {"re": re, "struct": struct, "LIMIT": 64 << 20, "MEMBER_LIMIT": 1 << 20})
    object_source = exact_function(hia / "build.py", "selfhost_object_source", {})
    report = {"schema": "codex.hia.native-source-layout-abi.v1", "passed": False,
              "build_report_sha256": sha(build_path.read_bytes()),
              "selection_sha256": sha(selection_path.read_bytes()),
              "library_sha256": sha(library.read_bytes()), "image_format": args.image_format,
              "oracle_function_sha256": ORACLE_SHA, "original_case_labels_sha256": LABELS_SHA,
              "input_files": {str(path): digest for path, digest in captured.items()},
              "original_limits_preserved": True, "inputs_unchanged": False,
              "cases": [], "skipped": 0, "product_qualified": False, "production_selected": False}
    from native_source_transport_abi import ident, run_edges
    transport_path = hia / "experimental/native_source_package_layout/transport_execute.py"
    spec = importlib.util.spec_from_file_location("qualified_source_transport", transport_path)
    transport_driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(transport_driver)
    for path in (transport_path, transport_path.with_name("transport_child.py"),
                 Path(__file__).with_name("native_source_transport_abi.py")):
        captured[path] = sha(path.read_bytes())
    report["input_files"].update({str(path): digest for path, digest in captured.items()})
    report["native_calls_scope"] = "original complete version-1 metadata population"
    report["opaque_transport_cases"], report["opaque_raw_cases"] = [], []
    transport_root = args.output / "complete-transport"
    transport_root.mkdir(mode=0o700)
    started = time.monotonic()

    def run(label, sources=None, *, frame=None, error=None, capacity=None, workspace=0):
        if time.monotonic() - started > 600:
            raise TimeoutError("component qualification cumulative 600-second budget")
        wire, plan = None, None
        if frame is None:
            frame = capture(sources)
            try:
                wire = package(sources)
            except ValueError as exc:
                error = ERRORS[str(exc)]
            else:
                plan = expected_plan(wire)
        expected = error if error is not None else len(plan)
        capacity = capacity if capacity is not None else (len(plan) if plan is not None else 224) + 13
        result, output = invoke(args.output, label, library, frame, image_format=args.image_format,
                                capacity=capacity, workspace_size=workspace)
        if (result.get("status") != "returned" or type(result.get("abi_status")) is not int
                or result["abi_status"] != 0 or type(result.get("core_u32")) is not int
                or result["core_u32"] != expected or result.get("source_unchanged") is not True
                or result.get("forbidden_compiler_modules_loaded") != []):
            raise AssertionError({"case": label, "expected": expected, "actual": result})
        if error is not None:
            if output != bytes([0xa5]) * capacity or result.get("output_unchanged") is not True:
                raise AssertionError("failure wrote output: " + label)
        else:
            if output[:len(plan)] != plan or output[len(plan):] != bytes([0xa5]) * (capacity - len(plan)):
                raise AssertionError("layout or untouched tail differs: " + label)
            produced = transport(output[:len(plan)], sources)
            if produced != wire:
                raise AssertionError("complete package bytes differ: " + label)
            evidence, native_wire = transport_driver.invoke(
                library, selection["kernel_image_sha256"], b"".join(sources.values()),
                output[:len(plan)], transport_root / label)
            if native_wire != wire or evidence["status"] != "returned" or evidence["input_unchanged"] is not True:
                raise AssertionError("complete native opaque transport differs: " + label)
            invocation = json.loads((transport_root / label / "invocation.json").read_bytes())
            report["opaque_transport_cases"].append(dict(label=label, wire_bytes=len(wire), wire_sha256=sha(wire),
                windows=len(invocation["chunks"]), cpu_seconds=invocation["cpu_user_seconds"] + invocation["cpu_system_seconds"],
                elapsed_seconds=evidence["elapsed_seconds"], complete_original_bytes_equal=True,
                driver=ident(transport_root / label / "driver.json"),
                invocation=ident(transport_root / label / "invocation.json"),
                complete_output=ident(transport_root / label / "output.partial.bin")))
        report["cases"].append({"label": label, "expected_return": expected,
                                "metadata_sha256": sha(frame), "native_output_sha256": sha(output),
                                "wire_bytes": None if wire is None else len(wire),
                                "wire_sha256": None if wire is None else sha(wire)})

    try:
        run("single", {"a": b"x"})
        run("ordered", {"z": b"second", "a9_b": b"first\0\xff"})
        run("max-name", {"a" + "_9z" * 38 + "zz": b"x"})
        run("max-members", {f"m{i}": bytes([i]) for i in range(128)})
        run("empty", {})
        run("too-many-members", {f"m{i}": b"x" for i in range(129)})
        run("name-too-long", {"a" * 118: b"x"})
        for i in range(256):
            run(f"first-byte-{i:03}", {chr(i): b"x"})
            run(f"tail-byte-{i:03}", {"a" + chr(i): b"x"})
        for i, name in enumerate(("", "abc\n", "中文", "a\ud800", 1, None, b"a")):
            run(f"invalid-name-{i}", {name: b"x"})
        for i, raw in enumerate((b"", bytearray(b"x"), memoryview(b"x"), None, "x", b"x" * ((1 << 20) + 1))):
            run(f"invalid-source-{i}", {"a": raw})
        large = bytes(range(256)) * 4096
        run("max-member-bytes", {"a": large})
        names = [f"m{i:03}" for i in range(64)]
        overhead = 24 + sum(30 + len(name) for name in names)
        exact = {name: large for name in names[:-1]}
        exact[names[-1]] = large[:-overhead]
        run("exact-64mib", exact)
        exact[names[-1]] += b"x"
        run("over-64mib-by-one", exact)
        over = {name: large for name in names}
        run("late-name-before-total", {**over, "BAD": b"x"})
        run("late-source-before-total", {**over, "last": b""})
        run("earlier-source-before-later-name", {"first": b"", "BAD": b"x"})
        run("same-entry-name-before-source", {"BAD": b""})
        valid = capture({"a": b"x"})
        for i, raw in enumerate((b"", valid[:31], valid[:-1], valid + b"x", bytes(20513))):
            run(f"metadata-truncated-or-extra-{i}", frame=raw, error=0xffffffff)
        for offset, value in ((0, 0), (0, 2), (16, 1), (24, 1), (65, 1), (191, 255)):
            raw = bytearray(valid)
            raw[offset] = value
            run(f"metadata-reserved-{offset}-{value}", frame=bytes(raw), error=0xffffffff)
        for count in (0, 129, (1 << 64) - 1):
            run(f"metadata-count-{count}", frame=struct.pack("<QQQQ", 1, count, 0, 0), error=0xfffffff0)
        for label, offset, value, code in (("name-flag", 32, 2, 0xfffffff1), ("raw-flag", 40, 2, 0xfffffff2),
                                           ("name-u64", 48, (1 << 64) - 1, 0xfffffff1),
                                           ("raw-u64", 56, (1 << 64) - 1, 0xfffffff2)):
            raw = bytearray(valid)
            struct.pack_into("<Q", raw, offset, value)
            run(label, frame=bytes(raw), error=code)
        run("capacity-zero", frame=valid, error=0xfffffffe, capacity=0)
        run("capacity-short", frame=valid, error=0xfffffffe, capacity=223)
        run("capacity-exact", {"a": b"x"}, capacity=224)
        run("workspace-rejected", frame=valid, error=0xffffffff, workspace=1)
        run("invalid-before-capacity", frame=capture({"BAD": b""}), error=0xfffffff1, capacity=0)
        lock = json.loads((args.oracle / "hia/toolchain.json").read_bytes())
        prepared = {}
        for name in [*lock["modules"], *lock.get("platform_components", [])]:
            raw = (args.oracle / "hia" / (name + ".hepta")).read_bytes()
            parsed = assemble_program(raw)
            prepared[name] = object_source(raw, parsed.as_dict())
        run("current-complete-prepared-source-inventory", prepared)
        report["current_inventory"] = {"modules": len(lock["modules"]),
                                       "platform_components": len(lock.get("platform_components", [])),
                                       "source_sha256": {k: sha(v) for k, v in prepared.items()}}
        labels = [row["label"] for row in report["cases"]]
        if len(labels) != 563 or len(set(labels)) != 563 or sha(
                json.dumps(labels, separators=(",", ":")).encode()) != LABELS_SHA:
            raise AssertionError("the original complete 563-case population changed")
        run_edges(args.output, library, invoke, package, expected_plan, transport_driver, started,
                  report["opaque_raw_cases"], report["opaque_transport_cases"])
        if len(report["opaque_transport_cases"]) != 72 or len(report["opaque_raw_cases"]) != 273:
            raise AssertionError("the complete opaque native population changed")
        if time.monotonic() - started >= 600:
            raise TimeoutError("component qualification cumulative 600-second budget")
        if any(sha(path.read_bytes()) != digest for path, digest in captured.items()):
            raise AssertionError("source-layout qualification inputs changed")
        report["inputs_unchanged"] = True
        report["passed"] = True
    finally:
        report["case_count"] = report["native_calls"] = len(report["cases"])
        report["opaque_transport_case_count"] = len(report["opaque_transport_cases"])
        report["opaque_raw_case_count"] = len(report["opaque_raw_cases"])
        report["opaque_transport_native_calls"] = sum(row["windows"] for row in report["opaque_transport_cases"])
        report["complete_native_calls"] = (report["native_calls"] + report["opaque_transport_native_calls"]
                                           + report["opaque_raw_case_count"])
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": report["passed"], "cases": report["case_count"], "product_qualified": False}))


if __name__ == "__main__":
    main()
