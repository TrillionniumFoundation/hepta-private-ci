"""Exercise the real archived consumers and fail-closed migration boundaries.

No model, training, new native execution, network fetch or source-rule edit.
All destructive probes use fresh temporary copies, never the candidate checkout.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.hcsn import editing_evidence_archive as archive


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    begin = time.monotonic()
    sources = [Path(__file__).relative_to(ROOT).as_posix(),
               "tools/hcsn/editing_evidence_archive.py",
               *archive.CONSUMERS.values(),
               archive.EDIT + "/ARCHIVED_EVIDENCE.md"]
    frozen = {name: archive.sha((ROOT / name).read_bytes()) for name in sources}
    save(out / "SOURCE_FREEZE.json", {
        "schema": "hepta.editing-evidence-migration-source-freeze.v1",
        "candidate_parent": archive.git(ROOT, "rev-parse", "HEAD").decode().strip(),
        "historical_commit": archive.COMMIT, "historical_tree": archive.TREE,
        "source_sha256": frozen, "before_first_consumer_in_this_attempt": True})
    result = {"schema": "hepta.editing-evidence-migration-regression.v1",
              "passed": False, "checks": [], "new_model_calls": 0,
              "new_native_calls": 0, "training_steps": 0, "git_network_fetches": 0,
              "python": platform.python_version()}

    def checked(name, detail):
        result["checks"].append({"name": name, "passed": True, "detail": detail})

    def rejected(name, action, expected):
        try:
            action()
        except Exception as error:
            archive.need(isinstance(error, expected), "unexpected rejection type: " + name)
            checked(name, {"exception_type": type(error).__name__, "message": str(error)})
        else:
            raise AssertionError("incorrectly accepted: " + name)

    def retained_equal(files, ignored):
        for name, identity in files.items():
            if name not in ignored:
                raw = (ROOT / name).read_bytes()
                archive.need(len(raw) == identity["bytes"] and archive.sha(raw) == identity["sha256"],
                             "original retained bytes changed: " + name)

    try:
        payloads, files, active = archive.closure(ROOT)
        save(out / "HISTORICAL_CLOSURE.json", {
            "commit": archive.COMMIT, "tree": archive.TREE, "files": files,
            "file_count": len(files), "bytes": sum(x["bytes"] for x in files.values()),
            "current_producer_input_paths": active})
        ignored = {archive.RETIRED, *archive.CONSUMERS.values()}
        retained_equal(files, ignored)
        archive.active_inputs(ROOT, files, active)
        checked("complete_original_material_and_current_input_binding",
                {"historical_files": len(files), "preserved_current_files": len(files)-len(ignored),
                 "active_producer_inputs": len(active), "retired_original_sha256": files[archive.RETIRED]["sha256"]})

        for consumer, path in archive.CONSUMERS.items():
            tick = time.monotonic()
            p = subprocess.run([sys.executable, "-B", str(ROOT / path),
                                "--output", str(out / (consumer + ".json"))],
                               cwd=ROOT, capture_output=True, text=True)
            (out / (consumer + ".stdout.txt")).write_text(p.stdout)
            (out / (consumer + ".stderr.txt")).write_text(p.stderr)
            save(out / (consumer + ".process.json"),
                 {"returncode": p.returncode, "wall_seconds": time.monotonic()-tick})
            p.check_returncode()
            observed = json.loads((out / (consumer + ".json")).read_bytes())
            archive.need(observed["passed"] is True, "real consumer failure")
            binding = observed["archived_evidence"]
            archive.need(binding["historical_consumer_sha256"] == files[path]["sha256"]
                         and binding["materialized_files"] == 552
                         and binding["active_input_binding"]["retained_files_verified"] == 310,
                         "real consumer provenance mismatch")
            if consumer == "collection":
                archive.need(observed["archive_members_verified"] == 61
                             and [x["checks"] for x in observed["runs"]] == [54, 56, 54],
                             "saved collection contract mismatch")
            else:
                archive.need(len(observed["checks"]) == 25
                             and all(x["passed"] for x in observed["checks"]),
                             "saved native collection contract mismatch")
            checked("real_" + consumer + "_facade_cli", {
                "historical_sha256": files[path]["sha256"],
                "result_sha256": archive.sha((out / (consumer + ".json")).read_bytes())})

        with tempfile.TemporaryDirectory(prefix="hepta-migration-negative-") as temporary:
            temporary = Path(temporary)
            empty = temporary / "empty-repository"
            subprocess.run(["git", "init", "--quiet", str(empty)], check=True)
            rejected("missing_exact_git_source_no_live_fallback",
                     lambda: archive.closure(empty), subprocess.CalledProcessError)

            # Exercise only this temporary local repository, never a network URL.
            transport = archive.git_args(empty, "-c", "protocol.file.allow=always",
                                         "ls-remote", empty.as_uri())
            inherited = os.environ.copy()
            inherited.update(GIT_ALLOW_PROTOCOL="file", LC_ALL="C")
            permitted = subprocess.run(transport, env=inherited, capture_output=True, text=True)
            archive.need(permitted.returncode == 0, "local file control transport failed")
            previous_allow = os.environ.get("GIT_ALLOW_PROTOCOL")
            os.environ["GIT_ALLOW_PROTOCOL"] = "file"
            try:
                denied_environment = archive.environment()
            finally:
                if previous_allow is None:
                    os.environ.pop("GIT_ALLOW_PROTOCOL", None)
                else:
                    os.environ["GIT_ALLOW_PROTOCOL"] = previous_allow
            archive.need(denied_environment["GIT_ALLOW_PROTOCOL"] == "",
                         "resolver inherited a transport permission")
            denied_environment["LC_ALL"] = "C"
            denied = subprocess.run(transport, env=denied_environment,
                                    capture_output=True, text=True)
            archive.need(denied.returncode != 0 and "transport 'file' not allowed" in denied.stderr,
                         "per-protocol configuration bypassed the empty transport allowlist")
            checked("inherited_and_configured_file_transport_denied", {
                "local_control_returncode": permitted.returncode,
                "resolver_returncode": denied.returncode,
                "inherited_GIT_ALLOW_PROTOCOL": "file",
                "configured_protocol_file_allow": "always",
                "resolver_GIT_ALLOW_PROTOCOL": "",
                "rejection": denied.stderr.strip(),
                "external_network_urls_or_requests": 0})

            live = temporary / "live-inputs"
            live.mkdir()
            for name in active + list(archive.CONSUMERS.values()):
                path = live / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / name).read_bytes())
            archive.active_inputs(live, files, active)
            for label, name in (
                ("changed_current_producer_array", archive.EDIT + "/results/local_v2/baseline/BASELINE.npz"),
                ("changed_current_producer_source", archive.TOOL + "/native_bridge/produce.py"),
            ):
                raw = (live / name).read_bytes()
                (live / name).write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
                rejected(label, lambda: archive.active_inputs(live, files, active), ValueError)
                (live / name).write_bytes(raw)
            retired = live / archive.RETIRED
            retired.parent.mkdir(parents=True, exist_ok=True)
            retired.write_bytes(payloads[archive.RETIRED])
            rejected("live_retired_path_not_silently_reused",
                     lambda: archive.active_inputs(live, files, active), ValueError)

            historical = temporary / "historical"
            archive.write_snapshot(historical, payloads, files)
            original_collection = runpy.run_path(str(historical / archive.CONSUMERS["collection"]))
            original_native = runpy.run_path(str(historical / archive.CONSUMERS["native"]))
            status = historical / archive.RETIRED
            bad = json.loads(status.read_bytes())
            bad["state"] = "failed"
            status.write_text(json.dumps(bad))
            rejected("original_collection_rejects_failed_status",
                     original_collection["verify"], ValueError)
            rejected("materialized_receipt_hash_drift_rejected",
                     lambda: archive.check_materialized(historical, files), ValueError)
            status.write_bytes(payloads[archive.RETIRED])
            old_manifest = archive.EDIT + "/PUBLICATION_MANIFEST.json"
            (historical / old_manifest).write_bytes(payloads[old_manifest] + b" ")
            original_report = {"passed": False, "checks": []}
            rejected("original_native_manifest_lock_preserved",
                     lambda: original_native["verify"](original_report), ValueError)
            archive.need(original_report["checks"][-1]["name"] == "prior_manifest_identity"
                         and original_report["checks"][-1]["passed"] is False,
                         "wrong original native predicate rejected")
            (historical / old_manifest).write_bytes(payloads[old_manifest])
            archive.check_materialized(historical, files)


            current_native = runpy.run_path(str(ROOT / archive.CONSUMERS["native"]))
            writer = archive.write_snapshot
            caller_prefix = {"name": "caller_prefix", "passed": True, "detail": "retained"}
            partial = {"passed": False, "checks": [caller_prefix]}

            def corrupt_snapshot_manifest(root, payloads, files):
                writer(root, payloads, files)
                (root / old_manifest).write_bytes(payloads[old_manifest] + b" ")

            try:
                archive.write_snapshot = corrupt_snapshot_manifest
                rejected("native_facade_retains_original_partial_failure",
                         lambda: current_native["verify"](partial), ValueError)
            finally:
                archive.write_snapshot = writer
            archive.need(partial["passed"] is False and partial["checks"][0] == caller_prefix
                         and partial["checks"][-1]["name"] == "prior_manifest_identity"
                         and partial["checks"][-1]["passed"] is False,
                         "current native facade lost caller or partial original checks")
            result["checks"][-1]["detail"]["retained_checks"] = [
                item["name"] for item in partial["checks"]]

            materialized = archive.check_materialized
            final_calls = 0
            late = {"passed": True, "checks": [caller_prefix]}

            def reject_final_materialized(root, files):
                nonlocal final_calls
                materialized(root, files)
                final_calls += 1
                if final_calls == 2:
                    archive.need(late["passed"] is True and len(late["checks"]) == 26
                                 and all(item["passed"] for item in late["checks"]),
                                 "original native checks did not finish before injection")
                    raise ValueError("injected_final_materialized_failure")

            try:
                archive.check_materialized = reject_final_materialized
                rejected("native_late_failure_resets_success_and_preserves_checks",
                         lambda: current_native["verify"](late), ValueError)
            finally:
                archive.check_materialized = materialized
            archive.need(final_calls == 2 and late["passed"] is False
                         and late["checks"][0] == caller_prefix and len(late["checks"]) == 26
                         and all(item["passed"] for item in late["checks"]),
                         "late failure retained successful caller status or lost checks")

            cli_output = out / "late_native_cli.json"
            cli_probe = out / "late_native_cli_probe.py"
            cli_path = ROOT / archive.CONSUMERS["native"]
            cli_probe.write_text("\n".join([
                "import runpy, sys",
                "sys.path.insert(0, " + repr(str(ROOT)) + ")",
                "from tools.hcsn import editing_evidence_archive as archive",
                "original = archive.check_materialized",
                "calls = 0",
                "def reject_final(root, files):",
                "    global calls",
                "    original(root, files)",
                "    calls += 1",
                "    if calls == 2:",
                "        raise ValueError('injected_final_materialized_failure')",
                "archive.check_materialized = reject_final",
                "sys.argv = [" + repr(str(cli_path)) + ", '--output', "
                + repr(str(cli_output)) + "]",
                "runpy.run_path(" + repr(str(cli_path)) + ", run_name='__main__')",
                "",
            ]))
            tick = time.monotonic()
            cli = subprocess.run([sys.executable, "-B", str(cli_probe)],
                                 cwd=ROOT, capture_output=True, text=True)
            (out / "late_native_cli.stdout.txt").write_text(cli.stdout)
            (out / "late_native_cli.stderr.txt").write_text(cli.stderr)
            save(out / "late_native_cli.process.json",
                 {"returncode": cli.returncode, "wall_seconds": time.monotonic() - tick})
            cli_report = json.loads(cli_output.read_bytes())
            archive.need(cli.returncode == 1 and cli_report["passed"] is False
                         and len(cli_report["checks"]) == 25
                         and all(item["passed"] for item in cli_report["checks"])
                         and "injected_final_materialized_failure" in cli_report["error"],
                         "actual facade CLI falsely reported late failure as success")
            result["checks"][-1]["detail"].update({
                "caller_passed_after_exception": late["passed"],
                "caller_prefix_preserved": late["checks"][0] == caller_prefix,
                "caller_original_checks_preserved": len(late["checks"]) - 1,
                "actual_cli_returncode": cli.returncode,
                "actual_cli_report_passed": cli_report["passed"],
                "actual_cli_original_checks_preserved": len(cli_report["checks"]),
                "injection_occurs_after_all_original_checks_succeed": True})

            for value in ("../outside", "/absolute", "a//b", "a/../b", "a\\b"):
                rejected("unsafe_path_" + value, lambda value=value: archive.relative(value), ValueError)

            replaced = temporary / "replacement-repository"
            subprocess.run(["git", "init", "--quiet", str(replaced)], check=True)
            objects = archive.git(ROOT, "rev-parse", "--git-path", "objects").decode().strip()
            objects = (ROOT / objects).resolve() if not Path(objects).is_absolute() else Path(objects)
            (replaced / ".git/objects/info/alternates").write_text(str(objects) + "\n")
            current = archive.git(ROOT, "rev-parse", "HEAD").decode().strip()
            subprocess.run(["git", "-C", str(replaced), "update-ref",
                            "refs/replace/" + archive.COMMIT, current], check=True)
            _, original_files, _ = archive.closure(replaced)
            archive.need(original_files == files, "replace ref affected exact historical source")
            checked("git_replace_cannot_rebind_historical_source", {"files": len(original_files)})

        retained_equal(files, ignored)
        archive.need({p: archive.sha((ROOT / p).read_bytes()) for p in frozen} == frozen,
                     "migration sources changed during regression")
        checked("original_results_manifests_locks_and_sources_preserved", {
            "preserved_current_files": len(files)-len(ignored), "source_files": len(frozen)})
        result["passed"] = True
    except Exception:
        result["error"] = traceback.format_exc()
    result["wall_seconds"] = time.monotonic() - begin
    save(out / "RESULT.json", result)
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "wall_seconds": result["wall_seconds"], "error": result.get("error")}))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
