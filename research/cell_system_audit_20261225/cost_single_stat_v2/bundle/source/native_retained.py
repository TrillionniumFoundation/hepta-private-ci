"""Check one actual bounded native return; no ctypes or numerical reexecution."""
import pathlib
from bindings import require, integer, pinned, pin, read, decode, sha, put

LIBRARIES = {
    "eligibility": ("be34e0c89ed0d670de1922dc5969e2339743aa47c6c4367e7a34bbe5f8ca10c8", 2120, 1736),
    "update": ("c6c4ed10821f92f5ded74ae07bc4d6840a66457d26c314b004dd51f8c7448300", 5584, 592),
}
PREFIX, SUFFIX = b"\xd3"*32, b"\x3d"*32

def unpack(value, size):
    require(type(value) is str and len(value) == 2*(size+64), "complete bounded raw native allocation")
    raw = bytes.fromhex(value)
    require(raw[:32] == PREFIX and raw[-32:] == SUFFIX, "actual guarded allocation")
    return raw, raw[32:-32]

def completed(directory, prepared, library_pin, source_manifest_pin, dispatch_pin):
    """A process failure/missing return stops upstream; it is never recounted zero."""
    directory = pathlib.Path(directory)
    role = prepared["role"]
    require(role in LIBRARIES and prepared["native_reserved"] == 1, "one prepaid actual call")
    expected_library, input_size, output_size = LIBRARIES[role]
    require(library_pin["sha256"] == expected_library, "original qualified HIA library")
    pinned(library_pin, 131072)
    pinned(source_manifest_pin, 1048576)
    input_raw = pinned(prepared["input"], 8192)
    require(len(input_raw) == input_size and prepared["output_bytes"] == output_size
            and prepared["workspace_bytes"] == 0
            and prepared["expected_return_u32"] == output_size, "original complete ABI shape")
    dispatch = decode(pinned(dispatch_pin, 65536))
    require(dispatch["schema"] == "hepta.learn.har.a4-native-dispatch.v2"
            and dispatch["input"] == prepared["input"] and dispatch["provenance"] == prepared["provenance"]
            and dispatch["library"] == library_pin and dispatch["source_manifest"] == source_manifest_pin
            and dispatch["role"] == role and dispatch["attempt"] == 1
            and dispatch["automatic_retries"] == 0, "original reviewed scientific child dispatch")
    process = decode(read(directory / "PROCESS_RESULT.json", 65536))
    command = decode(pinned(process["command"],65536))
    require(command["original_context"] == dispatch_pin and process["returncode"] == 0
            and process["timed_out"] is False and process["actual_child_exit_observed"] is True
            and process["status"] == "COMPLETE",
            "original child really returned, no timeout replacement")
    before = decode(read(directory / "F0_BEGIN.json", 32768))
    after = decode(read(directory / "F0_RETURN.json", 32768))
    require(before["schema"] == "hepta.learn.a1.native-intent.v1"
            and before["native_calls_planned_here"] == 1 and before["ctypes_return"] == "c_uint32"
            and before["source_sha256"] == sha(input_raw) and before["source_bytes"] == input_size
            and before["library_sha256"] == expected_library and before["output_length"] == output_size
            and before["workspace_length"] == 0
            and before["scientific_dispatch"] == dispatch_pin
            and before["original_clock"] == dispatch["original_clock"],
            "actual pre-f0 dispatch/input/clock and original library")
    require(after["schema"] == "hepta.learn.a1.native-reply.v1"
            and after["native_confirmed"] == 1 and after["return_u32"] == output_size,
            "one actual successful f0 return")
    source_before, source_body = unpack(before["source_before_hex"], input_size)
    source_after, _ = unpack(after["source_after_hex"], input_size)
    output_before, output_initial = unpack(before["output_before_hex"], output_size)
    output_after, output_body = unpack(after["output_after_hex"], output_size)
    workspace_before, workspace_initial = unpack(before["workspace_before_hex"], 1)
    workspace_after, _ = unpack(after["workspace_after_hex"], 1)
    require(source_body == input_raw and source_before == source_after
            and output_initial == b"\xa5"*output_size and workspace_initial == b"\xa5"
            and workspace_before == workspace_after, "original input/redzones/workspace unchanged")
    stdout, stderr = read(directory / "STDOUT.log", 65536), read(directory / "STDERR.log", 65536)
    require(len(stdout) == process["stdout"]["bytes"] and sha(stdout) == process["stdout"]["sha256"]
            and len(stderr) == process["stderr"]["bytes"] and sha(stderr) == process["stderr"]["sha256"]
            and decode(stdout) == after, "actual process stdout equals original raw return")
    for key in ("f0_cpu_ns", "f0_wall_ns", "peak_rss_bytes"):
        integer(after[key], 0, (1 << 63)-1, "actual retained native cost")
    # Copy only the actual returned output extent; never synthesize expected numbers.
    target = directory / "OUTPUT.bin"
    output_pin = pin(target, 8192) if target.exists() else put(target, output_body, 8192)
    require(pinned(output_pin, 8192) == output_body, "retained output equals actual native return bytes")
    return {"role": role, "input": prepared["input"], "provenance": prepared["provenance"],
            "dispatch": dispatch_pin, "process": pin(directory / "PROCESS_RESULT.json", 65536),
            "begin": pin(directory / "F0_BEGIN.json", 32768), "return": pin(directory / "F0_RETURN.json", 32768),
            "output": output_pin, "library": library_pin, "native_confirmed": 1,
            "f0_cpu_ns": after["f0_cpu_ns"], "f0_wall_ns": after["f0_wall_ns"],
            "f0_timing_not_added_again_to_outer_process_cost": True,
            "new_native_calls_by_checker": 0, "runtime_authority": False}
