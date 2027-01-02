"""Risk-boundary HIA qualification and one frozen fresh validation panel; no training."""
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
        require(count <= 6500 and total <= 64 * MIB, "raw output count/byte bound")


def guarded_source(root, inventory):
    actual = {}
    for name, identity in inventory.items():
        require(Path(name).name == name and name not in (".", ".."), "source basename")
        b = read_file(root / name)
        actual[name] = {"bytes": len(b), "sha256": sha(b)}
        require(actual[name] == identity, "source identity: " + name)
    return actual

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
    native_wall_start, native_cpu_start = time.monotonic(), time.process_time()
    raw = int(function(source.pointer, len(packet), source.pointer if alias else output.pointer, output_bytes,
                       work.pointer, work_bytes))
    native_wall, native_cpu = time.monotonic()-native_wall_start, time.process_time()-native_cpu_start
    CALLS["native_returned"] += 1
    for name, buffer in (("source", source), ("output", source if alias else output), ("work", work)):
        write_file(path / (name + "_after.bin"), buffer.complete())
    result = {"raw_return": raw, "abi_status": raw >> 32, "core_result": raw & 0xffffffff,
              "native_call_wall_seconds": native_wall, "native_call_cpu_seconds": native_cpu,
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


def reference_phase(C, Q, source_root):
    prepared, reports = [], []
    for case in Q.positive_cases():
        result = C.evaluate(case['rows'], case['alternate'], case['center'], case['risk_boundary'])
        packet = C.encode_input(case['rows'], case['alternate'], case['center'], case['risk_boundary'])
        decoded = C.decode_input(packet)
        require(decoded == (case['rows'], case['alternate'], case['center'], case['risk_boundary']), 'full input roundtrip')
        prepared.append((case['id'], packet, result['output'], result))
        reports.append({**case, 'input_sha256':sha(packet),
                        'output_sha256':sha(result['output']), 'work_sha256':sha(result['work']),
                        'reference_accepted':result['accepted'], 'reference_no_update':result['no_update'],
                        'divisions':result['divisions'], 'multiplications':result['multiplications'],
                        'final_node':result['final_node'], 'mantissa_bits':result['mantissa_bits'],
                        'biased_exponent':result['biased_exponent']})
    counts = {'deterministic_boundary_cases':62, 'positive_cases':62,
              'nonalias_refusal_packets':34, 'alias_refusal_packets':1,
              'new_observations_in_deterministic_phase':0, 'training_fits':0, 'owner_adoptions':0}
    require(len(prepared)==62 and len(Q.invalid_packets())==34, 'whole frozen case set')
    return prepared, {'counts':counts,'cases':reports,
                     'reference':'integer nearest-even arithmetic; no candidate arithmetic import',
                     'exact_new_product_implication':'separate saved-original reader required'}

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
    source = read_file(Path(__file__).resolve().parent / "hazard_risk_boundary.hepta")
    commands = []
    sys.setprofile(record_methods(functions))
    try:
        program = assemble_program(source)
        require(type(program) is VerifiedProgram, "original VerifiedProgram")
        document = program.as_dict()
        require(document["schema"] == "hepta.hia.program.v9"
                and document["module"] == "hazard_risk_boundary_r0"
                and [f["name"] for f in document["functions"]] == protocol["hia_functions"], "official canonical shape")
        require(sum(len(f["blocks"]) for f in document["functions"]) == 122
                and sum(len(b["ops"]) + 1 for f in document["functions"] for b in f["blocks"]) == 1048,
                "official canonical graph inventory")
        write_file(OUT / "CANONICAL_CORE.json", program.canonical_bytes)
        write_json(OUT / "CORE_RECEIPT.json", program.report())
        image = emit_program_machine(program, foreign_buffer_exports=(("f0", C.WORK_BYTES),))
        write_json(OUT / "MACHINE_ABI_BEFORE_CHECK.json", {
            "type": type(image).__name__, "exports": image.exports,
            "profile": image.profile, "foreign_buffer_exports": image.foreign_buffer_exports,
            "object_bytes": len(image.object_bytes), "object_sha256": sha(image.object_bytes)})
        expected_exports = ("f0", "gp_div_normal", "mish_log32_shrjam_r46_v1", "mul64",
                            "multiply_high", "pack64", "sg_exact_u64", "shrjam")
        require(tuple(protocol["toolchain"]["machine_exports"]) == expected_exports,
                "frozen exact scalar and borrowed export inventory")
        require(type(image) is HIAProgramMachine and image.exports == expected_exports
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
        require(actual['abi_status']==0 and actual['core_result']==C.OUTPUT_BYTES
                and output==expected and work==result['work'], 'complete native buffers: '+label)
        positive.append({'id':label,**actual,'output_sha256':sha(output),'work_sha256':sha(work),
                         'accepted':result['accepted'],'no_update':result['no_update'],
                         'divisions':result['divisions'],'multiplications':result['multiplications']})
        guard_budget(protocol)
    for label, packet, output_size, work_size, abi_status, core_result in Q.invalid_packets():
        actual, _, _ = invoke(function,'reject_'+label,packet,output_size,work_size)
        require(actual['abi_status']==abi_status and actual['core_result']==core_result
                and actual['output_unchanged'] and actual['work_unchanged'],
                'native refusal status or mutation: '+label)
        negative.append({'id':label,**actual})
    actual, _, _ = invoke(function,'reject_actual_alias',prepared[0][1],
                          C.OUTPUT_BYTES,C.WORK_BYTES,alias=True)
    require(actual['abi_status']==4 and actual['core_result']==0
            and actual['output_unchanged'] and actual['work_unchanged'],'actual ABI alias refusal')
    negative.append({'id':'actual_alias',**actual})
    import fresh_panel as F
    require(Path(F.__file__).resolve().parent == Path(__file__).resolve().parent,
            'original frozen fresh-panel module')
    def fresh_gate(label, rows, alternate, center, risk_boundary):
        reference_start = time.monotonic()
        expected = C.evaluate(rows, alternate, center, risk_boundary)
        packet = C.encode_input(rows, alternate, center, risk_boundary)
        require(C.decode_input(packet) == (rows, alternate, center, risk_boundary),
                'fresh exact input roundtrip')
        reference_seconds = time.monotonic()-reference_start
        actual, output, work = invoke(function, label, packet, C.OUTPUT_BYTES, C.WORK_BYTES)
        require(actual['abi_status']==0 and actual['core_result']==C.OUTPUT_BYTES
                and output==expected['output'] and work==expected['work'],
                'complete fresh native buffers: '+label)
        words=struct.unpack('<18Q',output)
        row={'id':label,**actual,'output_sha256':sha(output),'work_sha256':sha(work),
             'accepted':bool(words[7]),'no_update':bool(words[8]),
             'divisions':words[11],'multiplications':words[12],
             'reference_seconds':reference_seconds}
        positive.append(row)
        guard_budget(protocol)
        return row
    panel=F.run(Path(__file__).resolve().parent, OUT, protocol,
                read_file, write_file, write_json, fresh_gate)
    write_json(OUT/'FRESH_PANEL_RESULT.json',panel)
    require(read_file(OUT/'selector.so',16*MIB)==artifact,'native artifact unchanged')
    guarded_source(hepta/'hepta',protocol['official_interface_inputs'])
    return {'positive':positive,'negative':negative,'native_calls':dict(CALLS),
            'compiler_method_observations':dict(METHODS),'artifact_sha256':sha(artifact),
            'compared_bytes_per_positive':C.OUTPUT_BYTES+C.WORK_BYTES,
            'fresh_native_calls':panel['new_native_validation_calls'],
            'fresh_episodes':panel['new_validation_episodes'],'fresh_panel_summary':panel['summary']}

def closed_archive():
    rows = []
    for path in sorted(OUT.rglob("*")):
        if path.is_dir():
            continue
        b = read_file(path, 16 * MIB)
        with path.open("rb") as stream:
            os.fsync(stream.fileno())
        rows.append((path.relative_to(OUT).as_posix(), b))
    index = canonical({"schema": "risk-boundary.closed-members.r0", "files": [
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
    parser=argparse.ArgumentParser()
    parser.add_argument('--protocol',required=True)
    parser.add_argument('--hepta-root',required=True)
    parser.add_argument('--output-parent',required=True)
    args=parser.parse_args()
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,'use -I -S -B')
    source_root=Path(__file__).resolve().parent
    protocol_raw=read_file(args.protocol)
    protocol=json.loads(protocol_raw)
    require(protocol['schema']=='hepta.risk-boundary.qualification.r0','protocol schema')
    require(resource.getrlimit(resource.RLIMIT_CPU)==(240,250)
            and resource.getrlimit(resource.RLIMIT_AS)==(1024*MIB,1024*MIB)
            and resource.getrlimit(resource.RLIMIT_FSIZE)==(32*MIB,32*MIB)
            and resource.getrlimit(resource.RLIMIT_CORE)==(0,0),'exact inherited limits')
    require(platform.system()=='Linux' and platform.machine().lower() in ('x86_64','amd64')
            and sys.byteorder=='little' and ctypes.sizeof(ctypes.c_void_p)==ctypes.sizeof(ctypes.c_long)==8,
            'Linux x86_64 LP64 little-endian')
    before=guarded_source(source_root,protocol['inputs'])
    official=Path(args.hepta_root).resolve()
    guarded_source(official/'hepta',protocol['official_interface_inputs'])
    parent=Path(args.output_parent).resolve()
    require(parent.is_dir(),'owned outer parent')
    OUT=parent/'evidence';OUT.mkdir(mode=0o700)
    write_json(OUT/'ATTEMPT.json',{'protocol_sha256':sha(protocol_raw),'automatic_retry':False,
               'new_observations_before_attempt':0,'training_fits':0,'owner_adoptions':0})
    sys.path.insert(0,str(source_root))
    import reference as C
    import qualification_cases as Q
    for module in (C,Q):
        require(Path(module.__file__).resolve().parent==source_root,'exact module directory')
    prepared,reference=reference_phase(C,Q,source_root)
    write_json(OUT/'REFERENCE_RESULT.json',reference)
    require(reference['counts']==protocol['expected_reference_counts'],'fixed reference counts')
    guard_budget(protocol)
    native=native_phase(C,Q,prepared,official,protocol)
    write_json(OUT/'NATIVE_RESULT.json',native)
    require(len(native['positive'])==62+native['fresh_native_calls'] and len(native['negative'])==35
            and CALLS=={'native_entered':97+native['fresh_native_calls'],'native_returned':97+native['fresh_native_calls']}
            and native['fresh_native_calls']<=672 and native['fresh_episodes']<=1572864,'fixed native counts')
    after=guarded_source(source_root,protocol['inputs'])
    require(before==after,'complete source unchanged')
    result={'schema':'hepta.risk-boundary.qualification-result.r0','status':'passed_pending_outer',
            'reference_counts':reference['counts'],'native_counts':dict(CALLS),
            'native_positive':len(native['positive']),'native_refusals':35,'compiler_method_observations':METHODS,
            'fresh_native_calls':native['fresh_native_calls'],'fresh_episodes':native['fresh_episodes'],
            'fresh_panel_summary':native['fresh_panel_summary'],
            'inputs_before':before,'inputs_after':after,
            'elapsed_before_result_write_seconds':time.monotonic()-START,
            'process_cpu_before_result_write_seconds':time.process_time()-CPU_START,
            'scope':'finite native arithmetic and fresh D5 risk validation; original candidates unchanged; no new fit, complete cost qualification or owner adoption'}
    write_json(OUT/'RESULT.json',result);guard_budget(protocol)
    archive=closed_archive();guard_budget(protocol)
    terminal={'status':'passed_pending_outer','archive':archive,
              'wall_through_archive_readback_seconds':time.monotonic()-START,'native_counts':dict(CALLS)}
    write_json(parent/'TERMINAL.json',terminal);guard_budget(protocol)
    print(json.dumps(terminal,sort_keys=True),flush=True)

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
