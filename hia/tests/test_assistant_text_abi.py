#!/usr/bin/env python3
"""Validate native assistant frames and replay the complete original Rust owner.

The reference executable compiles the six full frozen original source files.
The observer only logs child calls and formats complete public return values.
It contains no parser, composition rule, EOF model or expected-value generator.
"""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from test_network_host_abi import native_inputs, recheck_inputs

ROOT = Path(__file__).resolve().parents[2]
GUARD = bytes(range(1, 34))
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
ORIGINAL = "5c07ad6792d73357f3678a27874d0565a479d474"
SOURCE_NAMES = ("assistant_text.rs", "citation.rs", "proposed_plan.rs",
                "stream_text.rs", "inline_hidden_tag.rs", "tagged_line_parser.rs")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(path, report, expected=None):
    path = path.resolve(strict=True)
    raw = path.read_bytes()
    actual = digest(raw)
    prior = report["inputs"].get(str(path))
    require(prior is None or prior == actual, f"input changed: {path}")
    require(expected is None or actual == expected, f"input identity differs: {path}")
    report["inputs"][str(path)] = actual
    return raw


def pack(values):
    require(all(type(v) is str and v.isascii() and v.isdecimal()
                and 0 <= int(v) < 1 << 64 for v in values),
            "literal word is not a decimal u64")
    return struct.pack("<" + "Q" * len(values), *(int(v) for v in values))


def raw_frames(directory, corpus, report, *, module="assistant_text"):
    library = ctypes.CDLL(str(directory / ("libcodex_hia_" + module + ".so")))
    function = getattr(library, "codex_hia_" + module)
    function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    function.restype = ctypes.c_uint64
    cases = []
    for row in corpus["valid_frames"]:
        raw = pack(row["words"])
        require(len(raw) == 64 and len(row["reply_suffix"]) == 4,
                "valid literal has incorrect extent")
        cases.append((row["id"], raw, raw + pack(row["reply_suffix"])))
    for row in corpus["invalid_frames"]:
        raw = pack(row["words"])
        require(len(raw) == 64, "invalid literal has incorrect extent")
        cases.append((row["id"], raw, None))
    canonical = pack(["1", "0", "0", "0", "0", "0", "0", "0"])
    for size in range(64):
        cases.append((f"truncated-{size}", canonical[:size], None))
    for size in (65, 66, 71, 72, 80, 96, 128):
        cases.append((f"trailing-{size}", canonical + bytes(size - 64), None))
    require(len({row[0] for row in cases}) == len(cases), "duplicate raw case")
    for label, raw, success in cases:
        for capacity in (0, 95, 96, 112):
            for fill in (0, 0xA5):
                source = bytearray(GUARD + raw + GUARD)
                output = bytearray(GUARD + bytes([fill]) * capacity + GUARD)
                workspace = bytearray(GUARD + b"untouched workspace" + GUARD)
                before = [bytes(v) for v in (source, output, workspace)]
                buffers = [(ctypes.c_ubyte * len(v)).from_buffer(v)
                           for v in (source, output, workspace)]
                pointers = [ctypes.cast(ctypes.byref(v, len(GUARD)), ctypes.c_void_p)
                            for v in buffers]
                returned = function(pointers[0], len(raw), pointers[1], capacity,
                                    pointers[2], len(b"untouched workspace"))
                expected = INVALID if success is None else SHORT if capacity < 96 else 96
                wanted = bytearray(before[1])
                if expected == 96:
                    wanted[len(GUARD):len(GUARD) + 96] = success
                record = {
                    "id": label, "source_bytes": len(raw),
                    "capacity": capacity, "fill": fill,
                    "expected": expected, "returned_u64": str(returned),
                    "return_high_u32": returned >> 32,
                    "source_unchanged": bytes(source) == before[0],
                    "workspace_unchanged": bytes(workspace) == before[2],
                    "whole_output_matches": bytes(output) == bytes(wanted),
                }
                record["passed"] = (returned == expected and returned >> 32 == 0
                                    and record["source_unchanged"]
                                    and record["workspace_unchanged"]
                                    and record["whole_output_matches"])
                report["calls"].append(record)
                require(record["passed"], f"native assistant frame differs: {label}")
    report["raw_cases"] = len(cases)
    report["native_calls"] = len(report["calls"])


def payload(corpus):
    lines, calls = [], 0
    for row in corpus["streams"]:
        require(type(row["plan_mode"]) is bool and row["calls"], "invalid stream fixture")
        lines.append("N|" + str(int(row["plan_mode"])))
        for call in row["calls"]:
            if set(call) == {"push"}:
                value = call["push"]
                if type(value) is dict:
                    require(set(value) == {"repeat", "count", "suffix"}
                            and type(value["count"]) is int
                            and 0 <= value["count"] <= 1048577,
                            "invalid repeated data fixture")
                    value = value["repeat"] * value["count"] + value["suffix"]
                require(type(value) is str, "push input is not text")
                lines.append("P|" + value.encode().hex())
            else:
                require(call == {"finish": True}, "unknown public operation")
                lines.append("F")
            calls += 1
    for row in corpus["is_empty"]:
        lines.append("E|" + row["visible"].encode().hex() + "|"
                     + ",".join("s" + value.encode().hex() for value in row["citations"])
                     + "|" + ",".join(row["segments"]))
        calls += 1
    return ("\n".join(lines) + "\n").encode(), calls


def prefix(source, native_source, *, include_stream_helpers=False):
    modules = [
        ("stream_text", source / "stream_text.rs"),
        ("inline_hidden_tag", source / "inline_hidden_tag.rs"),
        ("tagged_line_parser", source / "tagged_line_parser.rs"),
        ("citation", source / "citation.rs"),
        ("proposed_plan", source / "proposed_plan.rs"),
        ("assistant_text", source / "assistant_text.rs"),
    ]
    lines = []
    for name, path in modules:
        lines.append(f"#[path = {json.dumps(str(path))}] mod {name};")
    native_modules = [
        "hia_native_citation_stream_parser", "hia_native_citation_stream_parser_wire",
        "hia_native_assistant_text", "hia_native_assistant_text_wire",
    ]
    if include_stream_helpers:
        native_modules.extend([
            "hia_native_stream_text_helpers", "hia_native_stream_text_helpers_wire",
        ])
    for name in native_modules:
        lines.append('#[cfg(feature = "hia-native")]')
        lines.append(f"#[path = {json.dumps(str(native_source / (name + '.rs')))}] mod {name};")
    lines.extend([
        "pub use stream_text::{StreamTextChunk, StreamTextParser};",
        "pub use inline_hidden_tag::{ExtractedInlineTag, InlineHiddenTagParser, InlineTagSpec};",
        "pub use proposed_plan::ProposedPlanSegment;",
        "pub use assistant_text::{AssistantTextChunk, AssistantTextStreamParser};",
    ])
    return "\n".join(lines) + "\n"


def original_replay(args, directory, authority, corpus, observer, report):
    source = ROOT / "codex-rs/utils/stream-parser/src"
    expected_paths = {"codex-rs/utils/stream-parser/src/" + name for name in SOURCE_NAMES}
    require(authority["schema"] == "codex.hia.assistant-text-original-sources.v1"
            and authority["revision"] == ORIGINAL
            and set(authority["files"]) == expected_paths,
            "original source authority identity differs")
    work = args.report.parent / (args.report.stem + "-oracle")
    require(not work.exists(), "use a fresh report path for original oracle evidence")
    work.mkdir(parents=True, mode=0o700)
    snapshot = work / "original-sources"
    snapshot.mkdir(mode=0o700)
    report["oracle_evidence"] = str(work)
    old_pins = {}
    for path, row in authority["files"].items():
        raw = row["utf8"].encode()
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"],
                f"complete original source differs: {path}")
        (snapshot / Path(path).name).write_bytes(raw)
        old_pins[path] = {"bytes": len(raw), "sha256": digest(raw)}
    report["original_sources"] = old_pins
    # Capture every current production Rust file that the current observer can load.
    current_paths = sorted(source.glob("*.rs"))
    for path in current_paths:
        bind(path, report)
    data, public_calls = payload(corpus)
    input_file = work / "input.txt"
    input_file.write_bytes(data)
    report["public_calls"] = public_calls
    report["public_streams"] = len(corpus["streams"])
    report["is_empty_cases"] = len(corpus["is_empty"])
    report["oracle_input_sha256"] = digest(data)
    rustc = shutil.which(args.rustc)
    require(rustc is not None, "Rust reference compiler is unavailable")
    rustc = str(Path(rustc).resolve(strict=True))
    report["reference_rustc"] = {
        "path": rustc, "sha256": digest(Path(rustc).read_bytes()),
        "version": subprocess.check_output([rustc, "--version"], text=True).strip(),
    }
    outputs = []
    invocations = []
    for label, root, native in (("original", snapshot, False), ("native", source, True)):
        rust = work / (label + ".rs")
        rust.write_text(prefix(root, source, include_stream_helpers=(
            args.build_profile in ("full-native39", "full-native40", "full-native41", "full-native42", "full-native43", "full-native44"))) + observer)
        binary = work / label
        command = [rustc, "--edition=2024", "--crate-name", "assistant_observer",
                   "-Awarnings", "-C", "opt-level=1", str(rust), "-o", str(binary)]
        if native:
            command += ["--cfg", 'feature="hia-native"', "-L", "native=" + str(directory)]
            native_modules = [
                "assistant_text", "citation_stream_parser",
                "proposed_plan_parser", "inline_hidden_tag",
            ]
            if args.build_profile in ("full-native39", "full-native40", "full-native41", "full-native42", "full-native43", "full-native44"):
                native_modules.append("stream_text_helpers")
            for module in native_modules:
                command += ["-l", "static=codex_hia_" + module]
        with (work / (label + "-compile.stdout")).open("wb") as out, \
                (work / (label + "-compile.stderr")).open("wb") as err:
            result = subprocess.run(command, stdout=out, stderr=err, timeout=120)
        invocations.append({"label": label, "argv": command, "returncode": result.returncode})
        require(result.returncode == 0, f"{label} original-owner observer failed to compile")
        stdout = work / (label + ".stdout")
        with input_file.open("rb") as src, stdout.open("wb") as out, \
                (work / (label + ".stderr")).open("wb") as err:
            result = subprocess.run([str(binary)], stdin=src, stdout=out, stderr=err, timeout=120)
        require(result.returncode == 0, f"{label} observer failed")
        outputs.append(stdout.read_bytes())
    report["oracle_compile"] = invocations
    require(outputs[0] == outputs[1], "native call order or full public return differs from original Rust")
    original_lines = outputs[0].splitlines()
    require(sum(line.startswith(b"R|") for line in original_lines) == public_calls,
            "public result count differs")
    report["original_behavior_equal"] = True
    report["child_call_trace_equal"] = True
    report["oracle_stdout_sha256"] = digest(outputs[0])
    report["oracle_stdout_bytes"] = len(outputs[0])
    report["observed_child_calls"] = sum(line.startswith((b"C|", b"P|")) for line in original_lines)
    for path, row in authority["files"].items():
        require((snapshot / Path(path).name).read_bytes() == row["utf8"].encode(),
                "original source changed during oracle execution")
    require(input_file.read_bytes() == data, "oracle input changed during execution")


def verify(args, report):
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    verified, count = {
        "full-native38": ("full38_manifest_verified", 38),
        "full-native39": ("full39_manifest_verified", 39),
        "full-native40": ("full40_manifest_verified", 40),
        "full-native41": ("full41_manifest_verified", 41),
        "full-native42": ("full42_manifest_verified", 42),
        "full-native43": ("full43_manifest_verified", 43),
        "full-native44": ("full44_manifest_verified", 44),
    }[args.build_profile]
    require(report["native_build"][verified] is True
            and report["native_build"]["module_count"] == count,
            "assistant ABI requires the requested complete native build")
    bind(Path(__file__), report)
    contract = json.loads(bind(ROOT / "hia/assistant_text_buffer_contract.json", report))
    source = bind(ROOT / contract["source_path"], report, contract["source_sha256"])
    require(contract["schema"] == "codex.hia.assistant-text-buffer-contract.v1"
            and contract["module"] == "assistant_text"
            and contract["entry_profile"] == "borrowed-buffers-u32-v1"
            and len(source) == contract["source_bytes"],
            "assistant source/contract identity differs")
    authority = json.loads(bind(ROOT / contract["authority"]["path"], report,
                                contract["authority"]["sha256"]))
    corpus = json.loads(bind(ROOT / contract["corpus"]["path"], report,
                             contract["corpus"]["sha256"]))
    require(corpus["schema"] == "codex.hia.assistant-text-inputs.v1", "corpus schema differs")
    observer = bind(ROOT / "hia/tests/assistant_text_oracle.rs", report).decode()
    require(str(directory / "libcodex_hia_assistant_text.so") in report["inputs"],
            "namespaced assistant library was not admitted")
    require(recheck_inputs(report), "source/build changed before invocation")
    raw_frames(directory, corpus, report)
    original_replay(args, directory, authority, corpus, observer, report)
    require(recheck_inputs(report), "source/build changed during qualification")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["full-native38", "full-native39", "full-native40", "full-native41", "full-native42", "full-native43", "full-native44"], default="full-native38")
    parser.add_argument("--rustc", default=os.environ.get("RUSTC", "rustc"))
    args = parser.parse_args()
    args.report = args.report.resolve()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema": "codex.hia.assistant-text-abi.v1", "passed": False,
              "calls": [], "inputs": {},
              "scope": "Native frame admission/atomicity, complete original Rust composition and actual child call order. Cargo owner tests and Core integration are separate."}
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in
                      ("passed", "native_calls", "public_calls", "observed_child_calls",
                       "original_behavior_equal", "child_call_trace_equal")}))


if __name__ == "__main__":
    main()
