"""Build only the two frozen A1 kernels with the retained original B3."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
import platform
import resource
import shutil
import time
import traceback
from custody import admit_go, admit_source, require, run_recorded, sha, write_bytes, write_json

def main():
    started = time.perf_counter_ns()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler-root", required=True, type=Path)
    parser.add_argument("--bootstrap", required=True, type=Path)
    parser.add_argument("--recovery-receipt", required=True, type=Path)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--execution-go", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    source = Path(__file__).resolve().parent
    frozen = admit_source(source, arguments.source_manifest)
    admit_go(arguments.execution_go, arguments.source_manifest, "build_hia")
    output = arguments.output.resolve()
    require(source != output and source not in output.parents, "build outside frozen source")
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.learn.a1.hia-build.v1", "status": "FAIL",
              "source_manifest_sha256": sha(arguments.source_manifest)}
    try:
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "native build target")
        pins = json.loads((source / "REFERENCE_PINS.json").read_bytes())
        compiler = pins["compiler"]
        require(sha(arguments.recovery_receipt) == compiler["recovery_receipt_sha256"],
                "original compiler recovery receipt bytes")
        recovery = json.loads(arguments.recovery_receipt.read_bytes())
        require(recovery["status"] == "PASS" and recovery["compiler_revision"] == compiler["revision"],
                "original compiler recovery status/revision")
        exports = recovery["source_manifest"]
        require(all(sha(arguments.compiler_root / name) == expected for name, expected in exports.items()),
                "complete recovered compiler source export")
        require(sha(arguments.bootstrap) == compiler["bootstrap_sha256"]
                and arguments.bootstrap.stat().st_size == compiler["bootstrap_bytes"], "B3 bytes")
        driver = arguments.compiler_root / "tools/qualify_hia_selfhost.py"
        require(sha(driver) == compiler["driver_sha256"], "B3 original driver")
        write_json(output / "BUILD_INPUT.json", {
            "argv": sys.argv, "source_files": frozen, "compiler": compiler,
            "compiler_source_export_manifest": exports,
            "platform": platform.platform(), "python": sys.version,
        })
        snapshot = output / "source_snapshot"; snapshot.mkdir()
        for name in frozen:
            write_bytes(snapshot / name, (source / name).read_bytes())
        sys.path.insert(0, str(arguments.compiler_root.resolve()))
        from hepta.hia_agent_assembly import assemble_program
        from tools.qualify_hia_selfhost import compile_stage, inspect_selfhost_object
        import generate_eligibility
        import generate_update
        libraries = {}
        for role, module, generator in (
            ("eligibility", "learn_eligibility_a1_v1", generate_eligibility),
            ("update", "learn_update_a1_v1", generate_update),
        ):
            directory = output / role; directory.mkdir()
            raw = (source / (role + ".hepta")).read_bytes()
            require(raw == generator.render().encode(), "frozen generated source " + role)
            write_bytes(directory / (module + ".hepta"), raw)
            program = assemble_program(raw).as_dict()
            entry = program["functions"][0]
            require(program["module"] == module and entry["name"] == "f0", "module/entry")
            require(entry["returns"] == ["u32"]
                    and [item["type"] for item in entry["params"]] == ["readbuf", "mutbuf", "mutbuf"],
                    "new A1 buffer ABI")
            prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + raw.split(b"\n", 1)[1]
            write_bytes(directory / "prepared.hepta", prepared)
            write_json(directory / "COMPILE_BEGIN.json", {
                "role": role, "source_sha256": hashlib.sha256(raw).hexdigest(),
                "prepared_sha256": hashlib.sha256(prepared).hexdigest(),
                "bootstrap_sha256": sha(arguments.bootstrap),
            })
            obj, receipt = compile_stage(directory, module, arguments.bootstrap, prepared, output_extension=".o")
            write_json(directory / "COMPILE_RETURN.json", receipt)

            linker = shutil.which("ld")
            require(linker is not None, "system ELF linker")
            linker_sha = sha(linker)
            library = directory / ("lib" + module + ".so")
            command = [linker, "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                       "-z", "relro", "-z", "now", "--build-id=none", str(obj), "-o", str(library)]
            run_recorded(command, directory, directory, "LINK", 30)
            require(sha(linker) == linker_sha, "linker changed during invocation")
            libraries[role] = {
                "path": str(library.resolve()), "bytes": library.stat().st_size,
                "sha256": sha(library), "object_sha256": sha(obj),
                "object": inspect_selfhost_object(obj.read_bytes()), "compiler_receipt": receipt,
                "generated_sha256": hashlib.sha256(raw).hexdigest(),
                "prepared_sha256": hashlib.sha256(prepared).hexdigest(),
                "linker_path": linker, "linker_sha256": linker_sha,
            }
        require(admit_source(source, arguments.source_manifest) == frozen, "A1 source drift")
        require(all(sha(arguments.compiler_root / name) == expected for name, expected in exports.items()),
                "compiler source changed during build")
        require(sha(arguments.bootstrap) == compiler["bootstrap_sha256"], "B3 changed during build")
        report.update(status="PASS", libraries=libraries, compiler=compiler,
                      application_f0_calls=0, training_runs=0, public_data_reads=0)
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_ns"] = time.perf_counter_ns() - started
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["child_cpu_seconds"] = (usage.ru_utime + usage.ru_stime
                                      - child_before.ru_utime - child_before.ru_stime)
        report["coordinator_process_cpu_ns"] = time.process_time_ns()
        report["coordinator_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        report["child_max_individual_peak_rss_bytes"] = usage.ru_maxrss * 1024
        report["wall_scope"] = "main entry through receipt preparation; outer process includes startup/final fsync"
        write_json(output / "BUILD_RESULT.json", report)
        print(json.dumps({"status": report["status"], "wall_ns": report["wall_ns"]}))

if __name__ == "__main__":
    main()
