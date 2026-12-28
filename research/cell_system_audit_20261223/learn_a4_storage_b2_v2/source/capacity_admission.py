"""Portable admission of the actual B2 capacity originals; no execution authority."""
import pathlib
from bindings import require, pinned, decode, sha, integer, digest

E = "/home/alex/work/cell-fcf2-learn-a2-capacity-b2-validation-20261223-v1"
C = E + "/capacity-qualification-b2"
X = E + "/root-external-admission-v1"
QROOT = "/home/alex/work/cell-fcf2-learn-a4-b2-capacity-qualification-static-20261223-v1"
JOB = "1a2a6328db9-d253-17ed4"
REQUEST = "0865cc033aa6949d5270cae3c787bd231c3e867dbf4e57cf39ab111fe34c8a44"
KEY = "cell-fcf2-a2-b2-capacity-six-cli-20261223-v1"
SOURCE = "636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1"
CORE = "a0235c57aae45bb69aa18f39b6da9b116cd72c6e0354da1aca935c40dc6e84e7"
QUALIFICATION = "69b32b8c2afe9fb99c8636ebb6b81ba4e549fe2de2e752dc7fc3a4f9572cf144"
PATHS = {
    "H": X + "/H_TERMINAL_ORIGINAL.json",
    "launch": X + "/H_LAUNCH_ORIGINAL.json",
    "requested": X + "/ROOT_H_REQUEST_ARGUMENTS.json",
    "build_h": X + "/BUILD_H_TERMINAL_ORIGINAL.json",
    "request": "/home/alex/.local/state/hepta-runtime-mac-worker/jobs/" + JOB + "/request.json",
    "W": E + "/CAPACITY_QUALIFICATION_WRAPPER_RESULT_B2.json",
    "R": C + "/RESULT.json", "T": C + "/TERMINAL_DEADLINE_GATE.json",
    "O": E + "/CAPACITY_OBSERVED_INTERVAL_B2.json",
    "I": E + "/CAPACITY_QUALIFICATION_INPUT_B2.json",
    "command": E + "/CAPACITY_QUALIFICATION_B2.command.json",
    "G": E + "/ROOT_CAPACITY_QUALIFICATION_GO_B2.json", "B": E + "/BUILD_RESULT_B2.json",
}
MODULES = {
    "bindings": (4144, "ce14baab3dcb30962123ee8001324ea17b4808ac9c7c66ce72f2a9beb62f5210"),
    "cost_ledger": (9428, "50a11e01b34483f9d042b75f184c4a72fd991d59e786dbc0aa99ddb17c962b9b"),
    "ledger_schema": (6502, "0bb4a45779632453e0ababf28f458ce3e97ece3f8f4fd95d032396b0cce0d89e"),
    "runtime_measure": (4089, "f00e473e5e0a7d3d536f8dc6171e94a3acd571370365753c5e3225e92d1cb399"),
    "runtime_owner": (6670, "37b197a22ba6f144278e8826fd4ee6f626bd7a64f38c300d71b45a2c21c81b58"),
}


def _pin(record):
    require(type(record) is dict and set(record) == {"path", "bytes", "sha256"},
            "exact original metadata FilePin")
    path = pathlib.PurePosixPath(record["path"])
    require(path.is_absolute() and ".." not in path.parts, "original absolute provenance path")
    integer(record["bytes"], 0, 1048576, "bounded original metadata")
    digest(record["sha256"])
    return record


def _originals(receipt):
    records = receipt["main_originals"]
    require(type(records) is dict and set(records) == set(PATHS.values()),
            "all thirteen actual primary originals")
    checked = {}
    for original in receipt["all_checked_original_pins"]:
        _pin(original)
        require(original["path"] not in checked, "unique original metadata pin")
        checked[original["path"]] = original
    values, raws = {}, {}
    for role, path in PATHS.items():
        record = records[path]
        require(set(record) == {"original_pin", "raw_utf8"}
                and type(record["raw_utf8"]) is str, "unaltered embedded original UTF-8")
        original = _pin(record["original_pin"])
        raw = record["raw_utf8"].encode("utf-8")
        require(original["path"] == path and original == checked[path]
                and len(raw) == original["bytes"] and sha(raw) == original["sha256"],
                "embedded original bytes/SHA, never open a remote provenance path")
        values[role], raws[role] = decode(raw), raw
    return values, raws


def _terminal(value):
    require(value["state"] == "succeeded" and type(value["exit_code"]) is int
            and value["exit_code"] == 0 and value["cancelled"] is False
            and value["timed_out"] is False and value["automatic_retry"] is False
            and value["output_complete"] is True and value["output_durable"] is True
            and value["terminal_publication_confirmed"] is True,
            "original authoritative durable success, no cancellation or retry")


def _process(receipt, v):
    h, request, launch = v["H"], v["request"], v["launch"]
    _terminal(h)
    _terminal(v["build_h"])
    require(receipt["job_id"] == request["job_id"] == h["job_id"] == launch["job"]["id"] == JOB
            and receipt["request_digest"] == request["request_digest"]
            == launch["job"]["request_digest"] == REQUEST
            and receipt["launch_nonce"] == request["launch_nonce"] == h["launch_nonce"],
            "same actual h job/request/launch/terminal")
    require(launch["audit_recorded"] is True and launch["reused"] is False
            and launch["launch"]["ok"] is True and launch["job"]["host"] == "pocket4"
            and launch["job"]["idempotency_key"] == v["requested"]["idempotency_key"] == KEY
            and v["requested"]["host"] == "pocket4",
            "the original stable single dispatch")
    expected = {
        "executable": "/usr/bin/python3",
        "args": ["-B", QROOT + "/wrapper_capacity.py", "--go-sha256", v["W"]["root_go"]["sha256"]],
        "cwd": QROOT, "env": {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONOPTIMIZE": "0"},
        "timeout_seconds": 240, "memory_max_bytes": 2147483648,
        "cpu_quota_percent": 100, "nice": 15,
    }
    for key, value in expected.items():
        require(request[key] == v["requested"][key] == value, "original frozen dispatch " + key)
    for key in ("executable", "args", "cwd"):
        require(launch["job"][key] == request[key], "launch/request equality " + key)
    require(v["build_h"]["job_id"] == "1a2a6298a8b-d253-17dca",
            "the original unique B2 build terminal")


def _inner(config, receipt, v, raws, qualification):
    w, r, t, o, inp, go, build = (v[k] for k in ("W", "R", "T", "O", "I", "G", "B"))
    expected_schemas = {
        "W": "hepta.research.har.a2-capacity-wrapper.b2",
        "R": "hepta.research.har.a2-capacity-result.b2",
        "T": "hepta.research.har.a2-capacity-terminal.b2",
        "O": "hepta.research.har.a2-capacity-observed-interval.b2",
    }
    for key, schema in expected_schemas.items():
        require(v[key]["schema"] == schema and v[key]["status"] == "PASS", "actual gate " + key)
    wp = receipt["main_originals"][PATHS["W"]]["original_pin"]
    require(wp == receipt["wrapper_original_pin"]
            and wp["bytes"] == config["a2_qualification"]["bytes"]
            and wp["sha256"] == config["a2_qualification"]["sha256"]
            and w == qualification
            and raws["W"] == pinned(config["a2_qualification"], 1048576),
            "actual unchanged local wrapper bytes equal the embedded Pocket original")
    require(w["error"] is None and w["original_child"] == v["command"]
            and w["original_child"]["returncode"] == 0
            and w["original_result"] == r and w["original_terminal_deadline_gate"] == t
            and w["source_lineage"] == r["source_lineage"]
            and w["source_before"] == w["source_after"] == build["source_before"] == build["source_after"]
            and w["source_before"]["tracked_modified"] == 0,
            "same complete returned originals and unchanged tested source")
    require(receipt["source_manifest_sha256"] == config["a2_source_manifest"]["sha256"] == SOURCE
            and all(z["source_manifest_sha256"] == SOURCE for z in (w, inp, go, build))
            and receipt["binary_sha256"] == config["a2_binary"]["sha256"]
            == w["binary_sha256"] == go["binary_sha256"] == inp["binary"]["sha256"]
            == build["binary"]["sha256"],
            "actual qualified source and retained executable")
    require(config["a2_binary"]["bytes"] == inp["binary"]["bytes"]
            and {k: build["binary"][k] for k in ("path", "bytes", "sha256")} == inp["binary"]
            and receipt["qualification_core_manifest_sha256"] == CORE
            and receipt["qualification_manifest_sha256"] == QUALIFICATION
            and all(z["core_manifest_sha256"] == CORE
                    and z["qualification_manifest_sha256"] == QUALIFICATION for z in (w, inp, go)),
            "portable byte identity, unchanged original qualification core")
    require(build["status"] == "SUCCEEDED" and build["returncode"] == 0
            and build["cargo_build_attempts"] == 1 and build["automatic_retry"] is False
            and go["status"] == "GO" and go["stage"] == "capacity_qualification"
            and go["formal_study_authorized"] is False
            and w["root_go"] == inp["root_go"]
            == receipt["main_originals"][PATHS["G"]]["original_pin"]
            and w["build_result_sha256"] == go["build_result_sha256"] == inp["build_result"]["sha256"]
            == receipt["main_originals"][PATHS["B"]]["original_pin"]["sha256"],
            "actual build and original capacity GO, never a formal-study authorization")
    start, deadline = inp["original_started_ns"], inp["original_deadline_ns"]
    timeline = [start, r["actual_end_ns"], t["after_result_write_ns"],
                w["wrapper_after_all_verification_ns"], o["actual_monotonic_end_ns"], deadline]
    require(all(type(x) is int for x in timeline) and start >= 0
            and all(a <= b for a, b in zip(timeline, timeline[1:]))
            and timeline[-2] < deadline and deadline - start == 180000000000,
            "the one original 180-second interval includes final verification/retention")
    require(r["original_started_ns"] == t["original_started_ns"] == o["original_monotonic_start_ns"]
            == receipt["original_started_ns"] == start
            and r["original_deadline_ns"] == t["original_deadline_ns"]
            == receipt["original_deadline_ns"] == deadline
            and o["observed_elapsed_ns"] == receipt["observed_elapsed_ns"] == timeline[-2] - start
            and o["clock_id"] == receipt["clock_id"]
            and o["clock_id"].startswith("CLOCK_MONOTONIC|")
            and o["within_original_deadline_after_result"] is True
            and o["full_historical_total_active_ns"] is None,
            "same observed monotonic domain; no invented missing historical cost")
    for key, expected in {
        "actual_a2_child_attempts": 6, "actual_successful_invocations": 2,
        "actual_expected_refusals": 4, "actual_reader_calls": 17, "actual_native_calls": 0,
        "unknown_reader_upper": 0, "official_data_rows": 0, "production_study_executions": 0,
    }.items():
        require(type(r[key]) is int and r[key] == receipt["actual_counts"][key] == expected,
                "actual finite roster " + key)
    require(r["active_or_unknown_process"] is None and r["unverified_phase"] is None
            and r["qualification_only"] is True
            and all(type(x) is int and x == 0 for x in (
                t["reader_reexecutions"], w["model_reexecution_by_wrapper"],
                w["automatic_retries"], r["automatic_retries"]))
            and t["original_result_status"] == "PASS", "no unobserved or repeated model work")
    limits = r["actual_cgroup_limits"]
    require(limits == w["actual_cgroup_limits"] == receipt["actual_cgroup_limits"]
            and JOB in limits["cgroup"] and limits["memory_max_bytes"] == 2147483648
            and limits["cpu_max"] == [100000, 100000] and limits["rlimit_fsize_changed"] is False
            and (limits["rlimit_fsize"][0] == -1 or limits["rlimit_fsize"][0] >= 536870913),
            "the actual bounded qualification cgroup and unchanged inherited FSIZE")
    names = ("old_reject", "cap_minus", "cap_exact", "cap_plus", "actual_train", "actual_owned")
    require(len(r["calls"]) == 6, "six original CLI records")
    previous = start
    for name, row in zip(names, r["calls"], strict=True):
        begin, process, facts = row["begin"], row["process"], row["actual_facts"]
        readers = 16 if name == "actual_train" else 1 if name == "actual_owned" else 0
        require(begin["name"] == name and begin["attempt"] == process["attempt"] == 1
                and process["timed_out"] is False and begin["original_deadline_ns"] == deadline
                and previous <= begin["started_ns"] <= process["ended_ns"] <= r["actual_end_ns"]
                and process["returncode"] == (0 if readers else 1)
                and facts["reader_calls"] == readers and facts["native_calls"] == 0,
                "ordered actual case and checked returned count " + name)
        previous = process["ended_ns"]
    require(receipt["python_actual_cases"] == r["python_capacity_actual_cases"] == 6
            and receipt["python_actual_function_calls"] == r["python_capacity_function_calls"]
            == {"cost_ledger.audit": 7, "runtime_measure.retained": 4}
            and r["python_capacity_status"] == "PASS"
            and 0 <= receipt["retained_logical_bytes_observed_after_original_completion"] < 4 * 1024**3
            and 0 <= receipt["retained_entries"] <= 131072
            and receipt["sparse_files_metadata_checked"] == 9 and receipt["sparse_payload_reads"] == 0,
            "original Python cases and metadata-only sparse retention checks")


def checked_root_admission(config, qualification):
    receipt = decode(pinned(config["a2_capacity_admission"], 1048576))
    require(receipt["schema"] == "hepta.research.b2-capacity-external-admission.v1"
            and receipt["status"] == "ACCEPTED_FOR_FIXED_CAPACITY_DEPENDENCY"
            and receipt["formal_study_authorized"] is False and receipt["host"] == "pocket4"
            and receipt["five_gates"] == {k: "PASS" for k in ("H", "W", "R", "T", "O")}
            and receipt["new_Reader_native_or_official_calls"] == 0
            and receipt["historical_total_active_ns"] is None,
            "root-reviewed original metadata, not a new science or run authority")
    require(receipt["verifier_source"]["sha256"]
            == "d94c6c8351cfce13c9a4d5d0beea1b91db225d3e376bdcc48f8f741b8c58c63a"
            and receipt["checklist_sha256"]
            == "f2cac6c5abd35df0ec2ff6cea8df6d100181b61733f5a2b2aefec6a39ff137e9",
            "actual independent root metadata procedure")
    require(set(receipt["five_tested_module_pins"]) == set(MODULES),
            "exact inherited capacity-module frontier")
    for name, (size, checksum) in MODULES.items():
        original = _pin(receipt["five_tested_module_pins"][name])
        require((original["bytes"], original["sha256"]) == (size, checksum),
                "the actually qualified unchanged module " + name)
    values, raws = _originals(receipt)
    _process(receipt, values)
    _inner(config, receipt, values, raws, qualification)
    return receipt
