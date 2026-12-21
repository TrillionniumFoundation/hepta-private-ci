"""Construct fixed metadata requests; never invoke H, systemd, a model or a solver."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

PACKAGE_DELIVERY = ("DELIVERY.json", 7482, "c1b5ab57980a335fcd3641080980795cac489252cb13571a979545322f23986c")
INPUT_SHA = "8e995562ce6242c7eddbe71d9f11acd8190c1292cff5a73887d2ef01fef904ea"
PROCESS_SHA = "3bae200dad18401901ed92c93c29393525feedbdee3fddf7bbb81c84d9a36af9"
STAGE_SHA = "88fc9dd8bf3d6498a8693bd2c682a0e9ef51c10147d2216beec5433e77d153a9"
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-signed-kappa-restoration-v1"
OLD_SOURCE = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-l2-restoration-v1/source"
CAP = 1 << 20


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def read(path, expected_sha, expected_bytes=None):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path and path.is_file(), "literal regular metadata file")
    raw = path.read_bytes()
    need(len(raw) <= CAP and sha(raw) == expected_sha, "complete metadata SHA256 and size cap")
    need(expected_bytes is None or len(raw) == expected_bytes, "complete expected metadata byte count")
    return raw


def package(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve() == root and root.is_dir(), "literal complete frozen package")
    name, size, digest = PACKAGE_DELIVERY
    delivery = json.loads(read(root / name, digest, size))
    need(delivery["payload_count"] == 22 and delivery["payload_bytes"] == 434472
         and delivery["independent_peer"]["delivery_git_blob"] == "ccadf8407dcc52acfda4abc304d5f4e7302221a5",
         "normal immutable scientific package and completed static peer")
    files, pins = {}, {}
    for item in delivery["payloads"]:
        name = item["name"]
        need(type(name) is str and PurePosixPath(name).name == name and name not in files, "unique flat payload")
        raw = read(root / name, item["sha256"], item["bytes"])
        need(git(raw) == item["git_blob"], "complete immutable Git blob identity")
        files[name], pins[name] = raw, item
    need(len(files) == 22 and sum(map(len, files.values())) == 434472, "all payloads received")
    spec, process = json.loads(files["INPUT.json"]), json.loads(files["PROCESS.json"])
    need(sha(files["INPUT.json"]) == INPUT_SHA and sha(files["PROCESS.json"]) == PROCESS_SHA
         and spec["task_root"] == process["task_root"] == TASK, "fixed INPUT/PROCESS identity")
    need(process["driver"] == spec["sources"]["run_signed_kappa_restoration.py"]
         and process["input"]["sha256"] == INPUT_SHA, "exact source and command contract")
    stage_raw = read(Path(__file__).resolve().with_name("stage_only.py"), STAGE_SHA, 8107)
    return files, pins, spec, process, stage_raw


def stage_request(files, pins, spec, process, stage_raw):
    def embedded(name, path):
        return {"path": path, "bytes": pins[name]["bytes"], "sha256": pins[name]["sha256"],
                "git_blob": pins[name]["git_blob"], "content": files[name].decode("utf-8")}
    rows = [embedded(name, spec["sources"][name]["path"])
            for name in ("signed_kappa_restoration.py", "run_signed_kappa_restoration.py")]
    rows.extend((embedded("INPUT.json", TASK + "/INPUT.json"),
                 embedded("PROCESS.json", TASK + "/PROCESS.json"),
                 embedded("NATIVE_REUSE_BINDING.json", spec["native_reuse_binding"]["path"])))
    cloud = {"schema": "signed-kappa-cloud-contract-decision.v1",
        "source": "ROOT normal protocol observations and explicit fallback instruction; no provider query by generator",
        "protocol_sha256": "c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae",
        "private_process": {"wall_seconds": 60, "cpu_soft_seconds": 45, "cpu_hard_seconds": 46,
                            "file_bytes": 4194304, "total_input_bytes": 8388608, "cgroup_enforced": False},
        "task_contract": {"work_cpu_seconds": 180, "publication_wall_seconds": 250,
                          "memory_cgroup_bytes": 1073741824, "native_gradient_bytes": 158807616,
                          "direction_file_bytes": 6616984},
        "selection": "authorized desktop fallback subject to final frozen source/input/process review",
        "scientific_dispatches_by_generator": 0, "prior_unknown_jobs_replayed": False,
        "quality_diagnostic_provider_outcome_not_used_for_this_science_gate": True}
    stage = {"schema": "root-phase1-signed-kappa-minimal-source-stage-v1",
        "task_root": TASK, "unit": process["unit"], "input_pin": process["input"],
        "process_pin": {"path": TASK + "/PROCESS.json", **{k: pins["PROCESS.json"][k]
                        for k in ("bytes", "sha256", "git_blob")}},
        "rows": rows, "old_source_root": OLD_SOURCE, "cloud_protocol_decision": cloud}
    stdin = encode(stage)
    need(len(stdin) <= CAP and len(rows) == 5, "five whole embedded files inside observed stdin cap")
    request = {"host": "desktop", "executable": "/usr/bin/python3",
        "args": ["-I", "-B", "-c", stage_raw.decode("utf-8")], "stdin": stdin.decode("utf-8"),
        "cwd": "/home/qian-qi/HeptaRuntimeTasks",
        "idempotency_key": "ndu-full-theta-phase1-signed-kappa-restoration-stage-v1",
        "timeout_seconds": 120, "cpu_quota_percent": 100, "memory_max_bytes": 536870912, "nice": 15}
    need(len(encode(request)) <= CAP, "whole request metadata within cap")
    return stage, request, stdin


def expected_staged(spec, pins):
    rows = list(spec["sources"].values())
    rows += [{"path": TASK + "/INPUT.json", **{k: pins["INPUT.json"][k] for k in ("bytes", "sha256", "git_blob")}},
             {"path": TASK + "/PROCESS.json", **{k: pins["PROCESS.json"][k] for k in ("bytes", "sha256", "git_blob")}},
             spec["native_reuse_binding"]]
    need(len(rows) == 15 and len({row["path"] for row in rows}) == 15, "fifteen exclusive staged files")
    return {row["path"]: {k: row[k] for k in ("path", "bytes", "sha256", "git_blob")} for row in rows}


def accept_stage(args, spec, process, pins, stdin):
    for key in ("stage_receipt", "stage_receipt_sha256", "stage_status", "stage_status_sha256",
                "stage_stdout", "stage_stdout_sha256"):
        need(getattr(args, key), "launch metadata requires complete actual " + key)
    receipt_raw = read(args.stage_receipt, args.stage_receipt_sha256)
    status_raw = read(args.stage_status, args.stage_status_sha256)
    stdout_raw = read(args.stage_stdout, args.stage_stdout_sha256)
    record, wrapper, stdout = json.loads(receipt_raw), json.loads(status_raw), json.loads(stdout_raw)
    need(wrapper.get("isError") is False and wrapper.get("structuredContent") is None
         and type(wrapper.get("content")) is list and len(wrapper["content"]) == 1
         and wrapper["content"][0]["type"] == "text", "observed complete H terminal wrapper")
    terminal = json.loads(wrapper["content"][0]["text"])
    need(terminal["state"] == "succeeded" and terminal["exit_code"] == 0
         and terminal["output_complete"] is True and terminal["output_durable"] is True
         and terminal["terminal_publication_confirmed"] is True
         and terminal["automatic_retry"] is False and terminal["timed_out"] is False
         and terminal["cancelled"] is False and terminal["audit_recorded"] is True
         and type(terminal["job_id"]) is str and terminal["job_id"], "actual unique normal terminal")
    for stream in ("stdout", "stderr"):
        need(terminal["log_errors"][stream] is None and terminal["log_synced"][stream] is True
             and terminal["log_truncated"][stream] is False, "complete durable stage logs")
    need(terminal["log_bytes"]["stdout"]["seen"] == terminal["log_bytes"]["stdout"]["stored"] == len(stdout_raw)
         and terminal["log_bytes"]["stderr"]["seen"] == terminal["log_bytes"]["stderr"]["stored"] == 0,
         "complete normal stage stdout and empty stderr")
    need(stdout["normal"] is True and stdout["scientific_execution"] is False
         and stdout["stage_receipt"] == TASK + "/ROOT_STAGE.json"
         and stdout["bytes"] == len(receipt_raw) and stdout["sha256"] == sha(receipt_raw)
         and stdout["staged_files"] == 15 and stdout["native_files"] == 48,
         "normal stdout binds the entire actual stage receipt")
    need(record["schema"] == "root-phase1-signed-kappa-source-stage-receipt-v1"
         and record["normal"] is True and record["scientific_execution"] is False
         and record["root"] == TASK and record["stage_input_sha256"] == sha(stdin)
         and record["input_sha256"] == INPUT_SHA and record["process_sha256"] == PROCESS_SHA
         and record["actual_one_created"] is False and record["originals_modified"] is False
         and record["checks"] == stdout["checks"], "same prepared inputs and exclusive staging")
    actual = {row["path"]: row for row in record["staged_files"]}
    need(len(actual) == len(record["staged_files"]) == 15 and actual == expected_staged(spec, pins),
         "all complete source/input/process/binding pins match")
    need(record["bank_model_input_closure_verified"] == 145
         and record["bank_physical_inventory_claimed_complete"] is False
         and record["native_gradient_files_full_hash_verified"] == 48
         and record["native_stage_read_bytes"] == 158807616, "full original host input closure")
    prefix = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-restoration-v1/actual_one/gradients/"
    native = [row for row in record["full_read_pins"] if row["path"].startswith(prefix)]
    need(len(native) == 48 and {row["path"] for row in native}
         == {prefix + str(i).zfill(2) + ".f32le" for i in range(48)}
         and all(row["bytes"] == 3308492 for row in native), "all original native bytes hashed once at stage")
    unit = record["unit_before"]
    properties = dict(line.split("=", 1) for line in unit["stdout"].splitlines() if "=" in line)
    need(unit["exit_code"] in (0, 4) and properties.get("LoadState") == "not-found"
         and properties.get("MainPID") == "0" and properties.get("Id") == process["unit"],
         "original science unit absent before exclusive stage")
    return {"stage_job_id": terminal["job_id"], "normal_stage_only": True,
            "stage_receipt": {"bytes": len(receipt_raw), "sha256": sha(receipt_raw)},
            "stage_status": {"bytes": len(status_raw), "sha256": sha(status_raw)},
            "stage_stdout": {"bytes": len(stdout_raw), "sha256": sha(stdout_raw)},
            "all15_staged_pins_equal": True, "new_science_dispatched_by_generator": False}


def launch_request(process):
    command = process["scientific_command"]
    driver = process["driver"]
    args = ["--user", "--no-ask-password", "--unit=" + process["unit"],
            "--wait", "--pipe", "--service-type=exec",
            "--description=hepta-full-theta-phase1-signed-kappa-restoration:" + driver["sha256"] + ":" + INPUT_SHA,
            "--working-directory=" + TASK]
    args += ["--property=" + value for value in process["systemd_properties"]]
    args += ["--property=UnsetEnvironment=" + " ".join(process["unset_environment"]),
             "--setenv=TMPDIR=" + TASK + "/tmp",
             "--setenv=PATH=" + str(PurePosixPath(command["executable"]).parent) + ":/usr/bin:/bin",
             "--setenv=PYTHONNOUSERSITE=1", "--setenv=PYTHONDONTWRITEBYTECODE=1",
             command["executable"]] + command["args"]
    need(command["cwd"] == TASK and command["stdin"] == "" and command["args"][-1] == INPUT_SHA,
         "original exact isolated scientific command")
    return {"host": "desktop", "executable": "/usr/bin/systemd-run", "args": args, "cwd": TASK,
            "env": {"XDG_RUNTIME_DIR": "/run/user/1000", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"},
            "stdin": "", "idempotency_key": process["idempotency_key"], "cpu_quota_percent": 100,
            "memory_max_bytes": 134217728, "nice": 15, "timeout_seconds": 300}


def write_files(output, files):
    output = Path(output)
    need(output.is_absolute() and output.resolve() == output and output.parent.is_dir()
         and not output.exists(), "fresh metadata output directory only")
    output.mkdir(mode=0o700)
    result = []
    for name, raw in files:
        need(PurePosixPath(name).name == name and len(raw) <= CAP, "flat bounded metadata output")
        with (output / name).open("xb") as handle:
            handle.write(raw)
        need((output / name).read_bytes() == raw, "complete metadata output postimage")
        result.append({"name": name, "bytes": len(raw), "sha256": sha(raw), "git_blob": git(raw)})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("stage", "launch"), required=True)
    parser.add_argument("--package-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    for name in ("stage-receipt", "stage-receipt-sha256", "stage-status", "stage-status-sha256",
                 "stage-stdout", "stage-stdout-sha256"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    files, pins, spec, process, stage_raw = package(args.package_dir)
    stage, request, stdin = stage_request(files, pins, spec, process, stage_raw)
    if args.mode == "stage":
        need(not any(getattr(args, name) for name in
                     ("stage_receipt", "stage_receipt_sha256", "stage_status", "stage_status_sha256",
                      "stage_stdout", "stage_stdout_sha256")), "no fabricated actual receipt in preparation")
        payloads = [("ROOT_STAGE_INPUT.json", stdin), ("ROOT_STAGE_REQUEST.json", encode(request))]
        summary = {"schema": "signed-kappa-stage-request-preparation.v1", "metadata_only": True,
            "stage_not_executed": True, "science_not_executed": True, "ROOT_is_only_dispatcher": True,
            "scientific_package_delivery": PACKAGE_DELIVERY[2], "stage_source_sha256": STAGE_SHA,
            "staged_files_planned": 15, "embedded_whole_files": 5,
            "old_sources_read_in_place_and_copied": 10, "original_native48_read_only": True}
        payloads.append(("PREPARATION.json", encode(summary)))
    else:
        admission = accept_stage(args, spec, process, pins, stdin)
        payloads = [("ROOT_SCIENCE_REQUEST.json", encode(launch_request(process))),
                    ("LAUNCH_ADMISSION.json", encode({"schema": "signed-kappa-launch-request-admission.v1",
                        **admission, "metadata_only": True, "ROOT_is_only_dispatcher": True,
                        "no_execution_or_retry_function_exists": True,
                        "science_cgroup_memory_bytes": 1073741824,
                        "carrier_systemd_client_memory_bytes": 134217728}))]
    result = write_files(args.output_dir, payloads)
    print(json.dumps({"normal_metadata_generation": True, "mode": args.mode, "outputs": result,
                      "H_calls": 0, "science_calls": 0, "source_import_calls": 0}))


if __name__ == "__main__":
    main()
