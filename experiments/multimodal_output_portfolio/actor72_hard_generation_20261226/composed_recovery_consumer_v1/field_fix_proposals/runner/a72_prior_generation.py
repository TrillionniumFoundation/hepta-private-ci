"""Post-normal admission for the separately executed hard-cache consumer.

Read only existing original artifacts. No target path, model, codec, native
worker, scientific constructor, or forward replay is used to establish this
ordinary provenance chain. It is not an unforgeable authorization mechanism.
"""
import json
from pathlib import Path
from actor72_io import read, record, save, write, identity, verify_archive, manifest


def _tool(raw):
    value = json.loads(raw)
    if type(value) is not dict or value.get("isError") is True:
        raise ValueError("Original successful normal tool envelope")
    blocks = value.get("content")
    if (type(blocks) is not list or len(blocks) != 1 or blocks[0].get("type") != "text"
            or type(blocks[0].get("text")) is not str):
        raise ValueError("One complete original normal JSON response")
    return json.loads(blocks[0]["text"])


def _bound_original(pin, expected_path, output, name, cap):
    if type(pin) is not dict or set(pin) != {"path", "bytes", "sha256"} or pin["path"] != str(expected_path):
        raise ValueError("Exact previously completed producer original location")
    raw = read(expected_path, cap, {k: pin[k] for k in ("bytes", "sha256")})
    write(output / name, raw)
    return raw


def admit_generation(source, profile_root, binding_raw, expected_binding_sha, output,
                     source_sha, executor_sha, published_commit):
    """All assertions precede restoration of the new actor24 Tree dataclasses."""
    source, profile_root, output = Path(source), Path(profile_root), Path(output)
    if identity(binding_raw)["sha256"] != expected_binding_sha or len(binding_raw) > 65536:
        raise ValueError("Actual root-supplied successful generation binding")
    binding = json.loads(binding_raw)
    required = {"schema", "source_commit", "source_manifest_sha256", "executor_manifest_sha256",
                "execution_authorized", "generation_root", "generation_job_id", "normal",
                "outer_receipt", "outer_archive"}
    if (type(binding) is not dict or set(binding) != required
            or binding["schema"] != "ndu.actor72.successful-generation-input.v2"
            or binding["source_commit"] != published_commit
            or binding["source_manifest_sha256"] != source_sha
            or binding["executor_manifest_sha256"] != executor_sha
            or binding["execution_authorized"] is not True):
        raise ValueError("Published new source and separately authorized consumer input")
    generation = profile_root / "first_hard_generation_q1"
    if binding["generation_root"] != str(generation):
        raise ValueError("Only the single frozen G output, never an old failed prefix")
    output.mkdir(parents=False, exist_ok=False)
    write(output / "ROOT_GENERATION_BINDING.original.json", binding_raw)
    normal = binding["normal"]
    if type(normal) is not dict or set(normal) != {"request", "start", "status", "logs"}:
        raise ValueError("Four complete original normal controls")
    raws = {}
    for name in ("request", "start", "status", "logs"):
        p = profile_root / "controls_generation" / ("NORMAL_" + name.upper() + ".original.json")
        raws[name] = _bound_original(normal[name], p, output,
            "NORMAL_" + name.upper() + ".original.json", 4 << 20)
    request, start, status, logs = json.loads(raws["request"]), _tool(raws["start"]), _tool(raws["status"]), _tool(raws["logs"])
    job = binding["generation_job_id"]
    if (type(job) is not str or not job or start.get("audit_recorded") is not True
            or start.get("reused") is not False or start.get("local_record_pending") is not False
            or start.get("launch", {}).get("ok") is not True or start["job"]["id"] != job
            or start["job"].get("launch_state") != "launched" or start["job"].get("launch_error") is not None):
        raise ValueError("Original once-only successful normal launch")
    for name in ("executable", "args", "cwd", "idempotency_key", "host"):
        if request.get(name) != start["job"].get(name):
            raise ValueError("Original requested normal command differs from launched command")
    if (request["host"] != "rog" or request["cwd"] != str(profile_root)
            or request["executable"] != "/usr/bin/python3.14"
            or request["idempotency_key"] != "ndu-actor72-hard-generation-first-q1-29c216-20261226"
            or request.get("timeout_seconds") != 300 or request.get("cpu_quota_percent") != 100
            or request.get("memory_max_bytes") != 2 << 30 or request.get("nice") != 15
            or request["args"][:3] != ["-I", "-B", str(profile_root / "execution" / "execute_actor72.py")]):
        raise ValueError("Frozen generation executable/profile/key")
    argv = request["args"][3:]
    if len(argv) % 2 or len(argv) != len(set(argv[::2])) * 2:
        raise ValueError("Explicit unique outer arguments")
    actual_args = dict(zip(argv[::2], argv[1::2]))
    expected_args = {"--role": "generate", "--source": str(profile_root / "source"),
        "--executor": str(profile_root / "execution"), "--output": str(generation),
        "--source-manifest": source_sha, "--executor-manifest": executor_sha,
        "--published-commit": published_commit,
        "--publication": str(profile_root / "ROOT_GENERATION_PUBLICATION.json")}
    if set(actual_args) != set(expected_args) | {"--publication-sha256"}:
        raise ValueError("No hidden producer input or additional output role")
    if any(actual_args[k] != v for k, v in expected_args.items()):
        raise ValueError("Frozen generation arguments changed")
    publication_raw = read(generation / "PUBLICATION.original.json", 262144)
    if identity(publication_raw)["sha256"] != actual_args["--publication-sha256"]:
        raise ValueError("Actual launched G publication bytes differ")
    p = json.loads(publication_raw)
    if (p.get("schema") != "ndu.actor72.hard-profile.publication.v2"
            or p.get("commit") != published_commit or p.get("source_manifest_sha256") != source_sha
            or p.get("executor_manifest_sha256") != executor_sha
            or p.get("authorize_once") != "first_hard_generation_q1"
            or p.get("generation_input_binding_sha256") is not None or p.get("automatic_retry") is not False):
        raise ValueError("Source-bound original G publication role")
    if (status.get("job_id") != job or status.get("state") != "succeeded" or status.get("exit_code") != 0
            or any(status.get(k) is not True for k in ("audit_recorded", "output_complete", "output_durable", "terminal_publication_confirmed"))
            or status.get("timed_out") is not False or status.get("cancelled") is not False
            or status.get("automatic_retry") is not False):
        raise ValueError("Successful complete durable original normal termination")
    if logs.get("job_id") != job or logs.get("audit_recorded") is not True:
        raise ValueError("Original normal logs belong to the completed producer")
    streams = {}
    for name in ("stdout", "stderr"):
        row = logs[name]; data = bytes.fromhex(row["bytes_hex"])
        if (row["offset"] != 0 or row["eof"] is not True or row["size"] != len(data)
                or row["next_offset"] != len(data) or len(data) > 1 << 20
                or status["log_bytes"][name] != {"seen": len(data), "stored": len(data)}
                or status["log_truncated"][name] is not False or status["log_synced"][name] is not True
                or status["log_errors"][name] is not None):
            raise ValueError("Full original normal byte streams with EOF and durability")
        write(output / ("normal." + name + ".original"), data); streams[name] = data
    receipt_raw = _bound_original(binding["outer_receipt"], generation.with_name(generation.name + ".OUTER_RECEIPT.json"),
        output, "GENERATION_OUTER_RECEIPT.original.json", 4 << 20)
    receipt = json.loads(receipt_raw)
    if (receipt.get("passed") is not True or receipt.get("error") is not None
            or receipt.get("finalization_errors") != [] or receipt.get("role") != "generate"):
        raise ValueError("Original completed G outer result")
    printed = json.loads(streams["stdout"].decode("utf-8"))
    if printed != receipt:
        raise ValueError("Original full normal stdout binds the outer receipt")
    archive_pin = binding["outer_archive"]
    archive = generation.with_name(generation.name + ".original.zip")
    if type(archive_pin) is not dict or set(archive_pin) != {"path", "bytes", "sha256"} or archive_pin["path"] != str(archive):
        raise ValueError("Exactly the original completed G archive")
    outer_check = verify_archive(generation, archive,
        {k: archive_pin[k] for k in ("bytes", "sha256")}, 2 << 30)
    if receipt["archive"]["archive_record"] != outer_check["archive_record"]:
        raise ValueError("Outer receipt and complete archive differ")
    local_sf = manifest(source, "SOURCE_MANIFEST.json", source_sha)
    generation_sf = manifest(generation / "source", "SOURCE_MANIFEST.json", source_sha)
    generation_ef = manifest(generation / "execution", "EXECUTOR_MANIFEST.json", executor_sha)
    if local_sf != generation_sf: raise ValueError("Consumer and producer source words differ")
    science = generation / "science"
    sr_raw = read(generation / "science.RECEIPT.json", 4 << 20)
    write(output / "GENERATION_SCIENCE_RECEIPT.original.json", sr_raw)
    sr = json.loads(sr_raw)
    if sr.get("passed") is not True or sr.get("error") is not None or sr.get("finalization_errors") != []:
        raise ValueError("Original scientific process closed without failure")
    science_check = verify_archive(science, generation / "science.original.zip",
        sr["archive"]["archive_record"], 1536 << 20)
    def metadata(name):
        raw = read(science / name, 16 << 20)
        write(output / ("GENERATION_" + name), raw)
        return json.loads(raw)
    result, process, original = metadata("RESULT.json"), metadata("PROCESS.json"), metadata("KERNEL_RESULT.original.json")
    source_after, readback = metadata("SOURCE_AFTER.json"), metadata("GENERATION_COMPLETE_READBACK.json")
    if (result.get("passed") is not True or result.get("role") != "generate"
            or result.get("source_manifest_sha256") != source_sha or result.get("published_commit") != published_commit
            or process.get("status") != "PASSED" or process.get("error") is not None
            or process.get("finalization_errors") != [] or source_after != {"files": generation_sf, "unchanged": True}
            or readback.get("passed") is not True or readback.get("actual_normal_archive_still_required") is not True
            or readback.get("captures_read") != 2514 or readback.get("hard_payloads") != 176
            or readback.get("hard_bundle_rows") != 44 or readback.get("target_read_count") != 8
            or readback.get("target_first_release_file_returns") != 8
            or readback.get("target_integrity_recheck_file_returns") != 8
            or readback.get("target_payload_physical_file_returns") != 16):
        raise ValueError("Complete new G source/typed-return/target-release success")
    env_raw = read(science / "ENVIRONMENT_BEFORE.json", 16 << 20)
    env = json.loads(env_raw)
    if env["runtime_job_id"] != job: raise ValueError("Actual scientific process inherited original normal job")
    loc = original["capture_names"]
    names = (loc["dynamic_tree"], loc["dynamic_emissions"], loc["dynamic_scores"],
             loc["generation_seal"], loc["target_release"])
    from n4_return_reader import read_captures
    from a72g_typed import decode_capture
    from actor72_hard_cache import nonactor_identity, retained_hard_projection_digest, PSI_SHA
    from actor72_support import PROFILE as CACHE_PROFILE, digest
    import natural400_adaptive_actor_core as core
    caps = dict(read_captures(science / "records", names))
    capture_rows = {}
    roles = ("tree", "emissions", "scores", "generation_seal", "target_release")
    for role, name in zip(roles, names):
        m = caps[name]["manifest"]
        if readback["capture_identities"][name]["manifest_sha256"] != m["frame"]["manifest_sha256"]:
            raise ValueError("Actual complete readback capture identity differs")
        capture_rows[role] = {"name": name, "manifest_sha256": m["frame"]["manifest_sha256"]}
    for role, operation in (("tree", "tree_forward"), ("emissions", "emit_all"),
                            ("scores", "score_tree"), ("target_release", "target_release")):
        called = caps[capture_rows[role]["name"]]["manifest"]["computation_returned"]
        if called.get("role") != "actual_return_before_any_assert" or called.get("operation") != operation:
            raise ValueError("Actual completed source operation for cache")
    # Classes are restored only now, after source/normal/archive/ACK evidence.
    tree = decode_capture(caps[names[0]], actual_actor24_classes=True)
    emitted, scored = decode_capture(caps[names[1]]), decode_capture(caps[names[2]])
    seal_row = decode_capture(caps[names[3]])
    if (type(tree) is not core.Tree or tree.identity != original["dynamic_tree_identity"]
            or tree.owner.identity != original["owner_identity"]
            or tree.initial_tape.source_manifest_sha256 != source_sha
            or seal_row["operation"] != "hard_generation_seal"
            or digest(seal_row["value"]) != original["generation_seal_sha256"]):
        raise ValueError("Complete original actor24 data, never a newly forged old Tree")
    tree.validate()
    projection = retained_hard_projection_digest(tree, emitted, scored)
    if projection != original["dynamic_hard_projection_sha256"]:
        raise ValueError("Full hard-quality/emission/source projection differs")
    admission = {"schema": "ndu.actor72.hard-cache-admission.v2", "profile": CACHE_PROFILE,
        "core_profile": core.PROFILE, "source_manifest_sha256": source_sha,
        "source_pins_sha256": record(source / "SOURCE_PINS.json", 1 << 20)["sha256"],
        "psi_source_sha256": PSI_SHA, "environment_identity_sha256": identity(env_raw)["sha256"],
        "split": "train", "context_ids": ["original-bank-train-8", "original-bank-train-9"],
        "target_law_scope": "singleton_original_target_quartet_per_row",
        "fee_scope": "frozen_exact_path_tariff_plus_fixed_root_extra_research_not_measured",
        "uniform_context_prior": True, "nonactor_identity": nonactor_identity(tree.owner),
        "initial_mode": tree.owner.initial_weights.mode, "tree_identity": tree.identity,
        "hard_projection_sha256": projection, "captures": capture_rows, "normal_job_id": job,
        "normal_status_sha256": identity(raws["status"])["sha256"],
        "archive_sha256": outer_check["archive_record"]["sha256"],
        "archive_manifest_sha256": outer_check["manifest"]["sha256"],
        "normal_complete_exit0": True, "complete_archive_verified": True,
        "all_source_words_verified": True, "all_generation_before_targets_verified": True,
        "all_target_sources_verified": True, "all_actual_return_captures_verified": True,
        "hardware_cost_calibrated": False}
    save(output / "ACTUAL_HARD_ADMISSION.json", admission)
    admission_raw = read(output / "ACTUAL_HARD_ADMISSION.json", 262144)
    summary = {"schema": "ndu.actor72.generation-consumption-readback.v2", "passed": True,
        "normal_job_id": job, "generation_root": str(generation),
        "outer_archive": outer_check, "science_archive": science_check,
        "capture_rows": capture_rows, "source_members": len(generation_sf),
        "executor_members": len(generation_ef), "hard_projection_sha256": projection,
        "admission": identity(admission_raw), "new_model_codec_target_scoring_calls": 0}
    save(output / "GENERATION_ADMISSION_READBACK.json", summary)
    return tree, emitted, scored, admission_raw, identity(admission_raw)["sha256"], summary
