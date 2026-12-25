"""Locate fixture binary replacement by build phase without running a test or model."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import time
import traceback

SUBJECT = "904e9608d4c950d512d8b38f11b49cc1380a9150"
TMP_SOURCE = "ab037520e7eec04f6fbb6e457dcd866f832194a4"
TMP_SHA256 = "4433971929bad54a6961bc064fc8914d21e2e3a12ee8d0242bc8b333c5307845"
BASE = "343cbf11238db2a320bbbe7f34df92bd3614bf98"
PACKAGES = ["codex-hepta-neuron", "codex-hepta-agentd", "codex-skills-extension",
            "codex-utils-pty", "codex-http-client", "codex-hepta-infer-worker-host",
            "codex-hepta-memory"]


def require(value, message):
    if not value:
        raise ValueError(message)


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(args):
    driver = Path(__file__).resolve().parents[2]
    source, output, helper = args.subject.resolve(), args.output.resolve(), args.tmp_helper.resolve()
    require(not output.is_relative_to(source) and not output.is_relative_to(driver),
            "evidence must be outside both checkouts")
    output.mkdir(parents=True, exist_ok=False)
    commands, stages, failure, temporary = [], {}, None, None
    started = time.perf_counter()

    def git(repo, *argv):
        return subprocess.check_output(["git", "--no-replace-objects", *argv], cwd=repo)

    def command(name, argv, env=None):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        tick = time.perf_counter()
        with (output / (name + ".stdout")).open("xb") as stdout, (output / (name + ".stderr")).open("xb") as stderr:
            result = subprocess.run(argv, cwd=source / "codex-rs", env=env,
                                    stdout=stdout, stderr=stderr, check=False)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        row = dict(name=name, argv=[str(v) for v in argv], cwd=str(source / "codex-rs"),
                   exit_code=result.returncode, wall_seconds=time.perf_counter() - tick,
                   child_cpu_seconds=after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime)
        commands.append(row)
        save(output / (name + ".json"), row)
        print(json.dumps(row), flush=True)
        print((output / (name + ".stderr")).read_text(errors="replace")[-12000:], flush=True)
        require(result.returncode == 0, name + " failed")

    def snapshot(label, binaries):
        rows = {}
        for name, path in binaries.items():
            require(path.is_file(), "fixture binary absent: " + name)
            stat = path.stat()
            row = dict(path=str(path), bytes=stat.st_size, sha256=sha(path),
                       inode=stat.st_ino, mtime_ns=stat.st_mtime_ns,
                       executable=bool(stat.st_mode & 0o111), archived=False)
            # Keep the small issuer's actual bytes. The large CLI has hash receipts only.
            if name == "test_final_use_issuer" and stat.st_size <= 4 * 1024 * 1024:
                destination = output / (label + ".test_final_use_issuer.bin")
                with path.open("rb") as incoming, destination.open("xb") as outgoing:
                    shutil.copyfileobj(incoming, outgoing)
                require(sha(destination) == row["sha256"], "issuer copy identity")
                row["archived"] = True
            rows[name] = row
        stages[label] = rows
        save(output / (label + ".json"), rows)

    try:
        require(git(source, "rev-parse", "HEAD").decode().strip() == SUBJECT, "subject head")
        require(git(driver, "rev-parse", "HEAD").decode().strip() == os.environ["EXPECTED_DRIVER"], "driver head")
        require(not git(source, "status", "--porcelain") and not git(driver, "status", "--porcelain"), "initial source dirty")
        helper_repo = helper.parent.parents[1]
        require(git(helper_repo, "rev-parse", "HEAD").decode().strip() == TMP_SOURCE
                and sha(helper) == TMP_SHA256, "owned temporary helper identity")
        save(output / "SOURCE.json", dict(subject=SUBJECT,
            subject_tree=git(source, "rev-parse", "HEAD^{tree}").decode().strip(),
            driver=os.environ["EXPECTED_DRIVER"], driver_tree=git(driver, "rev-parse", "HEAD^{tree}").decode().strip(),
            temporary_helper=TMP_SOURCE, exact_packages=PACKAGES,
            original_failed_run=46597540897, original_failed_job=142470312343,
            original_failure="The old artifact retained no intermediate binary hashes or mismatching name.",
            native_tests_executed=False, models_executed=False,
            nextest_reference="nextest-rs/nextest@26ebeda79b9ae1d008cf64ddb01984bcaa6e1239",
            compilation_mode="nextest list --list-type binaries-only; not a just test execution"))
        for relative in ["justfile", "scripts/run-nextest.py", "scripts/just-shell.py", "codex-rs/.cargo/config.toml",
                         "codex-rs/.config/nextest.toml", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
                         "codex-rs/hepta-infer-worker-host/Cargo.toml", "codex-rs/hepta-infer-worker-host/src/bin/test_final_use_issuer.rs"]:
            target = output / "SOURCE_FILES" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((source / relative).read_bytes())
        spec = importlib.util.spec_from_file_location("owned_tmp", helper)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        temporary = module.OwnedTempRoot()
        with temporary:
            command("rust-version", ["rustc", "--version", "--verbose"])
            command("nextest-version", ["cargo", "nextest", "--version"])
            command("preflight-format", ["just", "fmt", "--check", "--base", BASE])
            command("prebuild-fixtures", ["cargo", "build", "--locked", "-p", "codex-cli", "--bin", "codex",
                    "-p", "codex-hepta-infer-worker-host", "--bin", "test_final_use_issuer", "--message-format=json-render-diagnostics"])
            artifacts = [json.loads(line) for line in (output / "prebuild-fixtures.stdout").read_text().splitlines()]
            binaries = {}
            for name in ["codex", "test_final_use_issuer"]:
                rows = [row for row in artifacts if row.get("reason") == "compiler-artifact"
                        and row["target"]["name"] == name and row.get("executable") and not row["profile"]["test"]]
                require(len(rows) == 1, "unique Cargo fixture executable: " + name)
                binaries[name] = Path(rows[0]["executable"])
            snapshot("after-prebuild", binaries)
            command("cargo-metadata", ["cargo", "metadata", "--locked", "--no-deps", "--format-version=1"])
            # Match the original just test compile environment without changing its wrapper.
            compile_env = os.environ.copy()
            compile_env.update(CODEX_REPO_ROOT=str(source), JUST_SHELL=str(source / "scripts/just-shell.py"),
                               NEXTEST_PROFILE="local", RUST_MIN_STACK="8388608")
            save(output / "COMPILE_ENVIRONMENT.json", {name: compile_env[name] for name in
                 ["CODEX_REPO_ROOT", "JUST_SHELL", "NEXTEST_PROFILE", "RUST_MIN_STACK"]})
            selectors = [arg for package in PACKAGES for arg in ("-p", package)]
            command("nextest-binaries-only", ["cargo", "nextest", "list", "--locked", *selectors,
                    "--cargo-metadata", str(output / "cargo-metadata.stdout"),
                    "--list-type", "binaries-only", "--message-format", "json"], compile_env)
            json.loads((output / "nextest-binaries-only.stdout").read_bytes())
            require(not (source / "codex-rs/target/nextest/local/junit.xml").exists(), "unexpected test report")
            snapshot("after-test-target-build", binaries)
            command("scoped-fix", ["just", "fix", *selectors])
            snapshot("after-scoped-fix", binaries)
            command("final-format", ["just", "fmt", "--base", BASE])
            snapshot("after-format", binaries)
            require(not git(source, "status", "--porcelain"), "source changed")
        transitions = []
        for earlier, later in zip(list(stages), list(stages)[1:]):
            transitions.append(dict(before=earlier, after=later,
                changed=[name for name in binaries if stages[earlier][name]["sha256"] != stages[later][name]["sha256"]]))
        save(output / "DIAGNOSIS.json", dict(status="observed", transitions=transitions,
            native_tests_executed=False, model_executions=0, qualification_pass=False,
            limitation="New instrumented build phases; does not retroactively add missing observations to run 46597540897."))
    except BaseException:
        failure = traceback.format_exc()
        raise
    finally:
        (output / "SOURCE_DIFF.patch").write_bytes(git(source, "diff", "--binary", "HEAD"))
        (output / "SOURCE_STATUS.txt").write_bytes(git(source, "status", "--porcelain"))
        if temporary is not None:
            save(output / "TEMP_ROOT.json", dict(cleaned=temporary.cleaned, root_exists=temporary.path.exists(),
                cleanup_error=temporary.cleanup_error, created=temporary.created, parent=temporary.parent))
        save(output / "EXECUTION.json", dict(commands=commands, stages=stages, failure=failure,
            wall_seconds=time.perf_counter() - started, native_tests_executed=False, model_executions=0,
            cost_scope="Waited child CPU and wrapper wall excluding checkout/tools; not training or useful-work cost."))
        save(output / "MANIFEST.json", {p.relative_to(output).as_posix(): dict(bytes=p.stat().st_size, sha256=sha(p))
            for p in sorted(output.rglob("*")) if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--tmp-helper", required=True, type=Path)
    run(parser.parse_args())
