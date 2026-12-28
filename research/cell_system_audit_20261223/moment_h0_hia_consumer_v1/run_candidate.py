"""Run once in the independently installed, task-owned direct HIA environment."""

import argparse
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    if not __debug__:
        raise RuntimeError("qualification rejects Python optimization")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    project = here.parents[2]
    sys.path.insert(0, str(project))  # Own repository only; HIA comes from the installed venv.
    from case_inputs import require
    from service_workflow import save

    output = args.output.absolute()
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"status": "FAIL", "automatic_retry": False, "D": 0, "E": 0, "new_training": 0,
              "default_installation_changed": False, "original_h0_sources_changed": None}
    save(output / "START.json", {"argv": sys.argv, "started_unix_ns": time.time_ns(),
         "python": sys.version, "executable": sys.executable, "prefix": sys.prefix,
         "platform": platform.platform(), "python_optimize": sys.flags.optimize})
    try:
        protocol_bytes = (here / "PROTOCOL.json").read_bytes()
        protocol = json.loads(protocol_bytes)
        pins = json.loads((here / "REFERENCE_PINS.json").read_bytes())
        require(digest(args.manifest) == args.expected_manifest_sha256, "source manifest identity changed")
        manifest = json.loads(args.manifest.read_bytes())
        compiler = args.compiler_root.resolve(strict=True)
        require(str(compiler) == protocol["candidate_source_root"], "unexpected candidate installation root")
        require(str(Path(sys.prefix).resolve()) == protocol["candidate_venv_root"], "use the task-owned installed venv")
        require(platform.system() == "Linux" and platform.machine() == "x86_64" and sys.byteorder == "little",
                "this direct ABI requires Linux x86-64 little endian")
        selected = sorted(key for key, value in os.environ.items() if key.startswith("HEPTA_HIA_") and value)
        require(not selected, "explicit HIA owner selection is present; refusing to clear or replace it")

        def guard():
            observed = {}
            for group, root, files in (("candidate", project, manifest["files"]),
                                       ("reference", project, pins["project_files"]),
                                       ("compiler", compiler, pins["compiler_files"])):
                for relative, expected in files.items():
                    path = root / relative
                    require(not path.is_symlink() and path.is_file(), group + " file missing or symlinked: " + relative)
                    actual = digest(path)
                    require(actual == expected, group + " source identity changed: " + relative)
                    observed[group + "/" + relative] = actual
            expected_python = {name for name in pins["compiler_files"] if name.startswith("hepta/") and name.endswith(".py")}
            actual_python = {str(path.relative_to(compiler)) for path in (compiler / "hepta").rglob("*.py")}
            require(actual_python == expected_python, "candidate Python module inventory changed")
            return observed

        before = guard()
        save(output / "PROTOCOL_AT_START.json", protocol_bytes)
        save(output / "SOURCE_AT_START.json", before)
        import hepta
        require(Path(hepta.__file__).resolve() == compiler / "hepta" / "__init__.py", "HIA imported from a different installation")
        distribution = importlib.metadata.distribution("hia-core")
        direct_url = json.loads(distribution.read_text("direct_url.json"))
        require(direct_url.get("dir_info", {}).get("editable") is True
                and direct_url.get("url") == compiler.as_uri(), "candidate must use its ordinary editable installation")
        save(output / "INSTALLATION.json", {"module": hepta.__file__, "distribution_version": distribution.version,
             "direct_url": direct_url, "compiler_file_count": len(pins["compiler_files"]),
             "compiler_repository": pins["compiler_repository"], "compiler_ref": pins["compiler_ref"],
             "default_profile_is_separate": True, "selected_hia_environment_keys": selected})
        from qualify_consumer import qualify

        result.update(qualify(output, protocol))
        after = guard()
        require(after == before, "source identities changed during execution")
        save(output / "SOURCE_AT_END.json", after)
        result.update(source_manifest_sha256=args.expected_manifest_sha256,
                      protocol_sha256=sha256(protocol_bytes).hexdigest(), source_identity_unchanged=True,
                      original_h0_sources_changed=False)
    except BaseException as error:
        result.update(status="FAIL", error_type=type(error).__name__, error=str(error),
                      partial_call_accounting="inspect retained public replies; no inferred successful native total")
        save(output / "ERROR.txt", traceback.format_exc().encode())
    finally:
        final_children = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(finished_unix_ns=time.time_ns(), wall_ns=time.monotonic_ns() - started,
                      parent_cpu_ns=time.process_time_ns() - cpu,
                      child_user_seconds=final_children.ru_utime - children.ru_utime,
                      child_system_seconds=final_children.ru_stime - children.ru_stime)
        save(output / "RESULT.json", result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
