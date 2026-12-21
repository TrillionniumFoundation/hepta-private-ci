"""One fixed target, object/shared builds only; never loads generated code."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

from vector_identity import (HEPTA_COMMIT, HEPTA_TREE, RUNTIME, dump, environment, helper,
    identity, local_module, members, parser, require, space_guard, target_spec, tool_identity, verify)


def compiler_snapshot(source):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=source, text=True, timeout=10).strip()
    return dict(head=git("rev-parse", "HEAD"), tree=git("rev-parse", "HEAD^{tree}"),
        git_status=git("status", "--porcelain", "--untracked-files=all"),
        files={name: identity(source / name) for name in helper().HEPTA_FILES})


def main():
    options = parser(__doc__)
    options.add_argument("--target", required=True)
    options.add_argument("--output", type=Path, required=True)
    options.add_argument("--run-root", type=Path, required=True)
    args = options.parse_args()
    output, run_root = args.output.resolve(), args.run_root.resolve()
    source, linker = args.hepta_source.resolve(), args.linker.resolve()
    require(output != run_root and output.is_relative_to(run_root)
            and not run_root.is_relative_to(source), "Fresh build must be inside its run, outside compiler")
    output.mkdir(parents=True, exist_ok=False)
    started, code = time.monotonic(), 1
    record = dict(schema="hepta.raw-f64-actor-native.build.v1", command=sys.argv,
        target_id=args.target, source_freeze_sha256=args.freeze_sha256,
        started_utc=datetime.now(timezone.utc).isoformat(), automatic_retry=False,
        generated_code_executed=False, fixture_generation_executed=False,
        raw_f64_parameter_hex_decoded_to_numbers=False)
    dump(output / "START.json", record)
    try:
        record["runtime"] = environment()
        record["space_before"] = space_guard(run_root)
        record["identity_before"] = verify(args)
        record["compiler_before"] = compiler_snapshot(source)
        require(record["compiler_before"]["head"] == HEPTA_COMMIT
                and record["compiler_before"]["tree"] == HEPTA_TREE
                and not record["compiler_before"]["git_status"], "Compiler must remain the fixed clean a2bc7")
        record["linker_before"] = tool_identity(linker, "linker")
        version = subprocess.run([str(linker), "--version"], capture_output=True, text=True, timeout=5)
        record["linker_version"] = dict(exit_code=version.returncode, stdout=version.stdout, stderr=version.stderr)
        require(version.returncode == 0 and version.stdout.splitlines()[0] == RUNTIME["linker"]["version"],
                "ROG C2 linker version")
        target = target_spec(args, args.target)
        record["target"] = target
        record["complete_profile_json_decoded"] = target["kind"] == "actor"
        codegen = local_module("actor_codegen")
        for name in ("core_templates", "rne_codegen"):
            local_module(name)
        if target["kind"] == "diagnostic":
            document = codegen.diagnostic_program(target["arm"], target["scale"])
        else:
            profile_raw = (args.profiles / target["profile_name"]).read_bytes()
            document = codegen.actor_program(profile_raw, (args.profiles / "MANIFEST.json").read_bytes())
            with (output / "profile.json").open("xb") as stream:
                stream.write(profile_raw)
        dump(output / "vector.core.json", document)
        with (output / "SOURCE_FREEZE.json").open("xb") as stream:
            stream.write(args.freeze.read_bytes())
        exports = codegen.foreign_exports(target["kind"])
        require(exports == ((target["export"], 768),), "Only the declared public buffer export")
        sys.path.insert(0, str(source))
        from hepta import hia_core_api
        require(Path(hia_core_api.__file__).resolve() == source / "hepta/hia_core_api.py", "Wrong compiler module")
        receipts = []
        for kind, suffix in (("object", "o"), ("shared", "so")):
            commands, begin = [], time.monotonic()
            try:
                built = hia_core_api.build_core(document, output / ("vector." + suffix), backend="native",
                    kind=kind, linker=str(linker), foreign_buffer_exports=exports, command_log=commands)
            finally:
                dump(output / (kind + ".commands.json"), commands)
                dump(output / (kind + ".elapsed.json"), dict(seconds=time.monotonic() - begin))
            dump(output / (kind + ".receipt.json"), built)
            require(built["ok"] and built["claims"]["direct_machine_code"] and not built["claims"]["self_hosted"]
                    and set(built["exports"]) == {target["export"]}, "Wrong backend or accidental helper export")
            require(not any("llvm" in name.lower() for name in sys.modules), "Unexpected LLVM dependency")
            receipts.append(built)
        obj, shared = identity(output / "vector.o"), identity(output / "vector.so")
        require(all(item["object_sha256"] == obj["sha256"] for item in receipts), "Object build mismatch")
        require(receipts[0]["artifact_sha256"] == obj["sha256"]
                and receipts[1]["artifact_sha256"] == shared["sha256"], "Artifact receipt mismatch")
        record["artifacts"] = dict(core=identity(output / "vector.core.json"), object=obj, shared=shared)
        record["build_api_calls"] = 2
        record["space_after_build"] = space_guard(run_root)
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    for name, read in (("identity_after", lambda: verify(args)),
                       ("compiler_after", lambda: compiler_snapshot(source)), ("linker_after", lambda: identity(linker))):
        try:
            record[name] = read()
            require(record[name] == record[name.replace("_after", "_before")], "Build source/input identity changed")
        except BaseException:
            code = 1
            record[name + "_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - started,
                  ended_utc=datetime.now(timezone.utc).isoformat())
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", members(output))
    print(json.dumps(dict(passed=code == 0, exit_code=code)), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
