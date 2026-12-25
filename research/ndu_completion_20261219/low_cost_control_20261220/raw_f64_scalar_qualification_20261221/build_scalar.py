"""Two fixed hosted-direct build API calls; generated code is never loaded here."""
import datetime
import json
from pathlib import Path
import subprocess
import sys
sys.dont_write_bytecode = True
import time
import traceback

from common import (HEPTA_COMMIT, HEPTA_FILES, HEPTA_TREE, LINKER_SHA, dump, environment,
                    identity, members, parser, require, scalar_module, verify)


def source_snapshot(source):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=source, text=True, timeout=10).strip()
    return dict(head=git("rev-parse", "HEAD"), tree=git("rev-parse", "HEAD^{tree}"),
                git_status=git("status", "--porcelain", "--untracked-files=all"),
                files={name: identity(source / name) for name in HEPTA_FILES})


def main():
    options = parser(__doc__)
    options.add_argument("--output", type=Path, required=True)
    args = options.parse_args()
    output, source, linker = args.output.resolve(), args.hepta_source.resolve(), args.linker.resolve()
    require(not output.is_relative_to(source), "Build output must be outside compiler checkout")
    output.mkdir(parents=True, exist_ok=False)
    start, code = time.monotonic(), 1
    record = dict(schema="hepta.raw-f64-scalar.build.v1", command=sys.argv, automatic_retry=False,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), generated_code_executed=False,
        source_freeze_sha256=args.freeze_sha256, python_version=sys.version,
        python_executable=identity(Path(sys.executable).resolve()))
    dump(output / "START.json", record)
    try:
        environment()
        record["identity_before"] = verify(args)
        record["hepta_before"] = source_snapshot(source)
        require(record["hepta_before"]["head"] == HEPTA_COMMIT
                and record["hepta_before"]["tree"] == HEPTA_TREE
                and not record["hepta_before"]["git_status"], "Compiler is not fixed and clean")
        record["linker_before"] = identity(linker)
        require(record["linker_before"]["sha256"] == LINKER_SHA, "Linker identity mismatch")
        version = subprocess.run([str(linker), "--version"], capture_output=True, text=True, timeout=5)
        record["linker_version"] = dict(exit_code=version.returncode, stdout=version.stdout, stderr=version.stderr)
        require(version.returncode == 0 and "GNU ld" in version.stdout and "2.44" in version.stdout,
                "Fixed GNU linker version required")
        codegen = scalar_module("scalar_codegen")
        document = codegen.program()
        dump(output / "scalar.core.json", document)
        (output / "SOURCE_FREEZE.json").write_bytes(args.freeze.read_bytes())
        sys.path.insert(0, str(source))
        from hepta import hia_core_api
        require(Path(hia_core_api.__file__).resolve() == source / "hepta/hia_core_api.py", "Wrong compiler module")
        receipts = []
        for kind, suffix in (("object", "o"), ("shared", "so")):
            commands, begin = [], time.monotonic()
            try:
                built = hia_core_api.build_core(document, output / ("scalar." + suffix), backend="native",
                    kind=kind, linker=str(linker), foreign_buffer_exports=codegen.foreign_exports(), command_log=commands)
            finally:
                dump(output / (kind + ".commands.json"), commands)
                dump(output / (kind + ".elapsed.json"), dict(seconds=time.monotonic() - begin))
            dump(output / (kind + ".receipt.json"), built)
            require(built["ok"] and built["claims"]["direct_machine_code"] and not built["claims"]["self_hosted"],
                    "Wrong compilation backend")
            require(set(built["exports"]) == {name for name, extent in codegen.foreign_exports()}, "Unexpected exports")
            require(not any("llvm" in name.lower() for name in sys.modules), "Unexpected LLVM dependency")
            receipts.append(built)
        obj, shared = identity(output / "scalar.o"), identity(output / "scalar.so")
        require(all(receipt["object_sha256"] == obj["sha256"] for receipt in receipts), "Object build mismatch")
        require(receipts[0]["artifact_sha256"] == obj["sha256"]
                and receipts[1]["artifact_sha256"] == shared["sha256"], "Artifact receipt mismatch")
        record["artifacts"] = dict(object=obj, shared=shared, core=identity(output / "scalar.core.json"))
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    for label, read in (("identity_after", lambda: verify(args)),
                        ("hepta_after", lambda: source_snapshot(source)), ("linker_after", lambda: identity(linker))):
        try:
            record[label] = read()
            require(record[label] == record[label.replace("_after", "_before")], "Build input/source changed")
        except BaseException:
            code = 1
            record[label + "_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - start,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", members(output))
    print(json.dumps(dict(passed=code == 0, exit_code=code)), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
