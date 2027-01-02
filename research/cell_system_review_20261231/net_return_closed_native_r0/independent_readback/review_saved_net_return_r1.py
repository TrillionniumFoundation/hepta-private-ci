#!/usr/bin/env python3
"""Read one frozen native qualification. Never load or execute its candidate."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
from fractions import Fraction
import hashlib
import io
import itertools
import json
import os
from pathlib import Path, PurePosixPath
import resource
import shlex
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile

START = time.monotonic()
CPU_START = time.process_time()
CHECKS: Counter[str] = Counter()
COUNTS: Counter[str] = Counter()
INTERVALS: dict[tuple[int, int, int], tuple[int, int]] = {}
OUT: Path | None = None
LOW, HIGH, SCALE = 1024, 130048, 65536
RETURN_DENOMINATOR = 655360000
MAGIC_IN = int.from_bytes(b"ACTRET01", "little")
MAGIC_OUT = int.from_bytes(b"AROUT001", "little")
FEES = (0, 1, 5, 10, 50)
ACTIONS = (1024, 1025, 32768, 65535, 65536, 65537, 98304, 130047, 130048)
DENOMINATORS = (2, 3, 5, 1001, 4294967295)
BAD_CORE = (1 << 32) - 1
MEMBERS = (
    "execution/BUILD_RECEIPT.private.json",
    "execution/CANONICAL_CORE.json",
    "execution/CHILD_EXECUTION_REQUEST.private.json",
    "execution/CHILD_REQUEST.private.json",
    "execution/CHILD_STDERR.original.txt",
    "execution/CHILD_STDOUT.original.txt",
    "execution/CHILD_TERMINATION.json",
    "execution/CLOSED.json",
    "execution/COMPILER_CALLS.json",
    "execution/CORE_REPORT.json",
    "execution/ENVIRONMENT_AFTER.private.json",
    "execution/ENVIRONMENT_BEFORE.private.json",
    "execution/INTENT.json",
    "execution/LINK_COMMANDS.private.json",
    "execution/RESULT.json",
    "execution/SOURCE_AFTER.private.json",
    "execution/SOURCE_AFTER_BUILD.private.json",
    "execution/SOURCE_BEFORE.private.json",
    "execution/child/ABI_RECORDS.json",
    "execution/child/BASE_RECORDS.jsonl",
    "execution/child/CALL_INTENTS.jsonl",
    "execution/child/CALL_RETURNS.jsonl",
    "execution/child/IDEMPOTENCE_RECORDS.jsonl",
    "execution/child/INTENT.json",
    "execution/child/RESULT.json",
    "execution/net_return.so",
    "frozen/EXPECTED_NATIVE.jsonl",
    "frozen/PROTOCOL_R0.private.json",
    "frozen/UPSTREAM_SOURCE_IDENTITIES.json",
    "frozen/candidate.hepta",
    "frozen/native_child.py",
    "frozen/qualify_native.py",
)
ROW_KEYS = {
    "ordinal", "source_hex", "output_before_hex", "output_after_hex",
    "workspace_before_hex", "workspace_after_hex", "return_code",
}


def need(condition: bool, label: str) -> None:
    if not condition:
        raise ValueError(label)
    CHECKS[label] += 1


def pin(raw: bytes) -> dict:
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def reject_constant(value: str):
    raise ValueError("non-finite JSON number")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "JSON object keys unique")
        result[key] = value
    return result


def document(raw: bytes):
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def rows(raw: bytes, count: int) -> list:
    lines = raw.splitlines()
    need(len(lines) == count and all(lines), "exact nonempty JSONL row count")
    return [document(line) for line in lines]


def hex_bytes(value: str) -> bytes:
    need(isinstance(value, str) and len(value) <= 8192, "bounded byte hex")
    result = bytes.fromhex(value)
    need(result.hex() == value, "canonical lower-case byte hex")
    return result


def file_bytes(path: Path, expected: dict) -> tuple[bytes, tuple]:
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode), "regular input without symlink")
    need(before.st_size == expected["bytes"], "input length pin")
    need(before.st_size <= 2 * 1024 * 1024, "reader input size cap")
    with path.open("rb") as stream:
        raw = stream.read(expected["bytes"] + 1)
    need(pin(raw) == expected, "input complete SHA256 pin")
    identity = (before.st_dev, before.st_ino, before.st_mode, before.st_size,
                before.st_mtime_ns, before.st_ctime_ns)
    return raw, identity


def same_file(path: Path, expected: dict, before: tuple) -> None:
    _, after = file_bytes(path, expected)
    need(after == before, "input descriptor unchanged")


def save(name: str, value) -> None:
    need(OUT is not None, "output directory established")
    raw = canonical(value)
    need(len(raw) <= 1024 * 1024, "bounded reader output")
    with (OUT / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def wall_check() -> None:
    need(time.monotonic() - START < 60, "reader wall budget")


def timeout_handler(signum, frame):
    raise TimeoutError("independent saved reader wall budget")


def exact_integer(value) -> bool:
    return type(value) is int


def net_returns(action: int, fee: int) -> tuple[Fraction, Fraction]:
    q = Fraction(action, SCALE)
    debit = Fraction(fee, 10000) * abs(q - 1)
    return q - debit, 2 - q - debit


def endpoints(parent: int, fee: int, denominator: int) -> tuple[int, int]:
    key = (parent, fee, denominator)
    if key in INTERVALS:
        return INTERVALS[key]
    parent_plus, parent_minus = net_returns(parent, fee)
    beta = Fraction(denominator - 1, denominator)
    need(parent_plus > 0 and parent_minus > 0, "parent net returns positive")
    plus_floor, minus_floor = beta * parent_plus, beta * parent_minus
    left, right, lower_steps = LOW, HIGH, 0
    while left < right:
        mid = (left + right) // 2
        if net_returns(mid, fee)[0] >= plus_floor:
            right = mid
        else:
            left = mid + 1
        lower_steps += 1
    lower = left
    left, right, upper_steps = LOW, HIGH, 0
    while left < right:
        mid = (left + right + 1) // 2
        if net_returns(mid, fee)[1] >= minus_floor:
            left = mid
        else:
            right = mid - 1
        upper_steps += 1
    upper = left
    need(lower_steps <= 17 and upper_steps <= 17, "bounded independent endpoint search")
    need(LOW <= lower <= parent <= upper <= HIGH, "baseline belongs to interval")
    for action in (lower, upper):
        positive, negative = net_returns(action, fee)
        need(positive >= plus_floor and negative >= minus_floor,
             "both endpoint net-return inequalities")
    need(lower == LOW or net_returns(lower - 1, fee)[0] < plus_floor,
         "lower adjacent point violates positive inequality")
    need(upper == HIGH or net_returns(upper + 1, fee)[1] < minus_floor,
         "upper adjacent point violates negative inequality")
    INTERVALS[key] = (lower, upper)
    return lower, upper


def output_for(parent: int, candidate: int, fee: int, denominator: int) -> tuple[bytes, dict]:
    lower, upper = endpoints(parent, fee, denominator)
    selected = max(lower, min(candidate, upper))
    pp, pm = net_returns(parent, fee)
    sp, sm = net_returns(selected, fee)
    beta = Fraction(denominator - 1, denominator)
    need(sp >= beta * pp and sm >= beta * pm, "selected exact net-return inequalities")
    numerators = [x * RETURN_DENOMINATOR for x in (pp, pm, sp, sm)]
    need(all(x.denominator == 1 and 0 <= x < (1 << 64) for x in numerators),
         "exact integral output numerators")
    npp, npm, nsp, nsm = (x.numerator for x in numerators)
    words = (MAGIC_OUT, 1, parent, candidate, fee, denominator, selected, lower,
             upper, npp, npm, nsp, nsm, denominator - 1)
    return struct.pack("<14Q", *words), {
        "parent": parent, "candidate": candidate, "fee_basis_points": fee,
        "retention_denominator": denominator, "selected": selected,
        "lower": lower, "upper": upper,
        "positive_parent_numerator": npp, "negative_parent_numerator": npm,
        "positive_selected_numerator": nsp, "negative_selected_numerator": nsm,
        "return_denominator": RETURN_DENOMINATOR,
    }


def input_domain(source: bytes, output: bytes, workspace: bytes) -> tuple | None:
    if (len(source), len(output), len(workspace)) != (48, 112, 0):
        return None
    magic, version, parent, candidate, fee, denominator = struct.unpack("<6Q", source)
    if not (magic == MAGIC_IN and version == 1 and LOW <= parent <= HIGH and
            LOW <= candidate <= HIGH and fee in FEES and 2 <= denominator < (1 << 32)):
        return None
    return parent, candidate, fee, denominator


def check_acyclic(edges: dict) -> None:
    active, done = set(), set()

    def visit(node):
        need(node in edges, "graph target exists")
        need(node not in active, "saved Core graph acyclic")
        if node in done:
            return
        active.add(node)
        for target in edges[node]:
            visit(target)
        active.remove(node)
        done.add(node)

    for node in edges:
        visit(node)


def check_source_and_execution(data: dict, control: dict, reference_pin: dict) -> dict:
    original = document(data["frozen/PROTOCOL_R0.private.json"])
    pins = original["inputs"]
    need(len(pins) == 258, "original complete source pin count")
    source_raw = data["execution/SOURCE_BEFORE.private.json"]
    need(source_raw == data["execution/SOURCE_AFTER_BUILD.private.json"] ==
         data["execution/SOURCE_AFTER.private.json"], "three original source snapshots byte equal")
    need(document(source_raw) == pins, "source snapshots equal frozen input map")
    upstream = document(data["frozen/UPSTREAM_SOURCE_IDENTITIES.json"])
    need(upstream["revision"] == original["compiler_revision"] ==
         "dc7c2d68440cc030426054e19665b6f20a85290a", "fixed official compiler revision")
    need(upstream["repository"] == "TrillionniumFoundation/Hepta" and
         len(upstream["files"]) == 250, "official source projection identity")
    compiler_paths = set()
    for row in upstream["files"]:
        relative = PurePosixPath(row["path"])
        need(not relative.is_absolute() and ".." not in relative.parts, "safe upstream source path")
        path = original["compiler"] + "/" + row["path"]
        need(path not in compiler_paths, "upstream source paths unique")
        compiler_paths.add(path)
        need(pins[path] == {"bytes": row["bytes"], "sha256": row["sha256"]},
             "all upstream file identities match frozen guard")
        need(isinstance(row["git_blob"], str) and len(row["git_blob"]) == 40,
             "saved upstream Git identity shape")
    parent_dir = str(PurePosixPath(original["candidate"]).parent)
    frozen_names = ("candidate.hepta", "native_child.py", "qualify_native.py",
                    "EXPECTED_NATIVE.jsonl", "UPSTREAM_SOURCE_IDENTITIES.json")
    for name in frozen_names:
        need(pins[parent_dir + "/" + name] == pin(data["frozen/" + name]),
             "saved driver and candidate bytes bound before execution")
    reference_paths = [path for path in pins if path.endswith("/PROJECTIONS.json")]
    need(len(reference_paths) == 1 and pins[reference_paths[0]] == reference_pin ==
         original["preparation"]["reference"], "original reference independently pinned")
    runtime_paths = {original["preparation"]["python"], original["linker"]}
    need(set(pins) == compiler_paths | {parent_dir + "/" + n for n in frozen_names} |
         set(reference_paths) | runtime_paths, "complete 258-input classification")
    environment_before = document(data["execution/ENVIRONMENT_BEFORE.private.json"])
    environment_after = document(data["execution/ENVIRONMENT_AFTER.private.json"])
    for key in ("affinity", "ambient_selector_names", "platform", "python", "version"):
        need(environment_before[key] == environment_after[key], "original environment context unchanged")
    need(environment_before["ambient_selector_names"] == [] and
         environment_before["platform"] == "linux", "original Linux selector boundary")
    for path, saved_pin in environment_before["files"].items():
        need(environment_after["files"].get(path) == saved_pin, "all common imported file bytes unchanged")
    imported_compiler_count = 0
    for path, saved_pin in environment_after["files"].items():
        if path.startswith(original["compiler"] + "/"):
            need(path in compiler_paths and pins[path] == saved_pin, "actual compiler imports match source guard")
            imported_compiler_count += 1
    need(imported_compiler_count == 38, "actual official compiler import count")

    graph = document(data["execution/CANONICAL_CORE.json"])
    functions = graph["functions"]
    need(graph["schema"] == "hepta.hia.program.v9", "saved Core schema")
    need({fn["name"] for fn in functions} ==
         {"f0", "net_positive", "net_negative", "lower_bound", "upper_bound"},
         "saved Core exact functions")
    shape = {"functions": len(functions),
             "blocks": sum(len(fn["blocks"]) for fn in functions),
             "ops_and_terminators": sum(len(b["ops"]) + 1 for f in functions for b in f["blocks"])}
    need(shape == {"functions": 5, "blocks": 9, "ops_and_terminators": 186},
         "closed-form saved graph size")
    calls = {f["name"]: [] for f in functions}
    for fn in functions:
        edges = {}
        for block in fn["blocks"]:
            term = block["term"]
            edges[block["id"]] = ([term["then"]["target"], term["else"]["target"]]
                                  if term["op"] == "branch" else [])
            need(term["op"] in ("branch", "ret"), "no unexpected Core terminator")
            for operation in block["ops"]:
                if operation["op"] == "call":
                    calls[fn["name"]].append(operation["attrs"]["function"])
                if operation["op"].startswith("buffer.store"):
                    need(fn["name"] == "f0" and block["id"] == "guard_72" and
                         operation["args"][0] == "guard_72_out",
                         "writes only guarded output block")
        check_acyclic(edges)
    check_acyclic(calls)
    core_pin = pin(data["execution/CANONICAL_CORE.json"])
    core_report = document(data["execution/CORE_REPORT.json"])
    need(core_report["ok"] is True and core_report["functions_checked"] == 5 and
         core_report["blocks_checked"] == 9 and core_report["word_bits"] == 64 and
         core_report["program_sha256"] == core_pin["sha256"] and
         core_report["input_sha256"] == core_pin["sha256"], "original Core report binding")
    artifact = data["execution/net_return.so"]
    artifact_pin = pin(artifact)
    need(artifact[:6] == b"\x7fELF\x02\x01" and
         struct.unpack_from("<HH", artifact, 16) == (3, 62), "saved ELF64 shared x86-64")
    build = document(data["execution/BUILD_RECEIPT.private.json"])
    need(build["ok"] is True and build["artifact_sha256"] == artifact_pin["sha256"] and
         build["artifact_bytes"] == artifact_pin["bytes"] and
         build["core_sha256"] == core_pin["sha256"] and
         build["foreign_buffer_exports"] == [["f0", 113]], "original build and borrowed extent binding")
    need(build["claims"]["direct_machine_code"] is True and
         build["claims"]["fallback_used"] is False and build["claims"]["self_hosted"] is False,
         "hosted direct build scope")
    for row in document(data["execution/LINK_COMMANDS.private.json"]):
        need(row["status"] == "completed" and row["returncode"] == 0 and
             row["stdout_complete"] is True and row["stderr_complete"] is True,
             "all original linker commands completed")
        need(row["argv"][0] == original["linker"], "original linker executable binding")
        for stream in ("stdout", "stderr"):
            need(len(hex_bytes(row[stream + "_hex"])) == row[stream + "_total_bytes"],
                 "complete original linker stream")
    compiler_calls = document(data["execution/COMPILER_CALLS.json"])
    wanted_compiler = {}
    for name, count in (("assemble_program", 1), ("build_program_machine", 1),
                        ("compile_program_machine", 1), ("emit_program_machine", 2),
                        ("verify_program", 6)):
        wanted_compiler[name + "_entered"] = count
        wanted_compiler[name + "_return_event"] = count
    need(compiler_calls == wanted_compiler, "exact original compiler call accounting")

    parent = document(data["execution/RESULT.json"])
    child = document(data["execution/child/RESULT.json"])
    need(parent["status"] == child["status"] == "passed", "original parent and child results passed")
    need(parent["graph"] == shape and parent["compiler_calls"] == compiler_calls,
         "parent graph and compiler result consistent")
    need(parent["selfhost_or_B3_qualification"] is False and parent["VM_calls"] == 0,
         "no inherited B3 or VM qualification")
    for result in (parent, child):
        need(result["model_calls"] == result["owner_calls"] == result["new_task_samples"] == 0,
             "original zero model owner and sample counts")
    need(0 < parent["wall_seconds"] < 60 and 0 < parent["cpu_seconds"] < 45 and
         0 < child["wall_seconds"] < 35 and 0 < child["cpu_seconds"] < 30 and
         parent["child_cpu_seconds"] == child["cpu_seconds"], "original recorded timing scopes")
    need(data["execution/CHILD_STDOUT.original.txt"] == data["execution/child/RESULT.json"] and
         data["execution/CHILD_STDERR.original.txt"] == b"", "complete original child streams")
    need(document(data["execution/CHILD_TERMINATION.json"]) ==
         {"pidfd_kill_requested": False, "returncode": 0, "termination_confirmed": True},
         "original child normal termination")
    child_request = document(data["execution/CHILD_REQUEST.private.json"])
    need(child_request["inputs"] == pins and child_request["compiler"] == original["compiler"] and
         child_request["expected"] == original["expected"] and
         child_request["artifact_sha256"] == artifact_pin["sha256"],
         "original child request source and artifact binding")
    child_argv = document(data["execution/CHILD_EXECUTION_REQUEST.private.json"])
    need(child_argv["argv"][:4] == [original["preparation"]["python"], "-I", "-S", "-B"] and
         child_argv["argv"][4] == parent_dir + "/native_child.py" and
         child_argv["argv"][-1] == pin(data["execution/CHILD_REQUEST.private.json"])["sha256"] and
         child_argv["automatic_retries"] == 0 and child_argv["timeout_seconds"] == 40,
         "original exact child execution request")
    child_intent = document(data["execution/child/INTENT.json"])
    need(child_intent["request_sha256"] == child_argv["argv"][-1] and
         child_intent["native_calls_planned"] == 4095, "original child prior intent")
    protocol_pin = pin(data["frozen/PROTOCOL_R0.private.json"])
    need(document(data["execution/INTENT.json"]) ==
         {"protocol_sha256": protocol_pin["sha256"], "schema": original["schema"],
          "scope": original["scope"]}, "original parent prior intent")
    original_argv = shlex.split(control["arguments"]["cmd"])
    need(original_argv[:4] == ["/usr/bin/timeout", "--signal=TERM", "--kill-after=3s", "75s"] and
         original_argv[4:] == [original["preparation"]["python"], "-I", "-S", "-B",
                              parent_dir + "/qualify_native.py", protocol_pin["sha256"]],
         "original authoritative command exactly bound")
    for key, member in (("artifact", "net_return.so"), ("canonical_core", "CANONICAL_CORE.json"),
                        ("base_records", "child/BASE_RECORDS.jsonl"),
                        ("idempotence_records", "child/IDEMPOTENCE_RECORDS.jsonl"),
                        ("abi_records", "child/ABI_RECORDS.json")):
        need(parent[key] == pin(data["execution/" + member]), "parent saved artifact identity")
    for key, member in (("base_records", "BASE_RECORDS.jsonl"),
                        ("idempotence_records", "IDEMPOTENCE_RECORDS.jsonl"),
                        ("abi_records", "ABI_RECORDS.json"), ("call_intents", "CALL_INTENTS.jsonl"),
                        ("call_returns", "CALL_RETURNS.jsonl")):
        need(child[key] == pin(data["execution/child/" + member]), "child saved record identity")
    return {"parent": parent, "child": child, "graph": shape,
            "compiler_input_files": 250, "original_input_files": 258,
            "actual_compiler_imports": imported_compiler_count,
            "environment_common_files": len(environment_before["files"]),
            "environment_after_files": len(environment_after["files"]),
            "compiler_calls": compiler_calls, "artifact": artifact_pin}


def review_records(data: dict, reference: list) -> dict:
    base = rows(data["execution/child/BASE_RECORDS.jsonl"], 2056)
    expected = rows(data["frozen/EXPECTED_NATIVE.jsonl"], 2056)
    need(data["execution/child/BASE_RECORDS.jsonl"] == data["frozen/EXPECTED_NATIVE.jsonl"] and
         base == expected, "all standard expected bytes equal actual bytes")
    repeated = rows(data["execution/child/IDEMPOTENCE_RECORDS.jsonl"], 2025)
    intents = rows(data["execution/child/CALL_INTENTS.jsonl"], 4095)
    returned = rows(data["execution/child/CALL_RETURNS.jsonl"], 4095)
    specials = document(data["execution/child/ABI_RECORDS.json"])
    need(len(reference) == 2025 and len(specials) == 14, "reference and ABI record cardinalities")
    need([r["ordinal"] for r in base] == list(range(2056)) and
         [r["ordinal"] for r in repeated] == list(range(2025)), "exact standard record ordinals")
    need([r["call_id"] for r in intents] == list(range(4095)) and
         [r["call_id"] for r in returned] == list(range(4095)), "complete intent return call IDs")

    call_id = 0
    def consume(identity: dict, lengths: list, before: list[bytes], after: list[bytes], code: int):
        nonlocal call_id
        need(intents[call_id] == {
            "call_id": call_id, "identity": identity, "range_lengths": lengths,
            "owned_before_hex": [v.hex() for v in before],
        }, "entire original call intent matches independent reconstruction")
        need(returned[call_id] == {
            "call_id": call_id, "return_code": code,
            "owned_after_hex": [v.hex() for v in after],
        }, "entire original call return matches independent reconstruction")
        COUNTS["entered"] += 1
        COUNTS["completed"] += 1
        COUNTS["success" if code == 112 else "core_refusal" if code == BAD_CORE else "abi_refusal"] += 1
        COUNTS["owned_bytes_before"] += sum(map(len, before))
        COUNTS["owned_bytes_after"] += sum(map(len, after))
        call_id += 1

    def separated(row: dict, kind: str, source: bytes, out_before: bytes,
                  work: bytes, out_after: bytes, code: int):
        wanted = {
            "ordinal": row["ordinal"], "source_hex": source.hex(),
            "output_before_hex": out_before.hex(), "output_after_hex": out_after.hex(),
            "workspace_before_hex": work.hex(), "workspace_after_hex": work.hex(),
            "return_code": code,
        }
        need(set(row) == ROW_KEYS and row == wanted, "entire standard record independently reconstructed")
        prefix, suffix = b"\xda" * 32, b"\xcd" * 32
        before = [prefix + v + suffix for v in (source, out_before, work)]
        after = [prefix + v + suffix for v in (source, out_after, work)]
        consume({"kind": kind, "ordinal": row["ordinal"], "loan_offsets": [32, 32, 32]},
                [len(source), len(out_before), len(work)], before, after, code)
        COUNTS["redzone_allocations"] += 3
        COUNTS["redzone_bytes_before"] += 192
        COUNTS["redzone_bytes_after"] += 192

    inputs_seen = set()
    bad_labels = []
    for ordinal, row in enumerate(base):
        wall_check()
        source, out_before, work = [hex_bytes(row[k]) for k in
                                   ("source_hex", "output_before_hex", "workspace_before_hex")]
        args = input_domain(source, out_before, work)
        if ordinal < 2025:
            need(args is not None and args not in inputs_seen, "all reference inputs valid and unique")
            inputs_seen.add(args)
            want_output, numeric = output_for(*args)
            ref = reference[ordinal]
            need(set(ref) == set(numeric) | {"lower_search_steps", "upper_search_steps"},
                 "original reference exact fields")
            need(all(exact_integer(v) for v in ref.values()), "reference fields exact integers")
            need({k: ref[k] for k in numeric} == numeric, "all reference numeric fields independently checked")
            need(0 <= ref["lower_search_steps"] <= 17 and 0 <= ref["upper_search_steps"] <= 17,
                 "historical reference search counts bounded")
            need(source == struct.pack("<6Q", MAGIC_IN, 1, *args) and
                 out_before == b"\xa5" * 112 and work == b"", "original valid fixture bytes")
            separated(row, "base", source, out_before, work, want_output, 112)
            selected = numeric["selected"]
            new_source = struct.pack("<6Q", MAGIC_IN, 1, args[0], selected, args[2], args[3])
            new_output, new_numeric = output_for(args[0], selected, args[2], args[3])
            need(new_numeric["selected"] == selected and new_numeric["lower"] == numeric["lower"] and
                 new_numeric["upper"] == numeric["upper"], "projection idempotence")
            need(new_output[:24] == want_output[:24] and new_output[32:] == want_output[32:] and
                 new_output[24:32] == struct.pack("<Q", selected), "only candidate echo changes on repeat")
            separated(repeated[ordinal], "idempotence", new_source, out_before, work, new_output, 112)
            COUNTS["idempotence"] += 1
        else:
            need(args is None and max(len(source), len(out_before), len(work)) <= 113,
                 "invalid standard input reaches Core refusal domain")
            separated(row, "base", source, out_before, work, out_before, BAD_CORE)
            if len(source) != 48:
                label = ("source_length", len(source))
            elif len(out_before) != 112:
                label = ("output_length", len(out_before))
            elif len(work) != 0:
                label = ("workspace_length", len(work))
            else:
                words = struct.unpack("<6Q", source)
                first_words = struct.unpack("<6Q", hex_bytes(base[0]["source_hex"]))
                differences = [(index, value) for index, value in enumerate(words)
                               if value != first_words[index]]
                need(len(differences) == 1, "Core bad-word cases change one field")
                label = ("word", *differences[0])
            bad_labels.append(label)
    need(inputs_seen == set(itertools.product(ACTIONS, ACTIONS, FEES, DENOMINATORS)),
         "complete fixed original 2025 input grid")
    bad_expected = [("source_length", n) for n in (0, 1, 47, 49)]
    bad_expected += [("output_length", n) for n in (0, 1, 111, 113)]
    bad_expected += [("workspace_length", 1)]
    for index, values in (
        (0, (0, 1, (1 << 64) - 1)), (1, (0, 2, (1 << 64) - 1)),
        (2, (0, 1023, 130049, (1 << 64) - 1)),
        (3, (0, 1023, 130049, (1 << 64) - 1)),
        (4, (2, 49, 51, (1 << 64) - 1)),
        (5, (0, 1, 1 << 32, (1 << 64) - 1)),
    ):
        bad_expected += [("word", index, value) for value in values]
    need(bad_labels == bad_expected, "all 31 specific Core refusals accounted")

    first = base[0]
    source = hex_bytes(first["source_hex"])
    before = hex_bytes(first["output_before_hex"])
    wanted, _ = output_for(*input_domain(source, before, b""))
    index = 0
    for family, status in (("extent", 1), ("null", 2), ("address_overflow", 3)):
        for which in range(3):
            values = [source, before, b""]
            if family == "extent":
                values[which] = (values[which] + bytes(114))[:114]
            lengths = list(map(len, values))
            if family in ("null", "address_overflow"):
                lengths[which] = 1 if family == "null" else 16
            code = status << 32
            consume({"kind": family, "range": which}, lengths, values, values, code)
            want_record = {
                "family": family, "range": which, "return_code": code,
                "owned_before_hex": [v.hex() for v in values],
                "owned_after_hex": [v.hex() for v in values],
                "pointer_mode": family, "range_lengths": lengths,
            }
            need(specials[index] == want_record, "complete pointer or extent refusal record")
            index += 1
    for family in ("source_output", "source_workspace", "output_workspace"):
        if family == "source_output":
            values, lengths = [source + before[40:], source, before], [48, 112, 0]
        else:
            values, lengths = [source, before], [48, 112, 1]
        code = 4 << 32
        consume({"kind": "alias_" + family}, lengths, values, values, code)
        need(specials[index] == {
            "family": "alias_" + family, "return_code": code,
            "owned_before_hex": [v.hex() for v in values],
            "owned_after_hex": [v.hex() for v in values], "range_lengths": lengths,
        }, "complete alias refusal record")
        index += 1
    for order in ("source_then_output", "output_then_source"):
        raw_before = source + before if order == "source_then_output" else before + source
        raw_after = source + wanted if order == "source_then_output" else wanted + source
        offsets = [0, 48, 0] if order == "source_then_output" else [112, 0, 0]
        consume({"kind": order}, [48, 112, 0], [raw_before], [raw_after], 112)
        need(specials[index] == {
            "family": order, "return_code": 112, "owned_before_hex": [raw_before.hex()],
            "owned_after_hex": [raw_after.hex()], "range_offsets": offsets,
            "range_lengths": [48, 112, 0],
        }, "complete adjacent nonaliasing output record")
        COUNTS["adjacency"] += 1
        index += 1
    need(call_id == 4095 and index == 14 and len(INTERVALS) == 225,
         "all saved calls and independent intervals exhausted")
    return dict(COUNTS)


def review(archive_raw: bytes, control_raw: bytes, reference_raw: bytes, protocol: dict) -> dict:
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        need(len(names) == len(set(names)) == 32 and set(names) == set(MEMBERS),
             "exact archive membership without duplicate names")
        need(sum(entry.file_size for entry in entries) <= 20 * 1024 * 1024,
             "bounded expanded original archive")
        for entry in entries:
            path = PurePosixPath(entry.filename)
            need(not path.is_absolute() and ".." not in path.parts and not entry.is_dir() and
                 not entry.flag_bits & 1 and entry.file_size <= 8 * 1024 * 1024,
                 "safe bounded archive member")
            need(not stat.S_ISLNK(entry.external_attr >> 16), "archive contains no symlink")
        need(archive.testzip() is None, "all original member CRCs")
        data = {name: archive.read(name) for name in names}
    control = document(control_raw)
    need(control["terminal"]["exit_code"] == 0, "original authoritative terminal zero")
    lines = control["terminal"]["output"].splitlines()
    need(len(lines) == 2 and lines[1].startswith("ORIGINAL_CUSTODY_TRANSPORT "),
         "complete original stdout transport framing")
    transport = document(lines[1].split(" ", 1)[1].encode())
    need(base64.b64decode(transport["archive_base64"], validate=True) == archive_raw and
         transport["archive"] == pin(archive_raw), "same authoritative returned archive bytes")
    need(transport["members"] == {name: pin(raw) for name, raw in data.items()},
         "complete transport member-set binding")
    need(transport["requires_original_tool_exit_zero_and_saved_independent_review"] is True,
         "original acceptance requires independent review")
    need(document(lines[0].encode()) == document(data["execution/RESULT.json"]),
         "original terminal result equals saved result")
    closed = document(data["execution/CLOSED.json"])
    execution = {name.removeprefix("execution/"): pin(raw) for name, raw in data.items()
                 if name.startswith("execution/") and name != "execution/CLOSED.json"}
    need(closed["files"] == execution and len(execution) == 25,
         "CLOSED binds complete execution member set")
    need(not any("FAILURE" in name for name in names), "original failure record absent from complete set")
    for name, expected in protocol["saved_member_pins"].items():
        need(pin(data[name]) == expected, "independently frozen original member identity")
    provenance = check_source_and_execution(data, control, pin(reference_raw))
    computed = review_records(data, document(reference_raw))
    wanted = {"entered": 4095, "completed": 4095, "success": 4052, "core_refusal": 31,
              "abi_refusal": 12, "idempotence": 2025, "adjacency": 2}
    need({key: computed[key] for key in wanted} == wanted ==
         provenance["parent"]["native_calls"] == provenance["child"]["calls"],
         "computed calls equal both original result inventories")
    need(provenance["child"]["whole_reply_idempotence_claimed"] is False,
         "original idempotence does not promise identical candidate echo")
    return {
        "original_scope": {
            "standard_rows": 2056, "independent_reference_rows": 2025,
            "independent_intervals": 225, "native_calls": wanted,
            "compiler_calls": provenance["compiler_calls"],
            "graph": provenance["graph"], "artifact": provenance["artifact"],
            "compiler_input_files": provenance["compiler_input_files"],
            "original_input_files": provenance["original_input_files"],
            "actual_compiler_imports": provenance["actual_compiler_imports"],
            "environment_common_files": provenance["environment_common_files"],
            "environment_after_files": provenance["environment_after_files"],
            "parent_wall_prepublication_seconds": provenance["parent"]["wall_seconds"],
            "parent_cpu_prepublication_seconds": provenance["parent"]["cpu_seconds"],
            "child_wall_prepublication_seconds": provenance["child"]["wall_seconds"],
            "child_cpu_prepublication_seconds": provenance["child"]["cpu_seconds"],
        },
        "computed_byte_coverage": computed,
        "qualified_scope": "Original hosted direct x86-64 f0 calls and saved artifacts only.",
        "limits": [
            "No B3/selfhost, live owner, currentness, training, or business adoption qualification.",
            "Saved pointer modes are tied to the pinned original child source; raw addresses were not logged.",
            "Standard and idempotence calls include all three 32-byte prefix/suffix redzones.",
            "Special ABI cases cover every logged owned byte; unlogged spare allocation bytes are not claimed.",
            "Projection is idempotent; the echoed candidate word may change on the second call.",
            "Saved file hashes corroborate the recorded source guard; this reader does not rerun the compiler.",
        ],
    }



def publish_transport() -> None:
    """Carry the complete small reader output in its authoritative tool return."""
    need(OUT is not None, "reader transport directory established")
    allowed = {"INTENT.json", "ENVIRONMENT.private.json", "INTERVALS.json",
               "RESULT.json", "CLOSED.json", "FAILURE.json"}
    captured = {}
    for path in sorted(OUT.iterdir()):
        need(path.name in allowed and path.is_file() and not path.is_symlink(),
             "reader transport exact allowed files")
        raw = path.read_bytes()
        need(len(raw) <= 1024 * 1024, "reader transport individual bound")
        captured[path.name] = raw
    need(sum(map(len, captured.values())) <= 2 * 1024 * 1024,
         "reader transport expanded bound")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, raw in captured.items():
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)
    encoded = buffer.getvalue()
    need(len(encoded) <= 512 * 1024, "reader transport compressed bound")
    with zipfile.ZipFile(io.BytesIO(encoded)) as archive:
        need(archive.testzip() is None and
             {n: archive.read(n) for n in archive.namelist()} == captured,
             "reader output transport complete byte readback")
    record = {"schema": "hepta.net-return-saved-independent-reader.transport.r1",
              "archive": pin(encoded), "members": {n: pin(v) for n, v in captured.items()},
              "archive_base64": base64.b64encode(encoded).decode("ascii")}
    print("SAVED_READER_CUSTODY_TRANSPORT " + canonical(record).decode().rstrip("\n"),
          flush=True)

def main() -> None:
    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGXCPU})
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 60 - (time.monotonic() - START)))
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "reader isolated interpreter")
    protocol_raw = args.protocol.read_bytes()
    need(len(protocol_raw) < 64 * 1024 and
         pin(protocol_raw)["sha256"] == args.protocol_sha256, "frozen reader protocol identity")
    protocol = document(protocol_raw)
    source_raw = Path(__file__).read_bytes()
    need(pin(source_raw) == protocol["reader"], "frozen reader source identity")
    need(pin(Path(sys.executable).read_bytes()) == protocol["reader_runtime"]["python_binary"] and
         sys.version == protocol["reader_runtime"]["python_version"], "frozen reader interpreter")
    need(protocol["limits"] == {
        "CPU_soft_hard_seconds": [30, 35], "AS_bytes": 536870912,
        "individual_output_bytes": 1048576, "wall_seconds": 60,
        "outer_seconds": 65, "outer_kill_seconds": 3, "automatic_retries": 0,
    }, "frozen reader limits")
    paths = {"archive": args.archive, "control": args.control, "reference": args.reference}
    inputs, descriptors = {}, {}
    for label, path in paths.items():
        inputs[label], descriptors[label] = file_bytes(path, protocol["inputs"][label])
    need(args.output.is_absolute() and not args.output.exists(), "fresh absolute reader output")
    args.output.mkdir(mode=0o700)
    OUT = args.output
    sync_directory(OUT.parent)
    save("INTENT.json", {
        "schema": "hepta.net-return-saved-independent-reader.intent.r1",
        "protocol": pin(protocol_raw), "reader": pin(source_raw),
        "inputs": protocol["inputs"], "new_native_calls": 0, "new_compiler_calls": 0,
        "new_model_calls": 0, "new_training_calls": 0, "new_owner_calls": 0,
    })
    save("ENVIRONMENT.private.json", {
        "executable": sys.executable, "version": sys.version,
        "platform": sys.platform, "affinity": sorted(os.sched_getaffinity(0)),
        "input_descriptors": descriptors, "limits": protocol["limits"],
    })
    answer = review(inputs["archive"], inputs["control"], inputs["reference"], protocol)
    for label, path in paths.items():
        same_file(path, protocol["inputs"][label], descriptors[label])
    need(args.protocol.read_bytes() == protocol_raw and Path(__file__).read_bytes() == source_raw,
         "reader and protocol unchanged")
    save("INTERVALS.json", [
        {"parent": p, "fee_basis_points": b, "retention_denominator": d, "lower": lo, "upper": hi}
        for (p, b, d), (lo, hi) in sorted(INTERVALS.items())
    ])
    wall_check()
    answer.update({
        "schema": "hepta.net-return-saved-independent-reader.result.r1",
        "status": "passed", "reader": pin(source_raw), "protocol": pin(protocol_raw),
        "inputs": protocol["inputs"], "input_source_before_after_equal": True,
        "new_native_calls": 0, "new_compiler_calls": 0, "new_model_calls": 0,
        "new_training_calls": 0, "new_owner_calls": 0, "new_scientific_samples": 0,
        "checks_by_contract": dict(sorted(CHECKS.items())),
        "check_invocations": sum(CHECKS.values()),
        "reader_wall_before_publication_seconds": time.monotonic() - START,
        "reader_cpu_before_publication_seconds": time.process_time() - CPU_START,
        "reader_max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "acceptance": "Require this new reader's authoritative outer exit 0, RESULT, CLOSED, and no FAILURE.",
    })
    save("RESULT.json", answer)
    sync_directory(OUT)
    wall_check()
    save("CLOSED.json", {
        "schema": "hepta.net-return-saved-independent-reader.custody.r1",
        "files": {path.name: pin(path.read_bytes()) for path in sorted(OUT.iterdir())},
        "wall_after_result_fsync_seconds": time.monotonic() - START,
        "cpu_after_result_fsync_seconds": time.process_time() - CPU_START,
        "timer_kept_active_through_publication": True,
    })
    sync_directory(OUT)
    wall_check()
    print(canonical({"status": "passed", "result": pin((OUT / "RESULT.json").read_bytes()),
                     "original_native_calls_reviewed": 4095, "new_native_calls": 0}).decode(),
          end="", flush=True)
    wall_check()
    publish_transport()
    wall_check()
    # The timer remains active until normal process exit.


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if OUT is not None:
            try:
                save("FAILURE.json", {
                    "schema": "hepta.net-return-saved-independent-reader.failure.r1",
                    "error_type": type(error).__name__, "error": str(error),
                    "checks_completed": sum(CHECKS.values()), "calls_completed": dict(COUNTS),
                    "traceback": traceback.format_exc(),
                })
                sync_directory(OUT)
            except BaseException:
                pass
        traceback.print_exc()
        if OUT is not None:
            try:
                publish_transport()
            except BaseException:
                traceback.print_exc()
        raise SystemExit(1)
