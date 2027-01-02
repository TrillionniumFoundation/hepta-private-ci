"""Recheck complete opaque source transport under the original package budget."""
import ast
import hashlib
import math
from pathlib import Path
import struct

from native_source_batches import decode, exact, require, sha

MODE = "native-hia-source-package-window-v1"
CAPACITY = 1 << 20
WINDOW = CAPACITY - 64 - (32 + 192 * 128)
LINUX_LIMITS = {"0": [10, 10], "9": [256 << 20, 256 << 20],
                "3": [8 << 20, 8 << 20], "1": [16 << 20, 16 << 20],
                "7": [32, 32], "4": [0, 0]}
FILES = ("driver.json", "invocation.json", "request.json", "observer.py",
         "opaque-source.bin", "plan.bin", "output.partial.bin", "stderr")


def _number(value, maximum, message):
    require(type(value) in (int, float) and math.isfinite(value)
            and 0 <= value <= maximum, message)


def _same(actual, expected):
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        return set(actual) == set(expected) and all(_same(actual[k], v) for k, v in expected.items())
    if type(expected) is list:
        return len(actual) == len(expected) and all(_same(a, b) for a, b in zip(actual, expected))
    return actual == expected


def _path(value, suffix):
    require(type(value) is str, "transport path must be a string")
    path = Path(value)
    require(path.is_absolute() and ".." not in path.parts
            and path.as_posix().endswith("/" + suffix), "transport original path differs")


def admit_transport(selected, directory, selection, recipe, wire, source_root):
    selected, directory, source_root = Path(selected), Path(directory), Path(source_root)
    inputs = {}

    def bind(path, expected):
        require(path.is_file() and not path.is_symlink(), "missing native transport evidence")
        raw = path.read_bytes()
        require(sha(raw) == expected, "native transport bytes differ: " + str(path))
        inputs[path] = expected
        return raw

    def document(path, expected):
        return decode(bind(path, expected))

    require(type(wire) is bytes and 24 <= len(wire) <= 64 << 20,
            "native transport complete output bound differs")
    require(recipe.get("transport_backend") == MODE
            and recipe.get("transport_input_unchanged") is True
            and recipe.get("transport_output_complete") is True,
            "native opaque transport was not completed")
    _number(recipe.get("package_cpu_seconds"), 10, "complete package CPU budget differs")
    _number(recipe.get("package_wall_seconds"), 20, "complete package wall budget differs")
    require(exact(recipe.get("package_budget_cpu_seconds"), 10)
            and exact(recipe.get("package_budget_wall_seconds"), 20),
            "complete metadata and opaque transport budgets differ")
    driver_source = bind(source_root / "experimental/native_source_package_layout/transport_execute.py",
                         selection["transport_driver_sha256"])
    observer_source = bind(source_root / "experimental/native_source_package_layout/transport_child.py",
                           selection["transport_observer_sha256"])
    bind(selected / "kernel.image.bin", selection["kernel_image_sha256"])
    require(bind(selected / "transport-execute.py", selection["transport_driver_sha256"])
            == driver_source and
            bind(selected / "transport-child.py", selection["transport_observer_sha256"])
            == observer_source, "captured transport programs differ from current selection")
    transport = directory / "transport"
    driver = document(transport / "driver.json", recipe["transport_driver_receipt_sha256"])
    invocation = document(transport / "invocation.json", recipe["transport_invocation_sha256"])
    request_raw = bind(transport / "request.json", recipe["transport_request_sha256"])
    request = decode(request_raw)
    source = bind(transport / "opaque-source.bin", recipe["transport_source_sha256"])
    plan = bind(transport / "plan.bin", recipe["layout_sha256"])
    require(bind(directory / "layout.bin", recipe["layout_sha256"]) == plan,
            "transport consumed another native layout")
    require(bind(transport / "observer.py", selection["transport_observer_sha256"])
            == observer_source, "transport observer changed")
    require(bind(transport / "output.partial.bin", sha(wire)) == wire,
            "transport did not emit the complete original package")
    require(bind(transport / "stderr", sha(b"")) == b"", "transport wrote stderr")
    count, reserved = struct.unpack_from("<QQ", wire, 8)
    require(wire[:8] == b"HIAREL01" and reserved == 0 and 1 <= count <= 128,
            "transport package header differs")
    cursor, opaque = 24, bytearray()
    for _ in range(count):
        require(cursor + 24 <= len(wire), "truncated source package header")
        label, mode, size = struct.unpack_from("<QQQ", wire, cursor)
        start = cursor + 24 + label
        require(7 <= label <= 123 and mode == 0o400 and 1 <= size <= CAPACITY
                and start + size <= len(wire), "source package member bound differs")
        opaque += wire[start:start + size]
        cursor = start + size
    require(cursor == len(wire) and source == bytes(opaque)
            and exact(recipe["transport_source_bytes"], len(source)),
            "captured opaque bytes differ from consumed package members")
    relative = directory.relative_to(selected).as_posix()
    require(relative == "." or (relative.startswith("packages/")
            and len(relative) == 15 and relative[9:].isdigit()), "transport package namespace differs")
    namespace = "native-source-layout" + ("" if relative == "." else "/" + relative) + "/transport"
    for value, suffix in ((request.get("image"), "native-source-layout/kernel.image.bin"),
                          (request.get("source_capture"), namespace + "/opaque-source.bin"),
                          (request.get("plan"), namespace + "/plan.bin"),
                          (request.get("invocation"), namespace + "/invocation.json")):
        _path(value, suffix)
    identity = request.get("source_identity")
    require(type(identity) is dict and set(identity) == {"device", "inode", "bytes", "seals", "sha256"}
            and all(type(identity.get(key)) is int and identity[key] >= 0 for key in ("device", "inode"))
            and identity["inode"] > 0 and exact(identity["bytes"], len(source))
            and exact(identity["seals"], 15) and identity["sha256"] == sha(source),
            "immutable opaque source identity differs")
    require(type(request.get("source_fd")) is int and request["source_fd"] >= 3,
            "transport did not receive an inherited source descriptor")
    expected_request = {"schema": "codex.hia.source-package-transport-request.v1",
                        "image_sha256": selection["kernel_image_sha256"],
                        "source_sha256": sha(source), "source_bytes": len(source),
                        "plan_sha256": sha(plan)}
    require(set(request) == {*expected_request, "image", "source_fd", "source_identity",
                            "source_capture", "plan", "invocation"}
            and all(exact(request.get(k), v) for k, v in expected_request.items()),
            "transport request or source identity differs")
    expected = {
        "schema": "codex.hia.source-package-transport-invocation.v1", "status": "returned",
        "request_sha256": sha(request_raw), "image_sha256": selection["kernel_image_sha256"],
        "source_sha256": sha(source), "source_bytes": len(source), "source_identity": identity,
        "source_capture": request["source_capture"], "plan_sha256": sha(plan), "plan_bytes": len(plan),
        "input_unchanged": True, "ordered_coverage": True, "dumpable": 0,
        "per_buffer_capacity": CAPACITY, "maximum_window_bytes": WINDOW, "workspace_bytes": 0,
        "one_process_for_complete_operation": True, "per_segment_limit_reset": False,
        "runtime_python": True, "runtime_linker": False, "producer_executed": False,
        "forbidden_compiler_modules_loaded": [], "limits": LINUX_LIMITS,
    }
    names = {"sha", "require", "span", "plan_extent", "layout", "frame", "validate_invocation"}
    require(all(_same(invocation.get(k), v) for k, v in expected.items()),
            "transport nested identity or resource types differ")
    functions = [n for n in ast.parse(driver_source).body
                 if isinstance(n, ast.FunctionDef) and n.name in names]
    require(len(functions) == len(names) and {n.name for n in functions} == names,
            "transport receipt validator functions differ")
    context = {"struct": struct, "hashlib": hashlib, "CAPACITY": CAPACITY, "WINDOW": WINDOW}
    exec(compile(ast.Module(body=functions, type_ignores=[]), "fixed-transport-validator", "exec"), context)
    chunks = context["validate_invocation"](invocation, expected, wire, source, plan)
    require(set(invocation) == {*expected, "output_sha256", "output_bytes", "chunks", "final_offset",
                               "pid", "process_start_ticks", "proc_limits", "elapsed_ns",
                               "cpu_user_seconds", "cpu_system_seconds"}
            and all(len(chunk) == 17 for chunk in chunks), "transport invocation inventory differs")
    require(type(invocation.get("proc_limits")) is str and "Max cpu time" in invocation["proc_limits"],
            "transport original process limits capture differs")
    require(type(recipe.get("transport_window_count")) is int
            and recipe["transport_window_count"] == len(chunks), "transport window count differs")
    for key in ("cpu_user_seconds", "cpu_system_seconds"):
        _number(invocation.get(key), 10, "transport actual CPU observation differs")
    require(invocation["cpu_user_seconds"] + invocation["cpu_system_seconds"] <= 10,
            "transport cumulative CPU exceeded its original budget")
    _number(invocation.get("elapsed_ns"), 20_000_000_000, "transport child wall budget differs")
    require(type(invocation["elapsed_ns"]) is int
            and sum(chunk["native_elapsed_ns"] for chunk in chunks) <= invocation["elapsed_ns"],
            "transport cumulative native timing differs")
    require(invocation["cpu_user_seconds"] + invocation["cpu_system_seconds"] <= recipe["package_cpu_seconds"],
            "complete package CPU counter omitted its native observer")
    fixed = {"schema": "codex.hia.source-package-transport-driver.v1", "status": "returned",
             "observer_sha256": selection["transport_observer_sha256"],
             "image_sha256": selection["kernel_image_sha256"], "source_sha256": sha(source),
             "source_bytes": len(source), "plan_sha256": sha(plan), "plan_bytes": len(plan),
             "budget_wall_seconds": 20, "budget_cpu_seconds": 10,
             "segments_share_one_process": True, "per_segment_limit_reset": False,
             "runtime_python": True, "runtime_linker": False, "producer_executed": False,
             "budget_scope": "one child CPU limit; one cumulative transport deadline including host custody",
             "request_sha256": sha(request_raw), "source_identity": identity, "returncode": 0,
             "output_bytes": len(wire), "output_sha256": sha(wire), "chunks": len(chunks),
             "invocation_sha256": recipe["transport_invocation_sha256"], "pid": invocation["pid"],
             "process_start_ticks": invocation["process_start_ticks"], "ordered_coverage": True,
             "final_offset": len(wire), "input_unchanged": True, "stdout_sha256": sha(wire),
             "stdout_bytes": len(wire), "stderr_sha256": sha(b""), "stderr_bytes": 0,
             "stdout_file": "output.partial.bin", "source_file": "opaque-source.bin", "plan_file": "plan.bin"}
    require(all(_same(driver.get(k), v) for k, v in fixed.items()),
            "transport driver, complete output or cumulative budget differs")
    require(set(driver) == {*fixed, "command", "removed_selector_keys", "runtime_job_id", "elapsed_seconds"},
            "transport driver inventory differs")
    _number(driver.get("elapsed_seconds"), 20, "transport driver wall budget differs")
    require(driver["elapsed_seconds"] <= recipe["package_wall_seconds"],
            "complete package wall counter omitted opaque transport")
    removed = driver.get("removed_selector_keys")
    require(type(removed) is list and all(type(key) is str and key.startswith("HEPTA_")
            and key != "HEPTA_RUNTIME_JOB_ID" for key in removed)
            and removed == sorted(set(removed)), "transport selector environment capture differs")
    require(driver.get("runtime_job_id") is None or type(driver.get("runtime_job_id")) is str,
            "transport runtime job identity differs")
    command = driver.get("command")
    require(type(command) is list and len(command) == 6 and command[1:4] == ["-I", "-S", "-B"],
            "transport observer argv differs")
    require(type(command[0]) is str and Path(command[0]).is_absolute()
            and ".." not in Path(command[0]).parts, "transport Python path differs")
    interpreter = Path(command[0]).name
    require(interpreter.startswith("python3") and all(c.isdigit() or c == "." for c in interpreter[7:]),
            "transport interpreter identity differs")
    _path(command[4], namespace + "/observer.py")
    _path(command[5], namespace + "/request.json")
    return inputs
