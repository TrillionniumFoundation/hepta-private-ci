"""Labelled, non-executed transport records for isolated admission unit tests.

No kernel, process, memfd or resource observation is executed here. These inputs
cannot establish product qualification; the actual ABI gate remains independent.
"""
import ast
import hashlib
from pathlib import Path
import struct
import time

from native_source_transport_admission import CAPACITY, LINUX_LIMITS, WINDOW


def attach(owner, fixture, layout, package, encoded):
    hia = Path(__file__).resolve().parents[1]
    root = hia / "experimental/native_source_package_layout"
    driver = (root / "transport_execute.py").read_bytes()
    observer = (root / "transport_child.py").read_bytes()
    sha = lambda raw: hashlib.sha256(raw).hexdigest()
    context = {"struct": struct, "hashlib": hashlib, "CAPACITY": CAPACITY, "WINDOW": WINDOW}
    names = {"sha", "require", "span", "frame"}
    functions = [node for node in ast.parse(driver).body if isinstance(node, ast.FunctionDef) and node.name in names]
    owner.assertEqual({node.name for node in functions}, names)
    exec(compile(ast.Module(body=functions, type_ignores=[]), "labelled-transport-fixture", "exec"), context)
    for name, raw in (("transport_execute.py", driver), ("transport_child.py", observer)):
        path = fixture.source / "experimental/native_source_package_layout" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    (layout.directory / "transport-execute.py").write_bytes(driver)
    (layout.directory / "transport-child.py").write_bytes(observer)
    layout.config.update(transport_driver_sha256=sha(driver), transport_observer_sha256=sha(observer))
    selection = encoded(layout.config)
    (fixture.source / "native_source_layout.selection.json").write_bytes(selection)
    (layout.directory / "selection.json").write_bytes(selection)
    fixture.transport_calls_fixture = []

    def invoke(image, image_digest, source, plan, directory, *, deadline):
        owner.assertGreater(deadline, time.monotonic())
        group = fixture.groups[len(fixture.transport_calls_fixture)]
        fixture.transport_calls_fixture.append(list(group))
        owner.assertEqual(source, b"".join(group.values()))
        output = package(group)
        directory.mkdir(parents=True, exist_ok=False)
        identity = dict(device=0, inode=1, bytes=len(source), seals=15, sha256=sha(source))
        request = dict(schema="codex.hia.source-package-transport-request.v1",
            image=str(image), image_sha256=image_digest, source_fd=3, source_identity=identity,
            source_capture=str(directory / "opaque-source.bin"), source_sha256=sha(source), source_bytes=len(source),
            plan=str(directory / "plan.bin"), plan_sha256=sha(plan), invocation=str(directory / "invocation.json"))
        request_raw = encoded(request)
        chunks = []
        for offset in range(0, len(output), WINDOW):
            count = min(WINDOW, len(output) - offset)
            raw = context["frame"](source, plan, offset, count)
            actual = output[offset:offset + count]
            chunks.append(dict(offset=offset, written=count, total=len(output), sha256=sha(actual),
                native_elapsed_ns=0, pid=1, process_start_ticks=1, input_unchanged=True,
                request_tail_guards_unchanged=True, output_guards_unchanged=True, workspace_guards_unchanged=True,
                input_bytes=len(raw), input_sha256=sha(raw), output_capacity=CAPACITY,
                output_buffer_sha256=sha(actual + b"\xa5" * (CAPACITY - count)), abi_status=0, workspace_bytes=0))
        invocation = dict(schema="codex.hia.source-package-transport-invocation.v1", status="returned",
            request_sha256=sha(request_raw), image_sha256=image_digest, source_sha256=sha(source), source_bytes=len(source),
            source_identity=identity, source_capture=request["source_capture"], plan_sha256=sha(plan), plan_bytes=len(plan),
            output_sha256=sha(output), output_bytes=len(output), chunks=chunks, input_unchanged=True,
            ordered_coverage=True, final_offset=len(output), pid=1, process_start_ticks=1, limits=LINUX_LIMITS,
            proc_limits="labelled non-executed fixture: Max cpu time", dumpable=0,
            per_buffer_capacity=CAPACITY, maximum_window_bytes=WINDOW, workspace_bytes=0,
            one_process_for_complete_operation=True, per_segment_limit_reset=False, elapsed_ns=0,
            cpu_user_seconds=0.0, cpu_system_seconds=0.0, forbidden_compiler_modules_loaded=[],
            runtime_python=True, runtime_linker=False, producer_executed=False)
        invocation_raw = encoded(invocation)
        driver_record = dict(schema="codex.hia.source-package-transport-driver.v1", status="returned",
            observer_sha256=sha(observer), image_sha256=image_digest, source_sha256=sha(source), source_bytes=len(source),
            plan_sha256=sha(plan), plan_bytes=len(plan), budget_wall_seconds=20, budget_cpu_seconds=10,
            segments_share_one_process=True, per_segment_limit_reset=False, runtime_python=True, runtime_linker=False,
            producer_executed=False, budget_scope="one child CPU limit; one cumulative transport deadline including host custody",
            stdout_file="output.partial.bin", source_file="opaque-source.bin", plan_file="plan.bin",
            command=["/labelled/python3", "-I", "-S", "-B", str(directory / "observer.py"), str(directory / "request.json")],
            request_sha256=sha(request_raw), source_identity=identity, removed_selector_keys=[], runtime_job_id=None,
            returncode=0, output_bytes=len(output), output_sha256=sha(output), chunks=len(chunks),
            invocation_sha256=sha(invocation_raw), pid=1, process_start_ticks=1, ordered_coverage=True,
            final_offset=len(output), input_unchanged=True, elapsed_seconds=0.0,
            stderr_sha256=sha(b""), stderr_bytes=0, stdout_sha256=sha(output), stdout_bytes=len(output))
        for name, raw in (("observer.py", observer), ("opaque-source.bin", source), ("plan.bin", plan),
                          ("request.json", request_raw), ("invocation.json", invocation_raw),
                          ("driver.json", encoded(driver_record)), ("output.partial.bin", output), ("stderr", b"")):
            (directory / name).write_bytes(raw)
        return driver_record, output

    layout.transport_invoke = invoke
