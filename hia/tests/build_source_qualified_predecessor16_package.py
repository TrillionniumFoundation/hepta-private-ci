#!/usr/bin/env python3
"""Independently copy a freshly qualified native16 closure and run original consumers."""

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

from capture_source_qualified_predecessor15 import bind_workflow_source
from capture_source_qualified_predecessor16_platform import capture_platform
from network_host_predecessor16_source_qualified import complete_marker
from network_host_predecessor16_source_qualified import consumer_platform_inputs
from network_host_predecessor16_source_qualified import independent_proof
from network_host_predecessor16_source_qualified import inspect_package
from network_host_predecessor16_source_qualified import mapped_consumer_command
from network_host_predecessor16_source_qualified import options
from network_host_predecessor16_source_qualified import unique
from source_qualified_predecessor16_evidence import RUSTC_SHA
from source_qualified_predecessor16_evidence import SOURCES
from source_qualified_predecessor16_evidence import checked
from source_qualified_predecessor16_evidence import digest
from source_qualified_predecessor16_evidence import identity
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


class Selection:
    def __init__(self, package, roots):
        self.package, self.roots = package, roots
        self.rows, self.originals = {}, {}

    def member(self, path):
        candidates = [(label, root) for label, root in self.roots.items() if path.is_relative_to(root)]
        label, root = unique(candidates, "permitted input root for " + str(path))
        require(not path.is_relative_to(self.package), "package selected its own output")
        return "files/" + label + "/" + str(path.relative_to(root))

    def add(self, path, category, expected=None, extent=None, symlink_text=None):
        path = Path(path)
        name = self.member(path)
        if symlink_text is None:
            record = regular(path)
            self.originals[str(path)] = record
        else:
            require(path.is_symlink() and os.readlink(path) == symlink_text, "Git symlink source changed")
            data = os.fsencode(symlink_text)
            record = {"path": str(path), "bytes": len(data), "sha256": digest(data), "mode": 0o644}
        require((expected is None or record["sha256"] == expected) and (extent is None or record["bytes"] == extent),
                "producer selection does not match actual receipt")
        if str(path) in self.rows:
            row = self.rows[str(path)]
            require(row["sha256"] == record["sha256"] and row["bytes"] == record["bytes"], "selected input changed")
            return row
        row = {"source": str(path), "member": name, "bytes": record["bytes"], "sha256": record["sha256"],
               "mode": 0o755 if record["mode"] & 0o111 else 0o644, "category": category,
               "git_symlink_text_materialized": symlink_text}
        self.rows[str(path)] = row
        return row

    def add_tree(self, root, category):
        for row in tree_files(root)["files"]:
            self.add(row["path"], category, row["sha256"], row["bytes"])

    def copy_pending(self):
        for row in self.rows.values():
            destination = self.package / row["member"]
            if "copy_inode" in row:
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            require(not destination.exists(), "independent destination already exists")
            if row["git_symlink_text_materialized"] is None:
                before = regular(row["source"])
                descriptor = os.open(row["source"], os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
                try:
                    descriptor_before = identity(os.fstat(descriptor))
                    require(all(descriptor_before[key] == before[key] for key in descriptor_before), "copy source descriptor changed")
                    with os.fdopen(descriptor, "rb", closefd=False) as source, destination.open("xb") as target:
                        shutil.copyfileobj(source, target, 1024 * 1024)
                    require(identity(os.fstat(descriptor)) == descriptor_before, "copy source descriptor changed during read")
                finally:
                    os.close(descriptor)
                require(regular(row["source"]) == before == self.originals[row["source"]], "source changed during independent copy")
            else:
                with destination.open("xb") as target:
                    target.write(os.fsencode(row["git_symlink_text_materialized"]))
                before = None
            destination.chmod(row["mode"])
            copied = regular(destination, independent=True)
            require(copied["sha256"] == row["sha256"] and copied["bytes"] == row["bytes"], "independent copy differs")
            require(before is None or (copied["device"], copied["inode"]) != (before["device"], before["inode"]),
                    "new package retained original inode")
            row.update(copy_device=copied["device"], copy_inode=copied["inode"], independently_copied=True)

    def manifest(self, fields):
        return {"schema": "codex.hia.source-qualified-owner16-link-package.v1", **fields,
                "files": sorted(self.rows.values(), key=lambda row: row["member"]),
                "files_count": len(self.rows), "bytes": sum(row["bytes"] for row in self.rows.values()),
                "directories": tree_files(self.package / "files", independent=True)["directories"],
                "copy_identity_scope": "New construction-copy identities are provenance. Every consumer captures its own complete byte and physical custody; no original frozen inode is claimed."}


def proof_command(label, argv, timeout, directory, environment, launcher, deadline, cwd):
    require(time.monotonic() + 5 < deadline, "package qualification total budget exhausted")
    audit = directory / (label + ".namespace.json")
    payload = {"uid": os.getuid(), "gid": os.getgid(), "groups": os.getgroups(),
               "mount_ns": os.readlink("/proc/self/ns/mnt"), "user_ns": os.readlink("/proc/self/ns/user"),
               "environment": environment, "argv": argv, "audit": str(audit)}
    outer = ["sudo", "-n", "/usr/bin/unshare", "--mount", "--propagation", "private",
             "/usr/bin/python3", "-I", "-B", "-c", launcher.decode()]
    begin, timed_out, cleanup = time.monotonic(), False, None
    stdout, stderr = directory / (label + ".stdout"), directory / (label + ".stderr")
    with stdout.open("xb") as out, stderr.open("xb") as err:
        process = subprocess.Popen(outer, cwd=cwd, env=environment, stdin=subprocess.PIPE,
                                   stdout=out, stderr=err, start_new_session=True)
        try:
            process.communicate(input=json.dumps(payload).encode(), timeout=min(timeout, deadline - time.monotonic() - 5))
            code = process.returncode
        except subprocess.TimeoutExpired:
            timed_out, code = True, 124
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(process.pid, sig)
                except ProcessLookupError:
                    pass
            process.wait(timeout=2)
            cleanup = {"owned_process_group": process.pid, "leader_reaped": True}
    row = {"label": label, "command": argv, "cwd": str(cwd), "returncode": code, "timed_out": timed_out,
           "timeout_seconds": timeout, "elapsed_seconds": time.monotonic() - begin,
           "namespace": json.loads(audit.read_bytes()) if audit.exists() else None,
           "stdout": regular(stdout), "stderr": regular(stderr), "timeout_cleanup": cleanup}
    write_new(directory / (label + ".result.json"), row)
    require(code == 0 and not timed_out, "independent original consumer failed: " + label)
    return row


def build(args):
    started = time.monotonic()
    output = args.output.absolute()
    require(not output.exists() and os.getuid() == os.geteuid() == os.getgid() == 1000,
            "new output and ordinary user are required")
    roots = {"source15": args.source15.resolve(strict=True), "source16": args.source16.resolve(strict=True),
             "compiler-source": args.compiler.resolve(strict=True), "workflow15": args.workflow15.resolve(strict=True),
             "workflow16": args.workflow16.resolve(strict=True), "capture15": args.capture15.resolve(strict=True),
             "public16": args.public16.resolve(strict=True), "producer-code": Path(__file__).resolve().parent}
    roots["provision"] = args.launcher.resolve(strict=True).parent
    require(all(not output.is_relative_to(root) and not root.is_relative_to(output) for root in roots.values())
            and not output.is_relative_to(Path("/home/qq/codex-hia-work")), "package output overlaps protected inputs")
    workflow15, source_before15, protected15 = workflow_evidence(roots["workflow15"], "native15")
    workflow16, source_before16, protected16 = workflow_evidence(roots["workflow16"], "native16")
    protected = [*protected15, *protected16]
    snapshots = {"native15": source_snapshot(roots["source15"], "native15"),
                 "native16": source_snapshot(roots["source16"], "native16"),
                 "compiler": source_snapshot(roots["compiler-source"], "compiler")}
    bind_workflow_source(snapshots["native15"], source_before15["codex"])
    bind_workflow_source(snapshots["native16"], source_before16["codex"])
    bind_workflow_source(snapshots["compiler"], source_before15["Hepta"])
    bind_workflow_source(snapshots["compiler"], source_before16["Hepta"])
    producer_record, production = json_record(roots["public16"] / "RESULT.json")
    require(production["passed"] is True and production["schema"] == "codex.hia.fresh-owner16-required-three-baseline.v1"
            and production["inputs_unchanged"] is True and production["original_workflow_blocks"] == {"native15": 39, "native16": 41},
            "full original source-qualified production is required")
    public_paths = {"native15": roots["workflow15"] / "hia-allowed-prefixes.json",
                    "native16": roots["public16"] / "command-dispatch-public.json"}
    public = {role: json_record(path)[1] for role, path in public_paths.items()}
    require(all(report["passed"] is True for report in public.values())
            and public["native16"]["three_baseline_performance_required"] is True
            and public["native16"]["three_baseline_performance_executed"] is True, "actual public baselines are incomplete")
    native_roots = {role: roots["workflow" + role[-2:]] / "hia-native" for role in ("native15", "native16")}
    native_inventories = {}
    for role in ("native15", "native16"):
        _, native_inventories[role], _ = native_evidence(native_roots[role], Path(snapshots[role]["root"]), role)
    descriptor = roots["capture15"] / "descriptor.json"
    require(production["fresh15_descriptor"] == regular(descriptor), "fresh15 descriptor changed after actual production")
    environment = os.environ.copy()
    checked(args.environment, ENVIRONMENT_SHA)
    environment.update(json.loads(args.environment.read_bytes()))
    require(environment.get("GITHUB_ACTIONS") != "true", "local capture cannot claim actual CI")
    for name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CODEX_HIA_SIMILAR_POLICY_CONFIG"):
        environment.pop(name, None)
    rustc = Path(environment["RUSTC"]).resolve(strict=True)
    protected.append(checked(rustc, RUSTC_SHA))
    environment["PATH"] = str(rustc.parent) + os.pathsep + environment["PATH"]
    launcher = args.launcher.read_bytes()
    require(digest(launcher) == LAUNCHER_SHA, "qualified namespace launcher changed")
    protected.extend((regular(args.environment), regular(args.launcher), producer_record))
    output.mkdir()
    package, metadata, proof_root = output / "package", output / "metadata", output / "consumer-proof"
    package.mkdir()
    metadata.mkdir()
    proof_root.mkdir()
    roots["production"] = output
    selection = Selection(package, roots)
    source_snapshots = {}
    for role, snapshot in snapshots.items():
        path = metadata / (role + "-source.json")
        write_new(path, snapshot)
        source_snapshots[role] = str(path)
        selection.add(path, "source-publication")
        for row in snapshot["files"]:
            selection.add(row["path"], "source", row["sha256"], row["bytes"], row.get("symlink_text"))
    code_names = (Path(__file__).name, "source_qualified_predecessor16_evidence.py",
                  "capture_source_qualified_predecessor15.py", "run_source_qualified_predecessor16_public.py",
                  "run_source_qualified_predecessor16_workflows.py", "capture_source_qualified_predecessor16_platform.py",
                  "network_host_predecessor16.py", "network_host_predecessor16_source_qualified.py")
    for name in code_names:
        selection.add(Path(__file__).with_name(name).resolve(), "producer-code")
    selection.add(Path(__file__).with_name("network_host_predecessor16_source_qualified_workflows.json").resolve(), "producer-code")
    preflight_path = args.environment.resolve(strict=True).parent / "RESULT.json"
    selection.add(preflight_path, "provision-evidence", "eeab2212b5bffdf495622e91f84c187fbc7372857893b23b0e066b522c84f236")
    selection.add(args.environment.resolve(strict=True), "provision-evidence", ENVIRONMENT_SHA)
    selection.add(args.launcher.resolve(strict=True), "provision-evidence", LAUNCHER_SHA)
    for row in protected:
        if any(Path(row["path"]).is_relative_to(root) for root in roots.values()):
            selection.add(row["path"], "execution-evidence", row["sha256"], row["bytes"])
    for role in ("native15", "native16"):
        selection.add(public_paths[role], "execution-evidence")
        selection.add_tree(native_roots[role], "native-construction")
        workflow_root = roots["workflow" + role[-2:]]
        selection.add(workflow_root / "PLAN.json", "execution-evidence")
        selection.add_tree(workflow_root / "scripts", "original-workflow-script")
    selection.add_tree(roots["capture15"], "execution-evidence")
    for name in ("RESULT.json", "PLAN.json", "INVOCATION.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json"):
        selection.add(roots["public16"] / name, "execution-evidence")
    invocation = json.loads((roots["public16"] / "INVOCATION.json").read_bytes())
    for stream in ("stdout", "stderr"):
        row = invocation[stream]
        selection.add(row["path"], "execution-evidence", row["sha256"], row["bytes"])
    all_units, captures = {}, {}
    for role, report in public.items():
        for command in report["commands"]:
            require(command["returncode"] == 0 and command.get("timed_out", False) is False, "public command failed")
            for stream in ("stdout", "stderr"):
                row = command[stream]
                selection.add(row["path"], "execution-evidence", row["sha256"], row["bytes"])
            if command["label"].startswith("compile-") and command["command"][-2] == "-o":
                selection.add(command["command"][-1], "executed-consumer")
        for build_record in report["builds"].values():
            for key in ("rlib", "binary"):
                selection.add(build_record[key], "actual-owner", build_record[key + "_sha256"])
            for row in build_record["compiler_captures"].values():
                selection.add(row["path"], "compiler-capture", row["sha256"])
        call = unique((row for row in report["commands"] if row["label"] == "build-native"), "native Cargo report")
        cargo = [json.loads(line) for line in Path(call["stdout"]["path"]).read_text().splitlines() if line]
        all_units[role] = [row for row in cargo if row.get("reason") == "compiler-artifact"]
        for unit in all_units[role]:
            for name in unit["filenames"]:
                selection.add(name, "cargo-unit")
        captures[role] = {kind: json.loads(Path(row["path"]).read_bytes())
                          for kind, row in report["builds"]["native"]["compiler_captures"].items()}
    for path, expected in public["native16"]["predecessor_inputs"].items():
        selection.add(path, "fresh15-baseline-input", expected)
    cargo16_call = unique((row for row in public["native16"]["commands"] if row["label"] == "build-native"), "native16 Cargo build")
    cargo16 = [json.loads(line) for line in Path(cargo16_call["stdout"]["path"]).read_text().splitlines() if line]
    scripts = [{key: row[key] for key in ("package_id", "linked_libs", "linked_paths")}
               for row in cargo16 if row.get("reason") == "build-script-executed"]
    directory_set = {("native", str(native_roots["native16"]))}
    linkage = []
    for kind, capture in captures["native16"].items():
        directory_set.update(tuple(value.split("=", 1)) for value in options(capture["argv"], "-L"))
        linkage.extend({"capture": kind, "flag": "-l", "value": value} for value in options(capture["argv"], "-l"))
    for script in scripts:
        directory_set.update(tuple(value.split("=", 1)) for value in script["linked_paths"])
    require(len(directory_set) == 4 and len(all_units["native16"]) == 234 and len(scripts) == 35,
            "original complete Cargo/search closure shape differs")
    directories = []
    for kind, name in sorted(directory_set):
        require(kind in ("native", "dependency"), "unreviewed link-search kind")
        selection.add_tree(Path(name), "link-search-closure")
        directories.append({"kind": kind, "source": name, "member": selection.member(Path(name))})
    link_inputs = {name for units in all_units.values() for unit in units for name in unit["filenames"]}
    link_roots = [Path(name) for _, name in directory_set] + list(native_roots.values())
    link_inputs.update(name for name in selection.rows if any(Path(name).is_relative_to(root) for root in link_roots))
    for report in public.values():
        link_inputs.update(report["builds"]["native"][name] for name in ("rlib", "binary"))
    platform, platform_record = capture_platform(rustc, sorted(link_inputs), output / "platform", environment)
    selection.add_tree(output / "platform", "platform-evidence")
    fields = {"source_snapshots": source_snapshots, "native_roots": {role: str(path) for role, path in native_roots.items()},
              "workflow_roots": {"native15": str(roots["workflow15"]), "native16": str(roots["workflow16"])},
              "public_reports": {role: str(path) for role, path in public_paths.items()},
              "three_baseline_result": str(roots["public16"] / "RESULT.json"), "fresh15_descriptor": str(descriptor),
              "platform_inventory": platform_record["path"], "native16_target": str(roots["public16"] / "target"),
              "cargo_units": all_units["native16"], "native15_cargo_units": all_units["native15"],
              "build_script_linkage": scripts, "directory_mapping": directories, "capture_linkage": linkage,
              "provision_evidence": {"preflight": str(preflight_path), "environment": str(args.environment.resolve(strict=True)),
                                     "launcher": str(args.launcher.resolve(strict=True))},
              "link_input_paths": sorted(link_inputs), "original_frozen_owner_identity_claimed": False}
    require(shutil.disk_usage(output).free > sum(row["bytes"] for row in selection.rows.values()) + 8 * 1024 ** 3,
            "insufficient room for independent copies")
    selection.copy_pending()
    core_manifest = selection.manifest(fields)
    write_new(output / "CORE_MANIFEST.json", core_manifest)
    admitted = inspect_package(package, core_manifest)
    core_inventory = tree_files(package / "files", independent=True)
    original_cwd = roots["source16"] / "codex-rs"
    require(str(original_cwd) == admitted["original_consumer_cwd"], "original consumer cwd differs")
    selected_platform = consumer_platform_inputs(platform, str(rustc), str(rustc.with_name("cargo")), environment)
    proof = {"schema": "codex.hia.source-qualified-owner16-independent-consumer-proof.v1", "passed": False,
             "construction_package_root": str(package), "commands": [], "consumers": {},
             "working_directory": str(original_cwd), "platform_selection": selected_platform,
             "input_member_sha256": {row["member"]: row["sha256"] for row in selection.rows.values()},
             "old_binary_reused": False, "performance_qualification": False}
    for kind in ("allocations", "performance"):
        label = "performance-native16" if kind == "performance" else kind
        original = unique((row for row in public["native16"]["commands"] if row["label"] == "compile-" + label), "original proof consumer")
        executable = proof_root / kind
        command = mapped_consumer_command(original["command"], admitted, package, executable)
        proof["commands"].append(proof_command("compile-" + kind, command, 180, proof_root, environment, launcher, started + 1790, original_cwd))
        symbols = proof_command("symbols-" + kind, ["nm", "--defined-only", "--extern-only", str(executable)],
                                180, proof_root, environment, launcher, started + 1790, original_cwd)
        proof["commands"].append(symbols)
        execution = proof_command("run-" + kind, [str(executable), *(["native16"] if kind == "performance" else [])],
                                  300, proof_root, environment, launcher, started + 1790, original_cwd)
        proof["commands"].append(execution)
        completion = complete_marker(Path(execution["stdout"]["path"]).read_text(), "command_dispatch_" + kind + "=")
        proof["consumers"][kind] = {"binary_path": str(executable), "binary_sha256": regular(executable)["sha256"],
                                    "completion": completion}
    recheck(admitted["protected"])
    require(consumer_platform_inputs(platform, str(rustc), str(rustc.with_name("cargo")), environment)
            == selected_platform, "selected consumer platform changed during package production")
    recheck(protected)
    recheck(selection.originals.values())
    require(tree_files(package / "files", independent=True) == core_inventory, "package changed during original consumers")
    for role, original in snapshots.items():
        require(source_snapshot(Path(original["root"]), role) == original, "complete source changed during package qualification")
    for role, original in native_inventories.items():
        require(tree_files(native_roots[role], independent=True) == original, "native construction changed during package qualification")
    selection.add_tree(proof_root, "package-proof-output")
    selection.copy_pending()
    manifest = selection.manifest(fields)
    manifest_record = write_new(package / "manifest.json", manifest)
    proof.update(passed=True, manifest_sha256=manifest_record["sha256"], new_consumer_compiled=True,
                 platform_inputs_unchanged=True,
                 new_consumer_executed=True, before_after_bytes_and_identity_equal=True)
    independent_proof(proof, inspect_package(package, manifest), manifest, package, manifest_record["sha256"])
    proof_record = write_new(package / "proof.json", proof)
    descriptor = {"schema": "codex.hia.approved-source-qualified-owner16.v1", "package_root": str(package),
                  "manifest_sha256": manifest_record["sha256"], "proof_sha256": proof_record["sha256"],
                  "protected_original_roots": [str(root) for label, root in roots.items() if label != "provision"]
                                              + [str(args.environment.resolve(strict=True).parent),
                                                 str(args.launcher.resolve(strict=True))],
                  "original_frozen_descriptor_or_inodes_claimed": False}
    descriptor_record = write_new(package / "descriptor.json", descriptor)
    profile = {"descriptor_sha256": descriptor_record["sha256"], "manifest_sha256": manifest_record["sha256"],
               "proof_sha256": proof_record["sha256"], "sources": SOURCES, "rustc_sha256": RUSTC_SHA}
    write_new(output / "CANDIDATE_PROFILE.json", profile)
    elapsed = time.monotonic() - started
    require(elapsed <= 1800, "new package-production budget exceeded")
    report = {"schema": "codex.hia.source-qualified-owner16-package-production.v1", "passed": True,
              "descriptor": descriptor_record, "manifest": manifest_record, "proof": proof_record,
              "files_count": len(selection.rows), "bytes": manifest["bytes"], "elapsed_seconds": elapsed,
              "production_budget_seconds": 1800, "native16_cargo_units": 234, "build_scripts": 35,
              "mapped_link_roots": 4, "native16_generated_files": 216,
              "independent_original_allocation_and_performance_consumers": True,
              "public_profile_admission_approved": False, "current39_consumer_qualified": False,
              "actual_ci_claimed": False, "whole_codex_rewritten": False, "legacy_retirement_qualified": False}
    write_new(output / "RESULT.json", report)
    print(json.dumps(report), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source15", "source16", "compiler", "workflow15", "workflow16", "capture15", "public16", "output", "environment", "launcher"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        build(args)
    except Exception as error:
        if args.output.is_dir():
            write_new(args.output / "FAILED.json", {"passed": False, "error": type(error).__name__ + ": " + str(error),
                                                   "actual_ci_claimed": False})
        raise


if __name__ == "__main__":
    main()
