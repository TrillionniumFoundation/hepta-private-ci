"""One profile-bound hosted-direct build; never executes the generated kernel."""
import argparse
import datetime
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
sys.dont_write_bytecode = True
import time
import traceback

from kernel_codegen import EXPORT, INPUT_BYTES, program
from native_identity import (HEPTA_COMMIT, HEPTA_FILES, LINKER_SHA, abi_gate, dump,
                             identity, own_freeze, profile_input, require)


def source_snapshot(source):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=source, text=True).strip()
    return dict(head=git("rev-parse", "HEAD"), tree=git("rev-parse", "HEAD^{tree}"),
                git_status=git("status", "--porcelain", "--untracked-files=all"),
                files={name: identity(source / name) for name in HEPTA_FILES})


def main():
    parser = argparse.ArgumentParser()
    for name in ("profile", "prepared-manifest", "quantized-freeze", "native-freeze", "abi-outer",
                 "hepta-source", "output", "linker"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("prepared-manifest-sha256", "native-freeze-sha256", "abi-outer-sha256", "abi-manifest-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    source, output, linker = args.hepta_source.resolve(), args.output.resolve(), args.linker.resolve()
    require(output != source and not output.is_relative_to(source), "Build output must be outside the compiler checkout")
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    record = dict(schema="hepta.quantized-native.build.v1", command=sys.argv,
                  started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  automatic_retry=False, model_inference_executed=False, generated_code_executed=False)
    inputs = {"profile.json": args.profile, "profiles_MANIFEST.json": args.prepared_manifest,
              "quantized_SOURCE_FREEZE.json": args.quantized_freeze, "native_SOURCE_FREEZE.json": args.native_freeze,
              "abi_outer_RESULT.json": args.abi_outer, "abi_MANIFEST.json": args.abi_outer.parent / "MANIFEST.json",
              "abi_inner_RESULT.json": args.abi_outer.parent / "qualification/RESULT.json"}
    code = 1
    dump(output / "START.json", record)
    try:
        require(sys.version_info[:3] == (3, 12, 16) and sys.platform == "linux"
                and platform.machine().lower() in ("x86_64", "amd64") and sys.byteorder == "little",
                "Fixed Linux x86_64 Python 3.12.16 build environment required")
        require(not [key for key in os.environ if key.startswith("HEPTA_HIA_")], "Unselected helper environment required")
        record["source_before"] = own_freeze(args.native_freeze, args.native_freeze_sha256)
        record["inputs_before"] = {name: identity(path) for name, path in inputs.items()}
        record["abi_gate"] = abi_gate(args.abi_outer, args.abi_outer_sha256, args.abi_manifest_sha256)
        profile = profile_input(args.profile, args.prepared_manifest, args.prepared_manifest_sha256,
                                args.quantized_freeze, "recompute")
        record["profile_sha256"] = record["inputs_before"]["profile.json"]["sha256"]
        record["actor_id"] = profile["actor_id"]
        record["python"] = dict(version=sys.version, executable=identity(Path(sys.executable).resolve()))
        record["linker_before"] = identity(linker)
        require(record["linker_before"]["sha256"] == LINKER_SHA, "Fixed linker identity required")
        version = subprocess.run([str(linker), "--version"], capture_output=True, text=True, timeout=5)
        record["linker_version"] = dict(stdout=version.stdout, stderr=version.stderr, exit_code=version.returncode)
        require(version.returncode == 0 and "GNU ld" in version.stdout and "2.44" in version.stdout, "Linker version mismatch")
        record["hepta_before"] = source_snapshot(source)
        require(record["hepta_before"]["head"] == HEPTA_COMMIT and not record["hepta_before"]["git_status"], "Compiler checkout is not fixed and clean")
        require(all(record["hepta_before"]["files"][n]["sha256"] == h for n, h in HEPTA_FILES.items()), "Compiler file identity differs")
        for name, path in inputs.items():
            (output / name).write_bytes(path.read_bytes())
        document = program(profile, record["profile_sha256"])
        dump(output / "actor.core.json", document)
        sys.path.insert(0, str(source))
        from hepta import hia_core_api
        require(Path(hia_core_api.__file__).resolve() == source / "hepta/hia_core_api.py", "Wrong compiler module")
        receipts = []
        for kind, suffix in (("object", "o"), ("shared", "so")):
            commands, begin = [], time.monotonic()
            try:
                built = hia_core_api.build_core(document, output / ("actor." + suffix), backend="native",
                    kind=kind, linker=str(linker), foreign_buffer_exports=((EXPORT, INPUT_BYTES),), command_log=commands)
            finally:
                dump(output / (kind + ".commands.json"), commands)
                dump(output / (kind + ".elapsed.json"), dict(seconds=time.monotonic() - begin))
            dump(output / (kind + ".receipt.json"), built)
            require(built["ok"] and built["claims"]["direct_machine_code"] and not built["claims"]["self_hosted"], "Wrong compilation backend")
            require(set(built["exports"]) == {EXPORT}, "Unexpected native exports")
            require(not any("llvm" in name.lower() for name in sys.modules), "Unexpected LLVM dependency")
            receipts.append(built)
        objects, library = identity(output / "actor.o"), identity(output / "actor.so")
        require(all(item["object_sha256"] == objects["sha256"] for item in receipts), "Object build identities differ")
        require(receipts[0]["artifact_sha256"] == objects["sha256"]
                and receipts[1]["artifact_sha256"] == library["sha256"], "Published artifact identity mismatch")
        record["artifacts"] = {"object": objects, "shared": library, "core": identity(output / "actor.core.json")}
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    for label, read in (("source_after", lambda: own_freeze(args.native_freeze, args.native_freeze_sha256)),
                        ("inputs_after", lambda: {name: identity(path) for name, path in inputs.items()}),
                        ("hepta_after", lambda: source_snapshot(source)), ("linker_after", lambda: identity(linker)),
                        ("abi_after", lambda: abi_gate(args.abi_outer, args.abi_outer_sha256, args.abi_manifest_sha256))):
        try:
            record[label] = read()
        except BaseException:
            record[label] = dict(read_failure=traceback.format_exc())
            code = 1
    for after, before in (("source_after", "source_before"), ("inputs_after", "inputs_before"),
                          ("hepta_after", "hepta_before"), ("linker_after", "linker_before"), ("abi_after", "abi_gate")):
        if before not in record or record[after] != record[before]:
            code = 1
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - started,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", {str(path.relative_to(output)): identity(path)
         for path in sorted(output.rglob("*")) if path.is_file()})
    print(json.dumps(dict(passed=code == 0, exit_code=code, actor_id=record.get("actor_id"))), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
