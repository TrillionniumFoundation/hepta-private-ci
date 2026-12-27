"""Qualify the reusable group in the existing complete native workspace."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    mirror, target, output, prior_manifest = [Path(value).resolve() for value in sys.argv[1:]]
    rust = Path("/tmp/native-round2-tools-13e483/rust-1.96.0/bin")
    tools = Path("/tmp/native-round2-tools-13e483/bin")
    temporary = target.parent / "reusable-router-tmp"
    temporary.mkdir(exist_ok=True)
    environment = dict(os.environ,
        PATH=f"{tools}:{rust}:" + os.environ["PATH"],
        RUSTC=str(rust / "rustc"), RUSTDOC=str(rust / "rustdoc"),
        CARGO_HOME="/tmp/hepta-native-cargo-13e483", CARGO_TARGET_DIR=str(target),
        CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true", TMPDIR=str(temporary),
        CARGO_HTTP_CAINFO="/opt/codex/browser-runtime/acs-proxy-ca-bundle.pem")
    linker_limit = os.environ.get("HEPTA_SINGLE_LINKER_WORKER") == "1"
    if linker_limit:
        shim = output / "operational_bin"
        shim.mkdir()
        shutil.copy2(Path(__file__).with_name("single_worker_linker.py"), shim / "cc")
        (shim / "cc").chmod(0o755)
        environment["PATH"] = f"{shim}:" + environment["PATH"]
        environment["HEPTA_LINKER_LOG"] = str(output / "linker-invocations.jsonl")
    names = set(json.loads(prior_manifest.read_text()))
    names.update(str(path.relative_to(mirror)) for path in (mirror / "codex-rs").rglob("*")
                 if path.is_file() and not path.is_relative_to(mirror / "codex-rs/target"))
    source_manifest = lambda: {name: sha(mirror / name) for name in sorted(names)}
    save(output / "environment.json", {
        "target": str(target), "cargo_home": environment["CARGO_HOME"],
        "cargo_build_jobs": 1, "offline": True, "temporary_directory": str(temporary),
        "single_lld_worker": linker_limit,
        "rustflags_changed": False, "optimization_features_and_lints_changed": False,
        "compiler": subprocess.check_output([str(rust / "rustc"), "-Vv"], text=True),
        "runner_sha256": sha(Path(__file__)), "prior_manifest_sha256": sha(prior_manifest)})
    stages = [("fmt-pre", ["fmt"]),
              ("package-tests", ["test", "-p", "codex-hepta-intelligence", "--release", "--locked"]),
              ("scoped-fix", ["fix", "-p", "codex-hepta-intelligence", "--release", "--locked"]),
              ("fmt-final", ["fmt"])]
    tested = None
    for stage, arguments in stages:
        if stage == "package-tests":
            tested = source_manifest()
            save(output / "test-source-files.json", tested)
        command = [str(tools / "just"), *arguments]
        started = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with (output / f"{stage}.log").open("xb") as stream:
            result = subprocess.run(command, cwd=mirror / "codex-rs", env=environment,
                                    stdout=stream, stderr=subprocess.STDOUT)
        record = {"stage": stage, "argv": command, "cwd": str(mirror / "codex-rs"),
                  "started_utc": started, "finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  "exit_code": result.returncode, "log_sha256": sha(output / f"{stage}.log")}
        save(output / f"{stage}.json", record)
        print(json.dumps(record), flush=True)
        if result.returncode:
            raise SystemExit(f"{stage} failed; complete attempt retained")
    final = source_manifest()
    save(output / "final-source-files.json", final)
    changed = {name: {"tested": tested.get(name), "final": final.get(name)}
               for name in sorted(set(tested) | set(final)) if tested.get(name) != final.get(name)}
    save(output / "source-identity.json", {"file_count": len(final), "tested_and_final_identical": not changed,
                                        "changes": changed, "tests_rerun_after_fix_or_format": False})
    if changed:
        raise SystemExit("post-test source differs; evidence retained without rerunning tests")
    print(json.dumps({"status": "qualified", "source_context_files": len(final)}), flush=True)


if __name__ == "__main__":
    main()
