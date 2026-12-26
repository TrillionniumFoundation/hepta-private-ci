"""Consume both experimental transforms in the original FD and producer paths.

The existing qualified build supplies immutable compiler/producer/archive inputs.
New native transforms, FD archive/linking and the sealed native source CLI run
again. The copied full build receipt remains a byte-identity reference, not a
claim that this experimental driver is the production builder.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
HIA = HERE.parents[1]
OBSERVER_SHA = "1d298396e97b6d362bcd51121eff1d2f411305133fadb1c974477b2dd9052c29"
DRIVER_SHA = "09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hepta-root", type=Path, required=True)
    p.add_argument("--kernel-dir", type=Path, required=True)
    p.add_argument("--artifacts", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    calls = out / "calls"
    calls.mkdir()
    hepta = args.hepta_root.resolve(strict=True)
    ref = args.artifacts.resolve(strict=True)
    kernel_dir = args.kernel_dir.resolve(strict=True)
    captured = {}

    def capture(path, expected=None):
        path = Path(path)
        raw = path.read_bytes()
        if expected is not None and sha(raw) != expected:
            raise ValueError("input hash changed: " + str(path))
        captured[path] = raw
        return raw

    capture(hepta / "tools/hia_selfhost_child.py", OBSERVER_SHA)
    capture(hepta / "tools/qualify_hia_selfhost.py", DRIVER_SHA)
    capture(Path(__file__))
    sys.path[:0] = [str(HIA), str(hepta)]
    from tools.qualify_hia_selfhost import invoke
    import native_source_producer as producer

    build = json.loads(capture(ref / "build.json"))
    kernels = json.loads(capture(kernel_dir / "kernels-build.json"))
    if kernels["status"] != "built" or kernels["build_mode"] != "ordinary-native":
        raise ValueError("launcher construction requires explicit ordinary native auxiliary build")
    record = {"schema": "codex.hia.elf-remainders-consumption.v1", "status": "running",
              "production_integrated": False, "whole_native_delivery_qualified": False,
              "bootstrap": "reused exact qualified B3 and archive kernel, no new B1/B2/B3 claim",
              "source_build_sha256": sha(captured[ref / "build.json"]), "transforms": [], "commands": []}

    def observe(label, library, raw, capacity, wanted, expected=None, workspace=0):
        image = capture(library)
        result, output = invoke(calls, label, library, raw, image_format="linked-selfhost",
                                capacity=capacity, workspace_size=workspace)
        fields = {
            "status": "returned", "abi_status": 0, "return_encoding": "zero-extended-u32",
            "source_unchanged": True, "forbidden_compiler_modules_loaded": [],
            "input_sha256": sha(raw), "source_sha256": sha(raw), "input_bytes": len(raw),
            "artifact_sha256": sha(image), "image_sha256": sha(image),
            "runner_sha256": OBSERVER_SHA, "format": "linked-selfhost",
            "core_u32": wanted, "result_u64": wanted,
            "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "core_dumpable": False,
                       "stack_bytes": 8 << 20, "output_capacity": capacity, "workspace_bytes": workspace},
        }
        if any(type(result.get(k)) is not type(v) or result.get(k) != v for k, v in fields.items()):
            raise ValueError("official observer result differs: " + label)
        if type(output) is not bytes or len(output) != capacity or result.get("output_sha256") != sha(output):
            raise ValueError("official observer output custody differs")
        expected_buffer = bytes([0xA5]) * capacity if expected is None else expected + bytes([0xA5]) * (capacity - len(expected))
        if output != expected_buffer:
            raise ValueError("official observer bytes differ: " + label)
        row = {"case": label, "library_sha256": sha(image), "input_sha256": sha(raw),
               "input_bytes": len(raw), "output_capacity": capacity, "workspace_bytes": workspace,
               "result": wanted, "invocation_sha256": sha((calls / (label + ".receipt.json")).read_bytes()),
               "request_sha256": sha((calls / (label + ".request.json")).read_bytes())}
        record["transforms"].append(row)
        return output[:wanted] if wanted <= capacity else b""

    def command(argv, name):
        started = time.monotonic()
        result = subprocess.run(argv, capture_output=True, timeout=60)
        (out / (name + ".stdout")).write_bytes(result.stdout)
        (out / (name + ".stderr")).write_bytes(result.stderr)
        record["commands"].append({"argv": argv, "returncode": result.returncode,
                                   "elapsed_seconds": time.monotonic() - started})
        if result.returncode:
            raise RuntimeError("command failed: " + name)

    try:
        fd_source = capture(HIA / "fd_transfer_syscalls.S")
        launcher_source = capture(HIA / "native_producer_budget.S")
        command(["/usr/bin/as", "--64", str(HIA / "fd_transfer_syscalls.S"), "-o", str(out / "fd.raw.o")], "fd-as")
        command(["/usr/bin/as", "--64", "-o", str(out / "budget.o"), str(HIA / "native_producer_budget.S")], "launcher-as")
        products = {}
        for name, raw_path, reference_path, size in (
                ("fd_rename", out / "fd.raw.o", ref / "fd_transfer.adapter.o", 1176),
                ("launcher_text", out / "budget.o", ref / "native-producer/budget.bin", 244)):
            row = kernels["kernels"][name]
            library = kernel_dir / (name + ".so")
            capture(library, row["library_sha256"])
            raw = capture(raw_path)
            original_path = ref / ("fd_transfer.adapter.raw.o" if name == "fd_rename" else "native-producer/budget.o")
            if raw != capture(original_path):
                raise ValueError("fresh assembler object differs from frozen original")
            expected = capture(reference_path)
            products[name] = observe(name, library, raw, size + 23, size, expected)
            observe(name + "-max-capacity", library, raw, 1 << 20, size, expected)
            observe(name + "-short", library, raw, size - 1, 0xFFFFFFFE)
            observe(name + "-invalid", library, raw[:-1], size, 0xFFFFFFFF)
            observe(name + "-workspace", library, raw, size, 0xFFFFFFFF, workspace=1)

        consumed = out / "consumed-build"
        shutil.copytree(ref, consumed, copy_function=shutil.copy2)
        adapter = consumed / "fd_transfer.adapter.o"
        adapter.write_bytes(products["fd_rename"])
        policy = capture(ref / "fd_transfer.namespaced.o")
        archive_reference = capture(ref / "libcodex_hia_fd_transfer.a")
        archive_selection = json.loads(capture(HIA / "native_archive.selection.json"))
        archive_library = ref / "native-archive/kernel.so"
        capture(archive_library, archive_selection["kernel_library_sha256"])
        packet = struct.pack("<QQQQ", 1, 2, len(products["fd_rename"]), len(policy)) + products["fd_rename"] + policy
        archive = observe("fd-archive", archive_library, packet, len(products["fd_rename"]) + len(policy) + 512,
                          len(archive_reference), archive_reference)
        (consumed / "libcodex_hia_fd_transfer.a").write_bytes(archive)
        command(["/usr/bin/ld", "-m", "elf_x86_64", "-shared", "-Bsymbolic", "-z", "defs",
                 "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
                 "--undefined=codex_hia_fd_transfer", str(consumed / "libcodex_hia_fd_transfer.a"),
                 "-o", str(consumed / "libcodex_hia_fd_transfer.so")], "fd-link")
        compared = {}
        for name in ("fd_transfer.adapter.o", "libcodex_hia_fd_transfer.a", "libcodex_hia_fd_transfer.so"):
            fresh = (consumed / name).read_bytes()
            if fresh != capture(ref / name):
                raise ValueError("new FD pipeline differs from qualified original: " + name)
            compared[name] = {"bytes": len(fresh), "sha256": sha(fresh)}
        command([sys.executable, "-B", str(HIA / "tests/test_fd_transfer_abi.py"), "--library-dir", str(consumed),
                 "--build-profile", "current-locked", "--report", str(out / "fd-original-abi.json")], "fd-original-abi")
        fd_result = json.loads((out / "fd-original-abi.json").read_text())
        if fd_result["passed"] is not True or fd_result["native_calls"] != 127:
            raise AssertionError("original FD gate did not exercise its complete scope")
        record["fd"] = {"bytewise_equal": compared, "original_gate_native_calls": fd_result["native_calls"],
                        "original_receipt_scope": "qualified byte-identical build preserved; new transform provenance in this experimental receipt"}
        image = capture(ref / "native-producer/producer.elf")
        header = struct.unpack_from("<16sHHIQQQIHHHHHH", image)
        expected_header = (b"\x7fELF\x02\x01\x01\0" + bytes(8), 2, 62, 1,
                           0x4000B0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
        load = struct.unpack_from("<IIQQQQQQ", image, 64)
        stack = struct.unpack_from("<IIQQQQQQ", image, 120)
        if (header != expected_header or
                load != (1, 5, 0, 0x400000, 0x400000, len(image), len(image), 4096) or
                stack != (0x6474E551, 6, 0, 0, 0, 0, 0, 16)):
            raise ValueError("producer is outside the original closed ELF profile")
        stub = bytearray(products["launcher_text"])
        if not 0 < len(stub) <= 1024 or stub[-8:] != bytes(8):
            raise ValueError("original fixed budget adapter shape differs")
        struct.pack_into("<Q", stub, len(stub) - 8, header[4])
        execution = bytearray(image)
        execution += bytes(-len(execution) % 16)
        entry = 0x400000 + len(execution)
        execution += stub
        struct.pack_into("<Q", execution, 24, entry)
        struct.pack_into("<QQ", execution, 96, len(execution), len(execution))
        execution = bytes(execution)
        if execution != capture(ref / "native-producer/execution.elf"):
            raise ValueError("new HIA launcher extraction changed the original execution image")
        (out / "execution.elf").write_bytes(execution)
        wire = capture(ref / "native-producer/sources.hiapack")
        expected_result = capture(ref / "native-producer/result.hiapack")
        source_members = producer.unpack(wire)
        fd = os.memfd_create("codex-hia-remainders-consumer", os.MFD_ALLOW_SEALING)
        try:
            with os.fdopen(os.dup(fd), "wb") as stream:
                stream.write(execution)
            os.fchmod(fd, 0o500)
            fcntl.fcntl(fd, fcntl.F_ADD_SEALS, 15)
            if fcntl.fcntl(fd, fcntl.F_GET_SEALS) != 15 or os.pread(fd, len(execution) + 1, 0) != execution:
                raise ValueError("new executable is not sealed and exact")
            argv = ["/usr/bin/strace", "-qq", "-f", "-e", "trace=execve,prctl,prlimit64,setrlimit",
                    "-o", str(out / "producer.strace"), "/proc/self/fd/" + str(fd), "build"]
            started = time.monotonic()
            process = subprocess.run(argv, input=wire, capture_output=True, env={"PATH": ""},
                                     cwd=out, pass_fds=(fd,), timeout=20)
            (out / "result.hiapack").write_bytes(process.stdout)
            (out / "producer.stderr").write_bytes(process.stderr)
            if process.returncode or process.stderr or process.stdout != expected_result:
                raise ValueError("new launcher failed native producer byte equality")
            elapsed = time.monotonic() - started
            direct_argv = ["/proc/self/fd/" + str(fd), "build"]
            direct_start = time.monotonic()
            child = subprocess.Popen(direct_argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, env={"PATH": ""}, cwd=out, pass_fds=(fd,))
            expected_effective = {
                "CORE": (resource.RLIMIT_CORE, 0), "CPU": (resource.RLIMIT_CPU, 10),
                "AS": (resource.RLIMIT_AS, 256 << 20), "STACK": (resource.RLIMIT_STACK, 8 << 20),
                "FSIZE": (resource.RLIMIT_FSIZE, 16 << 20), "NOFILE": (resource.RLIMIT_NOFILE, 32)}
            try:
                while True:
                    if child.poll() is not None:
                        raise RuntimeError("producer exited before independent resource observation")
                    effective = {name: list(resource.prlimit(child.pid, kind))
                                 for name, (kind, value) in expected_effective.items()}
                    if all(effective[name] == [value, value] for name, (kind, value) in expected_effective.items()):
                        break
                    if time.monotonic() - direct_start >= 2:
                        raise RuntimeError("effective post-exec limits did not converge to the exact profile")
                    time.sleep(0.001)
                direct_stdout, direct_stderr = child.communicate(wire, timeout=20 - (time.monotonic() - direct_start))
                if child.returncode or direct_stderr or direct_stdout != expected_result:
                    raise ValueError("independently observed native producer output differed")
                (out / "direct-result.hiapack").write_bytes(direct_stdout)
                (out / "direct-producer.stderr").write_bytes(direct_stderr)
                direct_record = {"argv": direct_argv, "pid": child.pid, "effective_limits": effective,
                                 "method": "parent prlimit queries while the post-exec producer awaits stdin",
                                 "source_package_sha256": sha(wire), "result_sha256": sha(direct_stdout),
                                 "elapsed_seconds": time.monotonic() - direct_start, "returncode": child.returncode}
                (out / "effective-limits.json").write_text(json.dumps(direct_record, indent=2, sort_keys=True) + "\n")
            finally:
                if child.poll() is None:
                    child.kill()
                    child.communicate()
        finally:
            os.close(fd)

        trace = (out / "producer.strace").read_text()
        execs = [line for line in trace.splitlines() if "execve(" in line]
        if len(execs) != 1 or '"/proc/self/fd/' not in execs[0] or '"build"' not in execs[0] or "= 0" not in execs[0]:
            raise ValueError("producer executed an unexpected additional program")
        expected_limits = {"CORE": 0, "CPU": 10, "AS": 256 << 20,
                           "STACK": 8 << 20, "FSIZE": 16 << 20, "NOFILE": 32}
        observed = {}
        for name, value in expected_limits.items():
            lines = [line for line in trace.splitlines() if "prlimit64(0, RLIMIT_" + name + "," in line]
            if len(lines) != 2 or any("= 0" not in line for line in lines):
                raise ValueError("missing effective post-exec resource set/readback: " + name)
            if (not any(re.search(r", NULL, 0x[0-9a-f]+\)\s+= 0", line) for line in lines) or
                    not any(re.search(r", 0x[0-9a-f]+, NULL\)\s+= 0", line) for line in lines)):
                raise ValueError("resource calls did not include both set and readback")
            if effective[name] != [value, value]:
                raise ValueError("independently observed post-exec budget differs")
            observed[name] = {"effective": effective[name], "set_and_readback_calls": lines,
                              "trace_value_visibility": "pointer only after nondumpable; values independently queried with prlimit"}
        dump = [line for line in trace.splitlines() if "prctl(PR_" in line]
        if (len(dump) != 2 or not any("PR_SET_DUMPABLE" in line and "= 0" in line for line in dump) or
                not any("PR_GET_DUMPABLE" in line and "= 0" in line for line in dump)):
            raise ValueError("post-exec nondumpability was not set and read back")
        result_members = producer.unpack(process.stdout)
        expected_names = set(source_members) | {name + ".bin" for name in source_members}
        if set(result_members) != expected_names or any(result_members[name] != raw for name, raw in source_members.items()):
            raise ValueError("native output inventory/source custody differs")
        objects = {name: {"bytes": len(result_members[name + ".bin"]), "sha256": sha(result_members[name + ".bin"])}
                   for name in source_members}
        record["launcher"] = {
            "stub_sha256": sha(products["launcher_text"]), "execution_sha256": sha(execution),
            "execution_equals_original": True, "source_package_sha256": sha(wire),
            "result_sha256": sha(process.stdout), "result_equals_original": True,
            "module_count": len(source_members), "objects": objects, "seals": 15,
            "argv": argv, "environment": {"PATH": ""}, "wall_seconds": 20,
            "elapsed_seconds": elapsed, "execve_count": len(execs), "dumpable": 0,
            "effective_limit_set_and_readback": observed, "direct_process": direct_record,
            "strace_sha256": sha(trace.encode()),
            "startup_adapter_owner": "unchanged transitional fixed Linux assembly",
            "host_owner": "Python Core/framing/ELF wrapping/FD IO/custody/receipts; GNU as; strace test observer",
            "native_owner": "HIA .text extraction, native launcher enforcement and actual HIA source compilation",
        }
        if any(path.read_bytes() != raw for path, raw in captured.items()):
            raise ValueError("captured input changed")
        record.update(status="passed", inputs={str(path): sha(raw) for path, raw in captured.items()},
                      inputs_unchanged=True, objcopy_invocations_in_new_consumption=0,
                      whole_host_exit=False)
    except BaseException as error:
        record.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        (out / "consumption.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": record["status"], "fd_native_calls": record["fd"]["original_gate_native_calls"],
                      "source_modules": record["launcher"]["module_count"], "receipt": str(out / "consumption.json")}))


if __name__ == "__main__":
    main()
