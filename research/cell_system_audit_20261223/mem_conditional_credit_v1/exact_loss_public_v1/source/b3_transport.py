"""Task-owned compiler transport derived from the pinned original B3 loader.

This file intentionally imports no HIA parser, verifier, authoring aid, emitter,
or object writer. It copies bytes, maps a supplied native image, and calls its
three-buffer entrypoint. It is a qualification helper, not a security sandbox
or a public service for running arbitrary submitted executable files.
"""
import ctypes
import fcntl
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
import resource
import sys
import time

MAX_BYTES = 1 << 20


def main():
    if not __debug__:
        raise RuntimeError("optimized transport is not admitted")
    request = json.loads(Path(sys.argv[1]).read_text())
    if (request.get("format") != "flat-x86-64"
            or request.get("image_sha256") != "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
            or request.get("capacity") != MAX_BYTES or request.get("workspace_size") != MAX_BYTES
            or request.get("observe_trap_writes", False) is not False
            or request.get("workspace_fill", 0) != 0 or "output_initial_hex" in request):
        raise RuntimeError("request is outside the retained B3 compiler profile")
    if Path(request["output"]).exists() or Path(request["before_call_marker"]).exists():
        raise RuntimeError("compiler output or call marker already exists")
    core_before = list(resource.getrlimit(resource.RLIMIT_CORE))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    # Linux may still invoke a piped system crash handler with RLIMIT_CORE=0.
    # Deliberate UD2 witnesses must remain real SIGILL failures without spawning
    # host crash collectors or copying caller buffers into diagnostic dumps.
    process_libc = ctypes.CDLL(None, use_errno=True)
    process_libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    process_libc.prctl.restype = ctypes.c_int
    if process_libc.prctl(4, 0, 0, 0, 0) or process_libc.prctl(3, 0, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "disable disposable native child core dumps")
    requested = {
        "CPU": (resource.RLIMIT_CPU, 10), "AS": (resource.RLIMIT_AS, 256 << 20),
        "STACK": (resource.RLIMIT_STACK, 8 << 20), "FSIZE": (resource.RLIMIT_FSIZE, MAX_BYTES),
        "NOFILE": (resource.RLIMIT_NOFILE, 32),
    }
    actual_limits = {"CORE": {"before": core_before, "after": list(resource.getrlimit(resource.RLIMIT_CORE))}}
    for name, (kind, ceiling) in requested.items():
        old = resource.getrlimit(kind)
        actual_limits[name] = {"before": list(old)}
        if name == "FSIZE" and any(x != resource.RLIM_INFINITY and x < MAX_BYTES for x in old):
            raise RuntimeError("inherited FSIZE cannot retain the fixed 1-MiB compiler output")
    for name, (kind, ceiling) in requested.items():
        old = tuple(actual_limits[name]["before"])
        hard = ceiling if old[1] == resource.RLIM_INFINITY else min(old[1], ceiling)
        soft = min(hard, ceiling if old[0] == resource.RLIM_INFINITY else old[0])
        resource.setrlimit(kind, (soft, hard))
        actual_limits[name]["after"] = list(resource.getrlimit(kind))
        if tuple(actual_limits[name]["after"]) != (soft, hard):
            raise RuntimeError("resource limit readback differs")
    image = Path(request["image"]).read_bytes()
    source = Path(request["source"]).read_bytes()
    assert sha256(image).hexdigest() == request["image_sha256"]
    assert sha256(source).hexdigest() == request["source_sha256"]
    assert len(image) == 679927 and len(source) <= MAX_BYTES
    capacity, workspace_size = request["capacity"], request["workspace_size"]
    assert type(capacity) is int and 0 <= capacity <= MAX_BYTES
    assert type(workspace_size) is int and 0 <= workspace_size <= MAX_BYTES
    signature = [ctypes.c_void_p, ctypes.c_uint64] * 3
    if request["format"] in {"seed-shared", "linked-selfhost"}:
        # Seal the exact checked seed bytes before handing them to the loader.
        fd = os.memfd_create("hia-bootstrap-seed", os.MFD_ALLOW_SEALING)
        try:
            offset = 0
            while offset < len(image):
                offset += os.write(fd, image[offset:])
            # Linux UAPI values are used when this Python build omits the names.
            all_seals = 0x0f  # SEAL_SEAL | SEAL_SHRINK | SEAL_GROW | SEAL_WRITE
            fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), all_seals)
            assert fcntl.fcntl(fd, getattr(fcntl, "F_GET_SEALS", 1034)) & all_seals == all_seals
            library = ctypes.CDLL("/proc/self/fd/" + str(fd), mode=os.RTLD_LOCAL | os.RTLD_NOW)
            entry = library.f0
            entry.argtypes, entry.restype = signature, ctypes.c_uint64
        finally:
            os.close(fd)
    else:
        assert request["format"] == "flat-x86-64"
        mapped = mmap.mmap(-1, len(image), prot=mmap.PROT_READ | mmap.PROT_WRITE)
        mapped.write(image)
        address = ctypes.addressof(ctypes.c_char.from_buffer(mapped))
        libc = ctypes.CDLL(None, use_errno=True)
        libc.mprotect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
        libc.mprotect.restype = ctypes.c_int
        if libc.mprotect(address, len(image), mmap.PROT_READ | mmap.PROT_EXEC):
            raise OSError(ctypes.get_errno(), "mprotect")
        entry = ctypes.CFUNCTYPE(ctypes.c_uint64, *signature)(address)
    source_array = ctypes.create_string_buffer(source, max(1, len(source)))
    output_initial = bytes.fromhex(request["output_initial_hex"]) if "output_initial_hex" in request else bytes([0xa5]) * capacity
    assert len(output_initial) == capacity
    workspace_initial = bytes([request.get("workspace_fill", 0)]) * workspace_size
    if request.get("observe_trap_writes", False):
        # Qualification-only observation: a shared file keeps actual output bytes
        # observable after UD2 terminates this child. No signal is intercepted.
        fd = os.open(request["output"], os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.ftruncate(fd, max(1, capacity))
            shared_output = mmap.mmap(fd, max(1, capacity), flags=mmap.MAP_SHARED,
                                      prot=mmap.PROT_READ | mmap.PROT_WRITE)
            shared_output[:capacity] = output_initial
            output = (ctypes.c_char * max(1, capacity)).from_buffer(shared_output)
        finally:
            os.close(fd)
    else:
        output = ctypes.create_string_buffer(output_initial, max(1, capacity))
    workspace = ctypes.create_string_buffer(workspace_initial, max(1, workspace_size))
    forbidden = [name for name in sys.modules if name.startswith("hepta.") or name.startswith("generate_hia_")]
    assert not forbidden, forbidden
    with Path(request["before_call_marker"]).open("xb") as stream:
        stream.write(b"ORIGINAL_B3_CALL_MAY_BEGIN\n")
        stream.flush()
        os.fsync(stream.fileno())
    started = time.monotonic_ns()
    returned = entry(source_array, len(source), output, capacity, workspace, workspace_size)
    elapsed = time.monotonic_ns() - started
    output_bytes, workspace_bytes = output.raw[:capacity], workspace.raw[:workspace_size]
    if request.get("observe_trap_writes", False):
        shared_output.flush()
    else:
        with Path(request["output"]).open("xb") as stream:
            stream.write(output_bytes)
            stream.flush()
            os.fsync(stream.fileno())
    fields = {str(i): int.from_bytes(workspace_bytes[i:i + 8], "little")
              for i in (0, 8, 16, 24, 40, 48, 56, 64, 72, 80, 88, 96, 104, 112, 224, 248, 1024)
              if workspace_size >= i + 8}
    print(json.dumps({
        "status": "returned", "result_u64": returned,
        "abi_status": returned >> 32,
        "return_encoding": "packed-ABI-status-and-u32" if request["format"] == "seed-shared" else "zero-extended-u32",
        "core_u32": returned & 0xffffffff,
        "source_sha256": sha256(source).hexdigest(),
        "image_sha256": sha256(image).hexdigest(),
        "output_sha256": sha256(output_bytes).hexdigest(),
        "source_unchanged": source_array.raw[:len(source)] == source,
        "output_unchanged": output_bytes == output_initial,
        "workspace_header": fields, "native_elapsed_ns": elapsed,
        "forbidden_compiler_modules_loaded": forbidden,
        "loader_operations": "copy; sealed shared loader or RW-to-RX mmap; fixed ABI call",
        "limits": actual_limits, "core_dumpable": False,
        "output_capacity": capacity, "workspace_bytes": workspace_size,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
