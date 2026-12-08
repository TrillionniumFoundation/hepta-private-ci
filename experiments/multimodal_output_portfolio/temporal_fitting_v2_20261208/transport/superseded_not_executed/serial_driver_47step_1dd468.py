"""Bounded finite temporal v2 Colab pipeline through normal HeptaRuntime CLIs.

One owner claim; one logical task per immutable source/step; no retry or new
identity on failure/unknown. Intermediate normal run fetch never releases the
owned runtime. Only a complete 47-task pipeline requests final compute collect.
"""
import argparse
import ast
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import time
import traceback
import zlib

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("temporal_cloud_transport", HERE / "cloud_transport_v1.py")
transport = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transport)
ACCOUNT = "qiqian"
ACCOUNT_IDENTITY = "ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01"
COMPUTE = "/home/qian-qi/.local/bin/hepta-compute"
COLAB = "/home/qian-qi/.local/bin/hepta-colab-account"
REQUEST = "ndu-portfolio-456586-temporal-v2-colab-v1"
PLAN_SCHEMA = "hepta.temporal-v2.fixed-cloud-pipeline.v1"


def build_entry(config, payload, library):
    require = transport.require
    require(hashlib.sha256(library).hexdigest() == config["transport_sha256"], "Transport library changed")
    text = "import base64,hashlib,json,zlib\n"
    text += "CONFIG=json.loads(" + repr(json.dumps(config, sort_keys=True, separators=(",", ":"))) + ")\n"
    text += "PAYLOAD_B85=" + repr(base64.b85encode(payload).decode() if config["step_index"] == 0 else "") + "\n"
    text += "LIBRARY_B85=" + repr(base64.b85encode(zlib.compress(library, 9)).decode()) + "\n"
    text += "raw=zlib.decompress(base64.b85decode(LIBRARY_B85))\n"
    text += "if hashlib.sha256(raw).hexdigest()!=CONFIG['transport_sha256']: raise ValueError('Pinned transport changed')\n"
    text += "scope={'__name__':'temporal_cloud_transport'}\nexec(compile(raw,'<pinned-temporal-transport>','exec'),scope)\n"
    text += "raise SystemExit(scope['main'](CONFIG,PAYLOAD_B85,raw))\n"
    ast.parse(text)
    require(len(text.encode()) <= 262144, "Normal Colab source-code cap exceeded")
    return text


def base_config(plan, index):
    return {"source_sha256": transport.SOURCE, "protocol_sha256": transport.PROTOCOL,
            "payload_sha256": transport.PAYLOAD, "transport_sha256": plan["transport_sha256"],
            "shared_root": transport.SHARED, "step_index": index, "step": plan["steps"][index],
            "pipeline_identity": plan["pipeline_identity"]}


def prepare(bundle, protocol_path, output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    payload, library = Path(bundle).read_bytes(), (HERE / "cloud_transport_v1.py").read_bytes()
    transport.require(hashlib.sha256(payload).hexdigest() == transport.PAYLOAD, "Sealed science bundle pin differs")
    protocol = transport.pinned(protocol_path, transport.PROTOCOL_FILE)
    transport.require(transport.identity(protocol) == transport.PROTOCOL, "Protocol canonical identity differs")
    plan = {"schema": PLAN_SCHEMA, "source_sha256": transport.SOURCE, "protocol_sha256": transport.PROTOCOL,
            "protocol_file_sha256": transport.PROTOCOL_FILE, "payload_sha256": transport.PAYLOAD,
            "payload_bytes": len(payload), "transport_sha256": hashlib.sha256(library).hexdigest(),
            "driver_sha256": transport.sha(__file__), "request_id": REQUEST, "account": ACCOUNT,
            "shared_root": transport.SHARED, "steps": transport.steps(protocol), "scientific_retry": False,
            "exact_counts": {"qualification_blocks": 6, "qualification_collectors": 1,
                             "training_chunks": 40, "training_runs": 24, "training_updates": 960,
                             "training_tasks": 14400, "training_particle_paths": 57600,
                             "training_core_transitions": 80640, "formal_TEST_requests": 0}}
    plan["pipeline_identity"] = transport.identity(plan)
    transport.write(output / "FROZEN_PIPELINE.json", plan)
    (output / "BUNDLE.tar.xz").write_bytes(payload)
    (output / "cloud_transport_v1.py").write_bytes(library)
    entry = build_entry(base_config(plan, 0), payload, library)
    (output / "entry-step-000.py").write_text(entry)
    transport.write(output / "PREPARATION.json", {"pipeline_sha256": transport.sha(output / "FROZEN_PIPELINE.json"),
          "entry_bytes": len(entry.encode()), "entry_sha256": transport.sha(output / "entry-step-000.py"),
          "transport_sha256": plan["transport_sha256"], "no_cloud_or_science_execution": True})
    return json.loads((output / "PREPARATION.json").read_bytes())


def call(root, label, command, timeout):
    """Persist intent before one subprocess; failures do not trigger repetition."""
    directory = root / label
    directory.mkdir()
    intent = {"command": command, "maximum_seconds": timeout, "internal_retry": False,
              "started_unix": time.time(), "status": "attempted"}
    transport.write(directory / "INTENT.json", intent)
    try:
        with (directory / "STDOUT.json").open("xb") as stdout, (directory / "STDERR.log").open("xb") as stderr:
            p = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=timeout, check=False)
        intent["returncode"] = p.returncode
        intent["status"] = "returned"
        value = json.loads((directory / "STDOUT.json").read_bytes())
        transport.require(p.returncode == 0, "Normal CLI returned nonzero: " + label)
        return value
    except BaseException as error:
        intent.update(status="failed_or_unknown", exception=type(error).__name__, message=str(error), traceback=traceback.format_exc())
        raise
    finally:
        intent["ended_unix"] = time.time()
        transport.write(directory / "CALL_RECEIPT.json", intent)


def account_prefix(provision):
    transport.require(type(provision) is str and provision.startswith("hc-") and len(provision) == 43, "Invalid original provision key")
    return [COLAB, "--provision-key", provision, ACCOUNT, "run"]


def verify_provider(job, code_pin, owned):
    transport.require(job["code_sha256"] == code_pin and job["submit_attempts"] == 1,
                      "Provider code or execution-attempt binding changed")
    for key in ("endpoint", "kernel_id", "session_id"):
        transport.require(job[key] == owned[key], "Owned runtime identity changed")
    transport.require(job["state"] in {"succeeded", "failed", "timed_out", "cancelled"}
                      and job["cloud_execution_stopped"] is True,
                      "Original job is not a proven terminal execution; inspect only")
    receipt = job["cloud_receipt"]
    transport.require(receipt["job_id"] == job["job_id"] and receipt["code_sha256"] == code_pin
                      and receipt["state"] == job["state"] and receipt["cloud_execution_stopped"] is True,
                      "Original cloud terminal receipt identity differs")


def fetch_all(step_root, provision, job):
    folder = step_root / "artifacts"
    folder.mkdir()
    requested = set(transport.ARTIFACTS) | {"stdout", "stderr"}
    entries = job.get("artifacts", {})
    transport.require(set(entries) <= requested, "Provider declared an unrequested artifact")
    fetches = []
    for name in transport.ARTIFACTS + ["stdout", "stderr"]:
        if name not in entries:
            fetches.append({"artifact": name, "status": "missing_from_original_manifest"})
            continue
        entry = entries[name]
        suffix = {"stdout": "/stdout.bin", "stderr": "/stderr.bin"}.get(name, "/work/" + name)
        transport.require(entry["remote_path"] == job["remote_dir"] + suffix
                          and type(entry["size"]) is int and 0 <= entry["size"] <= 16 * 1024 * 1024,
                          "Original artifact path or byte bound differs")
        output = folder / name
        result = call(step_root, "fetch-" + name.replace(".", "-"),
                      account_prefix(provision) + ["fetch", "--job-id", job["job_id"], "--artifact", name, "--destination", str(output)], 180)
        transport.require(result["verified"] is True and result["job_id"] == job["job_id"] and result["artifact"] == name
                          and result["size"] == entry["size"] == output.stat().st_size
                          and result["sha256"] == entry["sha256"] == transport.sha(output), "Fetched original bytes differ")
        fetches.append(result)
    transport.write(step_root / "FETCH_RECEIPTS.json", {"job_id": job["job_id"], "entries": entries, "fetches": fetches})
    transport.require(set(entries) == requested, "Full original 32 artifacts and two logs are not retained")
    return folder


def verify_archive(step_root, config, artifacts, payload):
    """Read every original member, not just a summary or a provider state."""
    envelope = json.loads((artifacts / "NDU_RESULT.json").read_bytes())
    transport.require(envelope["config_sha256"] == transport.identity(config)
                      and envelope["step_index"] == config["step_index"] and envelope["source_sha256"] == transport.SOURCE
                      and envelope["protocol_sha256"] == transport.PROTOCOL
                      and envelope["declared_artifacts"] == transport.ARTIFACTS,
                      "Wrong task envelope")
    transport.require([r["path"] for r in envelope["parts"]] == [f"ndu.part{i:02d}" for i in range(30)], "Wrong part order")
    archive_path = step_root / "complete.tar.gz"
    with archive_path.open("xb") as out:
        for row in envelope["parts"]:
            p = artifacts / row["path"]
            transport.require(p.stat().st_size == row["bytes"] <= transport.PART_BYTES
                              and transport.sha(p) == row["sha256"], "Archive part changed")
            with p.open("rb") as stream:
                for block in iter(lambda: stream.read(1048576), b""):
                    out.write(block)
    transport.require(envelope["archive"]["status"] == "complete" and archive_path.stat().st_size == envelope["archive"]["bytes"]
                      and transport.sha(archive_path) == envelope["archive"]["sha256"], "Full archive incomplete")
    extracted = step_root / "extracted"
    extracted.mkdir()
    names, file_rows = set(), {}
    with tarfile.open(archive_path, "r:gz") as archive:
        for member in archive:
            transport.relative(member.name)
            transport.require(member.name not in names and (member.isdir() or member.isfile())
                              and (member.name == "temporal-v2-step" or member.name.startswith("temporal-v2-step/")),
                              "Unsafe archive member")
            names.add(member.name)
            target = extracted / member.name
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            h, count = hashlib.sha256(), 0
            with target.open("xb") as out:
                stream = archive.extractfile(member)
                for block in iter(lambda: stream.read(1048576), b""):
                    h.update(block); count += len(block); out.write(block)
            transport.require(count == member.size, "Truncated tar member")
            file_rows[member.name.removeprefix("temporal-v2-step/")] = {"bytes": count, "sha256": h.hexdigest()}
    task = extracted / "temporal-v2-step"
    inventory = transport.pinned(task / "RETAINED_FILES.json", envelope["archive"]["inventory_sha256"])
    transport.require(set(file_rows) == set(inventory["files"]) | {"RETAINED_FILES.json"}
                      and len(file_rows) == envelope["archive"]["file_count"], "Archive population differs")
    transport.require(all(file_rows[k] == v for k, v in inventory["files"].items()), "Archive member bytes changed")
    transport.require(json.loads((task / "CONFIG.json").read_bytes()) == config
                      and transport.sha(task / "CLAIM.json") == envelope["claim_sha256"], "Claim/config mismatch")
    transport.require(transport.sha(task / "BUNDLE.tar.xz") == transport.PAYLOAD, "Retained source bundle changed")
    transport.verify_bundle(task / "frozen-audit", payload)
    byte_verified = {"schema": "hepta.temporal-v2.independent-task-retention.v1", "step_index": config["step_index"],
                     "source_sha256": transport.SOURCE, "protocol_sha256": transport.PROTOCOL,
                     "archive_sha256": transport.sha(archive_path), "archive_bytes": archive_path.stat().st_size,
                     "archive_files": len(file_rows), "all_original_members_read_and_verified": True,
                     "envelope_sha256": transport.sha(artifacts / "NDU_RESULT.json"),
                     "scientific_status": "not_yet_verified", "new_model_requests": 0, "new_optimizer_steps": 0}
    transport.write(step_root / "BYTE_RETENTION_VERIFIED.json", byte_verified)
    transport.require(envelope["scientific_success"] is True and envelope["fully_retained_success"] is True, "Original science failed; bytes retained")
    result_path = task / "scientific_result" / config["step"]["receipt"]
    transport.require(transport.sha(result_path) == envelope["scientific_result_sha256"]
                      == transport.sha(artifacts / "SCIENTIFIC_RESULTS.json"), "Scientific receipt bytes differ")
    result = json.loads(result_path.read_bytes())
    transport.verify_result(config["step"], result_path.parent, result, envelope["actual_environment"], config.get("qualified", {}).get("result_sha256"))
    verified = {**byte_verified, "scientific_status": "complete", "scientific_result_sha256": transport.sha(result_path),
                "actual_environment": envelope["actual_environment"], "cloud_scientific_directory": envelope["scientific_directory"]}
    transport.write(step_root / "VERIFIED.json", verified)
    return envelope, verified


def execute_pipeline(root, expected_plan):
    root = Path(root).resolve()
    plan = transport.pinned(root / "FROZEN_PIPELINE.json", expected_plan)
    transport.require(plan["schema"] == PLAN_SCHEMA and plan["source_sha256"] == transport.SOURCE
                      and plan["driver_sha256"] == transport.sha(__file__)
                      and plan["transport_sha256"] == transport.sha(HERE / "cloud_transport_v1.py"), "Reviewed driver/source pin changed")
    compare = dict(plan); compare.pop("pipeline_identity")
    transport.require(transport.identity(compare) == plan["pipeline_identity"], "Pipeline identity changed")
    owner = root / "OWNER_CLAIM"
    try:
        owner.mkdir()
    except FileExistsError:
        print(json.dumps({"status": "existing_pipeline_owner_reconcile_only", "scientific_launch": False}), flush=True)
        return 75
    transport.sync_dir(root)
    transport.write(owner / "CLAIM.json", {"pipeline_sha256": expected_plan, "claim_never_removed": True,
          "no_automatic_retry": True, "normal_CLIs_only": True, "pid": os.getpid(), "time": time.time()})
    payload, library = (root / "BUNDLE.tar.xz").read_bytes(), (root / "cloud_transport_v1.py").read_bytes()
    transport.require(hashlib.sha256(payload).hexdigest() == transport.PAYLOAD
                      and hashlib.sha256(library).hexdigest() == plan["transport_sha256"], "Pinned prepared bytes changed")
    results, envelopes, owned, provision = [], [], None, None
    try:
        for index, step in enumerate(plan["steps"]):
            step_root = root / f"step-{index:03d}"
            step_root.mkdir()
            config = base_config(plan, index)
            if index:
                previous = results[-1]
                config["previous"] = {"envelope_sha256": previous["envelope_sha256"],
                    "result_sha256": previous["scientific_result_sha256"], "archive_sha256": previous["archive_sha256"],
                    "independent_readback_sha256": transport.sha(root / f"step-{index-1:03d}" / "VERIFIED.json")}
                config["expected_environment"] = results[0]["actual_environment"]
            if index == 6:
                config["qualification_blocks"] = [{"envelope_sha256": r["envelope_sha256"]} for r in results]
            if index > 6:
                config["qualified"] = {"envelope_sha256": results[6]["envelope_sha256"], "result_sha256": results[6]["scientific_result_sha256"]}
                if step["start"] == 0:
                    config["ancestor"] = {"envelope_sha256": results[2 + step["ancestor_index"]]["envelope_sha256"]}
                else:
                    p = results[step["predecessor_index"]]
                    config["predecessor"] = {"envelope_sha256": p["envelope_sha256"], "result_sha256": p["scientific_result_sha256"]}
            transport.write(step_root / "CONFIG.json", config)
            entry = step_root / "entry.py"
            entry.write_text(build_entry(config, payload, library))
            code_pin = transport.sha(entry)
            if index == 0:
                args = [COMPUTE, "plan", "--provider", "colab", "--account", ACCOUNT, "--accelerator", "cpu",
                        "--timeout", "600", "--request-id", REQUEST, "--source", str(entry)]
                for name in transport.ARTIFACTS:
                    args += ["--artifact", name]
                planned = call(step_root, "compute-plan", args, 180)
                transport.require(planned.get("ok") is True and planned["result"]["state"] == "PLANNED", "No ready normally authorized cloud account")
                executed = call(step_root, "compute-execute-once", [COMPUTE, "execute", "--request-id", REQUEST], 1200)
                transport.require(executed.get("ok") is True, "Original cloud execution unresolved")
                state = executed["result"]
                transport.require(state["account"] == ACCOUNT and state["account_identity_sha256"] == ACCOUNT_IDENTITY, "Managed account identity changed")
                provision = state["provision_key"]
                owned = {k: state["receipts"]["run"][k] for k in ("endpoint", "kernel_id", "session_id")}
                job_id = state["adapter_job_id"]
                transport.write(root / "OWNED_RUNTIME.json", {"provision_key": provision, "request_id": REQUEST, "account": ACCOUNT,
                      "account_identity_sha256": ACCOUNT_IDENTITY, **owned, "initial_adapter_job_id": job_id,
                      "intermediate_collect_would_release_so_use_normal_run_fetch": True})
            else:
                args = account_prefix(provision) + ["submit", "--key", "456586-temporal-v2-7a3f-step-" + f"{index:03d}",
                        "--code-file", str(entry), "--wall-seconds", "600"]
                for name in transport.ARTIFACTS:
                    args += ["--artifact", name]
                submitted = call(step_root, "submit-once", args, 120)
                transport.require(submitted["state"] == "queued" and submitted["submit_attempts"] == 0
                                  and submitted["code_sha256"] == code_pin, "New fixed logical key is not a pristine queued task")
                job_id = submitted["job_id"]
                call(step_root, "run-once", account_prefix(provision) + ["run", "--job-id", job_id], 900)
            job = call(step_root, "observe-original", account_prefix(provision) + ["status", "--job-id", job_id], 180)
            verify_provider(job, code_pin, owned)
            folder = fetch_all(step_root, provision, job)
            envelope, verified = verify_archive(step_root, config, folder, payload)
            envelopes.append(envelope); results.append(verified)
            transport.write(root / f"PROGRESS-{index:03d}.json", {"complete_tasks": len(results), "of": 47,
                  "latest_step": step, "verified_sha256": transport.sha(step_root / "VERIFIED.json"),
                  "scientific_success": True, "byte_retention_success": True, "same_owned_runtime": owned})
            print(json.dumps({"complete_tasks": len(results), "of": 47, "role": step["role"], "step_index": index,
                              "archive_bytes": verified["archive_bytes"], "scientific_result_sha256": verified["scientific_result_sha256"]}), flush=True)
        transport.require(len(results) == 47 and sum(e["step"]["role"] == "train" for e in envelopes) == 40, "Pipeline incomplete")
        transport.write(root / "COMPLETE.json", {"schema": PLAN_SCHEMA + ".complete", "pipeline_sha256": expected_plan,
              "verified_tasks": results, "counts": plan["exact_counts"], "formal_TEST_requests": 0,
              "all_science_and_bytes_verified_before_release": True})
        released = call(root, "final-normal-collect-and-release", [COMPUTE, "collect", "--request-id", REQUEST], 600)
        transport.write(root / "FINAL_RELEASE_OBSERVATION.json", released)
        return 0
    except BaseException as exc:
        transport.write(root / "FAILED_OR_UNKNOWN.json", {"pipeline_sha256": expected_plan, "complete_tasks": len(results),
              "current_step_index": len(results), "original_provision_key": provision, "original_owned_runtime": owned,
              "exception": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
              "scientific_reexecution_performed": False, "same_source_retry_allowed": False,
              "inspect_original_ID_only": True, "failed_or_unknown_task_not_reassigned": True})
        raise


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare"); p.add_argument("--bundle", required=True); p.add_argument("--protocol", required=True); p.add_argument("--output", required=True)
    p = sub.add_parser("run"); p.add_argument("--root", required=True); p.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        print(json.dumps(prepare(args.bundle, args.protocol, args.output), sort_keys=True))
        return 0
    return execute_pipeline(args.root, args.plan_sha256)


if __name__ == "__main__":
    raise SystemExit(main())
