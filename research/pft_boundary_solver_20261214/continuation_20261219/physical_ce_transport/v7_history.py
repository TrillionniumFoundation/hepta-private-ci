"""Fixed v6 retirement admission; no scientific or management operation."""

def verify_retired_v6_predecessor(core, raw, prior, protocol, retirement, registered, failed):
    """Admit only the fixed v6 stopped chain and its original local retirement."""
    need, sha, pin = core.need, core.sha, core.pin
    parse_json, canonical = core.parse_json, core.canonical
    verify_absence, verify_submit = core.verify_absence, core.verify_submit
    require_undispatched_job = core.require_undispatched_job
    BINDING_FIELDS, IDENTITY_FIELDS = core.BINDING_FIELDS, core.IDENTITY_FIELDS
    need(set(raw) == set(prior["files"]), "retired_v6_evidence_set")
    for name, spec in prior["files"].items():
        need(len(raw[name]) == spec["bytes"] and sha(raw[name]) == pin(spec["sha256"]),
             "retired_v6_evidence_hash_mismatch")
    run = prior["relative_run"]
    get = lambda name: raw[run + "/" + name]
    stopped = parse_json(get("STOPPED.json"))
    lines = get("LEDGER.jsonl").splitlines(keepends=True)
    kinds = ('supervisor_started', 'initial_deployment_attached', 'predecessor_undispatched_job_retirement_verified', 'registered_cpu_binding_verified', 'predecessor_failed_controller_stop_verified', 'science_owner_registration_verified', 'source_admission', 'training_admission', 'command_intent', 'command_pid', 'command_result', 'command_json', 'prepared_problem', 'command_intent', 'command_pid', 'command_result', 'command_json', 'round_request', 'command_intent', 'command_pid', 'command_result', 'command_json', 'owner_verified', 'command_intent', 'command_pid', 'command_result', 'command_json', 'command_intent', 'command_pid', 'command_result', 'command_json', 'colab_round_source', 'adapter_plan_intent', 'adapter_plan_verified', 'command_intent', 'command_pid', 'command_result', 'command_json', 'colab_key_absent', 'adapter_plan_intent', 'adapter_plan_verified', 'command_intent', 'command_pid', 'command_result', 'command_json', 'colab_job_identity', 'adapter_plan_intent', 'adapter_plan_verified', 'command_intent', 'command_pid', 'command_result', 'session_stopped')
    need(len(lines) == 52, "retired_v6_ledger_extent")
    previous, events = None, []
    for index, line in enumerate(lines):
        event = parse_json(line)
        need(line == canonical(event) and event.get("schema") == "pft.physical-ce.transport-event.v1"
             and event.get("sequence") == index and event.get("previous_sha256") == previous
             and event.get("kind") == kinds[index], "retired_v6_ledger_chain")
        previous = sha(line)
        events.append(event["data"])
    cost = stopped.get("cost", {})
    need(stopped.get("schema") == "pft.physical-ce.transport-stop.v1"
         and stopped.get("status") == "stopped" and stopped.get("error_type") == "Stopped"
         and stopped.get("reason") == "command_failed" and stopped.get("run_id") == prior["run_id"]
         and stopped.get("automatic_retry") is False and stopped.get("automatic_cancellation") is False
         and stopped.get("pending_signal") is None and stopped.get("signal_handler_observations") == 0
         and cost.get("local_commands") == 8 and cost.get("known_successful_cloud_jobs") == 0
         and cost.get("sum_known_cloud_process_wall_seconds") == 0
         and stopped.get("last_ledger_event_sha256") == previous
         and events[-1] == {k: v for k, v in stopped.items() if k != "last_ledger_event_sha256"},
         "retired_v6_stop_or_count_mismatch")
    started = parse_json(get("STARTED.json"))
    need(started.get("schema") == "pft.physical-ce.transport-start.v1"
         and started.get("run_id") == prior["run_id"]
         and started.get("transport_freeze_sha256") == prior["transport_freeze_sha256"]
         and started.get("source_check_complete") is False
         and sha(canonical(started.get("argv"))) == prior["started_argv_sha256"]
         and type(started.get("pid")) is int and started["pid"] > 0,
         "retired_v6_started_identity")
    expected_owner_registration = {
        "owner0": "rog", "owner1": "colab:" + protocol["provision_key"],
        "provision_key": protocol["provision_key"],
        "scientific_protocol_sha256": prior["scientific_protocol_sha256"],
        "scientific_freeze_sha256": prior["scientific_freeze_sha256"],
        "logical_origin_equals_actual_provision": True,
        "no_origin_alias_or_runtime_creation": True}
    need(events[0].get("run_id") == prior["run_id"]
         and events[0].get("transport_freeze_sha256") == prior["transport_freeze_sha256"]
         and events[0].get("scientific_freeze_sha256") == prior["scientific_freeze_sha256"]
         and events[1] == cost.get("initial_deployment_receipt")
         and events[2] == retirement and events[3] == registered and events[4] == failed
         and events[5] == expected_owner_registration
         and sha(canonical(events[6].get("science"))) == prior["scientific_freeze_sha256"]
         and sha(canonical(events[6].get("transport"))) == prior["transport_freeze_sha256"]
         and events[7] == protocol["predecessor_failed_preparation_stop"]["training_record"],
         "retired_v6_exact_historical_admissions")

    starts = (8, 13, 18, 23, 27, 34, 41, 48)
    stages = ("preparation", "controller_init", "rog_owner", "controller_ingest_0",
              "colab_source_build", "colab_inspect_key", "colab_submit", "colab_run")
    results, values = [], []
    for index, (start, stage) in enumerate(zip(starts, stages)):
        call_id = "%04d_%s" % (index, stage)
        intent, launched, result = events[start:start + 3]
        folder = "commands/" + call_id
        need(get(folder + "/RECEIPT.json") == canonical(result)
             and result.get("call_id") == call_id and result.get("stage") == stage
             and result.get("cwd") == prior["run_path"] + "/" + folder
             and sha(canonical(result.get("argv"))) == prior["command_argv_sha256"][call_id]
             and result.get("shell") is False
             and intent == {key: result.get(key) for key in
                            ("argv", "call_id", "context", "cwd", "limits", "shell", "stage")}
             and type(result.get("pid")) is int and result["pid"] > 0
             and launched == {"argv": result["argv"], "call_id": call_id,
                 "context": result["context"], "pid": result["pid"], "process_group": result["pid"]},
             "retired_v6_command_binding")
        exit_code = 2 if index == 7 else 0
        life = result.get("lifecycle", {})
        group = life.get("group_before_reap", {})
        need(result.get("state") == ("failed" if index == 7 else "succeeded")
             and result.get("returncode") == exit_code and result.get("reason") is None
             and result.get("local_process_group_stopped") is True
             and result.get("pending_signal") is None and result.get("signal_handler_observations") == 0
             and life.get("returncode") == exit_code and life.get("local_process_group_stopped") is True
             and life.get("leader_reaped") is True and life.get("leader_held") is False
             and life.get("errors") == [] and life.get("signals_sent") == []
             and group.get("method") == "proc_scan_while_leader_unreaped"
             and group.get("scan_complete") is True and group.get("running") is False
             and group.get("members") == [{"pid": result["pid"], "state": "Z"}],
             "retired_v6_known_command_stop_not_proven")
        for stream in ("stdout", "stderr"):
            payload = get(folder + "/" + stream + ".bin")
            need(result.get(stream) == {"path": prior["run_path"] + "/" + folder + "/" + stream + ".bin",
                 "bytes": len(payload), "sha256": sha(payload)}, "retired_v6_command_raw_binding")
        need(get(folder + "/stderr.bin") == b"", "retired_v6_unexpected_stderr")
        value = parse_json(get(folder + "/stdout.bin"))
        if index < 7:
            need(events[start + 3] == {"call_id": call_id, "value": value},
                 "retired_v6_command_json_binding")
        else:
            need(get(folder + "/stdout.bin") == canonical({
                "code": "fixed_cloud_runtime_no_longer_exists", "error": "IntegrityError"}),
                "retired_v6_run_error_not_exact")
        results.append(result)
        values.append(value)
    need(stopped.get("last_command_receipt") == results[-1]
         and cost.get("sum_local_command_wall_seconds") == sum(r["cost"]["wall_seconds"] for r in results)
         and cost.get("sum_local_command_cpu_seconds") == sum(
             r["cost"]["cpu_user_seconds"] + r["cost"]["cpu_system_seconds"] for r in results)
         and cost.get("local_command_stdout_bytes") == sum(r["stdout"]["bytes"] for r in results)
         and cost.get("local_command_stderr_bytes") == 0,
         "retired_v6_command_cost_binding")
    key = "pft-ce-" + events[0]["key_nonce"] + "-r000-o1"
    identity = stopped.get("original_identity")
    binding = verify_absence(values[5], key)
    need(binding == registered["binding"], "retired_v6_cpu_binding_changed")
    code = get("round_000/owner_1/COLAB_TASK.py")
    submitted = verify_submit(values[6], binding, code, protocol["runtime_source_sha256"]["remote_runner.py"])
    need(identity == {k: v for k, v in events[45].items() if k != "submission"}
         and identity.get("idempotency_key") == key
         and identity.get("provision_key") == prior["provision_key"]
         and identity.get("round") == 0 and identity.get("owner") == 1
         and identity.get("observed_job_id") == submitted["job_id"]
         and all(identity.get(k) == submitted[k] for k in IDENTITY_FIELDS)
         and events[45].get("submission") == submitted and stopped.get("original_keys") == [key]
         and events[38] == {"key": key, "binding": binding, "call_id": "0005_colab_inspect_key"}
         and events[31].get("wrapped_source_sha256") == sha(code)
         and events[31].get("request_sha256") == identity.get("request_sha256")
         and events[17].get("request_sha256") == identity.get("request_sha256")
         and events[22].get("owner") == 0 and events[22].get("request_sha256") == identity.get("request_sha256")
         and values[3].get("complete") is False
         and values[3].get("next", {}).get("waiting_owner") == 1
         and values[3]["next"].get("round") == 0,
         "retired_v6_original_owner_job_binding")


    for at in (33, 40, 47):
        plan = events[at]
        need(plan.get("release") == protocol["runtime_release"]
             and all(plan.get("bootstrap_chain", {}).get(name, {}).get("sha256") == item["sha256"]
                     for name, item in protocol["runtime_bootstrap"].items())
             and all(plan.get("reviewed_contract_sources", {}).get(name, {}).get("sha256") == digest
                     for name, digest in protocol["runtime_source_sha256"].items()
                     if name != "release_dispatcher.py"),
             "retired_v6_runtime_source_binding")
    prefix = [protocol["colab_cli"], protocol["account_alias"],
              "--provision-key", prior["provision_key"], "run"]
    observations = []
    for filename, tail in [
        (prior["observation_file"], ["inspect-key", "--key", key]),
        (prior["cancellation_file"], ["cancel", "--job-id", submitted["job_id"]])
    ]:
        outer = parse_json(raw[filename])
        need(outer.get("argv") == prefix + tail and outer.get("returncode") == 0
             and outer.get("scientific_execution_requested", False) is False and outer.get("stderr") == ""
             and outer.get("timeout", False) is False and isinstance(outer.get("stdout"), str),
             "retired_v6_external_observation_failed")
        observations.append((outer, parse_json(outer["stdout"].encode())))
    (inspect_outer, observed), (cancel_outer, cancelled) = observations
    need(observed.get("idempotency_key") == key and observed.get("found") is True
         and observed.get("ledger_present") is True and observed.get("absence_verified") is False
         and {k: observed.get(k) for k in BINDING_FIELDS} == binding
         and observed.get("job") == values[6]
         and observed.get("request") == {"artifacts": ["OWNER_RESPONSE.json"],
             "code_sha256": submitted["code_sha256"], "private_inputs": None,
             "runner_matches_current": True,
             "runner_sha256": protocol["runtime_source_sha256"]["remote_runner.py"],
             "wall_seconds": 120},
         "retired_v6_key_observation_binding")
    require_undispatched_job(observed["job"], submitted, "queued")
    require_undispatched_job(cancelled, submitted, "cancelled")
    changed = {"state", "cancel_requested_at", "local_only_cancel", "updated_at"}
    need({k: v for k, v in cancelled.items() if k not in changed}
         == {k: v for k, v in values[6].items() if k not in changed},
         "retired_v6_cancelled_job_changed")


    return {"run_id": prior["run_id"], "stop_sha256": sha(get("STOPPED.json")),
        "ledger_sha256": sha(get("LEDGER.jsonl")), "ledger_events": 52, "local_commands": 8,
        "original_keys": [key], "original_identity": identity, "original_binding": binding,
        "known_successful_cloud_jobs": 0, "original_job_state": "cancelled",
        "submit_attempts": 0, "dispatched_at": None, "local_only_cancel": True,
        "cloud_receipt": None, "cloud_execution_stopped": False,
        "all_local_process_groups_stopped": True, "old_owner0_response_reused": False,
        "prior_cost": cost, "prior_cost_is_separate_from_new_run": True,
        "external_inspect_wall_seconds": inspect_outer.get("wall_seconds"),
        "external_cancel_wall_seconds": cancel_outer.get("wall_seconds"),
        "observation_sha256": sha(raw[prior["observation_file"]]),
        "cancellation_sha256": sha(raw[prior["cancellation_file"]]),
        "scope": "fixed original queued zero-attempt job retired locally before claim/dispatch; "
                 "not a claim that an unknown remote process was killed; no old scientific response reused"}



def admit_history(core, protocol, source_root):
    """Read fixed historical evidence without subprocess or provider operations."""
    from pathlib import Path

    spec = protocol["historical_v6"]
    def source(name):
        item = spec[name]
        rel = Path(item["relative_path"])
        core.need(not rel.is_absolute() and ".." not in rel.parts, "history_source_relative_path")
        raw = core.regular_bytes(source_root / rel, 262144)
        core.need(len(raw) == item["bytes"] and core.sha(raw) == core.pin(item["sha256"]),
                  "history_source_hash_changed")
        return raw
    historical = core.parse_json(source("protocol"))
    science = core.parse_json(source("science_protocol"))
    prior = core.parse_json(source("retirement_manifest"))
    core.need(prior.get("schema") == "pft.physical-ce.v6-retirement-evidence.v1"
              and historical["provision_key"] == "pft-ce-ray-53fa14228509-cloud-v2"
              and prior["provision_key"] == historical["provision_key"]
              and historical["scientific_freeze_sha256"] == prior["scientific_freeze_sha256"]
              and core.sha(source("science_protocol")) == prior["scientific_protocol_sha256"]
              and science["colab_provision_key"] == historical["provision_key"]
              and ["rog", "colab:" + historical["provision_key"]] in science["owner_pairs"],
              "historical_v6_source_registration")

    def evidence(entry):
        root = core.safe_path(entry["evidence_root"])
        result = {}
        for name in entry["files"]:
            rel = Path(name)
            core.need(not rel.is_absolute() and ".." not in rel.parts, "history_evidence_relative_path")
            result[name] = core.regular_bytes(root / rel, 1048576)
        return result

    v4raw = evidence(historical["retired_queued_predecessor"])
    v4 = core.verify_retired_queued_predecessor(v4raw,
        historical["retired_queued_predecessor"], historical)
    cpu_spec = historical["registered_cpu"]
    create_raw = core.regular_bytes(Path(cpu_spec["create"]["path"]), 32768)
    bind_raw = core.regular_bytes(Path(cpu_spec["bind"]["path"]), 32768)
    cpu_v2 = core.verify_registered_cpu_binding(create_raw, bind_raw, cpu_spec, historical, v4)
    old_create = core.parse_json(core.parse_json(create_raw)["stdout"].encode())
    old_bind = core.parse_json(core.parse_json(bind_raw)["stdout"].encode())
    email = old_create.get("account_email")
    core.need(isinstance(email, str) and bool(email)
              and old_bind.get("account_email", "").casefold() == email.casefold(),
              "historical_cpu_account_mismatch")
    v5raw = evidence(historical["failed_controller_predecessor"])
    v5 = core.verify_failed_controller_predecessor(v5raw,
        historical["failed_controller_predecessor"], historical, v4, cpu_v2)
    v6raw = evidence(prior)
    v6 = verify_retired_v6_predecessor(core, v6raw, prior, historical, v4, cpu_v2, v5)
    return {"v4": v4, "cpu_v2": cpu_v2, "v5": v5, "v6": v6,
            "cpu_v2_account_sha256": core.sha(email.casefold().encode()),
            "v6_protocol": historical, "v6_spec": prior,
            "evidence": v6raw, "source_records": spec,
            "historical_cpu_is_separate_from_current": True}
