"""Readonly admission of the one immutable FAILED producer, never a replay.

No successful-G claim is made here. A separate successful complete readonly
verifier must be admitted before these returns can enter the new C profile.
"""
import json
from pathlib import Path
from actor72_io import read, write, save, identity, record, verify_archive, manifest

G_PROFILE = Path("/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1/followup_actor72_hard_generation_v1/full_profile_v2")
G_OUTPUT = G_PROFILE / "first_hard_generation_q1"
G_JOB = "1a2b565350d-d253-387ab"
G_COMMIT = "8bff6e715a365f39e899da537f7232f4304987a1"
G_SOURCE = "3f70d9e082908ad0166e1dbcf7d3eca99f77945b3f8591fe6301348f0033328b"
G_EXECUTOR = "33c041094e064cdf2d3a68f0a3985433e9174ba3b3ae1b4039446a47fe5b3cf0"
G_ARCHIVE = {"bytes": 241625458, "sha256": "bb8d663a00d3d11cf420f79c9cc9a72eb1420fbb292249d47f9669971f6d276f"}
G_SCIENCE_ARCHIVE = {"bytes": 120485987, "sha256": "081ff9cff570da0c97236d369fe1e9d267a98f1d69dbb7e69dd26fbb8ec64e4c"}
G_PUBLICATION = {"bytes": 753, "sha256": "7380fac8e65fc683abbcbd202d60a5197e48665752feb261ba5b7f11322d3143"}
G_REQUEST = {"bytes": 1628, "sha256": "b66ace0302ece5217b28497cdacb7a16e0afdfedb6925f74caee9eb5a471642f"}
G_FRAMES = {"bytes": 105854172, "sha256": "6dbf9e751c48d57b572735d511b71d8d80bf0bea06012d747f5f36f3f24b0351"}


def tool_value(raw):
    value = json.loads(raw)
    if type(value) is not dict or value.get("isError") is True:
        raise ValueError("Complete actual normal tool envelope")
    blocks = value.get("content")
    if (type(blocks) is not list or len(blocks) != 1 or blocks[0].get("type") != "text"
            or type(blocks[0].get("text")) is not str):
        raise ValueError("One complete original normal JSON response")
    return json.loads(blocks[0]["text"])


def pinned(pin, output, label, cap, *, under=None, exact_path=None):
    if type(pin) is not dict or set(pin) != {"path", "bytes", "sha256"}:
        raise ValueError("Exact bounded original file pin")
    p = Path(pin["path"])
    if (not p.is_absolute() or ".." in p.parts
            or under is not None and not p.is_relative_to(under)
            or exact_path is not None and p != exact_path):
        raise ValueError("Approved original location")
    raw = read(p, cap, {k: pin[k] for k in ("bytes", "sha256")})
    write(output / label, raw)
    return raw


def normal_originals(pins, output, prefix, job, state, exit_code, *, under):
    if type(pins) is not dict or set(pins) != {"request", "start", "status", "logs"}:
        raise ValueError("Four complete original normal controls")
    raws = {n: pinned(pins[n], output, prefix + "_" + n.upper() + ".original.json",
                       4 << 20, under=under) for n in ("request", "start", "status", "logs")}
    request = json.loads(raws["request"])
    start, status, logs = (tool_value(raws[n]) for n in ("start", "status", "logs"))
    if (type(job) is not str or not job or start.get("audit_recorded") is not True
            or start.get("reused") is not False or start.get("local_record_pending") is not False
            or start.get("launch", {}).get("ok") is not True or start["job"]["id"] != job
            or start["job"].get("launch_state") != "launched" or start["job"].get("launch_error") is not None):
        raise ValueError("Original once-only actual normal launch")
    for n in ("executable", "args", "cwd", "idempotency_key", "host"):
        if request.get(n) != start["job"].get(n):
            raise ValueError("Original requested and launched normal command differ")
    if (status.get("job_id") != job or status.get("state") != state or status.get("exit_code") != exit_code
            or any(status.get(k) is not True for k in ("audit_recorded", "output_complete", "output_durable", "terminal_publication_confirmed"))
            or status.get("timed_out") is not False or status.get("cancelled") is not False
            or status.get("automatic_retry") is not False or logs.get("job_id") != job
            or logs.get("audit_recorded") is not True):
        raise ValueError("Actual complete durable normal termination, with its original outcome")
    streams = {}
    for n in ("stdout", "stderr"):
        row = logs[n]; data = bytes.fromhex(row["bytes_hex"])
        if (row["offset"] != 0 or row["eof"] is not True or row["size"] != len(data)
                or row["next_offset"] != len(data) or len(data) > 1 << 20
                or status["log_bytes"][n] != {"seen": len(data), "stored": len(data)}
                or status["log_truncated"][n] is not False or status["log_synced"][n] is not True
                or status["log_errors"][n] is not None):
            raise ValueError("Full original normal streams, including EOF and durability")
        write(output / (prefix + "." + n + ".original"), data); streams[n] = data
    return {"raws": raws, "request": request, "start": start, "status": status,
            "logs": logs, "streams": streams, "job_id": job}


def verify_original_failed_G(binding, output, local_source):
    expected_keys = {"profile_root", "job_id", "source_commit", "source_manifest_sha256",
                     "executor_manifest_sha256", "normal", "outer_receipt", "science_receipt"}
    if (type(binding) is not dict or set(binding) != expected_keys
            or binding["profile_root"] != str(G_PROFILE) or binding["job_id"] != G_JOB
            or binding["source_commit"] != G_COMMIT or binding["source_manifest_sha256"] != G_SOURCE
            or binding["executor_manifest_sha256"] != G_EXECUTOR):
        raise ValueError("Only the one frozen failed G, never another partial producer")
    normal = normal_originals(binding["normal"], output, "ORIGINAL_G_NORMAL", G_JOB,
                              "failed", 1, under=Path("/home/qian-qi/work/ndu-actor72-g-failure-readonly-29c21622-20261226-v1/inputs"))
    req = normal["request"]
    if identity(normal["raws"]["request"]) != G_REQUEST:
        raise ValueError("Original G exact requested bytes")
    if (req["host"] != "rog" or req["executable"] != "/usr/bin/python3.14"
            or req["cwd"] != str(G_PROFILE) or req["timeout_seconds"] != 300
            or req["cpu_quota_percent"] != 100 or req["memory_max_bytes"] != 2 << 30
            or req["nice"] != 15
            or req["idempotency_key"] != "ndu-actor72-hard-generation-first-q1-29c216-20261226"):
        raise ValueError("Original G normal resources and unique key")
    pub_raw = read(G_OUTPUT / "PUBLICATION.original.json", 262144, G_PUBLICATION)
    write(output / "ORIGINAL_G_PUBLICATION.json", pub_raw)
    pub = json.loads(pub_raw)
    if (pub["commit"] != G_COMMIT or pub["source_manifest_sha256"] != G_SOURCE
            or pub["executor_manifest_sha256"] != G_EXECUTOR
            or pub["authorize_once"] != "first_hard_generation_q1"):
        raise ValueError("Frozen original G publication")
    outer_raw = pinned(binding["outer_receipt"], output, "ORIGINAL_G_OUTER_RECEIPT.json", 4 << 20,
        exact_path=G_OUTPUT.with_name(G_OUTPUT.name + ".OUTER_RECEIPT.json"))
    science_raw = pinned(binding["science_receipt"], output, "ORIGINAL_G_SCIENCE_RECEIPT.json", 4 << 20,
        exact_path=G_OUTPUT / "science.RECEIPT.json")
    outer, sr = json.loads(outer_raw), json.loads(science_raw)
    if (outer.get("passed") is not False or sr.get("passed") is not False
            or outer.get("role") != "generate" or sr.get("role") != "generate"
            or outer.get("finalization_errors") != [] or sr.get("finalization_errors") != []
            or outer.get("error", {}).get("type") != "RuntimeError"
            or outer["error"]["message"] != "Actual child did not complete successfully"
            or sr.get("error", {}).get("type") != "KeyError"
            or sr["error"]["message"] != "'manifest_sha256'"):
        raise ValueError("Both immutable failed receipts and their exact known failure")
    if json.loads(normal["streams"]["stdout"].decode("utf-8")) != outer:
        raise ValueError("Original normal stdout and failed outer receipt differ")
    outer_check = verify_archive(G_OUTPUT, G_OUTPUT.with_name(G_OUTPUT.name + ".original.zip"), G_ARCHIVE, 2 << 30)
    science = G_OUTPUT / "science"
    science_check = verify_archive(science, G_OUTPUT / "science.original.zip", G_SCIENCE_ARCHIVE, 1536 << 20)
    for receipt, checked in ((outer, outer_check), (sr, science_check)):
        a = receipt["archive"]
        if (a["archive_record"] != checked["archive_record"] or a["preservation_passed"] is not True
                or a["full_member_sha_and_eof_crc_checked"] is not True
                or a["within_fixed_cap"] is not True or a["errors"] != []):
            raise ValueError("Complete preserved original archive, without treating it as science PASS")
    sf = manifest(G_OUTPUT / "source", "SOURCE_MANIFEST.json", G_SOURCE)
    ef = manifest(G_OUTPUT / "execution", "EXECUTOR_MANIFEST.json", G_EXECUTOR)
    for n, expected, origin in (("ORIGINAL_G_SOURCE_MANIFEST.json", G_SOURCE, G_OUTPUT / "source/SOURCE_MANIFEST.json"),
                                ("ORIGINAL_G_EXECUTOR_MANIFEST.json", G_EXECUTOR, G_OUTPUT / "execution/EXECUTOR_MANIFEST.json")):
        raw = read(local_source / "bindings" / n, 1 << 20)
        if identity(raw)["sha256"] != expected or raw != read(origin, 1 << 20):
            raise ValueError("Original manifest text is not the frozen ancestry")
    def metadata(name):
        raw = read(science / name, 16 << 20)
        write(output / ("ORIGINAL_G_" + name), raw)
        return json.loads(raw)
    process, failure = metadata("PROCESS.json"), metadata("FAILURE.json")
    kernel, counts, close = metadata("KERNEL_RESULT.original.json"), metadata("ACTUAL_COUNTS.json"), metadata("CLOSE_RETURN.original.json")
    after, captures = metadata("SOURCE_AFTER.json"), metadata("CAPTURE_LOCATORS.json")
    expected_setup = {"source": True, "environment": True, "study_returned": True,
                      "group_closed": True, "complete_readback": False, "prior_generation_admitted": False}
    if (process["status"] != "FAILED" or process["finalization_errors"] != []
            or process["setup"] != expected_setup or failure != process["error"]
            or failure != sr["error"] or failure.get("type") != "KeyError"
            or failure.get("message") != "'manifest_sha256'"
            or 'a72g_readback.py\", line 54' not in failure["traceback"]
            or process["scientific_return_received"] is not True or counts["setup"] != expected_setup
            or after != {"files": sf, "unchanged": True}):
        raise ValueError("Only the known post-study/post-close readonly field failure is admissible")
    from a72g_contract import GENERATION_CALLS
    expected = dict(GENERATION_CALLS, input_gate_admission=1, bank_postcheck=1)
    c = counts["counts"]
    if (sum(expected.values()) != 1342 or any(c[k] != 1342 for k in
            ("actual_returned_calls", "recorded_return_calls", "durable_return_calls"))
            or c["pending_return_ids"] or c["logging_errors"] or c["open_call_ids"]
            or kernel.get("status") != "PASSED" or kernel["cache_normal_admission_produced"] is not False
            or kernel["source_old_GM_decoded"] != 0):
        raise ValueError("All actual paid producer returns and no premature cache")
    if (close["status"] != "ACKNOWLEDGED_COMPLETE" or close["error"] is not None
            or close["storage_failed"] is not False
            or any(close[k] != 2514 for k in ("captures_recorded", "captures_durable"))
            or any(close[k] != 322 for k in ("events_recorded", "events_durable"))
            or any(close["frontier"][k] != 2836 for k in ("completed_frames", "durable_frames"))
            or close["pending_capture_names"] or close["pending_content_records"]
            or close["pending_array_cache_entries"] or close["failed_frames_recorded"]
            or close["failed_frames_durable"]
            or {k: close["file"][k] for k in ("bytes", "sha256")} != G_FRAMES
            or record(science / "records" / close["file"]["name"], 768 << 20) != G_FRAMES):
        raise ValueError("Original complete durable group frontier and full frames")
    env_raw = read(science / "ENVIRONMENT_BEFORE.json", 16 << 20)
    write(output / "ORIGINAL_G_ENVIRONMENT_BEFORE.json", env_raw)
    if json.loads(env_raw)["runtime_job_id"] != G_JOB:
        raise ValueError("Original scientific process and actual normal job")
    return {"normal": normal, "source_files": sf, "executor_files": ef,
            "outer_archive": outer_check, "science_archive": science_check,
            "original": kernel, "counts": counts, "close": close,
            "capture_locators": captures, "environment_raw": env_raw,
            "original_G_status": "FAILED", "original_G_exit_code": 1,
            "new_generation_calls": 0, "original_C_actual_calls": 0}
