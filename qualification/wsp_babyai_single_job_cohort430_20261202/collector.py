"""Authenticate one complete fresh-cohort native job before any31+K10 statistic."""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import time
import zipfile

START_WALL, START_CPU = time.monotonic(), time.process_time()
OWNED = False
OUT = None

def require(value, message):
    if not value:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique_object(pairs):
    obj = {}
    for k, v in pairs:
        require(k not in obj, "duplicate JSON key")
        obj[k] = v
    return obj

def parse(raw):
    def bad(v):
        raise ValueError("nonfinite JSON literal: " + v)
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=bad)

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def local_path(root, name):
    require(type(name) is str and name and not Path(name).is_absolute()
            and ".." not in Path(name).parts and "\\" not in name, "relative artifact path")
    path = root / name
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root.resolve()),
            "regular artifact path remains inside closure root")
    return path

def load_pin(root, item):
    require(set(item) == {"path", "bytes", "sha256"}, "exact external artifact pin schema")
    path = local_path(root, item["path"])
    expected = item["bytes"]
    require(type(expected) is int and 0 <= expected <= 134217728, "bounded expected artifact size")
    before = path.stat()
    require(before.st_size == expected, "artifact size before read")
    with path.open("rb") as stream:
        raw = stream.read(expected + 1)
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "artifact changed during read")
    require(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "external artifact pin mismatch")
    return raw

def source_module(name, raw, path):
    spec = importlib.util.spec_from_loader(name, loader=None)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

def dump(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    require(path.read_bytes() == raw, "collector output readback")

def authenticate_native(start, request_raw, status, launch_raw, request_info, launch_info,
                        expected, closure_sha):
    require(expected["native_task_count"] == 1 and expected["cohort_index"] == 2,
            "exact one-native-job separate cohort")
    request, launch = parse(request_raw), parse(launch_raw)
    job = start["job"]
    require(start["reused"] is False, "only the retained first original start response")
    expected_args = list(expected["argv_prefix"]) + ["--closure-sha256", closure_sha]
    require(job["idempotency_key"] == expected["idempotency_key"]
            and job["host"] == expected["host"], "original provider key/host binding")
    job_id = job["id"]
    unit = "hepta-runtime-job-" + job_id
    job_dir = "/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/" + job_id
    require(request["job_id"] == status["job_id"] == job_id
            and request["job_dir"] == job["remote_job_dir"] == job_dir
            and request["unit"] == job["unit"] == unit, "native receipt original job joins")
    require(request["launch_nonce"] == status["launch_nonce"], "native supervisor ownership nonce")
    require(job["request_digest"] == request["request_digest"] == request["request_fingerprint"],
            "native SHA digest; legacy start numeric fingerprint is not compared")
    require(job["executable"] == request["executable"] == expected["executable"]
            and job["args"] == request["args"] == expected_args, "exact frozen command")
    for key in ("cpu_quota_percent", "memory_max_bytes", "timeout_seconds", "env", "execution_mode", "platform"):
        require(request[key] == expected[key], "native requested resource/profile binding: " + key)
    require(request["terminal_publication_protocol"] == 1, "original durable terminal protocol")
    require(launch == {"backend": "systemd", "launcher_pid": None, "unit": unit},
            "original persisted systemd launch, not an invented ACK")
    for raw, info, name in ((request_raw, request_info, "request.json"), (launch_raw, launch_info, "launch.json")):
        require(info["path"] == job_dir + "/" + name and info["size"] == len(raw)
                and info["sha256"] == sha(raw) and type(info["version"]) is str,
                "original native file metadata and exact bytes")
        require(info["metadata"]["link_count"] == 1, "native record regular identity")
    acknowledged = (start.get("launch", {}).get("backend") == "systemd"
                    and start.get("launch", {}).get("ok") is True)
    if acknowledged:
        require(job["launch_state"] == "launched" and start["launch"]["unit"] == unit,
                "consistent original successful ACK")
        mode = "original_ack_confirmed"
    else:
        require(expected["ack_loss_recovery"] == "original_unknown_plus_kernel_launch_and_durable_terminal_v1",
                "ACK recovery not predeclared")
        require(job["launch_state"] == "launch_unknown"
                and job["launch_error"] == "Remote launch outcome unavailable",
                "only an explicitly retained original UNKNOWN is recoverable")
        require(start["launch"] == {"job_id": job_id, "state": "launch_unknown", "outcome": "unknown",
                "status_authoritative": False, "automatic_retry": False, "reconcile_via": "process_status"},
                "original native UNKNOWN schema retained unchanged")
        mode = "original_ack_unknown_execution_evidence_recovered"
    require(status["state"] == "succeeded" and type(status["exit_code"]) is int and status["exit_code"] == 0,
            "native complete exit0")
    for key in ("output_complete", "output_durable", "terminal_publication_confirmed"):
        require(status[key] is True, "native durable terminal publication")
    require(status["timed_out"] is False and status["cancelled"] is False, "no timeout/cancellation substitution")
    require(all(value is False for value in status["log_truncated"].values()), "complete native logs")
    require(all(value is True for value in status["log_synced"].values())
            and all(value is None for value in status["log_errors"].values()), "durable error-free native logs")
    return {"job_id": job_id, "mode": mode, "original_start_preserved": True,
            "request": request, "launch": launch, "request_raw": request_raw, "launch_raw": launch_raw,
            "request_info": request_info, "launch_info": launch_info}

def authenticate_kernel_chain(members, native, expected, kernel):
    paths = ["KERNEL_BEFORE.json"]
    phases = ["driver_before_science"]
    for index in range(16):
        for name, phase in (("BEFORE", "worker_before_worlds"), ("AFTER", "worker_after_worlds")):
            paths.append("segments/segment%02d/output/KERNEL_%s.json" % (index, name))
            phases.append(phase)
    paths.append("KERNEL_AFTER.json")
    phases.append("driver_after_science")
    snapshots = [parse(members[name]) for name in paths]
    require(len(snapshots) == 34, "exact full-cohort kernel snapshot count")
    for position, (snapshot, phase) in enumerate(zip(snapshots, phases)):
        require(snapshot["schema"] == "hepta.babyai.final.kernel_binding.v1" and snapshot["phase"] == phase,
                "fixed actual-kernel snapshot phase")
        require(snapshot["captured_before_first_model_or_world"] is (phase in ("driver_before_science", "worker_before_worlds"))
                and snapshot["no_job_start_or_limit_mutation_by_capture"] is True,
                "pre/post kernel evidence scope")
        cg_path, job_id, unit = kernel.membership(snapshot["proc_cgroup_text"].encode())
        require(job_id == native["job_id"] and unit == native["request"]["unit"]
                and snapshot["cgroup_path"] == cg_path and snapshot["job_id"] == job_id and snapshot["unit"] == unit,
                "actual process cgroup and original request/launch unit")
        quota = kernel.cpu_quota(snapshot["cpu_max_text"].encode())
        require(quota == snapshot["cpu_quota"]
                and quota["quota_microseconds"] * 100 == expected["cpu_quota_percent"] * quota["period_microseconds"],
                "actual finite CPU cgroup maximum")
        require(snapshot["memory_max_text"].strip().isdigit()
                and int(snapshot["memory_max_text"]) == snapshot["memory_max_bytes"] == expected["memory_max_bytes"],
                "actual finite memory cgroup maximum")
        require(snapshot["mount"] == {"mount_root": "/", "mount_point": "/sys/fs/cgroup", "filesystem": "cgroup2"},
                "pinned unified host cgroup mount")
        require(snapshot["request"] == native["request"] and snapshot["launch"] == native["launch"]
                and snapshot["request_raw_utf8"].encode() == native["request_raw"]
                and snapshot["launch_raw_utf8"].encode() == native["launch_raw"],
                "exact original native records inside actual process")
        require(snapshot["request_digest"] == native["request"]["request_digest"]
                and snapshot["launch_nonce"] == native["request"]["launch_nonce"], "actual-process supervisor identity")
        for kind in ("request", "launch"):
            raw, info = native[kind + "_raw"], native[kind + "_info"]
            meta = snapshot[kind + "_metadata"]
            require(snapshot[kind + "_pin"] == pin(raw) and meta["path"] == info["path"]
                    and meta["bytes"] == info["size"] and meta["sha256"] == info["sha256"],
                    "native snapshot file content identity")
            version = "%s:%s:%s:%s:%s" % (meta["device"], meta["inode"], meta["bytes"], meta["mtime_ns"], meta["ctime_ns"])
            require(version == info["version"] and meta["mode"] == info["mode"]
                    and meta["uid"] == info["metadata"]["uid"] and meta["gid"] == info["metadata"]["gid"],
                    "official native file version/metadata matches retained original snapshot")
        require(type(snapshot["pid"]) is int and snapshot["pid"] > 0
                and type(snapshot["ppid"]) is int and snapshot["ppid"] > 0, "actual process IDs")
        if position:
            kernel.same_binding(snapshots[position - 1], snapshot)
    require(snapshots[0]["pid"] == snapshots[-1]["pid"], "one original whole-cohort driver process")
    receipt = parse(members["H_RECEIPT.json"])
    children = receipt["children"]
    require([r["name"] for r in children] == ["RUNTIME_INVENTORY"]
            + ["SCIENCE_%02d" % i for i in range(16)] + ["RUNTIME_INVENTORY_AFTER"],
            "one preinventory,16 sequential scientific workers,one postinventory")
    require(all(r["requested"] is True and r["returned"] is True and r["returncode"] == 0
                and r.get("termination_unresolved", False) is False for r in children),
            "all original children completed; no unresolved process group")
    worker_pids = []
    for index in range(16):
        before, after = snapshots[1 + 2*index:3 + 2*index]
        require(before["pid"] == after["pid"] == children[index + 1]["pid"]
                and before["ppid"] == after["ppid"] == snapshots[0]["pid"],
                "each scientific segment is an authenticated direct child")
        worker_pids.append(before["pid"])
    require(len(set(worker_pids)) == 16, "sixteen distinct isolated scientific child processes")
    require(members["NATIVE_REQUEST.json"] == native["request_raw"]
            and members["NATIVE_LAUNCH.json"] == native["launch_raw"], "original native record archive join")
    return {"job_id": native["job_id"], "evidence_mode": native["mode"], "actual_kernel_snapshots": 34,
            "native_task_count": 1, "sequential_scientific_children": 16,
            "worker_pids": worker_pids, "original_ack_not_rewritten": True, "automatic_replay": False}

def authenticate_archive(raw, external_pack, archive_pin, limits):
    require(pin(raw) == archive_pin, "final archive pin")
    require(external_pack["archive"] == archive_pin and external_pack["complete_member_readback"] is True
            and external_pack["posthoc_RSS_acceptance"] is True, "external pack acceptance")
    require(external_pack["science_status"] == "fresh_cohort_complete", "chunk package science status")
    require(len(raw) <= limits["archive_bytes"], "archive cap")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        require(limits["members"] == 2048 and len(infos) <= 2048, "archive member count cap before CRC")
        require(sum(i.file_size for i in infos) <= limits["uncompressed_bytes"], "uncompressed cap before CRC")
        names = [i.filename for i in infos]
        require(len(names) == len(set(names)), "archive member uniqueness")
        require(z.testzip() is None, "archive CRC")
        for name in names:
            require(not Path(name).is_absolute() and ".." not in Path(name).parts and "\\" not in name,
                    "archive path escape")
        manifest = parse(z.read("MANIFEST.json"))
        require(manifest["schema"] == "hepta-artifact-manifest-v1", "manifest schema")
        rows = manifest["files"]
        require(type(rows) is list and len({r["path"] for r in rows}) == len(rows), "manifest member uniqueness")
        require(set(names) == {r["path"] for r in rows} | {"MANIFEST.json"}, "complete manifest member set")
        members = {}
        for row in rows:
            require(set(row) == {"path", "bytes", "sha256"}, "manifest pin schema")
            b = z.read(row["path"])
            require(pin(b) == {k: row[k] for k in ("bytes", "sha256")}, "manifest member pin")
            members[row["path"]] = b
    require(external_pack["members"] == len(names), "pack member count")
    return members

def runtime_matches(actual, expected, native_raw):
    for key, value in expected["required_fields"].items():
        require(actual[key] == value, "actual final runtime field differs from qualified profile: " + key)
    require(actual["native_files"] == expected["native_files"], "actual native core identities")
    wanted = {k: expected["all_native_files_manifest"][k] for k in ("bytes", "sha256")}
    require(pin(native_raw) == wanted and actual["all_native_files_manifest"] == wanted, "all135 native identities")

def authenticate_whole_source(members, closure, closure_sha, source_files, expected_runtime):
    require(members["FINAL_CLOSURE.json"] == closure["_raw"], "same complete fresh-cohort closure")
    for name in closure["archived_source_names"]:
        require(members["FROZEN_SOURCE/" + name] == source_files[name],
                "actual captured shared source differs from closure: " + name)
    stable = parse(members["SOURCE_STABILITY.json"])
    require(stable["all_source_files_unchanged"] is True and stable["source_errors"] == [],
            "execution source changed")
    for directory in ("runtime", "runtime_after"):
        runtime_matches(parse(members[directory + "/RUNTIME_IDENTITY.json"]), expected_runtime,
                        members[directory + "/NATIVE_FILES.json"])
    pre = parse(members["PRE_MODEL_SEAL.json"])
    require(pre["closure_sha256"] == closure_sha and pre["cohort_index"] == 2
            and pre["seeds"] == list(range(4300000, 4301024)) and pre["segment_indices"] == list(range(16)),
            "entire new cohort sealed before the first new world")
    require(pre["profile"] == closure["fixed_profile"] and pre["new_final_worlds_before_seal"] == 0
            and pre["new_model_forwards_before_seal"] == pre["new_training_steps"] == 0,
            "full policy/source scope before models")
    require(pre["runtime_identity_sha256"] == sha(members["runtime/RUNTIME_IDENTITY.json"])
            and pre["input_manifest_sha256"] == closure["input_manifest_sha256"]
            and pre["original_kernel_binding_sha256"] == sha(members["KERNEL_BEFORE.json"]),
            "whole-cohort runtime/kernel/qualified-input seal")
    receipt = parse(members["H_RECEIPT.json"])
    outcome = receipt["outcome"]
    require(receipt["schema"] == "hepta.babyai.fresh_cohort.h_receipt.v1"
            and receipt["closure_sha256"] == closure_sha and receipt["cohort_index"] == 2
            and outcome["status"] == "fresh_cohort_complete" and receipt["error"] is None
            and receipt["science_exit_code"] == 0 and receipt["automatic_replay"] is False,
            "one complete original native scientific attempt")
    require(outcome["all16_segments_complete"] is True and outcome["all15_complete"] is True
            and outcome["actual_final_episode_instances"] == 22528 and outcome["model_constructors"] == 96,
            "complete whole-cohort scientific work")
    progress = parse(members["SEGMENT_PROGRESS.json"])
    require(progress["cohort_index"] == 2 and progress["completed"] == 16
            and progress["new_training_steps"] == 0
            and progress["segments"] == receipt["segments"] and len(progress["segments"]) == 16,
            "complete retained original segment ledger")
    for index, row in enumerate(progress["segments"]):
        path = "segments/segment%02d/" % index
        complete = parse(members[path + "COMPLETE.json"])
        intent = parse(members[path + "INTENT.json"])
        require(row == complete and row["chunk_index"] == index and row["requested"] is True
                and row["complete"] is True and row["child_name"] == "SCIENCE_%02d" % index,
                "fixed original completed segment order")
        require(row["result_pin"] == pin(members[path + "output/RESULT.json"])
                == outcome["segment_results"][index], "scientific segment pin")
        require(intent["chunk_index"] == index and intent["closure_sha256"] == closure_sha
                and intent["previous_complete_segment_indices"] == list(range(index))
                and intent["source_captured_once"] is True, "sequential segment dependency journal")
        require(row["child_pid"] == receipt["children"][index + 1]["pid"], "segment/native child join")
    return pre

def authenticate_chunk(members, index, closure, closure_sha, source_files, endpoint_data, expected_runtime):
    del source_files, expected_runtime
    seeds = list(range(4300000 + index*64, 4300000 + (index+1)*64))
    expected_profile = closure["fixed_profile"]
    shared_pre = parse(members["PRE_MODEL_SEAL.json"])
    prefix = "segments/segment%02d/output/" % index
    worker_pre = parse(members[prefix + "PRE_MODEL_SEAL.json"])
    require(worker_pre["closure_sha256"] == closure_sha and worker_pre["chunk_index"] == index
            and worker_pre["seeds"] == seeds and worker_pre["profile"] == expected_profile
            and worker_pre["new_final_worlds_before_seal"] == worker_pre["new_training_steps"] == 0
            and worker_pre["native_files_verified_in_actual_process"] == 135
            and worker_pre["kernel_binding_sha256"] == sha(members[prefix + "KERNEL_BEFORE.json"])
            and worker_pre["runtime_identity_sha256"] == shared_pre["runtime_identity_sha256"]
            and worker_pre["input_manifest_sha256"] == closure["input_manifest_sha256"],
            "each isolated scientific process sealed before its own first world")
    result = parse(members[prefix + "RESULT.json"])
    require(result["status"] == "complete" and result["chunk_index"] == index
            and result["closure_sha256"] == closure_sha and result["seeds"] == seeds,
            "scientific segment source/seed identity")
    require(result["profile"] == expected_profile and result["new_training_steps"] == 0, "no refit or profile changes")
    require(result["all_15_labels_complete"] is True
            and result["actual_final_episode_instances"] == 1408 and result["final_seed_mission_slots"] == 128
            and result["progress"]["episodes_requested"] == result["progress"]["episodes_completed"] == 1408
            and result["progress"]["models_constructed"] == 6, "all15 complete with exact segment work")
    records = {}
    for endpoint in endpoint_data["endpoints"]:
        label = endpoint["label"]
        if label in endpoint_data["expected_identity_aliases"]:
            continue
        raw = members[prefix + label + "/EPISODES.jsonl"]
        require(raw.endswith(b"\n"), "complete JSONL terminal record")
        rows = [parse(line) for line in raw.splitlines()]
        require(len(rows) == 128, "exact old64+new64 per unique endpoint")
        saved = parse(members[prefix + label + "/RESULT.json"])
        require(saved == result["endpoints"][label], "endpoint result archive join")
        require(parse(members[prefix + label + "/FINAL_COUNTERS.json"]) == saved["counts"],
                "final counters retained")
        records[label] = rows
    result["records"] = records
    return result

def main():
    global OUT, OWNED
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--closure-sha256", required=True)
    parser.add_argument("--collection-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    raw = local_path(root, "FRESH_COHORT430_CLOSURE.json").read_bytes()
    require(sha(raw) == args.closure_sha256, "caller-pinned final closure")
    closure = parse(raw)
    require(closure["schema"] == "hepta.babyai.fresh_cohort.execution_closure.v1"
            and closure["execution_authorized"] is True and closure["backend"] == "H_CPU_FIXED",
            "final scope not authorized")
    require(closure["no_backend_switch_after_first_world"] is True and closure["new_training_steps"] == 0,
            "no adaptive backend or learning")
    require(closure["activation"]["original_inference_retired"] is True
            and closure["activation"]["new_cohort_only_formal_inference"] is True
            and closure["activation"]["old_remaining_waves_permanently_undispatched"] == list(range(8, 16)),
            "formal inference belongs only to this complete separate cohort")
    files = {name: load_pin(root, item) for name, item in closure["pinned_files"].items()}
    require(files["collector.py"] == Path(__file__).read_bytes(), "exact executed collector source")
    expected_core_sha = closure["authenticated_records_source_sha256"]
    require(sha(files["authenticated_records.py"]) == expected_core_sha, "record-auth source")
    core = source_module("frozen_authenticated_records", files["authenticated_records.py"], root/"authenticated_records.py")
    core.pinned(files["exact_statistics.py"], core.STATISTICS_SHA256)
    core.pinned(files["rowwise_engine.py"], core.ENGINE_SHA256)
    design, endpoints, selection, six = core.fixed_bindings(files["FINAL_DESIGN.json"], files["ENDPOINTS.json"],
            files["SIX_SELECTION_LINEAGE.json"], files["SIX_FAMILY_COMPLETE.json"])
    require(closure["final_design_sha256"] == core.DESIGN_SHA256, "approved31-pair/K10 family SHA")
    qualified_manifest = parse(files["INPUT_MANIFEST.json"])
    require(sha(files["INPUT_MANIFEST.json"]) == closure["input_manifest_sha256"], "qualified input manifest SHA")
    require(qualified_manifest["files"]["official/weightcode/models/e14_policy.py"]["sha256"] == core.POLICY_SOURCE_SHA256,
            "exact sequential module architecture used by count reconstruction")
    qualification = parse(files["QUALIFICATION_RESULT.json"])
    qualification_pre = parse(files["QUALIFICATION_PRE_MODEL_SEAL.json"])
    require(qualification_pre["runtime_identity_sha256"] == qualification["runtime_identity_sha256"],
            "qualification runtime join")
    require(qualification["status"] == "complete" and qualification["all_15_labels_qualified"] is True,
            "qualification not complete")
    require(closure["qualification_result_sha256"] == sha(files["QUALIFICATION_RESULT.json"]), "qualified-source closure")
    require(closure["qualification_native_job_id"] == parse(files["QUALIFICATION_NATIVE_STATUS.json"])["job_id"],
            "qualification original native job")
    qs = parse(files["QUALIFICATION_NATIVE_STATUS.json"])
    require(qs["state"] == "succeeded" and qs["exit_code"] == 0 and qs["output_complete"] is True
            and qs["output_durable"] is True and qs["terminal_publication_confirmed"] is True,
            "qualification native terminal chain")
    require(closure["fixed_profile"]["qualification_endpoint_identities"] == qualification_pre["endpoint_identities"],
            "full original qualified policy identities")
    require(closure["fixed_profile"]["runtime_contract_sha256"] == sha(files["EXPECTED_RUNTIME.json"]),
            "actual fixed H profile")
    require(closure["fixed_profile"]["engine_sha256"] == core.ENGINE_SHA256
            and closure["fixed_profile"]["forward_sha256"] == sha(files["forward.py"]),
            "exact function/finite guard sources")
    require(closure["fixed_profile"]["endpoint_declarations_sha256"] == core.ENDPOINTS_SHA256, "endpoint declarations")
    for item in endpoints["weights"].values():
        require(pin(files[item["path"]]) == {k: item[k] for k in ("bytes", "sha256")},
                "final weights differ from qualified frozen weights")
    # The profile component is a stable contract identity. Per-process inventory CPU/wall
    # measurements remain separately authenticated and are never confused with model identity.
    computed_identities = {}
    for endpoint in endpoints["endpoints"]:
        identity = {"canonical_weights": endpoints["weights"][endpoint["weight"]]["canonical_sha256"],
                    "backend": endpoint["backend"], "rule": endpoint.get("rule"),
                    "epsilon": 1e-5 if endpoint["backend"].startswith("torch") else None,
                    "engine_sha256": core.ENGINE_SHA256, "forward_sha256": sha(files["forward.py"]),
                    "runtime_contract_sha256": sha(files["EXPECTED_RUNTIME.json"]), "batch_size": 1}
        computed_identities[endpoint["label"]] = {"identity": identity, "sha256": sha(core.canonical(identity))}
    require(computed_identities == closure["fixed_profile"]["endpoint_identities"], "recomputed full15 identities")
    require(sha(files["SEEDS.json"]) == design["seed_contract"]["seed_file_sha256"]
            and parse(files["SEEDS.json"]) == list(range(4300000, 4301024)), "exact complete seed array")
    collection_raw = local_path(root, "FRESH_COHORT430_COLLECTION_SEAL.json").read_bytes()
    require(sha(collection_raw) == args.collection_sha256, "caller-pinned complete original native collection")
    collection = parse(collection_raw)
    require(collection["schema"] == "hepta.babyai.fresh_cohort.collection.v1"
            and collection["closure_sha256"] == args.closure_sha256
            and collection["original_native_terminal"] is True
            and collection["all16_segments_complete"] is True
            and collection["native_task_count"] == 1, "complete original one-job scope")
    OUT = Path(args.output).resolve()
    OUT.mkdir()
    OWNED = True
    expected_runtime = parse(files["EXPECTED_RUNTIME.json"])
    kernel = source_module("frozen_kernel_auth", files["kernel_binding.py"], root/"kernel_binding.py")
    closure["_raw"] = raw
    item = collection["native"]
    start = parse(load_pin(root, item["native_start"]))
    request_raw = load_pin(root, item["native_request"])
    status = parse(load_pin(root, item["native_status"]))
    launch_raw = load_pin(root, item["native_launch"])
    request_info = parse(load_pin(root, item["native_request_file_info"]))
    launch_info = parse(load_pin(root, item["native_launch_file_info"]))
    native = authenticate_native(start, request_raw, status, launch_raw, request_info, launch_info,
                                 closure["native_execution"], args.closure_sha256)
    packed = parse(load_pin(root, item["pack_receipt"]))
    stdout, stderr = load_pin(root, item["native_stdout"]), load_pin(root, item["native_stderr"])
    for name, raw_log in (("stdout", stdout), ("stderr", stderr)):
        require(status["log_bytes"][name]["stored"] == status["log_bytes"][name]["seen"] == len(raw_log),
                "complete original native log extent")
    require(parse(stdout.strip()) == packed, "original native stdout contains exact pack receipt")
    archive_raw = load_pin(root, item["archive"])
    members = authenticate_archive(archive_raw, packed, {k:item["archive"][k] for k in ("bytes", "sha256")},
                                   closure["artifact_limits"])
    kernel_chain = authenticate_kernel_chain(members, native, closure["native_execution"], kernel)
    authenticate_whole_source(members, closure, args.closure_sha256, files, expected_runtime)
    chunks = [authenticate_chunk(members, index, closure, args.closure_sha256,
                                files, endpoints, expected_runtime) for index in range(16)]
    vectors, audit, design = core.collect_complete_chunks(chunks, files["FINAL_DESIGN.json"], files["ENDPOINTS.json"],
            files["SIX_SELECTION_LINEAGE.json"], files["SIX_FAMILY_COMPLETE.json"],
            qualification, closure["fixed_profile"], args.closure_sha256)
    # No inferential p-value or retention declaration exists before every preceding gate passes.
    stats = source_module("frozen_exact_statistics", files["exact_statistics.py"], root/"exact_statistics.py")
    result = stats.compute_complete_vectors(vectors, design)
    dump(OUT/"AUTHENTICATION_AUDIT.json", {"status": "passed", "closure_sha256": args.closure_sha256,
        "collection_sha256": args.collection_sha256, "native_job_ids": [native["job_id"]], "native_kernel_chain": kernel_chain,
        "native_task_count": 1, "cohort_index": 2, "old_trial_inference_retired": True, **audit,
        "new_model_forwards": 0, "new_optimizer_steps": 0, "new_worlds": 0})
    dump(OUT/"FINAL_EXACT_STATISTICS.json", stats.json_safe(result))
    dump(OUT/"COLLECTOR_RECEIPT.json", {"status": "complete", "CPU_seconds": time.process_time()-START_CPU,
        "wall_seconds": time.monotonic()-START_WALL, "no_partial_hypothesis_family": True,
        "new_model_forwards": 0, "new_optimizer_steps": 0, "new_worlds": 0,
        "source_sha256": sha(Path(__file__).read_bytes()), "closure_sha256": args.closure_sha256,
        "collection_sha256": args.collection_sha256})
    print(json.dumps({"status": "complete", "native_tasks": 1, "segments": 16, "cohort_index": 2, "endpoints": 15, "K": 10, "M": 31}), flush=True)

if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if OWNED:
            dump(OUT/"FAILURE.json", {"status": "COLLECTOR_REJECTED", "exception_type": type(exc).__name__,
                "message": str(exc), "CPU_seconds": time.process_time()-START_CPU,
                "wall_seconds": time.monotonic()-START_WALL, "statistics_file_present": (OUT/"FINAL_EXACT_STATISTICS.json").is_file(),
                "complete_publication_requires_collector_receipt": True,
                "no_model_work": True})
        raise
