"""Pinned saved TEST/source evidence for a distinct postprocessing-only run."""
import base64

class SavedTestReference:
    def __init__(self, controller, inputs):
        self.c, self.inputs = controller, inputs
        self.record = {"status": "READING_SAVED_ORIGINALS", "checks": [],
                       "members": [], "current_member": None,
                       "original_gate_accepted": False, "original_junit_missing": True,
                       "new_test_calls": 0, "postprocessed_source_tested": False}
        controller.report["saved_test_reference"] = self.record

    def check(self, name, value):
        self.record["checks"].append({"name": name, "passed": bool(value)})
        require(value, "saved TEST reference: " + name)

    def read(self, name, expected, cap):
        path = Path(__file__).parent / name
        raw, observed = exact_read(path, cap)
        self.record.setdefault("input_observations", []).append(observed)
        self.check(name + " whole pin", pin(raw) == expected)
        self.inputs.append((path, expected))
        self.c.ev.put(name, raw)
        return raw

    def load(self):
        cfg = self.c.cfg
        spec = cfg["saved_test_reference"]
        raw = self.read(spec["file"], spec["pin"], 2097152)
        archive_join_raw = self.read(spec["archive_join_file"], spec["archive_join_pin"], 1048576)
        packet = json.loads(raw)
        join = json.loads(archive_join_raw)
        self.check("packet schema", packet["schema"] == "hepta.mcp-postprocess.saved-test-reference.v1")
        self.check("run identity", packet["original_run"] == spec["run_id"] == 53302934492)
        self.check("archive identity", packet["original_archive"] == spec["archive_pin"] == join["zip"])
        self.check("archive join", packet["archive_join"] == pin(archive_join_raw)
                   and join["zip_members"] == 327 and len(join["manifest"]) == 327
                   and join["all_original_crc_and_hash_reads"] is True)
        self.check("no reconstructed JUnit", packet["junit_reconstructed"] is False)
        self.check("fixed member count", len(packet["files"]) == 88)
        data = {}
        total = 0
        for member in packet["files"]:
            name = member["name"]
            self.record["current_member"] = {"name": name, "expected": {
                "bytes": member["bytes"], "sha256": member["sha256"]}}
            self.check("unique regular member " + name, type(name) is str
                       and name not in ("", ".", "..") and "/" not in name
                       and "\\" not in name and name not in data
                       and member["encoding"] == "base64")
            body = base64.b64decode(member["content"], validate=True)
            total += len(body)
            self.check("member pin " + name, pin(body) == {
                "bytes": member["bytes"], "sha256": member["sha256"]}
                       and total <= 2097152)
            data[name] = body
            self.record["members"].append({"name": name, **pin(body)})
        self.record["current_member"] = None
        original = json.loads(data["CONTROL_CONFIG.original.json"])
        result = json.loads(data["RESULT.json"])
        test = json.loads(data["053_TEST_MCP.RETURN.json"])
        self.record["original_status"] = result["status"]
        self.record["original_primary"] = result["primary"]
        self.record["original_secondary"] = result["secondary"]
        self.record["original_test_return"] = test
        self.check("original owner status retained", result["status"] == "FAILED_OR_INCOMPLETE"
                   and result["primary"]["type"] == "Refusal"
                   and result["primary"]["message"]["prefix"] ==
                       "successful nextest command produced no JUnit"
                   and result["primary"]["message"]["prefix_complete"] is True
                   and result["secondary"] == [] and result["retention_failed"] is False)
        self.check("only original TEST entered", result["phases_entered"] == ["TEST_MCP"]
                   and result["phases_completed"] == []
                   and result["control_source_after_complete"] is True)
        for field in ["base_commit", "base_tree", "changes", "build_inputs", "postprocess",
                      "format_base", "format_base_tree", "format_all_paths", "format_rust_paths",
                      "limits", "tool_versions"]:
            self.check("unchanged source/normal contract " + field, cfg[field] == original[field])
        self.check("only original FIX/FMT requested", cfg["phases"] == original["phases"][1:]
                   and [p["name"] for p in cfg["phases"]] == ["FIX", "FMT"])
        self.check("67 complete original commands", len(result["commands"]) == 67
                   and all(x["passed"] is True and x["returncode"] == 0
                           and x["stdout_eof"] is True and x["stderr_eof"] is True
                           and x["group_absent"] is True and x["name"] not in ("FIX", "FMT")
                           for x in result["commands"]))
        self.check("actual original TEST", test == result["commands"][52]
                   and test["name"] == "TEST_MCP"
                   and test["argv"] == original["phases"][0]["argv"]
                   and test["spawn_returned"] is True)
        for stream in ("stdout", "stderr"):
            observed = pin(data["053_TEST_MCP." + stream])
            self.check("complete original TEST " + stream, observed == test[stream + "_observed"]
                       and observed == {k: test[stream + "_prefix"][k] for k in ("bytes", "sha256")}
                       and test[stream + "_prefix"]["closed"] is True
                       and test[stream + "_prefix"]["fsync_complete"] is True)
        expected = {x["path"]: {"mode": "100644", "pin": x["after"]} for x in cfg["changes"]}
        empty = pin(b"")
        labels = ["BASE", "AFTER_PREREQUISITES", "BEFORE_TEST_MCP", "AFTER_TEST_MCP", "FAILURE_AFTER"]
        for label in labels:
            snapshot = json.loads(data[label + ".SNAPSHOT.json"])
            self.check("original clean snapshot " + label,
                       snapshot == next(x for x in result["snapshots"] if x["label"] == label)
                       and snapshot["complete"] is True and snapshot["mismatches"] == []
                       and snapshot["head_lines"] == [cfg["base_commit"], cfg["base_tree"]]
                       and snapshot["source_state"] == expected and snapshot["changed_paths"] == []
                       and all(snapshot[n] == empty for n in
                               ("status_pin", "cached_pin", "unstaged_pin", "total_pin", "names_pin")))
        for change in cfg["changes"]:
            suffix = hashlib.sha256(change["path"].encode()).hexdigest() + ".rs"
            before = data["BEFORE_TEST_MCP_TARGET_" + suffix]
            after = data["AFTER_TEST_MCP_TARGET_" + suffix]
            self.check("original target " + change["path"], before == after
                       and pin(before) == change["after"])
        self.expected_state = expected
        self.record["status"] = "SAVED_TEST_AND_SOURCE_BOUND"
        self.record["scope"] = ("Original normal TEST command success and clean source are preserved; "
            "the original missing-JUnit controller failure remains. This is not acceptance of that gate.")

    def join_current(self, snapshot):
        self.check("fresh complete BASE equals original after TEST",
                   snapshot["complete"] is True and snapshot["mismatches"] == []
                   and snapshot["head_lines"] == [self.c.cfg["base_commit"], self.c.cfg["base_tree"]]
                   and snapshot["source_state"] == self.expected_state
                   and snapshot["changed_paths"] == [])
        self.record["new_base_label"] = snapshot["label"]
        self.record["status"] = "SOURCE_EQUIVALENT_POSTPROCESS_INPUT"
        self.record["cross_host_identity_scope"] = (
            "Full fixed Git commit/tree and clean index/status plus eight complete target byte pins. "
            "No equality of filesystem inode, process, compiler cache or prior host environment is claimed.")
