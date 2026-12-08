"""Read-only audit of the one completed actual task; never executes its code."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile
import time


ARCHIVE_SHA = "fdcfebe3d9a41bcee90fd955b6dec4edbcdf4354eb0e1d3316674288e00c8f64"
INDEX_SHA = "94635ce6810015246621d705a9ae59fd9a2eaca7b07f7434b022e852c50be1b9"
ARTIFACT_SHA = "9a2429551c286d96555b804bd6059b994591e591f3e28d7ea15f1f3cd639a773"
SOURCE_COMMIT = "35a10925c69c8592b66d546f64bc83aeffc564a0"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(archive):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    raw = archive.read_bytes()
    require(len(raw) == 238108 and sha(raw) == ARCHIVE_SHA, "complete archive pin")
    with tarfile.open(archive, "r:gz") as stream:
        members = stream.getmembers()
        require(len(members) == 114, "complete public member count")
        names = [member.name for member in members]
        require(len(set(names)) == len(names), "duplicate archive member")
        require(all(member.isfile() and not PurePosixPath(member.name).is_absolute()
                    and ".." not in PurePosixPath(member.name).parts for member in members),
                "regular bounded relative archive members")
        files = {member.name: stream.extractfile(member).read() for member in members}
    require(sha(files["INDEX.json"]) == INDEX_SHA, "original complete index")
    index = json.loads(files["INDEX.json"])["members"]
    require(set(index) - set(files) == {"execution/world.sqlite"}, "only private SQLite excluded")
    require(set(files) - set(index) == {"INDEX.json"}, "unindexed public member")
    for name, content in files.items():
        if name != "INDEX.json":
            require(index[name] == {"bytes": len(content), "sha256": sha(content)},
                    "complete original bytes: " + name)
    obj = lambda name: json.loads(files[name])
    returned = obj("ORIGINAL-RETURN.json")
    result = obj("execution/RESULT.json")
    require(returned["source_commit"] == SOURCE_COMMIT and returned["source_unchanged"], "source pin")
    require(returned["result"] == "PASS" and returned["returncode"] == 0
            and returned["original_result"] == result, "complete actual return join")
    require(files["OWNER.stdout"] == files["execution/RESULT.json"] and not files["OWNER.stderr"],
            "original owner streams")
    require(all(result["gates"].values()) and len(result["gates"]) == 9, "all nine declared gates")
    require(sha(files["execution/inputs/ORIGINAL-ARTIFACT.json"]) == ARTIFACT_SHA
            and len(files["execution/inputs/ORIGINAL-ARTIFACT.json"]) == 22405, "unchanged complete prior")
    require(sum(name.startswith("execution/public-code/") for name in files) == 13,
            "exact thirteen public consumer files")
    require(result["native_authority"] is False and result["independent_science_n"] == 0
            and result["adoption"] == "NO_ADOPTION" and result["qualified_risk"] is None,
            "unanchored engineering boundary")
    require(result["new_fits"] == result["neural_forwards"] == result["new_training_labels"] == 0,
            "no fit, neural forward or new scientific label")
    expected_operations = ["read", "stage", "read", "commit", "read"]
    expected_decisions = ["CONDITIONAL_STAGE_PROPOSAL", "AWAIT_FRESH_STAGE_READ",
                          "CONDITIONAL_COMMIT_PROPOSAL", "AWAIT_FRESH_GOAL_READ", "OBSERVED_GOAL_STOP"]
    source_ids, pids, arithmetic, child_cpu = set(), set(), 0, 0.0
    for position, (operation, status) in enumerate(zip(expected_operations, expected_decisions), 1):
        prefix = f"execution/worker/child-{position:02}"
        attempt_name = f"execution/worker/ATTEMPT-{position:02}.json"
        body_name = f"execution/public/source-{position:02}.json"
        attempt = obj(attempt_name)
        tool = obj(f"execution/worker/TOOL-RETURN-{position:02}.json")
        admission = obj(f"execution/owner/ADMISSION-{position:02}.json")
        body = obj(body_name)
        decision = obj(f"execution/worker/DECISION-{position:02}.json")
        request = json.loads(attempt["raw_request_utf8"])
        require(request["operation"] == operation and body["request"]["operation"] == operation,
                "actual fixed request sequence")
        require(sha(attempt["raw_request_utf8"].encode()) == attempt["raw_request_sha256"]
                == admission["raw_request_sha256"], "complete request join")
        require(admission["original_attempt_sha256"] == sha(files[attempt_name])
                and admission["original_response_sha256"] == sha(canonical(tool["response"]))
                and admission["public_body_sha256"] == sha(files[body_name]), "owner public join")
        require(admission["journal_join"] == "exact_complete_record" and admission["problem"] is None,
                "original owner journal admission")
        require(tool["response_status"] == "RETURNED" and tool["problem"] is None
                and body["observation"]["outcome"] == tool["response"]["receipt"]["outcome"]
                and body["observation"]["resolution"] == "new", "actual returned exposure")
        require(decision["status"] == status and decision["observed_prefix_length"] == position,
                "decision uses only received prefix")
        if position > 1:
            previous = files[f"execution/worker/DECISION-{position - 1:02}.json"]
            # The owner's contract pins canonical decision JSON without the
            # newline used only by the saved DECISION file; both bytes stay indexed.
            require(attempt["previous_public_decision_sha256"] == sha(canonical(json.loads(previous))),
                    "previous decision join")
        process, launch = obj(prefix + "/PROCESS.json"), obj(prefix + "/LAUNCH.json")
        require(process == result["original_processes"][position - 1]
                and process["returncode"] == 0 and not process["timed_out"]
                and process["response_status"] == "COMPLETED", "complete actual cold child")
        require(sha(files[prefix + "/STDOUT.bin"]) == process["stdout_sha256"]
                and sha(files[prefix + "/STDERR.bin"]) == process["stderr_sha256"]
                and sha(files[prefix + "/STDIN.bin"]) == launch["request_sha256"]
                and len(files[prefix + "/STDIN.bin"]) == launch["request_bytes"], "exact child streams")
        require(launch["argv"][1:4] == ["-I", "-S", "-B"], "original isolated interpreter options")
        if operation in ("stage", "commit"):
            require(request["arguments"]["expected_version"] == 0
                    and request["arguments"]["expected_stage_revision"] == (position - 2) // 2,
                    "both original state and stage CAS counters")
        source_ids.add(body["source_id"])
        pids.add(process["pid"])
        arithmetic += decision["checkpoint_arithmetic_function_evaluations"] + decision["conditional_arithmetic_evaluations"]
        child_cpu += process["cpu_seconds"]
    require(len(source_ids) == len(pids) == 5, "five distinct actual sources and cold children")
    require(arithmetic == result["known_returned_consumer_arithmetic_evaluations"] == 440,
            "all returned consumer derivation categories")
    require(abs(child_cpu - result["complete_reaped_child_cpu_seconds"]) < 1e-12,
            "child CPU counted exactly once")
    final = obj("execution/owner/FINAL-SNAPSHOT.json")
    require(final["requests"] == final["exposures"] == 5 and final["quarantined"] == 0,
            "complete original task counts")
    require(final["world"] == [{"object_key": "a", "stage_revision": 2, "staged_base": None,
                                "staged_value": None, "value": 34, "version": 1}], "actual final state")
    require(body["observation"]["outcome"]["value"] == 34
            and body["observation"]["outcome"]["staged_value"] is None
            and decision["next_action"] is None, "stop from final fresh goal and clean-stage read")
    return {"schema": "hepta.actual-current-task.complete-public-root-audit.v1", "result": "PASS",
            "archive_sha256": ARCHIVE_SHA, "archive_bytes": len(raw), "indexed_original_files": len(index),
            "verified_public_original_files": len(files) - 1, "archive_members": len(files),
            "private_original_excluded": ["execution/world.sqlite"],
            "verified_public_original_bytes": sum(len(raw) for name, raw in files.items() if name != "INDEX.json"),
            "actual_original_tool_calls_verified": 5, "actual_original_cold_children_verified": 5,
            "known_owner_derivations": result["known_completed_owner_derivation_evaluations"],
            "known_consumer_derivations": arithmetic, "new_executions_by_audit": 0,
            "native_authority": False, "independent_science_n": 0, "adoption": "NO_ADOPTION",
            "read_only_audit_wall_ns": time.perf_counter_ns() - started,
            "read_only_audit_cpu_ns": time.process_time_ns() - cpu}


if __name__ == "__main__":
    import sys
    source = Path(sys.argv[1])
    value = audit(source)
    destination = source.with_name("COMPLETE-PUBLIC-ARCHIVE-AUDIT.json")
    with destination.open("x") as output:
        json.dump(value, output, ensure_ascii=False, indent=2, sort_keys=True)
        output.write("\n")
    print(json.dumps(value, ensure_ascii=False, sort_keys=True))
