"""Frozen reference + official-HIA/native qualification, not run at authorship.

Invoke only from the separately approved isolated resource envelope. This
script does not create an owner, fit empirical data, or adopt a parameter.
"""
from __future__ import annotations
import argparse
import ctypes
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import stat
import struct
import sys
import time
import traceback
import zipfile

START = time.monotonic()
CPU_START = time.process_time()
MIB = 1024 * 1024
CALLS = {"native_entered": 0, "native_returned": 0}
METHODS = {}
OUT = None


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def serial(value):
    if type(value) is Fraction:
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value


def canonical(value):
    return (json.dumps(serial(value), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_file(path, maximum=2 * MIB):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= maximum,
            "bounded single-link ordinary input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        data = stream.read(maximum + 1)
        closed = os.fstat(stream.fileno())
    after = path.lstat()
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(key(before) == key(opened) == key(closed) == key(after)
            and len(data) == before.st_size, "input changed during read")
    return data


def write_file(path, data):
    require(len(data) <= 16 * MIB, "single output bound")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    require(read_file(path, 16 * MIB) == data, "output full readback")
    sync_dir(Path(path).parent)
    return {"bytes": len(data), "sha256": sha(data)}


def write_json(path, value):
    return write_file(path, canonical(value))


def guard_budget(protocol):
    require(time.monotonic() - START < protocol["limits"]["main_wall_seconds"], "main wall bound")
    total, count = 0, 0
    if OUT is not None:
        for path in OUT.rglob("*"):
            s = path.lstat()
            if stat.S_ISDIR(s.st_mode):
                continue
            require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "ordinary output tree")
            count += 1; total += s.st_size
        require(count <= 1024 and total <= 16 * MIB, "raw output count/byte bound")


def guarded_source(root, inventory):
    actual = {}
    for name, identity in inventory.items():
        require(Path(name).name == name and name not in (".", ".."), "source basename")
        b = read_file(root / name)
        actual[name] = {"bytes": len(b), "sha256": sha(b)}
        require(actual[name] == identity, "source identity: " + name)
    return actual


def integer(digits):
    value = 0
    for digit in reversed(digits):
        value = 65536 * value + digit
    return value


def reference_phase(C, Q, O):
    primitive = []
    multiplication, addition, subtraction = Q.primitive_cases()
    for capacity, label, value, factor in multiplication:
        expected = value * factor
        overflow = expected.bit_length() > 16 * capacity
        try:
            result = C.multiply_small(C.limbs(value, capacity), factor)
        except C.LimbOverflow:
            require(overflow, "unexpected reference multiply refusal")
            result = None
        else:
            require(not overflow and integer(result) == expected, "limb multiply vs independent integer")
        primitive.append({"operation": "multiply", "capacity": capacity, "pattern": label,
                          "value": str(value), "factor": factor, "expected": str(expected), "overflow": overflow})
    for name, cases in (("add", addition), ("subtract", subtraction)):
        for capacity, a, b in cases:
            expected = a + b if name == "add" else a - b
            overflow = expected < 0 or expected.bit_length() > 16 * capacity
            try:
                result = getattr(C, name)(C.limbs(a, capacity), C.limbs(b, capacity))
            except C.LimbOverflow:
                require(overflow, "unexpected reference add/sub refusal")
            else:
                require(not overflow and integer(result) == expected, "limb add/sub vs independent integer")
            primitive.append({"operation": name, "capacity": capacity, "a": str(a), "b": str(b),
                              "expected": str(expected), "overflow": overflow})
    cases, evidence, path_count = Q.positive_cases()
    reports, prepared, grids = [], [], 0
    for case in cases:
        rows, bits, incumbent = case["rows"], case["bits"], case["incumbent"]
        q = 1 << bits
        actual = C.select(rows, bits, incumbent)
        oracle_rows = tuple(O.EvidenceRow(Fraction(r.low_units, C.D5), Fraction(r.high_units, C.D5), r.multiplicity) for r in rows)
        expected = O.fit(oracle_rows, incumbent, bits)
        expected_signs = tuple((j, (s > 0) - (s < 0)) for j, s in expected["sign_queries"])
        require(actual["word"] == expected["word"] and actual["reason"] == expected["reason"]
                and actual["queries"] == expected_signs and actual["candidates"] == expected["candidates"],
                "limb selector/Fraction selector exact equality: " + case["id"])
        candidates = actual["candidates"]
        products = [math.prod(((q - j) * r.low_units + j * r.high_units) ** r.multiplicity for r in rows)
                    for j in candidates]
        require(integer(actual["left_product"]) == products[0], "complete left product")
        if len(candidates) == 2:
            require(integer(actual["right_product"]) == products[1], "complete right product")
        denominator = (q * C.D5) ** sum(r.multiplicity for r in rows)
        for j, numerator in zip(candidates, products):
            require(Fraction(numerator, denominator) == O.likelihood(oracle_rows, Fraction(j, q)),
                    "candidate-independent denominator cancellation")
        grid = None
        if case["brute_grid"]:
            grid = [(j, math.prod((Fraction(q - j, q) * r.low + Fraction(j, q) * r.high) ** r.multiplicity
                                 for r in oracle_rows)) for j in range(q // 4, 3 * q // 4 + 1)]
            maximum = max(value for _, value in grid)
            winner = min((j for j, value in grid if value == maximum), key=lambda j: (abs(j - incumbent), j))
            require(actual["word"] == winner, "exhaustive grid global optimum")
            grids += len(grid)
        packet = C.encode_input(rows, bits, incumbent)
        require(C.decode_input(packet) == (rows, bits, incumbent), "canonical packet roundtrip")
        prepared.append((case["id"], packet, C.encode_output(actual), actual))
        reports.append({"id": case["id"], "rows": [[r.low_units, r.high_units, r.multiplicity, r.declared_t] for r in rows],
                        "bits": bits, "incumbent": incumbent,
                        "word": actual["word"], "reason": actual["reason"], "queries": actual["queries"],
                        "candidates": candidates, "integer_products": [str(p) for p in products],
                        "fraction_oracle": expected, "complete_small_grid": grid,
                        "input_sha256": sha(packet), "expected_output_sha256": sha(C.encode_output(actual))})
    rejects = []
    for label, args in Q.adapter_rejections():
        try:
            C.exact_row(*args)
        except C.UnsupportedDomain as error:
            rejects.append({"id": label, "error": str(error), "inputs": args})
        else:
            raise AssertionError("outside-D5 adapter input accepted: " + label)
    counts = {"component_histories": len(evidence), "component_values": 2 * len(evidence),
              "hidden_path_visits_including_seed": path_count, "positive_selectors": len(prepared),
              "complete_grid_objectives": grids, "limb_multiply_cases": len(multiplication),
              "limb_add_cases": len(addition), "limb_subtract_cases": len(subtraction),
              "exact_adapter_rejections": len(rejects)}
    return prepared, {"counts": counts, "evidence": evidence, "primitive_cases": primitive,
                      "selectors": reports, "adapter_rejections": rejects}


class Buffer:
    def __init__(self, payload):
        self.before = bytes([199]) * 32 + payload + bytes([199]) * 32
        self.raw = ctypes.create_string_buffer(self.before, len(self.before))
        self.length = len(payload)
        self.pointer = ctypes.c_void_p(ctypes.addressof(self.raw) + 32)

    def complete(self):
        return self.raw.raw

    def payload(self):
        return self.complete()[32:-32]

    def guards(self):
        b = self.complete()
        return b[:32] == self.before[:32] and b[-32:] == self.before[-32:]


def invoke(function, label, packet, output_bytes, work_bytes, *, alias=False):
    source = Buffer(packet)
    output = Buffer(bytes([165]) * output_bytes)
    work = Buffer(bytes([165]) * work_bytes)
    path = OUT / "calls" / label
    path.mkdir(mode=0o700)
    write_file(path / "input.bin", packet)
    write_json(path / "CALL_INTENT.json", {"source_bytes": len(packet), "output_bytes": output_bytes,
               "work_bytes": work_bytes, "alias_source_output": alias,
               "before_complete_sha256": [sha(source.before), sha(source.before if alias else output.before), sha(work.before)]})
    CALLS["native_entered"] += 1
    raw = int(function(source.pointer, len(packet), source.pointer if alias else output.pointer, output_bytes,
                       work.pointer, work_bytes))
    CALLS["native_returned"] += 1
    for name, buffer in (("source", source), ("output", source if alias else output), ("work", work)):
        write_file(path / (name + "_after.bin"), buffer.complete())
    result = {"raw_return": raw, "abi_status": raw >> 32, "core_result": raw & 0xffffffff,
              "redzones_unchanged": all(b.guards() for b in (source, output, work)),
              "source_unchanged": source.complete() == source.before,
              "output_unchanged": (source.complete() == source.before) if alias else (output.complete() == output.before),
              "output_capture_is_source_allocation": alias,
              "work_unchanged": work.complete() == work.before}
    write_json(path / "CALL_RETURN.json", result)
    require(result["redzones_unchanged"] and result["source_unchanged"], "native source or redzone mutation")
    return result, source.payload()[:output_bytes] if alias else output.payload(), work.payload()


def record_methods(functions):
    codes = {fn.__code__: name for name, fn in functions.items()}
    def observer(frame, event, arg):
        if event in ("call", "return") and frame.f_code in codes:
            key = codes[frame.f_code] + ("_entered" if event == "call" else "_returned")
            METHODS[key] = METHODS.get(key, 0) + 1
    return observer


def native_phase(C, Q, prepared, hepta, protocol):
    # The outer envelope must independently materialize the entire immutable
    # Hepta commit. These five exact local pins cover the interfaces used here;
    # they are explicitly not a claim to hash the full dependency closure.
    guarded_source(hepta / "hepta", protocol["official_interface_inputs"])
    sys.path.insert(0, str(hepta))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import VerifiedProgram, verify_program
    from hepta.hia_program_native import HIAProgramMachine, emit_program_machine, compile_program_machine
    functions = {"assemble_program": assemble_program, "verify_program": verify_program,
                 "emit_program_machine": emit_program_machine, "compile_program_machine": compile_program_machine}
    require(sys.getprofile() is None and sys.gettrace() is None, "prior tracing state")
    source = read_file(Path(__file__).resolve().parent / "hazard_d5_selector.hepta")
    commands = []
    sys.setprofile(record_methods(functions))
    try:
        program = assemble_program(source)
        require(type(program) is VerifiedProgram, "original VerifiedProgram")
        document = program.as_dict()
        require(document["schema"] == "hepta.hia.program.v9"
                and document["module"] == "hazard_d5_selector_r0"
                and [f["name"] for f in document["functions"]] == protocol["hia_functions"], "official canonical shape")
        require(sum(len(f["blocks"]) for f in document["functions"]) == 92
                and sum(len(b["ops"]) + 1 for f in document["functions"] for b in f["blocks"]) == 677,
                "official canonical graph inventory")
        write_file(OUT / "CANONICAL_CORE.json", program.canonical_bytes)
        write_json(OUT / "CORE_RECEIPT.json", program.report())
        image = emit_program_machine(program, foreign_buffer_exports=(("f0", C.WORK_BYTES),))
        require(type(image) is HIAProgramMachine and image.exports == ("f0",)
                and image.profile == "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1"
                and image.foreign_buffer_exports == (("f0", C.WORK_BYTES),), "official borrowed-buffer ABI")
        write_file(OUT / "MACHINE_OBJECT.o", image.object_bytes)
        build = compile_program_machine(image, program=program, output=OUT / "selector.so", kind="shared",
                 linker="/usr/bin/ld", command_log=commands, parent_death_guard=True, timeout_seconds=60)
        write_json(OUT / "BUILD_RECEIPT.private.json", build)
        write_json(OUT / "LINK_COMMANDS.private.json", commands)
        require(build["ok"] is True and build["status"] == "native_emitted_not_executed"
                and build["claims"]["native_execution_qualified"] is False, "compile-only receipt before loading")
    finally:
        sys.setprofile(None)
    require(METHODS.get("assemble_program_entered") == METHODS.get("assemble_program_returned") == 1
            and METHODS.get("emit_program_machine_entered") == METHODS.get("emit_program_machine_returned") == 2
            and METHODS.get("compile_program_machine_entered") == METHODS.get("compile_program_machine_returned") == 1,
            "official explicit/implicit compiler calls")
    require(len(commands) == 2 and all(c["status"] == "completed" and c["returncode"] == 0
            and c.get("process_guard", {}).get("profile") == "linux-pdeathsig-sigkill-exec-v1" for c in commands)
            and commands[0]["argv"][1:] == ["--version"], "two original bounded linker processes")
    artifact = read_file(OUT / "selector.so", 16 * MIB)
    require(sha(artifact) == build["artifact_sha256"] and len(artifact) == build["artifact_bytes"], "actual linked artifact")
    guard_budget(protocol)
    library = ctypes.CDLL(str((OUT / "selector.so").resolve()), mode=os.RTLD_LOCAL | os.RTLD_NOW)
    function = library.f0
    function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    function.restype = ctypes.c_uint64
    (OUT / "calls").mkdir(mode=0o700)
    positive, negative = [], []
    for label, packet, expected, result in prepared:
        actual, output, work = invoke(function, label, packet, C.OUTPUT_BYTES, C.WORK_BYTES)
        require(actual["abi_status"] == 0 and actual["core_result"] == C.OUTPUT_BYTES and output == expected,
                "native full response differs: " + label)
        words = struct.unpack("<2792Q", work)
        require(all(x <= 65535 for x in words[:2726]), "native canonical limb digits")
        require(tuple(words[470:1222]) == result["left_product"], "native whole left product")
        wanted_right = result["right_product"] if result["right_product"] is not None else (0,) * 752
        require(tuple(words[1222:1974]) == wanted_right and words[94 + 93] == 0,
                "native whole right product / S width")
        positive.append({"id": label, **actual, "output_sha256": sha(output), "work_sha256": sha(work)})
        guard_budget(protocol)
    for label, packet, output_size, work_size, abi_status, core_result in Q.invalid_packets():
        actual, _, _ = invoke(function, "reject_" + label, packet, output_size, work_size)
        require(actual["abi_status"] == abi_status and actual["core_result"] == core_result
                and actual["output_unchanged"] and actual["work_unchanged"], "native refusal mutated bytes or status")
        negative.append({"id": label, **actual})
    packet = prepared[0][1]
    actual, _, _ = invoke(function, "reject_actual_alias", packet, C.OUTPUT_BYTES, C.WORK_BYTES, alias=True)
    require(actual["abi_status"] == 4 and actual["core_result"] == 0
            and actual["output_unchanged"] and actual["work_unchanged"], "original ABI alias refusal")
    negative.append({"id": "actual_alias", **actual})
    require(read_file(OUT / "selector.so", 16 * MIB) == artifact, "native artifact changed")
    guarded_source(hepta / "hepta", protocol["official_interface_inputs"])
    return {"positive": positive, "negative": negative, "native_calls": dict(CALLS),
            "compiler_method_observations": dict(METHODS), "artifact_sha256": sha(artifact)}


def closed_archive():
    rows = []
    for path in sorted(OUT.rglob("*")):
        if path.is_dir():
            continue
        b = read_file(path, 16 * MIB)
        with path.open("rb") as stream:
            os.fsync(stream.fileno())
        rows.append((path.relative_to(OUT).as_posix(), b))
    index = canonical({"schema": "hazard-d5.closed-members.r0", "files": [
        {"path": name, "bytes": len(b), "sha256": sha(b)} for name, b in rows]})
    destination = OUT.parent / "CLOSED_RAW.zip"
    with destination.open("xb") as raw:
        with zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for name, data in rows + [("CLOSED_MEMBER_INDEX.json", index)]:
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED; info.external_attr = 0o100600 << 16
                archive.writestr(info, data)
        raw.flush(); os.fsync(raw.fileno())
    require(destination.stat().st_size <= 32 * MIB, "actual closed ZIP bound")
    with zipfile.ZipFile(destination) as archive:
        require(archive.testzip() is None and len(archive.namelist()) == len(rows) + 1, "closed ZIP CRC/set")
        for name, data in rows + [("CLOSED_MEMBER_INDEX.json", index)]:
            require(archive.read(name) == data, "closed ZIP full byte readback")
    for path in sorted((p for p in OUT.rglob("*") if p.is_dir()), reverse=True):
        sync_dir(path)
    sync_dir(OUT); sync_dir(OUT.parent)
    data = read_file(destination, 32 * MIB)
    return {"bytes": len(data), "sha256": sha(data), "members": len(rows) + 1}


def main():
    global OUT
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--hepta-root", required=True)
    parser.add_argument("--output-parent", required=True)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "use -I -S -B")
    source_root = Path(__file__).resolve().parent
    protocol_raw = read_file(args.protocol)
    protocol = json.loads(protocol_raw)
    require(protocol["schema"] == "hepta.hazard-d5.selector-qualification.r0", "protocol schema")
    limits = protocol["limits"]
    require(resource.getrlimit(resource.RLIMIT_CPU) == (limits["cpu_soft_seconds"], limits["cpu_hard_seconds"])
            and resource.getrlimit(resource.RLIMIT_AS) == (limits["address_space_bytes"], limits["address_space_bytes"])
            and resource.getrlimit(resource.RLIMIT_FSIZE) == (limits["closed_zip_bytes"], limits["closed_zip_bytes"])
            and resource.getrlimit(resource.RLIMIT_CORE) == (0, 0), "outer must install exact process limits")
    require(platform.system() == "Linux" and platform.machine().lower() in ("x86_64", "amd64")
            and sys.byteorder == "little" and ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_long) == 8,
            "Linux x86_64 LP64 little-endian native environment")
    before = guarded_source(source_root, protocol["inputs"])
    official = Path(args.hepta_root).resolve()
    guarded_source(official / "hepta", protocol["official_interface_inputs"])
    parent = Path(args.output_parent).resolve()
    require(parent.is_dir(), "outer must create one private parent")
    OUT = parent / "evidence"
    OUT.mkdir(mode=0o700)
    write_json(OUT / "ATTEMPT.json", {"protocol_sha256": sha(protocol_raw), "automatic_retry": False,
               "new_random_observations": 0, "empirical_fit_or_adoption": False})
    sys.path.insert(0, str(source_root))
    import selector_d5 as C
    import qualification_cases as Q
    import oracle_mixture_fit as O
    for module in (C, Q, O):
        require(Path(module.__file__).resolve().parent == source_root, "unexpected local module")
    prepared, reference = reference_phase(C, Q, O)
    write_json(OUT / "REFERENCE_RESULT.json", reference)
    require(reference["counts"] == protocol["expected_reference_counts"], "frozen reference counts")
    guard_budget(protocol)
    native = native_phase(C, Q, prepared, official, protocol)
    write_json(OUT / "NATIVE_RESULT.json", native)
    require(len(native["positive"]) == 110 and len(native["negative"]) == 28
            and CALLS == {"native_entered": 138, "native_returned": 138}, "frozen native counts")
    after = guarded_source(source_root, protocol["inputs"])
    require(before == after, "final source identity")
    result = {"schema": "hepta.hazard-d5.qualification-result.r0", "status": "passed_pending_outer",
              "reference_counts": reference["counts"], "native_counts": dict(CALLS),
              "native_positive": 110, "native_refusals": 28,
              "compiler_method_observations": METHODS,
              "inputs_before": before, "inputs_after": after,
              "elapsed_before_result_write_seconds": time.monotonic() - START,
              "process_cpu_before_result_write_seconds": time.process_time() - CPU_START,
              "scope": "finite exact numerical selector qualification; no episode authenticity, owner, adoption, RNG, or control benefit"}
    write_json(OUT / "RESULT.json", result)
    guard_budget(protocol)
    archive = closed_archive()
    guard_budget(protocol)
    # Terminal is external to the closed archive. Acceptance needs the actual
    # envelope/provider exit as well; this marker alone never supplies it.
    terminal = {"status": "passed_pending_outer", "archive": archive,
                "wall_through_archive_readback_seconds": time.monotonic() - START,
                "native_counts": dict(CALLS)}
    write_json(parent / "TERMINAL.json", terminal)
    guard_budget(protocol)
    print(json.dumps(terminal, sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        sys.setprofile(None)
        if OUT is not None:
            try:
                write_json(OUT / "FAILURE.json", {"type": type(error).__name__, "error": str(error),
                           "traceback": traceback.format_exc(), "native_counts": dict(CALLS),
                           "compiler_method_observations": METHODS})
            except BaseException:
                pass
        raise
