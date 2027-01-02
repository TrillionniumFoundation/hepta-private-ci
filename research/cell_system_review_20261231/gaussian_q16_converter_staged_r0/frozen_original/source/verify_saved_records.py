"""Independent inner saved-byte audit; no candidate import or native execution.

Provider/outer terminal, process closure and full environment guards are separate
mandatory evidence. A successful inner RESULT never proves that outer boundary.
"""
from __future__ import annotations
import argparse
import collections
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import zipfile

MIB = 1 << 20
Q, K = 1 << 24, 1 << 16
ONE, HALF = 0x3FF0000000000000, 0x3FE0000000000000
BAD, UNIT = 0xFFFFFFFF, 0xFFFFFFFE
MAGIC = int.from_bytes(b"HGPQ16I0", "little")
OUTPUT_MAGIC = int.from_bytes(b"HGPQ16O0", "little")
ROW = struct.Struct("<QIIQII80s128s64s96sQQ")
STANDARD_COUNT, SPECIAL_COUNT = 395573, 11
OUT0 = bytes((0xA5 + 17 * i) & 255 for i in range(128))
WORK0 = bytes((0x5A + 29 * i) & 255 for i in range(64))
REDZONE = bytes([0xD3]) * 16

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result

def decode_json(data):
    return json.loads(data, object_pairs_hook=unique_object,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

def fraction_of_bits(bits):
    require(type(bits) is int and 0 <= bits <= ONE, "canonical probability bits")
    e, f = divmod(bits, 1 << 52)
    if e == 0:
        return Fraction(f, 1 << 1074)
    return Fraction((1 << 52) + f) * Fraction(2) ** (e - 1075)

def signed_nearest_even(value):
    # Floor and nonnegative remainder, including for negative input; no HIA
    # positive translation or author's abs/sign RNE is called by this reader.
    quotient, remainder = divmod(value.numerator, value.denominator)
    increment = 2 * remainder > value.denominator or (
        2 * remainder == value.denominator and quotient % 2 != 0)
    return quotient + int(increment)

def expected_complete(source):
    require(len(source) == 80, "standard source width")
    magic, version, qscale, kscale, word, depth, prefix, bits, r0, r1 = struct.unpack("<10Q", source)
    if ((magic, version, qscale, kscale, r0, r1) != (MAGIC, 1, Q, K, 0, 0)
            or not Q // 4 <= word <= 3 * Q // 4 or depth > 4
            or prefix >= 1 << depth or bits > ONE):
        return BAD, OUT0, WORK0
    probability = fraction_of_bits(bits)
    action = signed_nearest_even(K * (2 * probability - 1))
    if not -K < action < K:
        return UNIT, OUT0, WORK0
    e = bits // (1 << 52)
    s = 1058 - e
    require(35 <= s <= 53, "independent successful normal-domain bound")
    mantissa = (1 << 52) + bits % (1 << 52)
    exact_scaled = 2 * K * probability
    floor = exact_scaled.numerator // exact_scaled.denominator
    remainder = (exact_scaled - floor) * (1 << s)
    require(remainder.denominator == 1, "integral diagnostic remainder")
    up = action + K - floor
    require(up in (0, 1), "one-bit rounded increment")
    sign = 1 if action > 0 else 2 if action < 0 else 0
    exact_sign = 1 if probability > Fraction(1, 2) else 2 if probability < Fraction(1, 2) else 0
    output = struct.pack("<16Q", OUTPUT_MAGIC, 1, Q, K, word, depth, prefix,
        bits, sign, abs(action), mantissa, s, floor, remainder.numerator, up, 0)
    work = struct.pack("<8Q", e, action + K, 1 << (s - 1), exact_sign, 0, 0, 0, 0)
    return 128, output, work

def request(bits, word=Q // 2, depth=0, prefix=0):
    return struct.pack("<10Q", MAGIC, 1, Q, K, word, depth, prefix, bits, 0, 0)

def encode_half_grid(k):
    numerator = 2 * k + 1
    top = numerator.bit_length() - 1
    return ((top + 1005) << 52) | ((numerator << (52 - top)) - (1 << 52))

def requests():
    for k in range(131072):
        middle = encode_half_grid(k)
        for offset in range(3):
            yield 1, 3 * k + offset, request(middle + offset - 1)
    for local in range(2010):
        e, extreme = divmod(local, 2)
        yield 2, local, request((e << 52) | (((1 << 52) - 1) if extreme else 0))
    for local in range(38):
        e, extreme = divmod(local, 2)
        yield 3, local, request(((1005 + e) << 52) | (((1 << 52) - 1) if extreme else 0))
    for local, bits in enumerate((HALF - 1, HALF, HALF + 1, ONE - 1, ONE, ONE + 1)):
        yield 4, local, request(bits)
    invalid = (0x8000000000000000, 0x8000000000000001, 0x8010000000000000,
        0xBFF0000000000000, 0x7FF0000000000000, 0xFFF0000000000000,
        0x7FF8000000000000, 0x7FF0000000000001, 0xFFF8000000000001,
        0x7FEFFFFFFFFFFFFF, ONE + 1)
    for local, bits in enumerate(invalid):
        yield 5, local, request(bits)
    local = 0
    for depth in range(5):
        for prefix in range(1 << depth):
            for word in (Q // 4, Q // 2, 3 * Q // 4):
                for bits in (0x3FD0000000000000, HALF, 0x3FE8000000000000):
                    yield 6, local, request(bits, word, depth, prefix)
                    local += 1
    mutations = ((0, 0), (1, 0), (1, 2), (2, Q - 1), (3, K - 1),
        (4, Q // 4 - 1), (4, 3 * Q // 4 + 1), (5, 5),
        (5, (1 << 64) - 1), (6, 1), (6, 16), (8, 1), (9, 1))
    for local, (field, value) in enumerate(mutations):
        source = bytearray(request(HALF, depth=4 if local == 10 else 0))
        struct.pack_into("<Q", source, field * 8, value)
        yield 7, local, bytes(source)

def audit_standard(archive, expected_identity):
    counts, families = collections.Counter(), collections.Counter()
    digest, total, last = hashlib.sha256(), 0, -1
    native_ns_sum = native_ns_max = 0
    with archive.open("STANDARD_RECORDS.bin") as stream:
        for sequence, (family, local, source) in enumerate(requests()):
            data = stream.read(416)
            require(len(data) == 416, "truncated standard record at " + str(sequence))
            digest.update(data)
            total += len(data)
            (seq, fam, loc, bits, expected_abi, recorded_core, actual_source,
             actual_output, actual_work, zones, raw, elapsed_ns) = ROW.unpack(data)
            label = "standard sequence " + str(sequence)
            require((seq, fam, loc) == (sequence, family, local), label + " identity")
            require(bits == struct.unpack_from("<Q", source, 56)[0], label + " input bits")
            core, output, work = expected_complete(source)
            require((expected_abi, recorded_core, raw) == (0, core, core), label + " return")
            require((actual_source, actual_output, actual_work) == (source, output, work), label + " whole buffers")
            require(zones == REDZONE * 6, label + " all redzones")
            require(elapsed_ns < (1 << 64), label + " elapsed representation")
            native_ns_sum += elapsed_ns
            native_ns_max = max(native_ns_max, elapsed_ns)
            counts[core] += 1
            families[family] += 1
            last = sequence
        require(stream.read(1) == b"", "trailing standard records")
    require(last + 1 == STANDARD_COUNT and total == 164558368, "full deterministic panel size")
    require(dict(counts) == {128: 393529, UNIT: 2018, BAD: 26}, "independent standard counts")
    require(dict(families) == {1: 393216, 2: 2010, 3: 38, 4: 6, 5: 11, 6: 279, 7: 13}, "independent family counts")
    require({"bytes": total, "sha256": digest.hexdigest()} == expected_identity, "whole standard record digest")
    return dict(counts), dict(families), {"observed_ABI_wall_ns_sum": native_ns_sum,
        "observed_ABI_wall_ns_max": native_ns_max}

def expected_special(index):
    normal = (request(HALF), OUT0, WORK0)
    all_lengths = ((79, 128, 64), (81, 128, 64), (129, 128, 64),
        (80, 127, 64), (80, 129, 64), (80, 128, 63),
        (80, 128, 65), (80, 128, 129))
    owners = [0, 1, 2]
    if index < 8:
        lengths = all_lengths[index]
        payloads = [(data + bytes(129))[:length] for data, length in zip(normal, lengths)]
        abi, core = (1, 0) if max(lengths) > 128 else (0, BAD)
    else:
        lengths = (80, 128, 64)
        payloads = list(normal)
        left, right = ((0, 1), (0, 2), (1, 2))[index - 8]
        size = max(lengths[left], lengths[right])
        shared = normal[left] + bytes(size - len(normal[left]))
        payloads[left] = payloads[right] = shared
        owners[right] = left
        abi, core = 4, 0
    complete = [REDZONE + data + REDZONE for data in payloads]
    loans = [complete[i][16:16 + lengths[i]] for i in range(3)]
    return list(lengths), owners, complete, loans, abi, core

def audit_special(archive):
    raw = archive.read("SPECIAL_RECORDS.json")
    require(len(raw) <= 131072, "special JSON byte bound")
    rows = decode_json(raw)
    require(type(rows) is list and len(rows) == 11, "complete special set")
    prefix = [decode_json(line) for line in archive.read("SPECIAL_PREFIX.jsonl").splitlines()]
    require(prefix == rows, "every original per-call prefix retained")
    fields = {"index", "sequence", "lengths", "allocation_indices", "loan_offsets",
        "before_complete_hex", "after_complete_hex", "before_loan_hex", "after_loan_hex",
        "raw_return", "expected_abi", "expected_core", "elapsed_ns"}
    counts = collections.Counter()
    for index, row in enumerate(rows):
        require(type(row) is dict and set(row) == fields, "exact special fields")
        for name in ("index", "sequence", "raw_return", "expected_abi", "expected_core", "elapsed_ns"):
            require(type(row[name]) is int, "exact special integer type")
        for name in ("lengths", "allocation_indices", "loan_offsets"):
            require(type(row[name]) is list and len(row[name]) == 3 and
                    all(type(x) is int for x in row[name]), "exact special vector type")
        lengths, owners, backing, loans, abi, core = expected_special(index)
        require((row["index"], row["sequence"]) == (index, STANDARD_COUNT + index), "special sequence")
        require(row["lengths"] == lengths and row["allocation_indices"] == owners and
                row["loan_offsets"] == [16, 16, 16], "actual special allocation relationship")
        expected_backing = [data.hex() for data in backing]
        expected_loans = [data.hex() for data in loans]
        require(row["before_complete_hex"] == row["after_complete_hex"] == expected_backing,
                "full special backing, including consistent aliases and redzones")
        require(row["before_loan_hex"] == row["after_loan_hex"] == expected_loans,
                "full special loan views unchanged")
        require((row["expected_abi"], row["expected_core"], row["raw_return"]) ==
                (abi, core, (abi << 32) | core), "original ABI/Core special return")
        require(0 <= row["elapsed_ns"] < (1 << 64), "special elapsed representation")
        counts["ABI" if abi else "Core_length"] += 1
    require(dict(counts) == {"Core_length": 5, "ABI": 6}, "special return split")
    return dict(counts), {"observed_ABI_wall_ns_sum": sum(row["elapsed_ns"] for row in rows),
        "observed_ABI_wall_ns_max": max(row["elapsed_ns"] for row in rows)}

def audit_metadata(archive, protocol, protocol_raw):
    get = lambda name: decode_json(archive.read(name))
    require(archive.read("EXECUTION_PROTOCOL.json") == protocol_raw, "original exact execution protocol")
    attempt = get("ATTEMPT.json")
    require(attempt == {"protocol_sha256": sha(protocol_raw), "automatic_retry": False,
        "random_samples": 0, "fit_calls": 0, "business_adoptions": 0, "official_VM": 0}, "original attempt scope")
    result = get("RESULT.json")
    require(result["schema"] == "hepta.gaussian-probability-q16.result.r0" and
        result["status"] == "passed_pending_outer", "inner result remains pending outer")
    require(result["calls"] == {"native_entered": 395584, "native_returned": 395584,
        "standard_saved": 395573, "special_saved": 11}, "complete original ABI count")
    source_rows = get("SOURCE_INPUTS.json")["files"]
    sources = {row["path"]: row for row in source_rows}
    require(len(sources) == len(source_rows) and set(sources) == set(protocol["inputs"]), "complete frozen source set")
    for name, row in sources.items():
        require(set(row) == {"path", "bytes", "sha256", "content"} and type(row["content"]) is str,
                "literal source content row")
        data = row["content"].encode("utf-8")
        require({"bytes": len(data), "sha256": sha(data)} == protocol["inputs"][name] ==
                {"bytes": row["bytes"], "sha256": row["sha256"]}, "source bytes " + name)
    require(result["inputs_before"] == result["inputs_after"] == protocol["inputs"], "all candidate source guards")
    core_raw = archive.read("CANONICAL_CORE.json")
    core = decode_json(core_raw)
    require(core["schema"] == "hepta.hia.program.v9" and core["module"] == "gaussian_probability_q16_r0", "official parsed Core")
    require([f["name"] for f in core["functions"]] == ["f0", "q16_validate"] and
        sum(len(f["blocks"]) for f in core["functions"]) == 11 and
        sum(len(b["ops"]) + 1 for f in core["functions"] for b in f["blocks"]) == 204, "official graph inventory")
    trace = get("COMPILER_METHOD_TRACE.json")
    stack, counts = [], collections.Counter()
    require(type(trace) is list and 0 < len(trace) <= 128, "bounded original method events")
    previous = -1
    for event in trace:
        require(set(event) == {"method", "event", "elapsed_seconds"}, "exact method event")
        name, phase = event["method"], event["event"]
        require(name in {"assemble_program", "verify_program", "emit_program_machine", "compile_program_machine"}
            and phase in {"call", "return"}, "allowed original method")
        elapsed = event["elapsed_seconds"]
        require(type(elapsed) in (int, float) and previous <= elapsed < 540, "method event order")
        previous = elapsed
        if phase == "call":
            stack.append(name)
        else:
            require(stack and stack.pop() == name, "balanced original method nesting")
        counts[name + "_" + phase] += 1
    require(not stack and dict(counts) == result["compiler_method_counts"], "all events and reported counts")
    for name, number in (("assemble_program", 1), ("emit_program_machine", 2), ("compile_program_machine", 1)):
        require(counts[name + "_call"] == counts[name + "_return"] == number, "exact compiler count")
    require(counts["verify_program_call"] == counts["verify_program_return"] > 0, "complete verifier events")
    commands = get("LINK_COMMANDS.private.json")
    require(type(commands) is list and len(commands) == 2 and commands[0]["argv"][1:] == ["--version"], "two original linker calls")
    require(all(c["status"] == "completed" and c["returncode"] == 0 and
        c.get("process_guard", {}).get("profile") == "linux-pdeathsig-sigkill-exec-v1" for c in commands), "original bounded linker closure")
    build = get("BUILD_RECEIPT.private.json")
    require(build["ok"] is True and build["status"] == "native_emitted_not_executed" and
        build["claims"]["native_execution_qualified"] is False and
        build["profile"] == "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1" and
        build["exports"] == ["f0"] and build["foreign_buffer_exports"] == [["f0", 128]], "exact original build/ABI receipt")
    artifact = archive.read("converter.so")
    require(result["artifact"] == {"bytes": len(artifact), "sha256": sha(artifact)} ==
        {"bytes": build["artifact_bytes"], "sha256": build["artifact_sha256"]}, "executed original linked artifact")
    require(build["object_sha256"] == sha(archive.read("MACHINE_OBJECT.o")), "original object digest")
    return result

def audit_archive(path, expected_sha, protocol_raw):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 31 * MIB,
            "bounded original ZIP")
    archive_raw = path.read_bytes()
    require(sha(archive_raw) == expected_sha, "original outer-bound archive SHA")
    protocol = decode_json(protocol_raw)
    require(protocol["schema"] == "hepta.gaussian-probability-q16.execution.r0", "frozen execution protocol")
    expected_names = {"ATTEMPT.json", "EXECUTION_PROTOCOL.json", "SOURCE_INPUTS.json",
        "CANONICAL_CORE.json", "CORE_RECEIPT.json", "MACHINE_OBJECT.o",
        "BUILD_RECEIPT.private.json", "COMPILER_METHOD_TRACE.json", "LINK_COMMANDS.private.json",
        "converter.so", "STANDARD_RECORDS.bin", "BATCH_INTENTS.jsonl", "SPECIAL_PREFIX.jsonl",
        "SPECIAL_RECORDS.json", "RESULT.json", "CLOSED_MEMBER_INDEX.json"}
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        infos = archive.infolist()
        require(len(infos) == len(expected_names) and {i.filename for i in infos} == expected_names,
                "complete original closed namespace, no FAILURE")
        require(sum(i.file_size for i in infos) <= 224 * MIB and
            all(i.file_size <= 176 * MIB and not i.is_dir() and not i.flag_bits & 1
                and i.compress_type == zipfile.ZIP_DEFLATED for i in infos), "bounded unencrypted members")
        require(sum(i.file_size for i in infos if i.filename.endswith((".json", ".jsonl"))) <= 8 * MIB,
                "all JSON sidecars aggregate")
        index = decode_json(archive.read("CLOSED_MEMBER_INDEX.json"))
        require(index["schema"] == "hepta.probability-q16.closed-members.r0", "member index identity")
        rows = index["files"]
        listed = {row["path"]: row for row in rows}
        require(len(rows) == len(listed) == len(expected_names) - 1 and
                set(listed) == expected_names - {"CLOSED_MEMBER_INDEX.json"}, "exact payload index")
        for name, row in listed.items():
            require(set(row) == {"path", "bytes", "sha256"}, "exact member identity")
            digest, size = hashlib.sha256(), 0
            with archive.open(name) as stream:
                while data := stream.read(MIB):
                    digest.update(data)
                    size += len(data)
            require(size == row["bytes"] and digest.hexdigest() == row["sha256"],
                    "whole member SHA and original ZIP CRC: " + name)
        result = audit_metadata(archive, protocol, protocol_raw)
        standard, families, standard_cost = audit_standard(archive, result["standard_records"])
        special, special_cost = audit_special(archive)
        require(result["standard_counts"] == {str(k): v for k, v in standard.items()} and
                result["family_counts"] == {str(k): v for k, v in families.items()}, "reported count agreement")
        require(result["special_counts"] == {"total": 11, "ABI_refusals": 6, "Core_length_refusals": 5},
                "reported special split")
        batches = [decode_json(line) for line in archive.read("BATCH_INTENTS.jsonl").splitlines()]
        starts = list(range(0, STANDARD_COUNT, 1024))
        require(len(batches) == len(starts) == 387, "all pre-call batch intents")
        for row, start in zip(batches, starts):
            require(row == {"first": start, "maximum_last": min(start + 1023, STANDARD_COUNT - 1),
                "previous_saved": start, "native_entered": start}, "batch frontier continuity")
        phase = result["native_phase_elapsed_through_records_seconds"]
        elapsed = result["elapsed_before_result_seconds"]
        require(type(phase) in (int, float) and type(elapsed) in (int, float) and
                0 <= phase < 360 and phase <= elapsed < 540, "frozen phase/inner wall bounds")
        total_native_ns = standard_cost["observed_ABI_wall_ns_sum"] + special_cost["observed_ABI_wall_ns_sum"]
        require(total_native_ns < 360 * 10**9, "serial observed ABI wall bounded by phase")
    return {"schema": "hepta.gaussian-probability-q16.saved-inner-review.r0",
        "status": "passed_inner_saved_records_only",
        "original_archive": {"bytes": len(archive_raw), "sha256": expected_sha, "members": 16,
            "all_member_hashes_and_crc_verified": True},
        "standard_records": 395573, "special_records": 11, "ABI_invocations_returned": 395584,
        "Core_successes": 393529, "Core_unit_refusals": 2018,
        "Core_domain_or_length_refusals": 31, "ABI_refusals_before_Core": 6,
        "family_counts": families, "all_original_buffer_bytes_and_redzones_exact": True,
        "standard_observed_call_wall": standard_cost, "special_observed_call_wall": special_cost,
        "total_observed_ABI_wall_ns": total_native_ns,
        "observed_call_wall_excludes_reference_and_serialization_not_total_computing_cost": True,
        "native_phase_elapsed_through_records_seconds": phase,
        "inner_elapsed_before_result_seconds": elapsed,
        "reader_new_compiler_VM_native_random_fit_adoption_calls": 0,
        "still_requires_original_provider_outer_exit_zero_and_process_environment_closure": True}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    protocol = Path(args.protocol).read_bytes()
    require(len(protocol) <= 2 * MIB and sha(protocol) == args.protocol_sha256,
            "external frozen protocol bytes")
    result = audit_archive(Path(args.archive), args.archive_sha256, protocol)
    encoded = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(encoded) <= MIB, "small saved review")
    with Path(args.output).open("xb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(Path(args.output).resolve().parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    print(json.dumps(result, sort_keys=True))

if __name__ == "__main__":
    main()
