"""Hash and actual-terminal gate for closed original evidence; no native imports."""
import hashlib
import json


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def identity(path):
    require(path.is_file() and not path.is_symlink(), "Regular retained file: " + str(path))
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def tool(path):
    record = read(path)
    require(record.get("isError") is False, "Successful original tool envelope")
    return json.loads(record["content"][0]["text"])


def checked_tree(root, expected):
    require(root.is_dir() and not root.is_symlink(), "Regular original root")
    paths = list(root.rglob("*"))
    require(all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in paths), "No links or special files in original tree")
    observed = {p.relative_to(root).as_posix(): identity(p) for p in paths if p.is_file()}
    require(observed == expected, "Complete original inventory and exact bytes")
    return observed


def nested_manifest(root):
    m = read(root / "MANIFEST.json")
    require(m.get("output_complete", m.get("excludes_self")) is True, "Closed nested manifest")
    actual = {p.relative_to(root).as_posix(): identity(p) for p in root.rglob("*")
              if p.is_file() and p != root / "MANIFEST.json"}
    require(actual == m["files"], "All nested members")


def owned_stage(raw, name, collector, pins):
    root = raw / name
    outer, inner = read(root / "RESULT.json"), read(root / "inner/RESULT.json")
    require(outer["phase"] == name and outer["passed"] is True and outer["output_complete"] is True
            and outer["wait_confirmed"] is True
            and outer["exit_code"] == outer["actual_popen_wait_return"] == outer["kernel_expected_returncode"] == 0
            and outer["timed_out"] is False and outer["automatic_retry"] is False, "Original actual owned exit")
    require(outer["journal_errors"] == [] and outer["journal_close_confirmed"] is True
            and outer["process_outputs_closed"] is True
            and outer["descendant_cleanup"] == dict(complete=True, final_waitid="ECHILD", live_polls=0, observed=[]),
            "Original owned I/O and child closure")
    require(outer["source_publication"] == inner["publication"] == pins["original_publication"]
            and outer["source_freeze_sha256"] == inner["source_freeze_sha256"] == pins["original_science_freeze"]
            and outer["identity_before"] == outer["identity_after"]
            and inner["identity_before"] == inner["identity_after"] and inner["passed"] is True
            and inner["exit_code"] == 0, "Original fixed source and successful inner result")
    require(outer["child_manifest"] == identity(root / "inner/MANIFEST.json")
            and outer["child_result"] == identity(root / "inner/RESULT.json")
            and collector["stages"][name]["manifest"] == identity(root / "MANIFEST.json")
            and collector["stages"][name]["result"] == identity(root / "RESULT.json"), "Nested actual-result identities")
    events = rows(root / "events.jsonl")
    names = ["owner_prepared", "leader_created", "leader_observed_unreaped", "group_signal_precondition",
             "group_signal_attempt", "group_signal_result", "leader_reaped", "adopted_final", "stage_finalization"]
    require(events == outer["journal_events"] and [e["event"] for e in events] == names, "Full owned event sequence")
    pid, info = events[1]["pid_from_popen"], events[2]["info"]
    require(events[0]["initial_waitid"] == "ECHILD" and events[0]["sigchld_flags"] == 0
            and events[0]["subreaper"] is True and info == outer["kernel_terminal"] == events[3]["info"]
            and info["si_pid"] == pid and info["si_code"] == 1 and info["si_status"] == 0
            and events[2]["timed_out"] is False, "Original non-reaped normal terminal")
    require(events[3]["leader_unreaped"] is True and events[3]["leader_pid_from_popen"] == pid
            and events[3]["group_from_getpgid"] == events[3]["session_from_getsid"] == pid
            and events[4]["pgid"] == pid and events[4]["signal"] == "SIGKILL"
            and events[5]["result"] == "syscall_success" and events[6]["exit_code"] == 0
            and events[7]["complete"] is True and events[7]["final_waitid"] == "ECHILD"
            and events[7]["observed"] == [], "Owned group then actual reap and ECHILD")
    return inner


def verify(raw, execution, pins):
    require(pins["schema"] == "hepta.ordered-f64-margin.inputs.v1", "Pinned input schema")
    observed = {"raw/" + name: value for name, value in checked_tree(raw, pins["raw_files"]).items()}
    require(len(pins["raw_files"]) == 48 and pins["plan"]["raw_payloads"] == 47, "47 original payloads plus manifest")
    for relative in ("", "build", "build/inner", "worker", "worker/inner"):
        nested_manifest(raw / relative)
    for name, expected in pins["execution_files"].items():
        actual = identity(execution / name)
        require(actual == expected, "Original actual tool receipt identity")
        observed["execution/" + name] = actual
    collector = read(raw / "RESULT.json")
    require(collector["passed"] is True and collector["exit_code"] == 0
            and collector["automatic_retry"] is False
            and collector["identity_before"] == collector["identity_after"]
            and collector["outer_identity_before"] == collector["outer_identity_after"]
            and collector["publication"] == pins["original_publication"]
            and collector["scientific_freeze_sha256"] == pins["original_science_freeze"]
            and collector["execution_freeze_sha256"] == pins["original_execution_freeze"], "Original collector closure")
    owned_stage(raw, "build", collector, pins)
    worker = owned_stage(raw, "worker", collector, pins)
    require(worker["build_gate_before"] == worker["build_gate_after"]
            and worker["loaded_runtime_before"] == worker["loaded_runtime_after"]
            and worker["record_rows"] == 1064
            and worker["generator_calls"] == worker["model_calls"] == worker["optimizer_updates"] == 0,
            "Saved worker scope and identity closure")
    for seed in pins["plan"]["seeds"]:
        name = "worker/inner/parameters_" + str(seed) + ".bin"
        require(worker["parameter_wires"][str(seed)] == observed["raw/" + name], "Seed parameter wire bound by worker")
    start = tool(execution / "TOOL_START.json")
    terminal = tool(execution / "TOOL_TERMINAL.json")
    streams = tool(execution / "TOOL_READ.json")
    require(start["job"]["id"] == terminal["job_id"] == streams["job_id"] == pins["original_job_id"], "One original H job")
    require(terminal["state"] == "succeeded" and terminal["exit_code"] == 0
            and terminal["output_complete"] is True and terminal["output_durable"] is True
            and terminal["terminal_publication_confirmed"] is True
            and terminal["timed_out"] is False and terminal["cancelled"] is False
            and terminal["automatic_retry"] is False and terminal["audit_recorded"] is True,
            "Original authoritative H terminal")
    for name, size in (("stdout", 74), ("stderr", 0)):
        item = streams[name]
        data = bytes.fromhex(item["bytes_hex"])
        require(item["offset"] == 0 and item["eof"] is True
                and item["next_offset"] == item["size"] == len(data) == size
                and item["text"].encode() == data
                and terminal["log_bytes"][name] == dict(seen=size, stored=size)
                and terminal["log_synced"][name] is True and terminal["log_truncated"][name] is False
                and terminal["log_errors"][name] is None, "Complete original H streams")
    request = read(execution / "REQUEST.json")
    for flag, expected in (("--publication", pins["original_publication"]),
                           ("--freeze-sha256", pins["original_science_freeze"]),
                           ("--outer-freeze-sha256", pins["original_execution_freeze"])):
        require(request["args"].count(flag) == 1
                and request["args"][request["args"].index(flag) + 1] == expected, "Actual request source binding")
    return observed
