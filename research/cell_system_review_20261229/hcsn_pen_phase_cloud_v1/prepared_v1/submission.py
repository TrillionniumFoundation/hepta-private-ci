"""Run one frozen Rust PenDigits program inside the installed private CPU600 child.

The entry source is assembled with a concrete configuration by package.py.
This module does not provision resources or execute when imported.
"""

import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import stat
import struct
import subprocess
import sys
import time


MAX_FILE = 4 << 20
MAX_INPUT = 8 << 20
ROWS = 3498
PREDICTION_BYTES = 12 + ROWS * 706
TRACE_ROW_BYTES = 5380


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_regular(path, maximum=MAX_FILE, expected=None):
    path = Path(path)
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("input path is not an absolute ordinary path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > maximum:
            raise ValueError("input is not a bounded ordinary file")
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    current = path.lstat()
    if len(raw) > maximum or any(getattr(before, k) != getattr(after, k) or getattr(after, k) != getattr(current, k) for k in fields):
        raise ValueError("input file changed while read")
    if expected is not None and (len(raw) != expected["bytes"] or digest(raw) != expected["sha256"]):
        raise ValueError("input identity differs from the frozen declaration")
    return raw


def static_elf(raw):
    """Check the limited ELF properties required by this frozen binary route."""
    if len(raw) < 64 or raw[:7] != b"\x7fELF\x02\x01\x01":
        raise ValueError("expected a little-endian ELF64 binary")
    header = struct.unpack_from("<HHIQQQIHHHHHH", raw, 16)
    kind, machine, version, entry, phoff, shoff, flags, ehsize, phsize, phnum, shsize, shnum, names = header
    if kind not in (2, 3) or machine != 62 or version != 1 or ehsize != 64 or phsize != 56 or not 1 <= phnum <= 128:
        raise ValueError("unsupported executable ELF header")
    if phoff + phnum * phsize > len(raw) or (shnum and (shsize != 64 or shoff + shnum * shsize > len(raw))):
        raise ValueError("ELF tables exceed the original bytes")
    executable_entry = False
    for index in range(phnum):
        typ, bits, offset, address, physical, file_size, memory_size, alignment = struct.unpack_from("<IIQQQQQQ", raw, phoff + index * phsize)
        if offset + file_size > len(raw) or file_size > memory_size:
            raise ValueError("ELF segment is out of bounds")
        if typ == 3:
            raise ValueError("dynamic interpreter dependency is not allowed")
        if typ == 1 and bits & 1 and address <= entry < address + memory_size:
            executable_entry = True
        if typ == 2:
            if file_size % 16:
                raise ValueError("ELF dynamic table is malformed")
            terminated = False
            for position in range(offset, offset + file_size, 16):
                tag, value = struct.unpack_from("<qQ", raw, position)
                if tag == 1:
                    raise ValueError("external shared-library dependency is not allowed")
                if tag in (0x6FFFFFF0, 0x6FFFFFFC, 0x6FFFFFFD, 0x6FFFFFFE, 0x6FFFFFFF):
                    raise ValueError("dynamic symbol version metadata is not allowed")
                if tag == 0:
                    terminated = True
                    break
            if not terminated:
                raise ValueError("ELF dynamic table has no terminator")
    if not executable_entry:
        raise ValueError("ELF entry is outside executable load segments")
    for index in range(shnum):
        section = struct.unpack_from("<IIQQQQIIQQ", raw, shoff + index * shsize)
        if section[1] in (0x6FFFFFFD, 0x6FFFFFFE, 0x6FFFFFFF) and section[5]:
            raise ValueError("symbol version sections are not allowed in this static route")
    return {"class": "ELF64", "machine": "x86_64", "little_endian": True,
            "interpreter": False, "needed_shared_libraries": False,
            "symbol_version_sections": False, "kind": kind}


def create(path, raw, mode=0o600):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def source_environment():
    limits = {}
    for name, kind, maximum in (("CPU", resource.RLIMIT_CPU, (550, 560)),
                                ("AS", resource.RLIMIT_AS, (16 << 30, 16 << 30)),
                                ("FSIZE", resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE)),
                                ("NOFILE", resource.RLIMIT_NOFILE, (64, 64)),
                                ("CORE", resource.RLIMIT_CORE, (0, 0))):
        actual = resource.getrlimit(kind)
        if any(value < 0 or value > cap for value, cap in zip(actual, maximum)):
            raise ValueError("installed private CPU600 limits were not applied")
        limits[name] = list(actual)
    affinity = sorted(os.sched_getaffinity(0))
    if len(affinity) != 1 or os.nice(0) < 15:
        raise ValueError("installed private CPU600 scheduling was not applied")
    if platform.system() != "Linux" or platform.machine() != "x86_64" or sys.byteorder != "little":
        raise ValueError("the frozen binary requires Linux x86_64 little-endian")
    return {"platform": platform.platform(), "python": sys.version,
            "libc": list(platform.libc_ver()), "limits": limits,
            "affinity": affinity, "nice": os.nice(0)}


def check_outputs(work, config):
    result = {}
    for name, expected_size in config["outputs"].items():
        raw = read_regular(work / name)
        if expected_size is not None and len(raw) != expected_size:
            raise ValueError("output size differs from the frozen record layout: " + name)
        result[name] = {"bytes": len(raw), "sha256": digest(raw)}
    prediction = read_regular(work / "results/PREDICTIONS.bin")
    if prediction[:12] != b"HCPABL01" + struct.pack("<I", ROWS):
        raise ValueError("prediction header differs from the frozen layout")
    for index in range(ROWS):
        if struct.unpack_from("<I", prediction, 12 + index * 706)[0] != index:
            raise ValueError("prediction row ordering differs")
    for part in range(7):
        first = part * 512
        count = min(512, ROWS - first)
        raw = read_regular(work / ("results/TRACES.part%03d.bin" % part))
        if raw[:12] != b"HCPABT01" + struct.pack("<I", count):
            raise ValueError("trace header differs from the frozen layout")
        for index in range(count):
            if struct.unpack_from("<I", raw, 12 + index * TRACE_ROW_BYTES)[0] != first + index:
                raise ValueError("trace row ordering differs")
    report = json.loads(read_regular(work / "results/RESULT.json").decode())
    required = {"schema": "hepta.hcsn-pen-phase.fixed-checkpoint-ablation.v1", "rows": ROWS,
                "model_sha256": config["inputs"]["model.bin"]["sha256"],
                "test_csv_sha256": config["inputs"]["pendigits.tes"]["sha256"],
                "production_reference_bitwise_parity_rows": ROWS,
                "training_updates": 0, "native_hia_calls": 0}
    if any(report.get(key) != value for key, value in required.items()):
        raise ValueError("program report differs from the frozen invocation")
    parts = report.get("trace_parts")
    if not isinstance(parts, list) or len(parts) != 7:
        raise ValueError("program trace part manifest differs")
    for index, part in enumerate(parts):
        count = min(512, ROWS - index * 512)
        wanted = {"filename": "TRACES.part%03d.bin" % index,
                  "first_row": index * 512, "rows": count,
                  "bytes": 12 + count * TRACE_ROW_BYTES}
        if any(part.get(key) != value for key, value in wanted.items()):
            raise ValueError("program trace part manifest differs")
    return result


def run(config):
    """Execute once, retaining real errors and any original partial output bytes."""
    work = Path.cwd().absolute()
    record = {"schema": "hepta.hcsn-pen-phase.private-execution.v1", "request_id": config["request_id"],
              "program_started": False, "state": "preflight", "returncode": None,
              "inputs": config["inputs"], "outputs": {}, "formal_run_repeated": False}
    start = time.monotonic()
    code = 1
    try:
        record["environment"] = source_environment()
        inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        attestation = read_regular(Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]), 65536)
        declared = json.loads(attestation.decode())
        expected_files = [{"name": name, **row} for name, row in config["inputs"].items()]
        if (declared.get("schema") != "hepta-colab-private-input-attestation-cpu600-v1"
                or declared.get("router_binding", {}).get("task_id") != config["request_id"]
                or declared.get("all_file_bytes_verified_before_child") is not True
                or sorted(declared.get("files", []), key=lambda row: row["name"]) != sorted(expected_files, key=lambda row: row["name"])):
            raise ValueError("private input attestation differs from the frozen task")
        record["input_attestation_before_sha256"] = digest(attestation)
        payloads = {name: read_regular(inputs / name, expected=row) for name, row in config["inputs"].items()}
        if sum(map(len, payloads.values())) > MAX_INPUT:
            raise ValueError("private input total exceeds the installed profile")
        record["elf"] = static_elf(payloads["program.bin"])
        executable = work / "program.bin"
        create(executable, payloads["program.bin"], mode=0o700)
        argv = [str(executable), str(inputs / "model.bin"), config["inputs"]["model.bin"]["sha256"],
                str(inputs / "pendigits.tes"), config["inputs"]["pendigits.tes"]["sha256"], str(work / "results")]
        with (work / "program.stdout.txt").open("xb") as stdout, (work / "program.stderr.txt").open("xb") as stderr:
            program_start = time.monotonic()
            try:
                with subprocess.Popen(argv, stdout=stdout, stderr=stderr) as child:
                    record["program_started"] = True
                    record["program_pid"] = child.pid
                    try:
                        record["returncode"] = child.wait(timeout=540)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        record["returncode"] = child.wait()
                        record["program_timeout"] = True
                        raise
            finally:
                record["program_wall_seconds"] = time.monotonic() - program_start
        if record["returncode"] != 0:
            raise RuntimeError("the frozen Rust program exited unsuccessfully")
        record["outputs"] = check_outputs(work, config)
        for name, expected in config["inputs"].items():
            read_regular(inputs / name, expected=expected)
        record["all_input_bytes_unchanged_after_program"] = True
        record["state"] = "succeeded"
        code = 0
    except Exception as error:
        record["state"] = "failed"
        record["error"] = {"type": type(error).__name__, "message": str(error)[:2048],
                           "message_truncated": len(str(error)) > 2048}
    finally:
        record["wall_seconds"] = time.monotonic() - start
        observed = {}
        for name in [*config["outputs"], "program.stdout.txt", "program.stderr.txt"]:
            path = work / name
            if path.exists():
                try:
                    raw = read_regular(path)
                    observed[name] = {"bytes": len(raw), "sha256": digest(raw)}
                except Exception as error:
                    observed[name] = {"read_error": type(error).__name__}
            else:
                observed[name] = {"present": False}
        record["observed_files_including_partial_outputs"] = observed
        create(work / "EXECUTION.json", (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
        print(json.dumps({"request_id": config["request_id"], "state": record["state"],
                          "program_started": record["program_started"], "returncode": record["returncode"]}), flush=True)
    return code


CONFIG = json.loads('{"inputs": {"BUILD_RECEIPT.json": {"bytes": 9655, "sha256": "ae3a712619a68382c6ca4b52720ef246ca06e77e9bb2187bcd96209c882760c2"}, "INPUT_PROVENANCE.json": {"bytes": 4242, "sha256": "52481675d32f91e6a3c171cb175e66ddc9892eefbb41a7a56ebeac393bcf4bad"}, "model.bin": {"bytes": 10664, "sha256": "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"}, "pendigits.tes": {"bytes": 234366, "sha256": "8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015"}, "program.bin": {"bytes": 1410336, "sha256": "1c2a8f4584371e503539d2d6374fdec26af18003c4c753f461b7c347ec8ac66f"}}, "outputs": {"results/PREDICTIONS.bin": 2469600, "results/RESULT.json": null, "results/TRACES.part000.bin": 2754572, "results/TRACES.part001.bin": 2754572, "results/TRACES.part002.bin": 2754572, "results/TRACES.part003.bin": 2754572, "results/TRACES.part004.bin": 2754572, "results/TRACES.part005.bin": 2754572, "results/TRACES.part006.bin": 2291892}, "request_id": "cell-rsi-pen-phase-ablation-1596-v1", "schema": "hepta.hcsn-pen-phase.private-run-config.v1"}')
if __name__ == '__main__':
    raise SystemExit(run(CONFIG))
