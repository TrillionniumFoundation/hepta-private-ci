"""Run once in the pinned installed compiler; never replace a default selection."""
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


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save(path, value):
    data = value if type(value) is bytes else (json.dumps(value, indent=2, sort_keys=True)+"\n").encode()
    with path.open("xb") as stream:
        stream.write(data)


def main():
    if not __debug__:
        raise RuntimeError("qualification rejects Python optimization")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here, output = Path(__file__).resolve().parent, args.output.absolute()
    project = here.parents[2]
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    before, guard = None, None
    result = {"status": "FAIL", "automatic_retry": False, "D": 0, "E": 0, "new_training": 0,
              "default_installation_changed": False, "source_identity_unchanged": None}
    save(output / "START.json", {"argv": sys.argv, "started_unix_ns": time.time_ns(),
         "python": sys.version, "executable": sys.executable, "prefix": sys.prefix,
         "platform": platform.platform(), "python_optimize": sys.flags.optimize})
    try:
        require(digest(args.manifest) == args.expected_manifest_sha256, "source manifest changed")
        manifest = json.loads(args.manifest.read_bytes())
        protocol_bytes = (here / "PROTOCOL.json").read_bytes()
        protocol = json.loads(protocol_bytes)
        pins = json.loads((here / "REFERENCE_PINS.json").read_bytes())
        compiler = args.compiler_root.resolve(strict=True)
        require(output.resolve().is_relative_to(Path(protocol["task_root"]).resolve()),
                "result must use the independent task-owned root")
        require(str(compiler) == protocol["candidate_source_root"], "unexpected compiler root")
        require(str(Path(sys.prefix).resolve()) == protocol["candidate_venv_root"], "use the pinned installed venv")
        require(platform.system() == "Linux" and platform.machine() == "x86_64" and sys.byteorder == "little",
                "this direct ABI requires Linux x86-64 little endian")
        selected = sorted(key for key, value in os.environ.items() if key.startswith("HEPTA_HIA_") and value)
        require(not selected, "nonempty HIA owner selection exists; do not clear or replace it")

        def guard():
            observed = {}
            for group, root, files in (("candidate", project, manifest["files"]),
                                       ("reference", project, pins["project_files"]),
                                       ("compiler", compiler, pins["compiler_files"])):
                for relative, expected in files.items():
                    path = root / relative
                    require(not path.is_symlink() and path.is_file(), group+" missing or symlink: "+relative)
                    actual = digest(path)
                    require(actual == expected, group+" identity changed: "+relative)
                    observed[group+"/"+relative] = actual
            expected = {name for name in pins["compiler_files"] if name.startswith("hepta/") and name.endswith(".py")}
            actual = {str(path.relative_to(compiler)) for path in (compiler / "hepta").rglob("*.py")}
            require(actual == expected, "compiler Python module inventory changed")
            return observed

        before = guard()
        save(output / "PROTOCOL_AT_START.json", protocol_bytes)
        save(output / "SOURCE_AT_START.json", before)
        save(output / "SOURCE_MANIFEST_AT_START.json", args.manifest.read_bytes())
        import hepta
        require(Path(hepta.__file__).resolve() == compiler / "hepta" / "__init__.py", "wrong HIA installation")
        distribution = importlib.metadata.distribution("hia-core")
        direct_url = json.loads(distribution.read_text("direct_url.json"))
        require(direct_url.get("dir_info", {}).get("editable") is True and direct_url.get("url") == compiler.as_uri(),
                "compiler must use its pinned ordinary editable installation")
        save(output / "INSTALLATION.json", {"module": hepta.__file__, "distribution_version": distribution.version,
             "direct_url": direct_url, "compiler_file_count": len(pins["compiler_files"]),
             "compiler_repository": pins["compiler_repository"], "compiler_ref": pins["compiler_ref"],
             "default_profile_is_separate": True, "selected_hia_environment_keys": selected})
        sys.path.insert(0, str(project))
        from qualify_consumer import qualify
        result.update(qualify(output, protocol))
    except BaseException as error:
        result.update(status="FAIL", error_type=type(error).__name__, error=str(error),
                      partial_call_accounting="retained actual replies only; unknown native total remains unknown")
        save(output / "ERROR.txt", traceback.format_exc().encode())
    finally:
        if before is not None:
            try:
                after = guard()
                save(output / "SOURCE_AT_END.json", after)
                require(after == before, "sources changed during execution")
                result["source_identity_unchanged"] = True
            except BaseException as error:
                result.update(status="FAIL", source_identity_unchanged=False,
                              source_guard_error_type=type(error).__name__, source_guard_error=str(error))
        final_children = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(source_manifest_sha256=args.expected_manifest_sha256, finished_unix_ns=time.time_ns(),
                      wall_ns=time.monotonic_ns()-started, parent_cpu_ns=time.process_time_ns()-cpu,
                      child_user_seconds=final_children.ru_utime-children.ru_utime,
                      child_system_seconds=final_children.ru_stime-children.ru_stime)
        save(output / "RESULT.json", result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
