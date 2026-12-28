#!/usr/bin/env python3
"""Run unchanged b762 public owners with the freshly qualified native15 input."""

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import time

from capture_source_qualified_predecessor15 import bind_workflow_source
from source_qualified_predecessor16_evidence import RUSTC_SHA
from source_qualified_predecessor16_evidence import SOURCES
from source_qualified_predecessor16_evidence import checked
from source_qualified_predecessor16_evidence import command_records
from source_qualified_predecessor16_evidence import digest
from source_qualified_predecessor16_evidence import json_record
from source_qualified_predecessor16_evidence import native_evidence
from source_qualified_predecessor16_evidence import recheck
from source_qualified_predecessor16_evidence import regular
from source_qualified_predecessor16_evidence import require
from source_qualified_predecessor16_evidence import source_snapshot
from source_qualified_predecessor16_evidence import tree_files
from source_qualified_predecessor16_evidence import workflow_evidence
from source_qualified_predecessor16_evidence import write_new


ENVIRONMENT_SHA = "b4dbeedfbece2a6388bdfad467950c1ef8b38e561ef66d65b5a2a2c59cdcae51"
LAUNCHER_SHA = "beae573595cbeccd3627a2de4c4958651fb89c26c9c8e6a90ce36717f2ff28c8"


def execute(argv, payload, cwd, environment, output, deadline):
    before = time.monotonic()
    cleanup = None
    with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
        process = subprocess.Popen(argv, cwd=cwd, env=environment, stdin=subprocess.PIPE,
                                   stdout=stdout, stderr=stderr, start_new_session=True)
        try:
            process.communicate(input=json.dumps(payload).encode(), timeout=max(0.01, deadline - time.monotonic()))
            code = process.returncode
        except subprocess.TimeoutExpired:
            code = 124
            cleanup = {"owned_process_group": process.pid}
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            grace = time.monotonic() + 2
            while time.monotonic() < grace:
                if os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None:
                    break
                time.sleep(0.02)
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=2)
            cleanup["leader_reaped"] = True
            try:
                os.killpg(process.pid, 0)
                cleanup["group_still_present"] = True
            except ProcessLookupError:
                cleanup["group_still_present"] = False
    invocation = {"command": payload["argv"], "cwd": str(cwd), "returncode": code,
                  "elapsed_seconds": time.monotonic() - before, "timeout_cleanup": cleanup,
                  "namespace": json.loads((output / "namespace.json").read_bytes()),
                  "stdout": regular(output / "stdout.log"), "stderr": regular(output / "stderr.log")}
    write_new(output / "INVOCATION.json", invocation)
    return invocation


def run(args):
    started = time.monotonic()
    source, first, second = args.source.resolve(strict=True), args.workflow15.resolve(strict=True), args.workflow16.resolve(strict=True)
    descriptor_path = args.predecessor_descriptor.resolve(strict=True)
    output = args.output.absolute()
    require(os.getuid() == os.geteuid() == os.getgid() == 1000, "ordinary ai395 user is required")
    require(not output.exists(), "select a new three-baseline output")
    protected_roots = [source, first, second, descriptor_path.parent, Path("/home/qq/codex-hia-work")]
    require(all(not output.is_relative_to(root) and not root.is_relative_to(output) for root in protected_roots),
            "three-baseline output overlaps protected input")
    workflow15, previous_sources, inputs15 = workflow_evidence(first, "native15")
    workflow16, current_sources, inputs16 = workflow_evidence(second, "native16")
    protected = [*inputs15, *inputs16]
    before = source_snapshot(source, "native16")
    bind_workflow_source(before, current_sources["codex"])
    compiler_root = Path(current_sources["Hepta"]["root"])
    compiler_before = source_snapshot(compiler_root, "compiler")
    bind_workflow_source(compiler_before, current_sources["Hepta"])
    bind_workflow_source(compiler_before, previous_sources["Hepta"])
    source15 = Path(previous_sources["codex"]["root"])
    before15 = source_snapshot(source15, "native15")
    bind_workflow_source(before15, previous_sources["codex"])
    descriptor_record, descriptor = json_record(descriptor_path)
    capture_record, capture = json_record(descriptor_path.parent / "RESULT.json")
    require(capture["passed"] is True and capture["descriptor"] == descriptor_record
            and descriptor["schema"] == "codex.hia.source-qualified-owner15-for-unchanged-owner16.v1"
            and descriptor["published_revision"] == SOURCES["native15"][0]
            and descriptor["published_tree"] == SOURCES["native15"][1]
            and descriptor["public_report"] == str(first / "hia-allowed-prefixes.json")
            and descriptor["library_dir"] == str(first / "hia-native"), "unqualified or crossed fresh15 descriptor")
    protected.extend((descriptor_record, capture_record,
                      checked(descriptor["public_report"], descriptor["public_report_sha256"]),
                      checked(descriptor["source_manifest"], descriptor["source_manifest_sha256"])))
    native15, inventory15, _ = native_evidence(first / "hia-native", source15, "native15")
    native16, inventory16, _ = native_evidence(second / "hia-native", source, "native16")
    protected.extend(inventory15["files"])
    protected.extend(inventory16["files"])
    public15 = json.loads(Path(descriptor["public_report"]).read_bytes())
    protected.extend(command_records(public15))
    source_files = {row["relative_path"]: row for row in before["files"]}
    original = source / "hia/tests/test_native_command_dispatch.py"
    require(source_files[str(original.relative_to(source))]["git_blob"] == "8c0b0c5d4e6a0057d9e3d73d576c1a4508b1e953",
            "unchanged original b762 public producer is required")
    code = [regular(Path(__file__).resolve()),
            regular(Path(__file__).with_name("source_qualified_predecessor16_evidence.py").resolve()),
            regular(Path(__file__).with_name("capture_source_qualified_predecessor15.py").resolve())]
    protected.extend(code)
    protected.extend((checked(args.environment, ENVIRONMENT_SHA), checked(args.launcher, LAUNCHER_SHA)))
    environment = os.environ.copy()
    environment.update(json.loads(args.environment.read_bytes()))
    require(environment.get("GITHUB_ACTIONS") != "true", "local execution cannot claim GitHub Actions")
    for name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CODEX_HIA_SIMILAR_POLICY_CONFIG"):
        environment.pop(name, None)
    rustc = Path(environment["RUSTC"]).resolve(strict=True)
    protected.append(checked(rustc, RUSTC_SHA))
    environment["PATH"] = str(rustc.parent) + os.pathsep + environment["PATH"]
    target, public_path = output / "target", output / "command-dispatch-public.json"
    environment.update(CARGO_TARGET_DIR=str(target), CODEX_HIA_NATIVE_LIB_DIR=str(second / "hia-native"), TMPDIR="/tmp")
    argv = ["/usr/bin/python3", "-B", str(original), "--library-dir", str(second / "hia-native"),
            "--rustc", str(rustc), "--cargo", str(rustc.with_name("cargo")), "--target-dir", str(target),
            "--predecessor-manifest", str(descriptor_path), "--require-predecessor", "--report", str(public_path)]
    host = {"mount_ns": os.readlink("/proc/self/ns/mnt"), "user_ns": os.readlink("/proc/self/ns/user"),
            "tmp_device": Path("/tmp").stat().st_dev, "tmp_inode": Path("/tmp").stat().st_ino}
    output.mkdir()
    write_new(output / "SOURCE_BEFORE.json", {"native15": before15, "native16": before, "compiler": compiler_before})
    write_new(output / "PLAN.json", {"schema": "codex.hia.fresh-owner16-three-baseline-plan.v1",
              "command": argv, "producer_files": code, "original_budget_seconds": 3600,
              "original_cargo_timeout_seconds": 1800, "original_harness_timeout_seconds": 300,
              "source15_workflow": inputs15[0], "source16_workflow": inputs16[0], "fresh15_descriptor": descriptor_record,
              "original_source": {"revision": before["revision"], "tree": before["tree"]},
              "actual_ci_claimed": False, "old_prelinked_consumer_used": False})
    payload = {"uid": os.getuid(), "gid": os.getgid(), "groups": os.getgroups(),
               "mount_ns": host["mount_ns"], "user_ns": host["user_ns"],
               "environment": environment, "argv": argv, "audit": str(output / "namespace.json")}
    launcher_argv = ["sudo", "-n", "/usr/bin/unshare", "--mount", "--propagation", "private",
                     "/usr/bin/python3", "-I", "-B", "-c", args.launcher.read_text()]
    invocation = execute(launcher_argv, payload, source / "codex-rs", environment, output, started + 3590)
    require(invocation["returncode"] == 0 and invocation["timeout_cleanup"] is None, "original three-baseline command failed")
    public_record, public = json_record(public_path)
    require(public["passed"] is True and public["three_baseline_performance_required"] is True
            and public["three_baseline_performance_executed"] is True and public["performance_qualification"] is False
            and set(public["performance"]) == {"original", "native15", "native16"}
            and public["predecessor"]["status"] == "validated_frozen_source_only_artifacts"
            and public["predecessor"]["descriptor_sha256"] == descriptor_record["sha256"]
            and public["rustc"] == public15["rustc"], "required fresh15/fresh16 public observations did not complete")
    for observation in public["performance"].values():
        require(observation["passed"] is True and observation["compiled_now"] is True and observation["executed_now"] is True
                and observation["build_method"] == "current_rustc_compile" and observation["skipped"] == 0
                and len(observation["rows"]) == 16, "three-baseline process was skipped or reused")
    require(len(public["source_sha256"]) == 54 and all(
            name in source_files and source_files[name]["sha256"] == value for name, value in public["source_sha256"].items()),
            "complete public source is not the exact b762 tree")
    protected.extend(command_records(public))
    for name, expected in public["predecessor_inputs"].items():
        protected.append(checked(Path(name), expected))
    protected.append(public_record)
    recheck(protected)
    require(tree_files(first / "hia-native", independent=True) == inventory15
            and tree_files(second / "hia-native", independent=True) == inventory16, "native construction inputs changed")
    after = {"native15": source_snapshot(source15, "native15"), "native16": source_snapshot(source, "native16"),
             "compiler": source_snapshot(compiler_root, "compiler")}
    require(after == {"native15": before15, "native16": before, "compiler": compiler_before}, "complete sources changed")
    write_new(output / "SOURCE_AFTER.json", after)
    require(os.readlink("/proc/self/ns/mnt") == host["mount_ns"] and os.readlink("/proc/self/ns/user") == host["user_ns"]
            and (Path("/tmp").stat().st_dev, Path("/tmp").stat().st_ino) == (host["tmp_device"], host["tmp_inode"]),
            "host namespace or global temporary directory changed")
    elapsed = time.monotonic() - started
    require(elapsed <= 3600, "original total qualification budget exceeded")
    report = {"schema": "codex.hia.fresh-owner16-required-three-baseline.v1", "passed": True,
              "public_report": public_record, "fresh15_descriptor": descriptor_record,
              "original_workflow_blocks": {"native15": workflow15["executed_original_validation_blocks"],
                                            "native16": workflow16["executed_original_validation_blocks"]},
              "source_tuple": SOURCES, "native15_compiler": native15["compiler_sha256"],
              "native16_compiler": native16["compiler_sha256"], "inputs_unchanged": True,
              "elapsed_seconds": elapsed, "original_budget_seconds": 3600,
              "performance_qualification": False, "actual_ci_claimed": False,
              "package_consumer_qualified": False, "current39_consumer_qualified": False}
    write_new(output / "RESULT.json", report)
    print(json.dumps({"passed": True, "public_report": public_record, "elapsed_seconds": elapsed}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "workflow15", "workflow16", "predecessor-descriptor", "output", "environment", "launcher"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        run(args)
    except Exception as error:
        if args.output.is_dir():
            write_new(args.output / "FAILED.json", {"passed": False, "error": type(error).__name__ + ": " + str(error),
                                                   "actual_ci_claimed": False})
        raise


if __name__ == "__main__":
    main()
