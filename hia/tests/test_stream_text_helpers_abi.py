#!/usr/bin/env python3
"""Compare native complete-string helpers with six whole original Rust sources."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from test_assistant_text_abi import (
    ORIGINAL, ROOT, SOURCE_NAMES, bind, digest, prefix, raw_frames, require,
)
from test_network_host_abi import native_inputs, recheck_inputs


def input_bytes(corpus):
    lines = []
    for row in corpus["texts"]:
        value = row["text"]
        if type(value) is dict:
            require(set(value) == {"prefix", "repeat", "count", "suffix"}
                    and type(value["count"]) is int
                    and 0 <= value["count"] <= 1048577,
                    "invalid repeated input fixture")
            value = value["prefix"] + value["repeat"] * value["count"] + value["suffix"]
        require(type(value) is str, "helper input is not text")
        lines.append("T|" + value.encode().hex())
    for row in corpus["is_empty"]:
        lines.append("E|" + row["visible"].encode().hex() + "|"
                     + ",".join("s" + text.encode().hex() for text in row["elements"]))
    return ("\n".join(lines) + "\n").encode()


def replay(args, directory, authority, corpus, observer, report):
    expected = {"codex-rs/utils/stream-parser/src/" + name for name in SOURCE_NAMES}
    require(authority["schema"] == "codex.hia.assistant-text-original-sources.v1"
            and authority["revision"] == ORIGINAL and set(authority["files"]) == expected,
            "original complete source authority differs")
    work = args.report.parent / (args.report.stem + "-oracle")
    require(not work.exists(), "use a fresh report path for original helper evidence")
    work.mkdir(parents=True, mode=0o700)
    snapshot = work / "original-sources"
    snapshot.mkdir(mode=0o700)
    report["oracle_evidence"] = str(work)
    for path, row in authority["files"].items():
        raw = row["utf8"].encode()
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"],
                "original source is incomplete: " + path)
        (snapshot / Path(path).name).write_bytes(raw)
    source = ROOT / "codex-rs/utils/stream-parser/src"
    for path in sorted(source.glob("*.rs")):
        bind(path, report)
    data = input_bytes(corpus)
    input_file = work / "input.txt"
    input_file.write_bytes(data)
    report["oracle_input_sha256"] = digest(data)
    report["text_cases"] = len(corpus["texts"])
    report["is_empty_cases"] = len(corpus["is_empty"])
    report["public_calls"] = 3 * len(corpus["texts"]) + len(corpus["is_empty"])
    rustc = shutil.which(args.rustc)
    require(rustc is not None, "original Rust reference compiler unavailable")
    rustc = str(Path(rustc).resolve(strict=True))
    report["reference_rustc"] = dict(path=rustc, sha256=digest(Path(rustc).read_bytes()),
        version=subprocess.check_output([rustc, "--version"], text=True).strip())
    outputs = []
    commands = []
    for label, root, native in (("original", snapshot, False), ("native", source, True)):
        program = work / (label + ".rs")
        program.write_text(prefix(root, source, include_stream_helpers=True)
            + "pub use citation::CitationStreamParser;\n"
            + "pub use proposed_plan::ProposedPlanParser;\n" + observer)
        binary = work / label
        command = [rustc, "--edition=2024", "--crate-name", "stream_helpers_observer",
                   "-Awarnings", "-C", "opt-level=1", str(program), "-o", str(binary)]
        if native:
            command += ["--cfg", 'feature="hia-native"', "-L", "native=" + str(directory)]
            for module in ("stream_text_helpers", "assistant_text", "citation_stream_parser",
                           "proposed_plan_parser", "inline_hidden_tag"):
                command += ["-l", "static=codex_hia_" + module]
        with (work / (label + "-compile.stdout")).open("wb") as out, \
                (work / (label + "-compile.stderr")).open("wb") as err:
            result = subprocess.run(command, stdout=out, stderr=err, timeout=120)
        commands.append(dict(label=label, argv=command, returncode=result.returncode))
        require(result.returncode == 0, label + " original helper observer failed to compile")
        stdout = work / (label + ".stdout")
        with input_file.open("rb") as src, stdout.open("wb") as out, \
                (work / (label + ".stderr")).open("wb") as err:
            result = subprocess.run([str(binary)], stdin=src, stdout=out, stderr=err, timeout=120)
        require(result.returncode == 0, label + " original helper observer failed")
        outputs.append(stdout.read_bytes())
    report["oracle_compile"] = commands
    require(outputs[0] == outputs[1], "native helper public returns differ from complete original Rust")
    require(sum(line.startswith(b"R|") for line in outputs[0].splitlines()) == report["public_calls"],
            "original public call count differs")
    report["original_behavior_equal"] = True
    report["oracle_stdout_sha256"] = digest(outputs[0])
    report["oracle_stdout_bytes"] = len(outputs[0])
    for path, row in authority["files"].items():
        require((snapshot / Path(path).name).read_bytes() == row["utf8"].encode(),
                "original source changed during replay")
    require(input_file.read_bytes() == data, "original helper input changed")


def verify(args, report):
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    verified, count = {
        "full-native39": ("full39_manifest_verified", 39),
        "full-native40": ("full40_manifest_verified", 40),
        "full-native41": ("full41_manifest_verified", 41),
        "full-native42": ("full42_manifest_verified", 42),
        "full-native43": ("full43_manifest_verified", 43),
        "full-native44": ("full44_manifest_verified", 44),
    }[args.build_profile]
    require(report["native_build"][verified] is True
            and report["native_build"]["module_count"] == count,
            "stream helper ABI requires the requested complete native build")
    bind(Path(__file__), report)
    bind(ROOT / "hia/tests/test_assistant_text_abi.py", report)
    contract = json.loads(bind(ROOT / "hia/stream_text_helpers_buffer_contract.json", report))
    source = bind(ROOT / contract["source_path"], report, contract["source_sha256"])
    require(contract["schema"] == "codex.hia.stream-text-helpers-buffer-contract.v1"
            and contract["module"] == "stream_text_helpers"
            and contract["entry_profile"] == "borrowed-buffers-u32-v1"
            and len(source) == contract["source_bytes"], "helper source/contract differs")
    authority = json.loads(bind(ROOT / contract["authority"]["path"], report,
                                contract["authority"]["sha256"]))
    corpus = json.loads(bind(ROOT / contract["corpus"]["path"], report,
                             contract["corpus"]["sha256"]))
    require(corpus["schema"] == "codex.hia.stream-text-helpers-inputs.v1", "helper corpus differs")
    observer = bind(ROOT / "hia/tests/stream_text_helpers_oracle.rs", report).decode()
    require(str(directory / "libcodex_hia_stream_text_helpers.so") in report["inputs"],
            "namespaced helper library was not admitted")
    require(recheck_inputs(report), "helper inputs changed before invocation")
    raw_frames(directory, corpus, report, module="stream_text_helpers")
    replay(args, directory, authority, corpus, observer, report)
    require(recheck_inputs(report), "helper inputs changed during qualification")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["full-native39", "full-native40", "full-native41", "full-native42", "full-native43", "full-native44"], default="full-native39")
    parser.add_argument("--rustc", default=os.environ.get("RUSTC", "rustc"))
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(not args.report.exists(), "report must be new; preserve prior results")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.stream-text-helpers-abi.v1", passed=False,
        calls=[], inputs={}, scope="Raw helper frames/guards and complete original public helper returns. Existing assistant child-trace, crate, Core and installed gates remain separate.")
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in
        ("passed", "native_calls", "public_calls", "original_behavior_equal")}))


if __name__ == "__main__":
    main()
