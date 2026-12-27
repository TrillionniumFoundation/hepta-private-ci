"""Compile the exact original request validator and reproduce both retained streams."""
from pathlib import Path
import gzip
import hashlib
import json
import os
import stat
import struct

from intuition_request_admission_cases import (
    U64_MAX, WIDE_COUNTS, inventory, patch_bound, request_cases,
)
from intuition_request_admission_dependencies import (
    LIMIT, build_sha2, command, identity, track, write_json,
)

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures/intuition_request_admission"
MANIFEST = FIXTURE / "manifest.json"
REVISION = "7c8e1aeb3776ea85225ebe31e2e0114f43bbe4ea"
CORE_SHA = "0f40a281dcff496b34bd7529390c2d6b2dc81e8f05694cb8dd63c171bb7767df"
MAIN_SHA = "dc11101ed13c03492d5a142748fbe4bf2334bccfefbe676fe22d0549a8a0791a"
VECTOR_SHA = "a7e6d5ed87eb1189778a6655096a7ca553321e35aa20dc980e521960013a5a60"
VECTOR_BYTES = 57_593_090


def admit_originals(report):
    track(report, MANIFEST)
    manifest = json.loads(MANIFEST.read_bytes())
    if (manifest["schema"] != "codex.hia.intuition-request-admission-original.v3"
            or manifest["revision"] != REVISION
            or manifest["tree"] != "fc257ea1486d62500c6d3d96c8909d80024d9f11"):
        raise ValueError("original request source authority differs")
    seen = set()
    for row in manifest["files"]:
        relative = Path(row["name"])
        if relative.name != row["name"] or row["name"] in seen:
            raise ValueError("invalid or duplicate original fixture path")
        seen.add(row["name"])
        path = FIXTURE / relative
        track(report, path, row)
        raw = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if row["git_blob"] != blob:
            raise ValueError("original fixture Git blob differs")
    calibrated = (FIXTURE / "original_calibrated.rs.txt").read_bytes()
    extraction = json.loads((FIXTURE / "source-extraction-manifest.json").read_bytes())
    if extraction["revision"] != REVISION:
        raise ValueError("original extraction revision differs")
    blocks = []
    for row in extraction["functions"]:
        original = calibrated[row["byte_start"]:row["byte_end"]]
        fixture = FIXTURE / f"original_{row['name']}.rs.txt"
        if (original != fixture.read_bytes() or len(original) != row["bytes"]
                or hashlib.sha256(original).hexdigest() != row["sha256"]):
            raise ValueError("original function slice differs")
        blocks.append(original)
    types = extraction["request_type_block"]
    original_types = calibrated[types["byte_start"]:types["byte_end"]]
    if original_types != (FIXTURE / "original_request_types.rs.txt").read_bytes():
        raise ValueError("original request/error type block differs")
    helper = json.loads((FIXTURE / "original-hash-helper-manifest.json").read_bytes())
    digest = (FIXTURE / "original_digest.rs.txt").read_bytes()
    actual = digest[helper["byte_start"]:helper["byte_end"]]
    if (actual != (FIXTURE / "original_Digest32_of_bytes.rs.txt").read_bytes()
            or hashlib.sha256(actual).hexdigest() != helper["sha256"]):
        raise ValueError("the sixth original helper differs")
    core = (FIXTURE / "original_core.rs.txt").read_bytes()
    body = original_types + b"\n" + b"\n".join(blocks)
    if (hashlib.sha256(core).hexdigest() != CORE_SHA or core.count(body) != 1
            or identity(FIXTURE / "oracle_main.rs.txt")["sha256"] != MAIN_SHA):
        raise ValueError("independent original core or transport scaffold differs")
    for name in ("bounded", "fixed", "identity", "digest"):
        row = next(value for value in extraction["source_inputs"]
                   if value["local_path"] == f"authority/{name}.rs")
        track(report, FIXTURE / f"original_{name}.rs.txt", row)
    authoring = json.loads((FIXTURE / "kernel-authoring-report.json").read_bytes())
    wire = FIXTURE / "original_wire_digest.hepta.txt"
    track(report, wire, authoring["source_wire"])
    kernel = HERE.parent / "intuition_request_admission.hepta"
    track(report, kernel, authoring["kernel"])
    wire_bytes, kernel_bytes = wire.read_bytes(), kernel.read_bytes()
    for row in authoring["frozen_standard_sha_helpers"]:
        block = wire_bytes[row["byte_start"]:row["byte_end"]]
        if (len(block) != row["bytes"] or hashlib.sha256(block).hexdigest() != row["sha256"]
                or kernel_bytes.count(block) != 1):
            raise ValueError("the copied standard digest helper differs from its original source")
    report["original_authority"] = {
        "revision": REVISION, "tree": manifest["tree"],
        "validator_bytes": 4044,
        "validator_sha256": "b173b374c28072189b92541b96ffcb707e67a0d6d3d2ac2eb981b01240a9e272",
        "value_type_files": 4, "helper_functions": 6, "live_hia_reference": False,
        "core_sha256": CORE_SHA, "main_sha256": MAIN_SHA,
    }
    return manifest


def write_lines(path, lines):
    with path.open("x", encoding="ascii", newline="\n") as stream:
        for line in lines:
            stream.write(line + "\n")
    if path.stat().st_size > LIMIT:
        raise ValueError("generated oracle input exceeds the fixed byte budget")


def read_lines(path, count):
    if path.stat().st_size > LIMIT:
        raise ValueError("oracle output exceeds the fixed byte budget")
    lines = path.read_text(encoding="ascii").splitlines()
    if len(lines) != count:
        raise ValueError(f"oracle returned {len(lines)} lines, expected {count}")
    return lines


def bind_sources(cases, lines):
    cursor, sources = iter(lines), []
    for case in cases:
        if case.bind:
            value = bytes.fromhex(next(cursor))
            if (len(value) != len(case.source) or value[:416] != case.source[:416]
                    or value[480:] != case.source[480:]):
                raise ValueError(f"original bind changed non-digest bytes: {case.label}")
        else:
            value = case.source
        sources.append(patch_bound(value, case.after_bind))
    if next(cursor, None) is not None:
        raise ValueError("excess original bind output")
    return sources


def validate_reply(case, source, output):
    if len(output) != len(source) + 80:
        raise ValueError(f"original reply width differs: {case.label}")
    header = struct.unpack_from("<8Q", output)
    count = struct.unpack_from("<Q", source, 8)[0]
    if (header[:2] != (1, count) or header[4:] != (len(source), 0, 0, 0)
            or output[64:-16] != source or output[-16:] != bytes(16)):
        raise ValueError(f"original reply framing differs: {case.label}")
    if case.expected is not None and header[2:4] != case.expected:
        raise ValueError(f"source-review expected error differs: {case.label}: {header[2:4]}")
    if header[2] == 2:
        if header[3] > 16:
            raise ValueError("unrecognized original digest label")
    elif header[2] not in (0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13) or header[3] != U64_MAX:
        raise ValueError("unrecognized original status")


def original_toolchain_snapshot(rustc, host, report, *, record_inputs):
    root = rustc.parent.parent
    library_root = root / "lib"
    standard_library = library_root / "rustlib" / host / "lib"
    if not stat.S_ISDIR(standard_library.lstat().st_mode):
        raise ValueError("the explicit target standard-library directory is required")

    def file_row(path):
        value = track(report, path) if record_inputs else identity(path)
        return {**value, "mode": stat.S_IMODE(path.lstat().st_mode)}

    def entry(path, relative):
        info = path.lstat()
        if stat.S_ISREG(info.st_mode):
            return {"relative_path": relative, "kind": "file", **file_row(path)}
        if stat.S_ISLNK(info.st_mode):
            resolved = path.resolve(strict=True)
            if not resolved.is_file():
                raise ValueError("directory symlinks are not admitted in the standard-library closure")
            return {"relative_path": relative, "kind": "symlink", "path": str(path),
                    "mode": stat.S_IMODE(info.st_mode), "link_text": os.readlink(path),
                    "resolved": file_row(resolved)}
        if stat.S_ISDIR(info.st_mode):
            return {"relative_path": relative, "kind": "directory", "path": str(path),
                    "mode": stat.S_IMODE(info.st_mode)}
        raise ValueError("unexpected file type in the compiler/standard-library closure")

    drivers = sorted(library_root.glob("*rustc_driver*"))
    llvm = sorted(library_root.glob("*LLVM*"))
    if not drivers:
        raise ValueError("the actual compiler driver is missing")
    runtime = [entry(path, path.name) for path in sorted(set(drivers + llvm))]
    standard = [entry(path, path.relative_to(standard_library).as_posix())
                for path in sorted(standard_library.rglob("*"))]
    if not any(row["kind"] == "file" for row in standard):
        raise ValueError("the complete target standard library is empty")
    return {
        "schema": "codex.hia.intuition-request-original-toolchain.v1",
        "root": str(root), "host": host, "compiler": file_row(rustc),
        "compiler_runtime": runtime, "standard_library_root": str(standard_library),
        "standard_library_root_mode": stat.S_IMODE(standard_library.lstat().st_mode),
        "standard_library_entries": standard,
        "system_sdk_and_linker_closure_fully_bound": False,
        "scope": "Actual compiler, observed rustc_driver/LLVM entries, and every target standard-library file, link and directory. External platform SDK/linker dependencies are outside this closure claim.",
    }


def run_originals(work, rustc, report):
    manifest = admit_originals(report)
    rustc = Path(rustc).resolve(strict=True)
    if rustc.name != "rustc":
        raise ValueError("an actual explicit rustc executable is required")
    host = "x86_64-unknown-linux-gnu"
    before = original_toolchain_snapshot(rustc, host, report, record_inputs=True)
    before_path = work / "original-toolchain-before.json"
    write_json(before_path, before)
    report["original_toolchain"] = {
        "before_manifest": track(report, before_path), "unchanged": False,
        "standard_library_entry_count": len(before["standard_library_entries"]),
        "system_sdk_and_linker_closure_fully_bound": False,
    }
    try:
        return run_admitted_originals(work, rustc, host, manifest, report)
    finally:
        try:
            after = original_toolchain_snapshot(rustc, host, report, record_inputs=False)
            after_path = work / "original-toolchain-after.json"
            write_json(after_path, after)
            report["original_toolchain"]["after_manifest"] = track(report, after_path)
            report["original_toolchain"]["unchanged"] = before == after
            if before != after:
                raise ValueError("actual original compiler/standard-library bytes or complete file set changed")
        except BaseException as error:
            report["original_toolchain"].update(
                unchanged=False, postcheck_error=f"{type(error).__name__}: {error}")
            raise


def run_admitted_originals(work, rustc, host, manifest, report):
    version_path = command([rustc, "--version", "--verbose"], work, "01-rustc-version",
                           report, group="original")
    version = version_path.read_text()
    if not version.startswith("rustc 1.96.0 ") or f"host: {host}\n" not in version:
        raise ValueError("this current Linux qualification requires the pinned Rust 1.96 host")
    sha2, closure = build_sha2(work, rustc, host, FIXTURE, manifest, report)
    cases = list(request_cases())
    plan = inventory()
    if len(cases) != 2850 or plan["protocol_refusal_cases_planned"] != 410:
        raise ValueError("fixed current request corpus differs")
    bind_input = work / "bind-input.txt"
    write_lines(bind_input, ("bind " + case.source.hex() for case in cases if case.bind))
    track(report, bind_input)
    profiles = []
    for index, (name, optimization, overflow) in enumerate(
            (("o0_checked", "0", "yes"), ("o3_unchecked", "3", "no"))):
        executable = work / f"original-{name}"
        number = 2 + index * 3
        command([rustc, "--edition=2024", "--crate-name", "frozen_intuition_request_oracle",
                 "-C", f"opt-level={optimization}", "-C", f"overflow-checks={overflow}",
                 "--extern", f"sha2={sha2}", "-L", f"dependency={closure}",
                 "-L", f"native={closure}", FIXTURE / "oracle_main.rs.txt", "-o", executable],
                work, f"{number:02}-compile-{name}", report, group="original")
        track(report, executable)
        bindings = command([executable], work, f"{number + 1:02}-bind-{name}",
                           report, group="original", stdin=bind_input)
        sources = bind_sources(cases, read_lines(bindings, plan["original_bind_requests_per_build"]))
        inputs = work / f"validate-input-{name}.txt"
        lines = [f"{case.mode} {source.hex()}" for case, source in zip(cases, sources, strict=True)]
        lines.extend(f"count-helper {count}" for count in WIDE_COUNTS)
        write_lines(inputs, lines)
        track(report, inputs)
        answers = command([executable], work, f"{number + 2:02}-validate-{name}",
                          report, group="original", stdin=inputs)
        results = read_lines(answers, len(cases) + len(WIDE_COUNTS))
        observed = []
        for case, source, line in zip(cases, sources, results[:len(cases)], strict=True):
            output = bytes.fromhex(line)
            validate_reply(case, source, output)
            observed.append((case.label, source, output))
        if results[len(cases):] != [f"1 {U64_MAX}"] * len(WIDE_COUNTS):
            raise ValueError("separate original wide-count helper outcomes differ")
        profiles.append(observed)
    if profiles[0] != profiles[1]:
        raise ValueError("the two actual original overflow/optimization profiles disagree")
    vectors = work / "original-request-vectors.jsonl"
    write_lines(vectors, (json.dumps(
        {"label": label, "source_hex": source.hex(), "reply_hex": reply.hex()},
        sort_keys=True, separators=(",", ":")) for label, source, reply in profiles[0]))
    actual = track(report, vectors)
    if actual["bytes"] != VECTOR_BYTES or actual["sha256"] != VECTOR_SHA:
        raise ValueError("the actual current original differs from the retained complete vectors")
    retained = FIXTURE / "original-request-vectors.jsonl.gz"
    digest, size = hashlib.sha256(), 0
    with gzip.open(retained, "rb") as stream:
        while chunk := stream.read(1_048_576):
            size += len(chunk)
            if size > VECTOR_BYTES:
                raise ValueError("retained original vector length exceeded")
            digest.update(chunk)
    if size != VECTOR_BYTES or digest.hexdigest() != VECTOR_SHA:
        raise ValueError("retained original vector bytes differ")
    if len(report["original_commands"]) != 7 or len(report["dependency_commands"]) != 2:
        raise ValueError("fixed original/dependency process inventory differs")
    original = {
        "original_rust_profiles_agree": True, "request_vectors": actual,
        "wide_count_helper_results": [
            {"count": count, "status": 1, "detail": U64_MAX} for count in WIDE_COUNTS],
        "actual_original_request_cases": len(cases),
        "original_processes": 7, "separate_dependency_processes": 2,
        "native_calls_from_count_helpers": 0, "native_calls": 0,
    }
    write_json(work / "original-only-result.json", original)
    report["actual_original_result"] = original
    report["retained_original_vectors_matched"] = True
    return vectors, original
