"""Saved prior-reference R2 custody review. No saved source is imported or run."""
import time
START = time.monotonic()
CPU_START = time.process_time()
import signal
import resource
import sys
import os
import json
import hashlib
import math
import re
import stat
import struct
import io
import base64
import zipfile
import traceback
from pathlib import Path, PurePosixPath

CHECKS = 0
OUT = None
WRITTEN = 0
UNCOMPRESSED = 0
MiB = 1 << 20
ONE = 0x3FF0000000000000
GOOD = 17648
STRUCTURE = 0xFFFFFFFF
NUMERIC = 0xFFFFFFFD
COMPATIBILITY = 0xFFFFFFFC
POSITIVE_IDS = [
    frame + "/" + mode
    for frame in ("native_seed", "native_t1", "native_t64")
    for mode in ("identity", "tilt", "quarter", "four")
] + ["structural_positive_history/tilt"]
NEGATIVE_DECLARATIONS = [
    ("input_magic", STRUCTURE), ("input_version", STRUCTURE),
    ("profile", STRUCTURE), ("reserved40", STRUCTURE),
    ("reserved48", STRUCTURE), ("reserved56", STRUCTURE),
    ("old_model_magic", STRUCTURE), ("new_model_version", STRUCTURE),
    ("old_weight_zero", STRUCTURE), ("new_weight_nan", STRUCTURE),
    ("frame_magic", STRUCTURE), ("frame_publication", STRUCTURE),
    ("frame_reserved", STRUCTURE), ("cursor65", STRUCTURE),
    ("history_above_cursor", STRUCTURE), ("sequence", STRUCTURE),
    ("old_identity_zero", STRUCTURE), ("new_identity_zero", STRUCTURE),
    ("old_frame_tag", COMPATIBILITY), ("same_generation", COMPATIBILITY),
    ("rollback_generation", COMPATIBILITY), ("wrong_prior_sum", COMPATIBILITY),
    ("p_dynamics_changed", COMPATIBILITY), ("h_dynamics_changed", COMPATIBILITY),
    ("changed_prior_reuses_tag", COMPATIBILITY),
    ("mass_zero", NUMERIC), ("mass_nan", NUMERIC),
    ("mass_negative", NUMERIC), ("mass_sum_outside", NUMERIC),
    ("ratio_eighth", NUMERIC), ("ratio_eight", NUMERIC),
    ("wrong_seed_metadata", STRUCTURE), ("weak_codec_input_fails_post_floor", NUMERIC),
    ("short_input", STRUCTURE), ("long_input", STRUCTURE),
    ("short_output", STRUCTURE), ("long_output", STRUCTURE),
    ("nonempty_workspace", STRUCTURE),
]
DECLARED = [(name, GOOD) for name in POSITIVE_IDS] + NEGATIVE_DECLARATIONS
LIMITS = {
    "wall_trigger_seconds": 60, "cpu_soft_hard_seconds": [30, 35],
    "address_space_bytes": 512 * MiB, "core_bytes": 0,
    "file_limit_bytes": 8 * MiB, "max_total_output_bytes": 8 * MiB,
    "outer_wall_seconds": 70, "outer_kill_grace_seconds": 5,
    "input_zip_cap_bytes": 32 * MiB, "uncompressed_cap_bytes": 64 * MiB,
}


def need(condition, message):
    global CHECKS
    CHECKS += 1
    if not condition:
        raise ValueError(message)


def expire(signum, frame):
    raise TimeoutError("original saved-reader wall budget")


def pairs(items):
    result = {}
    for name, value in items:
        if name in result:
            raise ValueError("duplicate JSON key")
        result[name] = value
    return result


def reject_constant(value):
    raise ValueError("non-finite JSON constant")


def obj(raw):
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def pinned(data, wanted, label):
    need(type(wanted) is dict and set(wanted) == {"bytes", "sha256"}, label + ": pin shape")
    need(type(wanted["bytes"]) is int and wanted["bytes"] >= 0, label + ": byte type")
    need(type(wanted["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", wanted["sha256"]) is not None,
         label + ": SHA shape")
    need(pin(data) == wanted, label + ": full bytes")


def read_regular(path, cap):
    path = Path(path)
    first = path.lstat()
    need(stat.S_ISREG(first.st_mode) and not path.is_symlink(), "regular original input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need((first.st_dev, first.st_ino) == (before.st_dev, before.st_ino), "opened original identity")
        need(0 <= before.st_size <= cap, "bounded original input")
        data = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    need(len(data) == before.st_size and len(data) <= cap, "whole original input")
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
         "original input unchanged while read")
    return data


def relative(name):
    need(type(name) is str and 0 < len(name) <= 512 and "\\" not in name, "bounded path")
    p = PurePosixPath(name)
    need(not p.is_absolute() and str(p) == name and
         all(part not in ("", ".", "..") for part in p.parts), "canonical relative path")
    return name


def zip_map(raw, cap_members, stored=False):
    global UNCOMPRESSED
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows = z.infolist()
        need(0 < len(rows) <= cap_members, "bounded ZIP member count")
        need(len({v.filename for v in rows}) == len(rows), "unique ZIP members")
        UNCOMPRESSED += sum(v.file_size for v in rows)
        need(UNCOMPRESSED <= 64 * MiB, "combined outer and inner uncompressed budget")
        for row in rows:
            relative(row.filename)
            kind = stat.S_IFMT(row.external_attr >> 16)
            need(not row.is_dir() and kind in (0, stat.S_IFREG) and
                 not row.flag_bits & 1 and 0 <= row.file_size <= 32 * MiB, "regular bounded ZIP entry")
            need(row.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "known ZIP compression")
            need(not stored or row.compress_type == zipfile.ZIP_STORED, "actual original stored compression")
            data = z.read(row)  # The ZIP implementation checks the stored CRC here.
            need(len(data) == row.file_size, "complete CRC-checked ZIP member")
            result[row.filename] = data
    return result


def file_subset(files, prefix):
    return {name[len(prefix):]: data for name, data in files.items() if name.startswith(prefix)}


def complete_dictionary_manifest(files, rows, self_name):
    need(type(rows) is dict and set(files) == set(rows) | {self_name}, "closed dictionary namespace")
    for name, wanted in rows.items():
        relative(name)
        pinned(files[name], wanted, "manifest " + name)


def complete_list_manifest(files, rows, self_name):
    need(type(rows) is list and len(rows) == len({v["path"] for v in rows}), "unique list manifest")
    need(set(files) == {v["path"] for v in rows} | {self_name}, "closed list namespace")
    for row in rows:
        need(set(row) == {"path", "bytes", "sha256"}, "list manifest row shape")
        name = relative(row["path"])
        pinned(files[name], {k: row[k] for k in ("bytes", "sha256")}, "inner manifest " + name)


def save(name, value):
    global WRITTEN
    data = encode(value)
    need(WRITTEN + len(data) <= 6 * MiB, "reader sidecar aggregate reserves two MiB for outer streams")
    path = OUT / relative(name)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    WRITTEN += len(data)
    return pin(data)


def fsync_output():
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def literal_api_response(raw):
    wrapper = obj(raw)
    body = wrapper["structuredContent"]["content"]
    need(type(body) is str, "retained complete API response text")
    return obj(body)


def external_authority(inputs, binding):
    a = binding["original"]
    run = literal_api_response(inputs["run"])
    jobs = literal_api_response(inputs["jobs"])
    artifacts = literal_api_response(inputs["artifacts"])
    need(run["id"] == a["run_id"] and run["run_attempt"] == a["attempt"] == 1 and
         run["head_sha"] == a["head"] and run["repository"]["full_name"] == binding["repository"] and
         run["status"] == "completed" and run["conclusion"] == "success" and run["event"] == "push" and
         run["path"] == binding["workflow"], "original authoritative successful run")
    need(jobs["total_count"] == len(jobs["jobs"]) == 1, "complete original single-job response")
    job = jobs["jobs"][0]
    need(job["id"] == a["job_id"] and job["run_id"] == a["run_id"] and
         job["run_attempt"] == a["attempt"] and job["head_sha"] == a["head"] and
         job["status"] == "completed" and job["conclusion"] == "success", "original successful job")
    need([(v["number"], v["name"]) for v in job["steps"]] ==
         [tuple(v) for v in binding["expected_job_steps"]] and len(job["steps"]) == 15,
         "complete original fifteen-step inventory")
    need(all(v["status"] == "completed" and v["conclusion"] == "success" for v in job["steps"]),
         "every original job step succeeded")
    need(artifacts["total_count"] == len(artifacts["artifacts"]) == 1, "one complete original artifact record")
    artifact = artifacts["artifacts"][0]
    need(artifact["id"] == a["artifact_id"] and artifact["name"] == binding["artifact_name"] and
         artifact["size_in_bytes"] == a["artifact_bytes"] and artifact["expired"] is False and
         artifact["digest"] == "sha256:" + a["artifact_sha256"] and
         artifact["workflow_run"]["id"] == a["run_id"] and
         artifact["workflow_run"]["head_sha"] == a["head"], "original artifact API binding")
    log = obj(inputs["job_log"])["structuredContent"]["content"]
    need(type(log) is str and len(log) == binding["job_log_characters"] > 0, "complete original job log")
    return {"run_id": a["run_id"], "attempt": a["attempt"], "head": a["head"],
            "job_id": a["job_id"], "artifact_id": a["artifact_id"], "steps": len(job["steps"])}


def actions_identity(actions, binding):
    a = binding["original"]
    expected = {
        "repository": binding["repository"], "sha": a["head"], "workflow_sha": a["head"],
        "run_id": str(a["run_id"]), "run_attempt": "1", "event_name": "push",
        "ref": "refs/heads/main", "phase": "reference", "job": "qualification",
        "runner_os": "Linux", "runner_arch": "X64",
        "workflow_ref": binding["repository"] + "/" + binding["workflow"] + "@refs/heads/main",
    }
    need(actions == expected, "exact original Actions identity")


def source_and_environment(art, raw, binding):
    frozen = file_subset(art, "frozen/")
    published = file_subset(art, "published_capsule/")
    manifest_bytes = frozen["CONTROL_MANIFEST_R1.json"]
    pinned(manifest_bytes, binding["control_manifest"], "approved R2 control manifest")
    manifest = obj(manifest_bytes)
    need(manifest["repository"] == binding["repository"] and len(manifest["files"]) == 45,
         "approved forty-five payload manifest")
    complete_dictionary_manifest(published, manifest["files"], "CONTROL_MANIFEST_R1.json")
    need(published["CONTROL_MANIFEST_R1.json"] == manifest_bytes, "published original manifest")
    need(len(published) == 46 and all(frozen[k] == v for k, v in published.items()),
         "published and executed frozen payloads byte-identical")
    protocol_raw = frozen["PROTOCOL_R1.private.json"]
    protocol = obj(protocol_raw)
    pinned(protocol_raw, binding["runtime_protocol"], "original generated runtime protocol")
    need(protocol["files"] == {k: pin(v) for k, v in published.items()},
         "runtime protocol closes the approved source")
    need(protocol["schema"] == "hepta.prior-migration.runtime.r1", "runtime schema")
    actions_identity(protocol["actions"], binding)
    need(protocol["execution_identity"] == protocol["actions"], "same execution identity")
    env_raw = frozen["FROZEN_ENVIRONMENT_R1.private.json"]
    pinned(env_raw, protocol["environment"], "actual original environment")
    need(env_raw == art["probe/FROZEN_ENVIRONMENT_R1.private.json"], "same observed environment copy")
    expected_source = dict(protocol["files"])
    expected_source["PROTOCOL_R1.private.json"] = pin(protocol_raw)
    expected_source["FROZEN_ENVIRONMENT_R1.private.json"] = pin(env_raw)
    need(set(frozen) == set(expected_source) and len(frozen) == 48, "exact forty-eight frozen files")
    for name, expected in expected_source.items():
        pinned(frozen[name], expected, "frozen " + name)
    need(obj(raw["SOURCE_BEFORE.private.json"]) == obj(raw["SOURCE_AFTER.private.json"]) == expected_source,
         "both original full source guards")
    template = obj(frozen["REFERENCE_ACCEPTANCE_TEMPLATE_R1.json"])
    need(protocol["reference_acceptance"] == template and template["accepted"] is False and
         template["archive"] is None and template["actual_reference_native_calls"] == 0,
         "original reference has no native acceptance")

    compiler = file_subset(art, "official_compiler/")
    inventory_raw = frozen["inputs/COMPILER_SOURCE_INVENTORY.json"]
    need(compiler["SOURCE_COMPLETE_READBACK.json"] == inventory_raw, "same official package inventory")
    inventory = obj(inventory_raw)
    need(inventory["repository"] == "TrillionniumFoundation/Hepta" and
         inventory["revision"] == binding["compiler_commit"] and len(inventory["files"]) == 250,
         "fixed official package projection")
    rows = inventory["files"]
    need(len({v["path"] for v in rows}) == len(rows), "unique official paths")
    compiler_pins = {}
    for row in rows:
        name = relative(row["path"])
        data = compiler[name]
        wanted = {k: row[k] for k in ("bytes", "sha256")}
        pinned(data, wanted, "official " + name)
        need(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == row["git_blob"],
             "official Git content identity")
        compiler_pins[name] = wanted
    compiler_pins["SOURCE_COMPLETE_READBACK.json"] = pin(inventory_raw)
    need(set(compiler) == set(compiler_pins), "complete official projection namespace")
    need(obj(raw["COMPILER_BEFORE.private.json"]) == obj(raw["COMPILER_AFTER.private.json"]) == compiler_pins,
         "both original compiler source guards")

    env = obj(env_raw)
    need(env["status"] == "observed" and env["candidate_imports"] == env["VM_calls"] ==
         env["native_calls"] == env["new_samples"] == 0 and env["official_function_entries"] == [] and
         env["pidfd_self_zero_signal"] is True, "original data-only environment observation")
    need(env["input_before_after"] == protocol["files"], "probe observed unchanged approved source")
    allowed = dict(env["stdlib"]["files"])
    for name, wanted in compiler_pins.items():
        if name != "SOURCE_COMPLETE_READBACK.json":
            allowed[protocol["compiler_source_root"] + "/" + name] = wanted
    for name, wanted in protocol["files"].items():
        allowed[protocol["frozen_root"] + "/" + name] = wanted
    summaries = []
    for name in ("ENVIRONMENT_BEFORE.private.json", "ENVIRONMENT_AFTER.private.json"):
        observed = obj(raw[name])
        for field in ("python", "version", "implementation", "system", "machine",
                      "byteorder", "pointer_bits", "long_bits", "flags", "affinity"):
            need(observed[field] == env["observation"][field], "saved runtime field " + field)
        need(observed["mappings"]["deleted_mappings"] == [] and
             observed["mappings"]["files"] == env["observation"]["mappings"]["files"],
             "complete saved mapped-file inventory")
        for module, row in observed["loaded_modules"].items():
            need(row["path"] in allowed and
                 {k: row[k] for k in ("bytes", "sha256")} == allowed[row["path"]],
                 "saved loaded-module binding " + module)
        summaries.append({"record": name, "loaded_modules": len(observed["loaded_modules"]),
                          "mapped_files": len(observed["mappings"]["files"])})
    return protocol, env, {"frozen_files": len(frozen), "official_files": len(rows),
                          "source_guards": 2, "compiler_guards": 2,
                          "stdlib_inventory_rows": len(env["stdlib"]["files"]),
                          "environment_observations": summaries,
                          "stdlib_original_bytes_not_in_artifact": True}


def property_text(data):
    result = {}
    for line in data.decode("utf-8").splitlines():
        need("=" in line, "complete property line")
        key, value = line.split("=", 1)
        need(key not in result, "unique property name")
        result[key] = value
    return result


def finite_cost(value, maximum, label):
    need(type(value) in (int, float) and math.isfinite(value) and 0 <= value < maximum, label)


def original_commands(art):
    prefixes = sorted(name[:-len(".result.json")] for name in art
                      if "/commands/" in name and name.endswith(".result.json"))
    expected = {"control/commands/" + n for n in
                ("environment_probe", "official_revision", "service_permission")}
    expected |= {"services/reference/control/commands/" + n for n in
                 ("unit_before_creation", "start_original_service", "original_running_identity",
                  "original_terminal_0", "pre_stop_identity", "stop_original_service", "after_stop_identity")}
    need(set(prefixes) == expected and len(prefixes) == 10, "ten complete original command records")
    result = {}
    for prefix in prefixes:
        receipt = obj(art[prefix + ".result.json"])
        request = obj(art[prefix + ".request.json"])
        need(receipt["exit_code"] == 0 and receipt["error"] is None and
             receipt["original_leader_reaped"] is True and receipt["pidfd_bound"] is True and
             type(receipt["original_pid"]) is int and receipt["original_pid"] > 0,
             "successful original command and reaped original leader")
        need(receipt["descendant_isolation_qualified"] is False,
             "command receipt does not claim arbitrary descendant isolation")
        need(receipt["cleanup"] is None, "no command cleanup failure")
        for stream in ("stdout", "stderr"):
            pinned(art[prefix + "." + stream], receipt[stream], "original command " + stream)
        need(art[prefix + ".stderr"] == b"", "empty original successful command stderr")
        finite_cost(receipt["elapsed_seconds"], 120, "bounded saved command elapsed")
        result[prefix] = (request, receipt)
    return result


def held_group(c):
    capture = c["cgroup_capture"]
    directory = capture["directory"]
    need(capture["captured_while_original_running"] is True and
         capture["original_path"] == c["cgroup"] and
         capture["filesystem_path"] == capture["fd_link"] == "/sys/fs/cgroup" + c["cgroup"],
         "original running cgroup descriptor capture")
    need(directory["type"] == stat.S_IFDIR and directory["device"] > 0 and directory["inode"] > 0,
         "captured real cgroup directory")
    observations = c["cgroup_observations"]
    need([v["label"] for v in observations] ==
         ["original_terminal_0.empty_control_group", "before_stop",
          "pre_stop_identity.empty_control_group", "after_stop"], "complete saved cgroup observation sequence")
    for observation in observations + [c["cgroup_before_stop"], c["cgroup_after_stop"]]:
        need(observation["status"] == "observed" and observation["mode"] == "removed_held_original" and
             observation["original_group_empty"] is True and
             observation["original_path"] == c["cgroup"] and
             observation["filesystem_path"] == capture["filesystem_path"] and
             observation["captured_directory"] == directory and
             observation["path_before"] is None and observation["path_after"] is None,
             "actually removed held original cgroup")
        for label in ("descriptor_before", "descriptor_after"):
            need(all(observation[label][k] == directory[k] for k in ("device", "inode", "type")),
                 "held descriptor did not change identity")
        need(observation["fd_link_before"] == observation["fd_link_after"] ==
             capture["filesystem_path"] + " (deleted)", "held deleted link evidence")
    need(c["cgroup_before_stop"] == observations[1] and c["cgroup_after_stop"] == observations[-1],
         "same final cgroup records")
    need(c["cgroup_limits"] == {"cpu.max": "100000 100000", "memory.max": "2147483648",
                              "memory.swap.max": "0", "pids.max": "64"}, "observed cgroup limits")


def service_and_closure(art, raw, protocol, env, binding, result, closed):
    pre_raw = art["control/PREEXECUTION_BINDING.private.json"]
    pre = obj(pre_raw)
    actions_identity(pre["actions"], binding)
    need(pre["source_manifest"] == binding["control_manifest"] and
         pre["protocol"] == binding["runtime_protocol"] and pre["environment"] == protocol["environment"] and
         pre["native_calls_so_far"] == pre["official_calls_so_far"] == pre["reference_calls_so_far"] == 0,
         "original preexecution identity and zero calls")
    need(obj(art["control/PREPARATION_CLOSED.json"]) ==
         {"binding": pin(pre_raw), "native_calls": 0}, "original preparation closure")
    need(pre["native_process_environment"] == protocol["native_process_environment"] and
         pre["environment_python_path"] == env["observation"]["python"]["path"], "original process environment")
    control_raw = art["services/reference/ORIGINAL_CONTROL.private.json"]
    c = obj(control_raw)
    actions_identity(c["actions"], binding)
    need(c["stage"] == "reference" and c["systemd_scope_closed"] is True and
         c["main_pidfd_exited"] is True and c["cgroup_observed_empty"] is True and
         c["service_start_attempted"] is True and not c.get("service_cleanup_error") and
         not c.get("error") and c["stop_returncode"] == 0 and c["stop_terminal_class"] == "inactive",
         "strict original successful service closure")
    unit_name = "hepta-prior-r1-reference-" + str(binding["original"]["run_id"]) + "-1"
    need(c["unit"] == unit_name and c["cgroup"] == "/system.slice/" + unit_name + ".service",
         "original service and cgroup names")
    need(c["native_process_cgroup"] == "0::" + c["cgroup"] + "\n", "original cgroup membership")
    before, terminal, stopped = c["unit_before"], c["unit_after_main"], c["unit_after_stop"]
    invocation = c["invocation"]
    need(type(invocation) is str and re.fullmatch("[0-9a-f]{32}", invocation) is not None and
         int(before["MainPID"]) > 0 and before["MainPID"] == before["ExecMainPID"],
         "original invocation and timeout leader")
    pid = before["MainPID"]
    need(before["ActiveState"] == "active" and before["SubState"] == "running" and
         before["ControlGroup"] == c["cgroup"], "original leader was running in captured group")
    for unit in (before, terminal, c["unit_before_stop"]):
        need(unit["Id"] == unit_name + ".service" and unit["Description"] == c["description"] and
             unit["InvocationID"] == invocation and unit["ExecMainPID"] == pid,
             "same retained original service identity")
    for unit in (terminal, c["unit_before_stop"]):
        need(unit["ActiveState"] == "active" and unit["SubState"] == "exited" and
             unit["Result"] == "success" and unit["MainPID"] == "0" and
             unit["ExecMainCode"] == "1" and unit["ExecMainStatus"] == "0" and
             unit["ControlGroup"] == "", "normal original terminal success remains strict")
    for unit in (c["unit_before_creation"], stopped):
        need(unit["Id"] == unit_name + ".service" and unit["LoadState"] == "not-found" and
             unit["ActiveState"] == "inactive" and unit["MainPID"] == "0" and
             unit["ControlGroup"] == "" and unit["InvocationID"] == "",
             "original unit absent before creation and after explicit stop")
    fdinfo = {}
    for line in c["pidfd_fdinfo_before"].splitlines():
        key, value = line.split(":", 1)
        need(key not in fdinfo, "unique pidfd field")
        fdinfo[key] = value.strip()
    need(fdinfo["Pid"] == pid and fdinfo["NSpid"] == pid, "pidfd bound to original timeout leader")
    held_group(c)
    original_limits = {
        "address_space_bytes": 512 * MiB, "cgroup_memory_bytes": 2 << 30,
        "cpu_soft_hard_seconds": [120, 125], "entry": "source/materialize_reference.py",
        "max_artifact_bytes": 64 * MiB, "outer_timeout_seconds": 190, "wall_trigger_seconds": 180,
    }
    need(protocol["stages"]["reference"] == original_limits, "original fixed stage limits")
    need(obj(raw["INTENT.private.json"]) ==
         {"automatic_retries": 0, "execution_identity": protocol["actions"], "limits": original_limits,
          "protocol": binding["runtime_protocol"], "stage": "reference"},
         "actual stage intent and installed-limit contract")
    finite_cost(result["elapsed_prepublication_seconds"], 180, "original stage wall")
    finite_cost(result["CPU_prepublication_seconds"], 120, "original process CPU")
    finite_cost(c["native_service_wall_seconds"], 190, "original service wall")
    need(type(result["peak_rss_kib"]) is int and result["peak_rss_kib"] > 0 and
         type(result["actual_pid"]) is int and result["actual_pid"] > 0,
         "actual reference process observations")
    commands = original_commands(art)
    observations = c["systemd_observations"]
    labels = ["unit_before_creation", "original_running_identity", "original_terminal_0",
              "pre_stop_identity", "after_stop_identity"]
    need([v["label"] for v in observations] == labels, "complete systemd property sequence")
    expected_properties = [c["unit_before_creation"], before, terminal, c["unit_before_stop"], stopped]
    for observation, expected in zip(observations, expected_properties):
        prefix = "services/reference/control/commands/" + observation["label"]
        need(observation["properties"] == expected == property_text(art[prefix + ".stdout"]) and
             observation["stdout_text"].encode() == art[prefix + ".stdout"] and
             observation["stderr_text"].encode() == art[prefix + ".stderr"] and
             observation["terminal"] == commands[prefix][1], "original property stdout and command receipt")
    request_raw = art["services/reference/control/ORIGINAL_STAGE_REQUEST_R1.private.json"]
    request = obj(request_raw)
    need(request == c["execution_request"] and request_raw.decode() == c["execution_request_original_text"],
         "complete exact original stage request")
    pinned(request_raw, c["execution_request_pin"], "original request identity")
    python = env["observation"]["python"]["path"]
    expected_argv = [
        protocol["timeout"]["path"], "--signal=TERM", "--kill-after=5s", "190s",
        python, "-I", "-S", "-B", protocol["frozen_root"] + "/source/materialize_reference.py",
        protocol["frozen_root"], binding["runtime_protocol"]["sha256"],
    ]
    need(request["native_argv"] == expected_argv and
         request["environment"] == c["environment"] == protocol["native_process_environment"] and
         request["protocol"] == binding["runtime_protocol"] and request["actions"] == protocol["actions"] and
         request["automatic_retries"] == 0 and
         request["operation_key"] == protocol["operation_key"] + "-reference" and
         request["cwd"] == protocol["work"] + "/services/reference",
         "exact reference-only argv and environment")
    need(c["tools"] == pre["control_tools"] and c["tools"]["timeout"] == protocol["timeout"],
         "same original control-tool identities")
    service_start(art, c, pre, request, expected_argv, commands, unit_name)
    need(art["control/commands/official_revision.stdout"].decode().strip() == binding["compiler_commit"],
         "actual fixed compiler checkout revision")
    stdout = obj(art["services/reference/control/NATIVE_STDOUT.txt"])
    need(stdout == {"stage": "reference", "result": closed["result"], "archive": closed["archive"]["archive"]} and
         art["services/reference/control/NATIVE_STDERR.txt"] == b"", "original stage complete stdout/stderr")
    closure = obj(art["control/IN_JOB_CLOSURE.json"])
    actions_identity(closure["actions"], binding)
    need(closure["status"] == "passed_in_job" and closure["phase"] == "reference" and
         closure["native_calls"] == closure["automatic_retries"] == 0 and
         closure["reference_not_yet_native_permission"] is True and
         closure["requires_external_job_exit_zero_and_complete_artifact_readback"] is True and
         closure["source_manifest"] == binding["control_manifest"] and
         closure["protocol"] == binding["runtime_protocol"] and
         closure["services"] == [{"stage": "reference", "control": pin(control_raw)}],
         "complete reference-only in-job closure")
    need({name for name in art if name.startswith("stages/")} ==
         {"stages/reference/CLOSED.json", "stages/reference/STAGE_RAW.zip"}, "no compile or native stage products")
    return {
        "strict_successful_terminal": True, "main_pidfd_exited": True,
        "original_held_group_removed": True, "original_service_stopped": True,
        "original_command_records": len(commands), "reference_process_pid": result["actual_pid"],
        "timeout_leader_pid": int(pid), "original_service_wall_seconds": c["native_service_wall_seconds"],
        "process_prepublication_wall_seconds": result["elapsed_prepublication_seconds"],
        "process_prepublication_CPU_seconds": result["CPU_prepublication_seconds"],
        "process_peak_rss_kib": result["peak_rss_kib"],
        "systemd_CPUUsageNSec_literal": terminal["CPUUsageNSec"],
        "systemd_MemoryPeak_literal": terminal["MemoryPeak"],
        "systemd_fields_not_reinterpreted_as_verified_descendant_peak": True,
        "aggregate_CPU_limit_not_claimed": True,
    }


def service_start(art, c, pre, request, expected_argv, commands, unit_name):
    props = {
        "Description": c["description"], "RemainAfterExit": "yes", "MemoryMax": str(2 << 30),
        "MemorySwapMax": "0", "TasksMax": "64", "CPUQuota": "100%", "CPUQuotaPeriodSec": "100ms",
        "RuntimeMaxSec": "190", "TimeoutStopSec": "5", "KillMode": "control-group", "OOMPolicy": "stop",
        "StandardOutput": "append:" + request["cwd"] + "/control/NATIVE_STDOUT.txt",
        "StandardError": "append:" + request["cwd"] + "/control/NATIVE_STDERR.txt",
    }
    need(c["service_properties"] == props, "exact original service resource properties")
    dispatch = obj(art["services/reference/control/SERVICE_DISPATCH_INTENT_R1.private.json"])
    need(dispatch["actions"] == c["actions"] and dispatch["automatic_retries"] == 0 and
         dispatch["original_request"] == request and
         dispatch["unit_absent_observation"] == c["unit_before_creation"], "single original dispatch intent")
    start = c["service_start_argv"]
    need(dispatch["argv"] == start, "same service-start intent")
    need(start[:6] == [c["tools"]["sudo"]["path"], "-n", "--", c["tools"]["systemd-run"]["path"],
                       "--quiet", "--service-type=exec"], "official service-start command prefix")
    split = start.index("--", 6)
    options = start[6:split]
    need(len(options) == 4 + len(props) and len(set(options)) == len(options), "closed service options")
    for key, value in props.items():
        need("--property=" + key + "=" + value in options, "exact systemd property " + key)
    nonprops = [v for v in options if not v.startswith("--property=")]
    need(len(nonprops) == 4 and "--unit=" + unit_name in nonprops and
         "--working-directory=" + request["cwd"] in nonprops and
         sum(bool(re.fullmatch(r"--uid=[0-9]+", v)) for v in nonprops) == 1 and
         sum(bool(re.fullmatch(r"--gid=[0-9]+", v)) for v in nonprops) == 1,
         "closed uid/gid/unit/working-directory options")
    expected_tail = [c["tools"]["env"]["path"], "-i"]
    expected_tail += [k + "=" + v for k, v in sorted(c["environment"].items())]
    expected_tail += expected_argv
    need(start[split + 1:] == expected_tail, "exact env-i and reference-only child invocation")
    prefix = "services/reference/control/commands/start_original_service"
    need(commands[prefix][0]["argv"] == start and commands[prefix][1] == c["service_start_result"],
         "real original start receipt")


def unhex(text, limit, label):
    need(type(text) is str and len(text) <= 2 * limit and len(text) % 2 == 0 and
         re.fullmatch("[0-9a-f]*", text) is not None, label + ": canonical hexadecimal")
    return bytes.fromhex(text)


def word(data, offset):
    need(type(offset) is int and 0 <= offset <= len(data) - 8, "bounded saved word")
    return struct.unpack_from("<Q", data, offset)[0]


def normal_word(value):
    return 0 < (value >> 52) < 2047


def fraction_words(value):
    need(normal_word(value), "positive normal saved scalar word")
    exponent = (value >> 52) - 1023 - 52
    significand = (1 << 52) | (value & ((1 << 52) - 1))
    return (significand << exponent, 1) if exponent >= 0 else (significand, 1 << -exponent)


def certificate_fraction(record, positive):
    need(type(record) is dict and set(record) == {"numerator_hex", "denominator_hex"},
         "saved certificate fraction shape")
    values = []
    for key in ("numerator_hex", "denominator_hex"):
        text = record[key]
        need(type(text) is str and 3 <= len(text) <= 4096 and
             re.fullmatch(r"0x(?:0|[1-9a-f][0-9a-f]*)", text) is not None,
             "bounded canonical certificate integer")
        values.append(int(text, 16))
    numerator, denominator = values
    need(denominator > 0 and numerator >= (1 if positive else 0) and
         math.gcd(numerator, denominator) == 1, "normalized saved certificate fraction")
    return numerator, denominator


def saved_certificate(certificate, output, ordinal, identifier):
    need(certificate["ordinal"] == ordinal and certificate["id"] == identifier and
         certificate["bound"] == "strictly < 2^-48" and certificate["full_mass_word_checks"] == 2178 and
         certificate["fresh_history_bit_replay"] is False and
         len(certificate["exact_raw"]) == len(certificate["relative_error"]) == 2,
         "original independent certificate identity and scope")
    for index in range(2):
        exact_num, exact_den = certificate_fraction(certificate["exact_raw"][index], True)
        error_num, error_den = certificate_fraction(certificate["relative_error"][index], False)
        returned_num, returned_den = fraction_words(word(output, 64 + 128 + 8 * index))
        difference = abs(returned_num * exact_den - exact_num * returned_den)
        divisor = returned_den * exact_num
        need(error_num * divisor == error_den * difference, "saved relative-error arithmetic identity")
        need((error_num << 48) < error_den, "strict saved scalar error certificate bound")


def successful_frame(source, output, identifier, originals):
    need(len(source) == 21072 and len(output) == 17648, "complete successful extents")
    old_model, new_model, before, after = source[64:1776], source[1776:3488], source[3488:], output[64:]
    cursor = word(before, 16)
    need(cursor <= 64 and output[:8] == b"GPEOUT01" and
         struct.unpack_from("<7Q", output, 8) ==
         (1, word(source, 16), word(before, 72), word(source, 24), cursor, 1, 1),
         "complete output header echoes")
    need(old_model == originals["model.bin"] and old_model[128:1184] == new_model[128:1184],
         "same complete original model and unchanged dynamics")
    if identifier.startswith("native_"):
        fixture = identifier.split("/", 1)[0] + ".bin"
        need(before == originals[fixture], "complete unchanged original native frame")
    else:
        fixture = bytearray(originals["native_t1.bin"])
        fixture[160:8872], fixture[8872:] = fixture[8872:], fixture[160:8872]
        struct.pack_into("<Q", fixture, 64, 1)
        need(identifier == "structural_positive_history/tilt" and before == bytes(fixture),
             "explicit synthetic sign permutation only")
    unchanged = list(range(0, 32)) + list(range(64, 72)) + list(range(80, 128)) + list(range(152, 160))
    need(all(before[i] == after[i] for i in unchanged), "all unchanged frame bytes")
    need(after[32:64] == new_model[32:64] and word(after, 72) == word(source, 24),
         "new complete opaque tag and generation")
    floor = (959 - 14 * cursor) << 52
    for offset in range(160, 17584, 8):
        mass = word(after, offset)
        need(normal_word(mass) and floor <= mass <= ONE, "saved posterior word floor and upper bound")
    for offset in (128, 136, 144):
        need(normal_word(word(after, offset)), "positive normal saved metadata")
    if cursor == 0:
        need((word(after, 128), word(after, 136)) == (ONE, 0x3FE0000000000000),
             "seed metadata exact one and half")


def fixtures(frozen):
    capsule = obj(frozen["prototype/FIXTURE_SOURCE_R0.json"])
    expected = {
        "model.bin": (1712, "49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525"),
        "native_seed.bin": (17584, "606fa06fb33cdf953bcff0238e98ec66e38973c9cfc60b28994a03410dfac2c5"),
        "native_t1.bin": (17584, "dbf6c2beb9416588cb523520899bdf4b83472e71dc224ac6219a28f5d1fd03ea"),
        "native_t64.bin": (17584, "3923d900f7626364c021d68177c63d68b6a275f02a42be6e9869ab01cc5bf273"),
    }
    answer = {}
    need(len(capsule["files"]) == 4, "four original numerical fixtures")
    for row in capsule["files"]:
        name = row["name"]
        need(name in expected and name not in answer, "unique original numerical fixture")
        need(row.get("encoding") == "base64" and type(row["content"]) is str,
             "original fixture declared base64 text")
        encoded = row["content"]
        need(re.fullmatch(r"[A-Za-z0-9+/=\n]+", encoded) is not None,
             "original fixture base64 alphabet and LF separators only")
        compact = encoded.replace("\n", "")
        data = base64.b64decode(compact, validate=True)
        need(base64.b64encode(data).decode("ascii") == compact,
             "original fixture canonical base64 bytes")
        pinned(data, dict(zip(("bytes", "sha256"), expected[name])), "original fixture " + name)
        answer[name] = data
    need(set(answer) == set(expected), "complete original fixture set")
    return answer


def json_lines(data, expected_count):
    lines = data.splitlines()
    need(data.endswith(b"\n") and len(lines) == expected_count and
         all(0 < len(line) <= 256 * 1024 for line in lines), "bounded complete JSONL records")
    return [obj(line) for line in lines]


def standard_records(art, raw, result):
    frozen = file_subset(art, "frozen/")
    originals = fixtures(frozen)
    declared_ids = [name for name, status in DECLARED]
    need(len(DECLARED) == len(set(declared_ids)) == 51, "fixed source-derived case declarations")
    generated = obj(raw["GENERATED_INPUT_MANIFEST.json"])
    need(set(generated) == {"files"} and len(generated["files"]) == 51, "complete generated input manifest")
    standards = json_lines(raw["STANDARD_EXPECTED.jsonl"], 51)
    certificates = json_lines(raw["INDEPENDENT_CERTIFICATES.jsonl"], 13)
    need(len({v["ordinal"] for v in certificates}) == 13 and
         [v["ordinal"] for v in certificates] == list(range(13)), "thirteen ordered original certificates")
    entry_count = 0
    success_count = 0
    saved_mass_words = 0
    statuses = {}
    for ordinal, (identifier, status) in enumerate(DECLARED):
        row = standards[ordinal]
        intent = obj(raw["CASE_INTENT_" + str(ordinal) + ".json"])
        returned = obj(raw[f"REFERENCE_RETURNS/{ordinal:03d}.json"])
        generated_row = generated["files"][ordinal]
        need(type(row["ordinal"]) is int and type(row["expected_return"]) is int and
             row["ordinal"] == ordinal and row["id"] == identifier and row["expected_return"] == status,
             "original record matches the source-declared expected status")
        input_length = {"short_input": 21071, "long_input": 21073}.get(identifier, 21072)
        output_length = {"short_output": 17647, "long_output": 17649}.get(identifier, 17648)
        work_length = 1 if identifier == "nonempty_workspace" else 0
        source = unhex(row["source_hex"], 21073, "saved full source")
        output_before = unhex(row["output_before_hex"], 17649, "saved output before")
        output_after = unhex(row["output_after_hex"], 17649, "saved output after")
        work_before = unhex(row["workspace_before_hex"], 1, "saved work before")
        work_after = unhex(row["workspace_after_hex"], 1, "saved work after")
        need(len(source) == input_length and len(output_before) == len(output_after) == output_length and
             len(work_before) == len(work_after) == work_length, "exact original case extents")
        need(output_before == b"\xa5" * output_length and
             work_before == work_after == b"\x5d" * work_length, "complete original sentinels and unchanged work")
        need(source == raw[f"GENERATED_INPUTS/{ordinal:03d}.bin"], "complete saved generated input")
        need(generated_row == {"ordinal": ordinal, "id": identifier, "path": f"{ordinal:03d}.bin",
                               "source": pin(source), "output_length": output_length,
                               "workspace_length": work_length}, "full generated manifest row")
        need(intent == {"ordinal": ordinal, "id": identifier, "source": pin(source),
                        "output_length": output_length, "workspace_length": work_length},
             "complete pre-evaluation original intent")
        need(returned == {"ordinal": ordinal, "id": identifier, "actual_return": status,
                          "reason": row["reason"], "actual_output_hex": output_after.hex(),
                          "input": pin(source)}, "complete original reference return")
        if (input_length, output_length, work_length) == (21072, 17648, 0):
            entry_count += 1
        if status == GOOD:
            need(row["reason"] is None, "success has no rejection reason")
            expected_origin = ("synthetic_sign_permutation_no_native_provenance" if ordinal == 12
                               else "unchanged_public_native_fixture")
            need(row["frame_source"] == expected_origin, "actual fixture provenance distinction")
            successful_frame(source, output_after, identifier, originals)
            saved_certificate(certificates[ordinal], output_after, ordinal, identifier)
            success_count += 1
            saved_mass_words += 2178
        else:
            need(type(row["reason"]) is str and 0 < len(row["reason"]) <= 1024 and
                 row["frame_source"] == "negative_control" and output_after == output_before,
                 "complete unchanged refusal output")
        statuses[str(status)] = statuses.get(str(status), 0) + 1
    need(entry_count == 46 and success_count == 13 and len(standards) - success_count == 38,
         "separate original case, operator-entry and rejection totals")
    need(statuses == {str(GOOD): 13, str(STRUCTURE): 24, str(NUMERIC): 7, str(COMPATIBILITY): 7},
         "all source-declared status classes")
    need((result["standard_evaluations"], result["word_operator_entries"],
          result["success"], result["core_refusal"], result["exact_raw_lifts"],
          result["independent_word_oracle_checks"]) == (51, 46, 13, 38, 13, 13),
         "original stage summary unchanged")

    calls_raw = raw["CALL_INVENTORY_R1.json"]
    need(calls_raw == frozen["inputs/CALL_INVENTORY_R1.json"], "future call inventory exact frozen bytes")
    calls = obj(calls_raw)
    need(calls["standard_ids"] == declared_ids and calls["positive_ids"] == POSITIVE_IDS and
         calls["total"] == 78 and calls["success"] == 28 and calls["core_refusal"] == 38 and
         calls["abi_refusal"] == 12 and len(calls["calls"]) == 78, "future call totals only")
    groups = {}
    for ordinal, call in enumerate(calls["calls"]):
        need(type(call["ordinal"]) is int and call["ordinal"] == ordinal and
             type(call["standard_index"]) is int and 0 <= call["standard_index"] < 51,
             "future call ordinal and standard binding")
        group = call["group"]
        groups[group] = groups.get(group, 0) + 1
        if group == "standard":
            need(ordinal < 51 and call["standard_index"] == ordinal and
                 call["id"] == "standard/" + declared_ids[ordinal], "standard mapping")
        elif group == "repeat":
            need(51 <= ordinal < 64 and call["standard_index"] == ordinal - 51,
                 "thirteen positive repeat mappings")
        elif group == "abi":
            need(64 <= ordinal < 76, "twelve future ABI mappings")
        elif group == "adjacency":
            need(76 <= ordinal < 78 and call["standard_index"] == 5, "two future adjacency mappings")
        else:
            raise ValueError("unknown future call group")
    need(groups == {"standard": 51, "repeat": 13, "abi": 12, "adjacency": 2},
         "complete future inventory distribution")
    reference_binding = obj(raw["REFERENCE_BINDING.json"])
    need(reference_binding["files"] == {name: pin(raw[name]) for name in
         ("STANDARD_EXPECTED.jsonl", "INDEPENDENT_CERTIFICATES.jsonl", "CALL_INVENTORY_R1.json")} and
         reference_binding["actual_native_calls"] == 0 and reference_binding["planned_native_calls"] == 78 and
         reference_binding["requires_independent_saved_review_before_native"] is True and
         reference_binding["candidate"] == pin(frozen["prototype/gaussian_prior_migration_words_r0.hepta"]) and
         reference_binding["prototype_manifest"] == pin(frozen["prototype/SOURCE_MANIFEST_R0.json"]),
         "full saved reference binding")
    need(result["reference_binding"] == pin(raw["REFERENCE_BINDING.json"]), "original result binds expectations")
    return {
        "original_standard_cases": 51, "original_word_operator_entries": entry_count,
        "original_successes": success_count, "original_refusals": 38,
        "entry_length_refusals_with_no_word_operator_call": 5,
        "word_operator_refusals": 33, "source_declared_return_codes": statuses,
        "full_original_input_intents_returns_and_expected_rows": 51,
        "saved_mass_words_structurally_checked": saved_mass_words,
        "saved_independent_certificates": 13, "saved_scalar_fraction_error_identities_checked": 26,
        "original_oracle_full_mass_checks_reported_per_success": 2178,
        "full_mass_values_not_recomputed_by_this_reader": True,
        "future_native_call_plan": groups, "future_native_call_total": 78,
        "actual_new_reference_evaluations": 0, "actual_new_native_calls": 0,
        "reference_acceptance_or_native_admission_issued": False,
    }


def main():
    global OUT
    # Install the whole-reader limits before artifact I/O or archive parsing.
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (512 * MiB, 512 * MiB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * MiB, 8 * MiB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    before_mask = sorted(int(v) for v in signal.pthread_sigmask(signal.SIG_BLOCK, set()))
    before_xcpu = int(signal.getsignal(signal.SIGXCPU))
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    after_mask = sorted(int(v) for v in signal.pthread_sigmask(signal.SIG_BLOCK, set()))
    need(int(signal.SIGALRM) not in after_mask and int(signal.SIGXCPU) not in after_mask and
         signal.getsignal(signal.SIGXCPU) == signal.SIG_DFL, "actual signal preflight")
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 60 - (time.monotonic() - START)))
    need(len(sys.argv) == 3 and sys.flags.isolated == 1 and sys.flags.no_site == 1 and
         sys.dont_write_bytecode is True, "isolated explicit reader invocation")
    binding_raw = read_regular(sys.argv[1], 65536)
    need(hashlib.sha256(binding_raw).hexdigest() == sys.argv[2], "exact frozen private reader binding")
    binding = obj(binding_raw)
    need(binding["schema"] == "hepta.prior-reference-r2.saved-reader-binding.r0" and
         binding["limits"] == LIMITS and binding["attempts"] == 1 and binding["automatic_retries"] == 0,
         "original reader contract")
    source = read_regular(__file__, MiB)
    pinned(source, binding["reader"], "frozen reader source")
    OUT = Path(binding["output"])
    OUT.mkdir(mode=0o700)
    need(resource.getrlimit(resource.RLIMIT_CPU) == (30, 35) and
         resource.getrlimit(resource.RLIMIT_AS) == (512 * MiB, 512 * MiB), "actual installed resource limits")
    signal_observation = {
        "mask_before": before_mask, "mask_after": after_mask,
        "SIGXCPU_disposition_before": before_xcpu, "SIGXCPU_disposition_after": int(signal.getsignal(signal.SIGXCPU)),
        "SIGALRM_handler": "expire", "effective_CPU_soft_hard_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "effective_AS_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
    }
    save("INTENT.private.json", {
        "schema": "hepta.prior-reference-r2.saved-reader-intent.r0", "binding": pin(binding_raw),
        "reader": binding["reader"], "limits": LIMITS, "signal_preflight": signal_observation,
        "attempts": 1, "automatic_retries": 0, "reference_regeneration": False,
        "new_native_calls": 0,
    })
    expected_input_names = {"archive", "run", "jobs", "artifacts", "job_log", "plan"}
    need(set(binding["inputs"]) == expected_input_names, "exact input namespace")
    inputs = {}
    for name, row in binding["inputs"].items():
        data = read_regular(row["path"], 32 * MiB if name == "archive" else 2 * MiB)
        pinned(data, row["pin"], "reader input " + name)
        inputs[name] = data
    plan = obj(inputs["plan"])
    need(plan["reader_limits"] == LIMITS and plan["original"] == binding["original"] and
         plan["attempts"] == 1 and plan["automatic_retries"] == 0, "approved plan unchanged")
    authority = external_authority(inputs, binding)
    original = binding["original"]
    pinned(inputs["archive"], {"bytes": original["artifact_bytes"],
                              "sha256": original["artifact_sha256"]}, "original API artifact")
    whole = zip_map(inputs["archive"], 1024)
    need(len(whole) == original["outer_members"] == 406, "complete original outer inventory")
    prefix = "hepta-gaussian-prior-reference-r2-" + str(original["run_id"]) + "-1-artifact/"
    bootstrap_prefix = prefix.replace("-artifact/", "-bootstrap/")
    art = file_subset(whole, prefix)
    bootstrap = file_subset(whole, bootstrap_prefix)
    need(set(bootstrap) == {"START.json", "STATUS_BEFORE_UPLOAD.json"} and
         len(whole) == len(art) + len(bootstrap), "closed artifact and bootstrap roots")
    start = obj(bootstrap["START.json"])
    need(start == {"repository": binding["repository"], "sha": original["head"],
                   "run_id": str(original["run_id"]), "run_attempt": "1", "event_name": "push",
                   "native_calls": 0}, "original bootstrap identity")
    upload = obj(bootstrap["STATUS_BEFORE_UPLOAD.json"])
    need(upload == {"requires_external_final_run_job_and_artifact_acceptance": True,
                    "run_attempt": "1", "run_id": str(original["run_id"]), "sha": original["head"],
                    "status_before_upload": "success"}, "original upload status")
    outer_manifest = obj(art["ARTIFACT_MANIFEST.json"])
    need(outer_manifest["schema"] == "hepta.prior-migration.artifact-manifest.r1", "outer manifest schema")
    actions_identity(outer_manifest["actions"], binding)
    complete_dictionary_manifest(art, outer_manifest["files"], "ARTIFACT_MANIFEST.json")
    need(len(outer_manifest["files"]) == 403, "complete original outer payload count")
    need(not any(PurePosixPath(name).name.startswith("FAILURE") for name in art), "no original late failure")
    custody = obj(art["ARTIFACT_CUSTODY.json"])
    actions_identity(custody["actions"], binding)
    need(custody["in_job_closure_observed"] is True and custody["new_native_calls"] == 0 and
         custody["retained_failure_paths"] == [] and custody["payload_files"] == 402 and
         custody["payload_bytes"] == sum(v["bytes"] for k, v in outer_manifest["files"].items()
                                        if k != "ARTIFACT_CUSTODY.json") and
         custody["source_manifest"] == binding["control_manifest"] and
         custody["requires_external_job_and_artifact_API_identity_readback"] is True,
         "original complete artifact custody")
    closed = obj(art["stages/reference/CLOSED.json"])
    need(closed["requires_original_outer_exit_zero_and_no_FAILURE"] is True, "original stage closure condition")
    inner_bytes = art["stages/reference/STAGE_RAW.zip"]
    expected_inner = original["inner_reference_archive"]
    pinned(inner_bytes, {"bytes": expected_inner["bytes"], "sha256": expected_inner["sha256"]},
           "original inner reference archive")
    need(closed["archive"]["archive"] == pin(inner_bytes) and
         closed["archive"]["compression"] == "ZIP_STORED" and
         closed["archive"]["all_crc_and_hashes"] is True, "original archive closure")
    raw = zip_map(inner_bytes, 512, stored=True)
    need(len(raw) == expected_inner["members"] == closed["archive"]["members"] == 167,
         "complete original inner namespace")
    inner_manifest = obj(raw["ARCHIVE_MANIFEST.json"])
    complete_list_manifest(raw, inner_manifest["files"], "ARCHIVE_MANIFEST.json")
    need(len(inner_manifest["files"]) == closed["archive"]["payload_files"] == 166 and
         sum(len(v) for k, v in raw.items() if k != "ARCHIVE_MANIFEST.json") ==
         closed["archive"]["payload_bytes"], "complete inner payload totals")
    expected_names = {
        "CALL_INVENTORY_R1.json", "GENERATED_INPUT_MANIFEST.json", "INDEPENDENT_CERTIFICATES.jsonl",
        "INTENT.private.json", "REFERENCE_BINDING.json", "RESULT.json", "STANDARD_EXPECTED.jsonl",
        "SOURCE_BEFORE.private.json", "SOURCE_AFTER.private.json",
        "COMPILER_BEFORE.private.json", "COMPILER_AFTER.private.json",
        "ENVIRONMENT_BEFORE.private.json", "ENVIRONMENT_AFTER.private.json", "ARCHIVE_MANIFEST.json",
    }
    for ordinal in range(51):
        expected_names |= {f"GENERATED_INPUTS/{ordinal:03d}.bin", f"REFERENCE_RETURNS/{ordinal:03d}.json",
                           "CASE_INTENT_" + str(ordinal) + ".json"}
    need(set(raw) == expected_names, "all required original evidence, no extra member")
    pinned(raw["RESULT.json"], closed["result"], "original stage result")
    result = obj(raw["RESULT.json"])
    need(result["schema"] == "hepta.prior-migration.stage-result.r1" and result["status"] == "passed" and
         result["stage"] == "reference" and result["protocol"] == binding["runtime_protocol"],
         "original reference result identity")
    for name in ("native_calls", "official_compiler_calls", "model_training", "owner_calls", "new_statistical_samples"):
        need(type(result[name]) is int and result[name] == 0, "original zero scope " + name)
    protocol, environment, source_review = source_and_environment(art, raw, binding)
    controls = service_and_closure(art, raw, protocol, environment, binding, result, closed)
    records = standard_records(art, raw, result)
    for name, row in binding["inputs"].items():
        after = read_regular(row["path"], 32 * MiB if name == "archive" else 2 * MiB)
        need(after == inputs[name], "reader input unchanged after " + name)
    need(read_regular(__file__, MiB) == source and read_regular(sys.argv[1], 65536) == binding_raw,
         "reader and private binding unchanged")
    need(not any(n == "hepta" or n.startswith("hepta.") or n in
                 ("reference_words", "oracle_lift", "planned_cases", "materialize_reference")
                 for n in sys.modules), "no saved candidate/reference/compiler imported")
    report = {
        "schema": "hepta.prior-reference-r2.saved-review-result.r0", "status": "passed",
        "original_authority": authority, "original_archive": binding["inputs"]["archive"]["pin"],
        "original_inner_archive": pin(inner_bytes), "original_result": pin(raw["RESULT.json"]),
        "outer_members": len(whole), "inner_members": len(raw), "combined_uncompressed_bytes": UNCOMPRESSED,
        "complete_original_CRC_and_member_hashes": True,
        "source_and_saved_environment": source_review, "original_controls": controls, "saved_records": records,
        "reference_acceptance_or_native_permission_issued": False,
        "scope": "Original execution custody and saved scalar certificate consistency; no regeneration of mass values or exact raw-lift integrals.",
        "actual_new_reference_evaluations": 0, "actual_new_HIA_or_native_calls": 0,
        "reader_source": binding["reader"], "reader_binding": pin(binding_raw),
        "signal_preflight": signal_observation, "checks_before_publication": CHECKS,
        "reader_elapsed_before_publication_seconds": time.monotonic() - START,
        "reader_CPU_before_publication_seconds": time.process_time() - CPU_START,
        "reader_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "requires_original_outer_exit_zero_and_no_FAILURE": True,
    }
    need(time.monotonic() - START < 60, "reader wall before publication")
    result_pin = save("RESULT.json", report)
    save("CLOSED.json", {"result": result_pin, "binding": pin(binding_raw), "reader": binding["reader"],
                        "actual_new_reference_evaluations": 0, "actual_new_native_calls": 0,
                        "requires_outer_exit_zero_and_no_FAILURE": True})
    fsync_output()
    need(time.monotonic() - START < 60, "reader final wall after fsync")
    print(encode({"status": "passed", "result": result_pin, "checks": CHECKS}).decode(), end="", flush=True)
    need(time.monotonic() - START < 60, "reader wall after stdout")


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        failure = {"schema": "hepta.prior-reference-r2.saved-review-failure.r0",
                   "type": type(error).__name__, "message": str(error)[:8192],
                   "traceback": traceback.format_exc(limit=20)[-65536:],
                   "checks": CHECKS, "elapsed_seconds": time.monotonic() - START,
                   "actual_new_reference_evaluations": 0, "actual_new_native_calls": 0}
        if OUT is not None:
            try:
                save("FAILURE.json", failure)
                fsync_output()
            except BaseException:
                pass
        print(encode({"status": "failed", "type": failure["type"],
                      "message": failure["message"]}).decode(), end="", file=sys.stderr, flush=True)
        raise SystemExit(1)
