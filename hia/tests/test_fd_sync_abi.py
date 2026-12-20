"""Qualify the production sync archive against libc and real injected syscalls."""
import argparse
import ctypes as C
import errno
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from fd_admission import admit, require, sha, unchanged


def policy_cases(directory):
    library = C.CDLL(str(directory / "fd_sync.so"))
    policy = library.f0
    policy.argtypes = [C.c_void_p, C.c_size_t] * 3
    policy.restype = C.c_uint32
    mask = (1 << 64) - 1
    vectors = [(0, 0, 0xffffffff), (1, 0, 0)]
    vectors += [(1, (-n) & mask, 0xffffffff if n == errno.EINTR else n) for n in range(1, 4096)]
    vectors += [(1, n, 0xfffffffe) for n in [*range(1, 257), 1 << 32, 1 << 63, mask - 4095]]
    vectors += [(p, 0, 0xfffffffe) for p in (2, 3, mask)]
    vectors += [(0, n, 0xfffffffe) for n in (1, 4, mask)]
    records = []
    packets = [(struct.pack("<QQ", p, n), expected) for p, n, expected in vectors]
    packets += [(bytes(n), 0xfffffffe) for n in (0, 1, 8, 15, 17, 24)]
    for packet, expected in packets:
        source = C.create_string_buffer(b"\xa5" * 16 + packet + b"\xa5" * 16)
        out, scratch = C.create_string_buffer(b"\xa5" * 16), C.create_string_buffer(b"\xa5" * 16)
        before = (source.raw, out.raw, scratch.raw)
        value = policy(C.byref(source, 16), len(packet), out, 0, scratch, 0)
        require(value == expected and before == (source.raw, out.raw, scratch.raw),
                "sync policy result or borrowed-buffer custody differs")
        records.append({"input": packet.hex(), "result": value})
    return records


def real_descriptors(directory, evidence):
    library = C.CDLL(str(directory / "libcodex_hia_fd_sync.so"))
    sync = library.codex_hia_fd_sync
    sync.argtypes, sync.restype = [C.c_int32], C.c_uint32
    libc = C.CDLL(None, use_errno=True)
    libc.fsync.argtypes, libc.fsync.restype = [C.c_int], C.c_int
    rows = []
    with tempfile.TemporaryFile(dir=evidence) as file:
        file.write(b"original durable bytes"); file.flush(); file.seek(7)
        before = os.fstat(file.fileno())
        require(sync(file.fileno()) == 0 and file.tell() == 7, "sync changed file offset")
        after = os.fstat(file.fileno())
        require((before.st_dev, before.st_ino, before.st_size) ==
                (after.st_dev, after.st_ino, after.st_size), "sync changed file identity")
        require(os.pread(file.fileno(), before.st_size, 0) == b"original durable bytes", "sync changed bytes")
        rows.append({"case": "regular-file", "result": 0, "offset": 7})
    fd = os.open(evidence, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        require(sync(fd) == 0 and os.fstat(fd).st_ino == evidence.stat().st_ino, "directory ACK or custody")
        rows.append({"case": "directory", "result": 0})
    finally:
        os.close(fd)
    reader, writer = os.pipe()
    try:
        for name, fd in (("pipe", writer), ("invalid", -1), ("max-fd", (1 << 31) - 1)):
            C.set_errno(0)
            returned = libc.fsync(fd)
            require(returned == -1, "independent errno fixture did not fail")
            reference = C.get_errno()
            value = sync(fd)
            require(value == reference and value > 0, "native errno differs from libc fsync")
            rows.append({"case": name, "result": value, "libc_errno": reference})
        os.write(writer, b"live")
        require(os.read(reader, 4) == b"live", "error closed or consumed borrowed descriptor")
    finally:
        os.close(reader); os.close(writer)
    return rows


def injected_archive(directory, evidence, fault, expected, count):
    strace = shutil.which("strace")
    require(strace is not None, "sync qualification requires actual strace")
    with tempfile.TemporaryFile(dir=evidence) as data, tempfile.TemporaryFile(dir=evidence) as result:
        data.write(b"durable probe"); data.flush()
        source = evidence / (fault + ".S")
        source.write_text(f""".text
.globl _start
_start:
    mov {chr(36)}{data.fileno()}, %edi
    call codex_hia_fd_sync
    mov %eax, result(%rip)
    mov $1, %eax
    mov {chr(36)}{result.fileno()}, %edi
    lea result(%rip), %rsi
    mov $4, %edx
    syscall
    cmp $4, %rax
    jne failed
    xor %edi, %edi
    jmp exit
failed:
    mov $1, %edi
exit:
    mov $60, %eax
    syscall
.data
result: .long 0
.section .note.GNU-stack,"",@progbits
""")
        obj, binary, trace = source.with_suffix(".o"), source.with_suffix(".bin"), source.with_suffix(".strace")
        subprocess.run(["as", "--64", str(source), "-o", str(obj)], check=True, capture_output=True, timeout=10)
        subprocess.run(["ld", "-z", "noexecstack", "--build-id=none", str(obj),
                        str(directory / "libcodex_hia_fd_sync.a"), "-o", str(binary)],
                       check=True, capture_output=True, timeout=10)
        process = subprocess.run([strace, "-qq", "-e", "trace=fsync", "-e",
                                  f"inject=fsync:error={fault}:when=1", "-o", str(trace), str(binary)],
                                 pass_fds=(data.fileno(), result.fileno()), capture_output=True,
                                 timeout=10, env={"PATH": ""})
        require((process.returncode, process.stdout, process.stderr) == (0, b"", b""),
                "static fsync execution failed: " + process.stderr.decode(errors="replace"))
        result.seek(0); observed = result.read()
        require(observed == struct.pack("<I", expected), "static fsync acknowledgement differs")
        (evidence / (fault + ".observed")).write_bytes(observed)
        require(data.tell() == 13 and os.pread(data.fileno(), 13, 0) == b"durable probe",
                "static fsync altered borrowed descriptor or bytes")
        lines = [line for line in trace.read_text().splitlines() if line.startswith("fsync(")]
        require(len(lines) == count and sum("(INJECTED)" in line for line in lines) == 1
                and fault in lines[0], "unexpected retry, fallback or missing fault injection")
        return {"case": fault, "result": expected, "syscalls": count}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = {"schema": "codex.hia.fd-sync-native-test.v1", "passed": False,
              "skipped": 0, "native_calls": 0, "cases": []}
    try:
        directory = args.library_dir.resolve(strict=True)
        inputs = admit(directory, "fd_sync")
        inputs[Path(__file__).resolve()] = sha(__file__)
        evidence = args.report.parent / (args.report.stem + "-native")
        evidence.mkdir(parents=True, exist_ok=False)
        policies = policy_cases(directory)
        (evidence / "policy-cases.json").write_text(json.dumps(policies) + "\n")
        report["policy_cases"] = len(policies)
        report["cases"] = real_descriptors(directory, evidence)
        for fault, expected, count in (("EINTR", 0, 2), ("EIO", errno.EIO, 1)):
            report["cases"].append(injected_archive(directory, evidence, fault, expected, count))
        report["native_calls"] = len(policies) + len(report["cases"])
        report["inputs"] = {str(path): digest for path, digest in inputs.items()}
        report["evidence"] = {path.name: sha(path) for path in sorted(evidence.iterdir())}
        unchanged(inputs)
        report["passed"] = True
    finally:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "native_calls": report["native_calls"],
                      "cases": len(report["cases"]), "report": str(args.report)}))


if __name__ == "__main__":
    main()
