"""One owned call through the existing pinned HIA adapter; no retry or fallback."""
from pathlib import Path
import sys

from ..binary_stopping_field_20261231 import arbitrary_solver, field, finite_observation
from ..integer_mass_bellman_20261231 import compiler
from ..integer_mass_bellman_native_20261231 import layout, raw
from . import adapter, admission, bridge



def admission_workload(request):
    """Freeze the actual three original-adapter cases, including complete buffers."""
    if type(request) is not bridge.BoundRequest:
        raise TypeError("exact bound request required")
    outside = bytearray(request.config)
    raw.put32(outside, 32, layout.D+1)
    examples = ((request.config, 0), (b"BAD!"+request.config[4:], 10), (bytes(outside), 11))
    cases = [dict(function=adapter.FUNCTION,
        arguments=[dict(bytes_hex=config.hex()), dict(bytes_hex=request.query.hex()),
                   dict(bytes_hex=request.before.hex())],
        expected=dict(status="returned", values=[status])) for config, status in examples]
    return dict(schema="hepta.hia.agent.workload.v2",
        foreign_buffer_exports=[dict(function=adapter.FUNCTION, max_buffer_bytes=262144)],
        cases=cases, warmup_iterations=0, repetitions=1)

def freeze_protocol(request):
    """Freeze this exact source closure and complete-head request before construction."""
    if type(request) is not bridge.BoundRequest:
        raise TypeError("exact bound request required")
    root = Path(__file__).resolve().parents[3]
    modules = (arbitrary_solver, field, finite_observation, compiler, adapter, admission, layout, raw, bridge)
    files = {Path(__file__).resolve(), adapter.SOURCE_FILE.resolve(strict=True)}
    for module in modules:
        files.add(Path(module.__file__).resolve())
    packages = {"tools", "tools.hcsn", __package__}
    packages.update(module.__package__ for module in modules)
    for name in packages:
        filename = getattr(sys.modules.get(name), "__file__", None)
        if filename:
            files.add(Path(filename).resolve())
    if any(not path.is_relative_to(root) for path in files):
        raise ValueError("binding source escaped the frozen tree")
    sources = {str(path.relative_to(root)): adapter.identity(path.read_bytes())
               for path in sorted(files)}
    return adapter.canonical(dict(schema="hepta.finite-observation-bulk-native-one-call.v1", profile=adapter.PROFILE,
        binding_identity=request.identity, sources=sources,
        admission_workload=adapter.identity(adapter.canonical(admission_workload(request))+b"\n"),
        source_sha256=adapter.SOURCE_SHA, image=dict(adapter.IMAGE),
        planned_owned_calls=1, planned_build_admission_native_calls=6,
        maximum_total_native_calls=7, automatic_retry=False,
        rejection_before_constructor_native_calls=0,
        rejection_after_constructor_may_already_include_six_native_calls=True,
        planned_compiler_emissions=2, planned_reference_cases=6,
        reference_steps_per_case=10_000_000,
        native_wall_budget_ms=dict(admission_two_roles_shared=5000, owned_call_separate=5000),
        original_instance_requires_fresh_process=True,
        scope="one complete unpruned <=3-step subtree from the exact selected finite-head row",
        owner_currentness_verified=False, native_profile_qualified=False))


def invoke_once(native, request, protocol_bytes):
    """Retain complete head and intent before the first and only owned invocation.

    Create NativeIntegerBellmanBulkV1 separately using sha256(protocol_bytes) and
    admission_workload(request)["cases"]. Its
    constructor performs six admission calls. This function does not create a
    second service instance, and never automatically repeats an unknown call.
    """
    if type(native) is not adapter.NativeIntegerBellmanBulkV1 or type(request) is not bridge.BoundRequest:
        raise TypeError("original native adapter and exact bound request required")
    if type(protocol_bytes) is not bytes or protocol_bytes != freeze_protocol(request):
        raise ValueError("exact pre-frozen source closure and head/state protocol required")
    protocol_sha = adapter.identity(protocol_bytes)["sha256"]
    if (native.protocol_sha256 != protocol_sha
            or native.receipt.get("protocol_sha256") != protocol_sha
            or native.receipt.get("source", {}).get("sha256") != adapter.SOURCE_SHA
            or native.receipt.get("image") != adapter.IMAGE):
        raise ValueError("protocol, source and image must match the original instance")
    if native.sequence != 0 or native.fenced or native.owner is None:
        raise ValueError("fresh open instance with no previous owned attempt required")
    if (native.workdir/"ADMISSION_WORKLOAD.json").read_bytes() != (
            adapter.canonical(admission_workload(request))+b"\n"):
        raise ValueError("actual build admission workload differs from the frozen three cases")
    directory = native.workdir/"finite_observation_binding"
    request_key, created = adapter.REQUEST_PREFIX+"/1", False
    try:
        directory.mkdir(exist_ok=False)
        created = True
        adapter.syncdir(directory.parent)
        adapter.write_bytes(directory/"PROTOCOL.json", protocol_bytes)
        adapter.write_bytes(directory/"HEAD.json", request.payload)
        adapter.save(directory/"INTENT.json", dict(binding=request.binding(),
            binding_identity=request.identity, protocol_sha256=protocol_sha,
            request_key=request_key, planned_owned_calls=1, automatic_retry=False,
            head_membership_only=True, physical_observation_not_attested=True))
        code, after, receipt = native.invoke(request.config, request.query,
                                             request.before, request_key)
        checked = bridge.inspect_retained(request, receipt, [request.config, request.query, after])
        adapter.save(directory/"DONE.json", dict(status=code, checked=checked,
            request_key=request_key, protocol_sha256=protocol_sha,
            original_native_receipt=adapter.identity(adapter.canonical(receipt))))
        return checked, receipt
    except BaseException as error:
        native.fenced = True
        if created:
            try:
                adapter.save(directory/"BRIDGE_FAILURE.json", dict(type=type(error).__name__,
                    error=str(error), request_key=request_key,
                    recovery="inspect this same owned attempt; never automatically replay"))
            except BaseException as secondary:
                error.add_note("bridge failure retention also failed: " + repr(secondary))
        raise
