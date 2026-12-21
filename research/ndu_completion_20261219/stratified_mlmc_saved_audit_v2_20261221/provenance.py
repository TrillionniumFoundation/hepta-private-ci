"""Read closed bytes and actual execution evidence; never import the old solver."""
import hashlib
import json


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def identity(path):
    require(path.is_file() and not path.is_symlink(), "Regular saved member")
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def closed(root, expected):
    require(root.is_dir() and not root.is_symlink(), "Closed saved directory")
    paths = list(root.rglob("*"))
    require(all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in paths), "No linked or special input files")
    observed = {p.relative_to(root).as_posix(): identity(p) for p in paths if p.is_file()}
    require(observed == expected, "Complete expected files and byte identities")
    manifest = read(root / "MANIFEST.json")
    if "files" in manifest:
        require(manifest["output_complete"] is True, "Closed original output")
        manifest = manifest["files"]
    require(manifest == {k: v for k, v in expected.items() if k != "MANIFEST.json"}, "Every top-level manifest member")
    for path in root.rglob("MANIFEST.json"):
        if path == root / "MANIFEST.json":
            continue
        nested = read(path)
        if "files" in nested:
            require(nested["output_complete"] is True, "Closed nested output")
            nested = nested["files"]
        actual = {p.relative_to(path.parent).as_posix(): identity(p) for p in path.parent.rglob("*")
                  if p.is_file() and p != path}
        require(nested == actual, "Complete nested manifest")
    return observed


def loaded_history(outer, pins):
    before, after = outer["identity_before"], outer["identity_after"]
    require(set(before) == set(after) == {"frozen", "loaded_runtime"}
            and before["frozen"] == after["frozen"], "Historical immutable identities, separate from observations")
    contract, frozen = pins["saved_loaded_runtime_observation"], before["frozen"]
    require(contract["schema"] == "hepta.stratified-saved-audit.loaded-history.v1"
            and contract["scope"] == "one fixed saved history, not a future runtime whitelist", "Explicit observation scope")
    project = contract["project_module_paths"]
    require(len(project) == 3 and {(v["group"], v.get("name")) for v in project.values()}
            == {("execution", "run_once.py"), ("execution", "outer_common.py"), ("owner", None)},
            "Two original execution modules and the fixed Owner")
    for path, binding in project.items():
        require(binding["group"] in {"execution", "owner"}, "Only original declared project sources")
        expected = frozen["owner"] if binding["group"] == "owner" else frozen["execution"][binding["name"]]
        require(binding["identity"] == expected, "Observed project path is backed by an original frozen source")
    known_modules = set(frozen["runtime"]) | set(project)
    known_maps = set(frozen["runtime"]) | {contract["python_path"]}
    require(contract["python_identity"] == frozen["python"]
            and contract["python_path"] == pins["runtime"]["python"]["resolved"], "Historical interpreter identity")
    a, b = before["loaded_runtime"], after["loaded_runtime"]
    for observation in (a, b):
        require(set(observation) == {"module_files", "mapped_files"}, "Original observation fields")
        require(all(isinstance(k, str) and isinstance(v, str) and v in known_modules
                    for k, v in observation["module_files"].items()), "Every saved module path was already bound")
        require(observation["mapped_files"] == sorted(set(observation["mapped_files"]))
                and set(observation["mapped_files"]) <= known_maps, "Every saved mapping was already bound")
    common = set(a["module_files"]) & set(b["module_files"])
    require(set(a["module_files"]) <= set(b["module_files"])
            and all(a["module_files"][k] == b["module_files"][k] for k in common), "No module removal or changed existing origin")
    added_modules = {k: b["module_files"][k] for k in b["module_files"] if k not in a["module_files"]}
    require(added_modules == contract["added_module_files"] and len(added_modules) == 12,
            "Exact twelve saved post-Owner module additions, not arbitrary new modules")
    require(set(a["mapped_files"]) <= set(b["mapped_files"])
            and sorted(set(b["mapped_files"]) - set(a["mapped_files"])) == contract["added_mapped_files"]
            and len(contract["added_mapped_files"]) == 4, "Exact four saved mapped additions and no removal")


def original_exit(run, execution, pins):
    outer, inner = read(run / "RESULT.json"), read(run / "science/RESULT.json")
    wait, receipt = read(run / "CHILD_WAIT.json"), read(execution / "ACTUAL_EXECUTION_RECEIPT.json")
    cleanup = dict(complete=True, final_waitid="ECHILD", live_polls=0, observed=[])
    require(outer["schema"] == "hepta.mlmc-stratified.execution.v1" and outer["passed"] is True
            and outer["actual_child_exit"] == outer["intended_exit_code"] == 0
            and outer["timed_out"] is False and outer["automatic_retry"] is False
            and outer["errors"] == outer["io_errors"] == [] and outer["descendant_cleanup"] == cleanup
            and outer["identity_before"]["frozen"] == outer["identity_after"]["frozen"], "Original owned outer closure")
    loaded_history(outer, pins)
    require(wait["actual_popen_wait_exit"] == 0 and wait["actual_processes_started"] == 1
            and wait["timed_out"] is False and wait["descendant_cleanup"] == cleanup
            and wait["kernel_terminal"] == outer["kernel_terminal"], "Saved real Popen.wait and kernel observation")
    require(inner["schema"] == "hepta.mlmc-stratified.result.v1" and inner["passed"] is True
            and inner["intended_exit_code"] == 0 and inner["errors"] == []
            and inner["identity_before"] == inner["identity_after"] and len(inner["identity_before"]) == 119
            and inner["new_random_draws"] == inner["new_atoms"] == inner["model_calls"] == inner["training_updates"] == 0,
            "Saved scientific source/input closure and scope")
    require(outer["publication"] == inner["publication"] == receipt["publication"] == pins["original_publication"]
            and inner["source_freeze_sha256"] == outer["science_freeze_sha256"] == pins["original_science_freeze"]
            and outer["execution_freeze_sha256"] == pins["original_execution_freeze"], "Original fixed publication and freezes")
    events = [json.loads(line) for line in (run / "ownership_events.jsonl").read_text().splitlines()]
    names = ["owner_prepared", "leader_created", "leader_observed_unreaped", "group_signal_precondition",
             "group_signal_attempt", "group_signal_result", "leader_reaped", "adopted_final", "execution_closed"]
    require(events == outer["events"] and [e["event"] for e in events] == names
            and [e["index"] for e in events] == list(range(1, 10)), "Complete actual ownership sequence")
    pid, terminal = events[1]["pid_from_popen"], outer["kernel_terminal"]
    require(events[0]["initial_waitid"] == "ECHILD" and events[0]["sigchld_flags"] == 0
            and events[0]["subreaper"] is True and events[2]["timed_out"] is False
            and events[2]["info"] == events[3]["info"] == terminal
            and terminal["si_pid"] == pid and terminal["si_code"] == 1 and terminal["si_status"] == 0,
            "Actual unreaped normal child exit")
    require(events[3]["leader_unreaped"] is True and events[3]["leader_pid_from_popen"] == pid
            and events[3]["group_from_getpgid"] == events[3]["session_from_getsid"] == pid
            and events[4]["pgid"] == pid and events[4]["signal"] == "SIGKILL"
            and events[5]["result"] == "syscall_success" and events[6]["exit_code"] == 0
            and {k: events[7][k] for k in cleanup} == cleanup
            and events[8]["validation_complete"] is True and events[8]["errors_before_close"] == 0
            and events[8]["io_errors_before_close"] == 0, "Owned cleanup before final closure")
    initial, actual = read(execution / "ACTUAL_TOOL_INITIAL.json"), read(execution / "ACTUAL_TOOL_TERMINAL.json")
    polls = read(execution / "ACTUAL_POLL_RETURNS.json")
    require(initial["chunk_id"] == receipt["initial_chunk"] == "5b4d2a" and initial["session_id"] == receipt["session"] == 6794
            and actual["chunk_id"] == receipt["terminal_chunk"] == "195ec4"
            and actual["exit_code"] == receipt["actual_tool_exit"] == 0 and polls[-1] == actual,
            "Independent actual tool terminal, not the intended science exit")
    for field, name in (("actual_tool_initial", "ACTUAL_TOOL_INITIAL.json"), ("actual_tool_terminal", "ACTUAL_TOOL_TERMINAL.json"),
                        ("actual_exec_request", "ACTUAL_EXEC_REQUEST.json"), ("request", "REQUEST.json"),
                        ("publication_receipt", "PUBLICATION_RECEIPT.json"), ("outer_stdout", "outer.stdout.log"),
                        ("outer_stderr", "outer.stderr.log")):
        require(receipt[field] == identity(execution / name), "Actual execution receipt member binding")
    request, actual_request = read(execution / "REQUEST.json"), read(execution / "ACTUAL_EXEC_REQUEST.json")
    require({k: request[k] for k in actual_request} == actual_request
            and request["publication"] == pins["original_publication"] and request["automatic_retry"] is False,
            "Actual original launch arguments")
    require(receipt["raw_manifest"] == identity(run / "MANIFEST.json")
            and receipt["actual_child_wait_exit"] == 0 and receipt["actual_scientific_invocations"] == 1
            and receipt["descendant_cleanup"] == cleanup and receipt["kernel_terminal"] == terminal
            and receipt["automatic_retry"] is False and receipt["timed_out"] is False
            and receipt["outer_passed"] is True and receipt["inner_passed"] is True
            and receipt["identities_before_after_equal"] is True and receipt["streams_read_after_actual_terminal"] is True,
            "Complete independent receipt and source equality")
    require((run / "stderr.log").read_bytes() == (execution / "outer.stderr.log").read_bytes() == b"",
            "Complete saved stderr streams")
    log = json.loads((run / "stdout.log").read_bytes())
    outerlog = json.loads((execution / "outer.stdout.log").read_bytes())
    require(log["passed"] is True and log["rows"] == inner["completed_rows"] == 75
            and log["states"] == inner["states"] and log["transitions"] == inner["transitions"]
            and outerlog == dict(passed=True, actual_child_exit=0, timed_out=False), "Saved stdout/result binding")
    pub = read(execution / "PUBLICATION_RECEIPT.json")
    frozen = outer["identity_before"]["frozen"]
    require(pub["schema"] == "hepta.mlmc-stratified.publication.v1" and pub["publication"] == pins["original_publication"]
            and pub["remote_content_and_git_blobs_verified"] is True and pub["actual_ls_remote"]["exit_code"] == 0
            and pub["actual_ls_remote"]["head"] == pins["original_publication"], "Actual old source publication")
    for group, freeze_key, prefix in (("science", "scientific_freeze", "stratified_mlmc_hard_budget_20261221"),
                                      ("execution", "execution_freeze", "stratified_mlmc_execution_20261221")):
        ids = dict(pub[group], **{"SOURCE_FREEZE.json": pub[freeze_key]})
        require(frozen[group] == ids, "Original owned source identity group")
        matches = {r["path"]: r for r in pub["readback_checks"]}
        for name in ids:
            r = matches["research/ndu_completion_20261219/" + prefix + "/" + name]
            require(r["status"] == "fulfilled" and r["content_equal"] is True and r["git_blob_equal"] is True,
                    "Original content/Git blob readback")
    require(len(frozen["inputs"]) == 38 and len(frozen["runtime"]) == 819
            and len(frozen["science"]) == len(frozen["execution"]) == 4, "Saved group scopes, not seven files")
    return inner, outer


def verify(args, pins):
    require(pins["schema"] == "hepta.stratified-saved-audit.inputs.v1", "Fixed saved-audit inputs")
    observed = {key: closed(getattr(args, key), ids) for key, ids in pins["roots"].items()}
    inner, outer = original_exit(args.run, args.execution, pins)
    for key, prefix in (("prior_run", "original_run"), ("cost_run", "cost_run")):
        for name, value in observed[key].items():
            require(inner["identity_before"][prefix + "/" + name] == value, "Upstream bytes are exactly the original run inputs")
    expected_science = {p.name: identity(p) for p in (args.run / "science").iterdir() if p.is_file()}
    require(outer["scientific_output"]["files"] == expected_science, "Owned validation bound every science artifact")
    return observed, inner
