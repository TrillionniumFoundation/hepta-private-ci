"""Whole local Kaggle delivery -> original RetainedBatch interface; no RPC/science."""
from pathlib import Path
import cloud_collection as C
import kaggle_receipts as K

OWNER = tuple("owner/"+n+".json" for n in
    ("OWNER_REQUEST", "OWNED_LAUNCH", "OWNED_PROCESS", "PROCESS_RESULT", "OWNER_RESULT"))
BOOT = ("BOOTSTRAP_RESULT.json", "BOOTSTRAP_OWNER.stdout", "BOOTSTRAP_OWNER.stderr")
LOGS = ("logs/STDOUT.log", "logs/STDERR.log")


def limit(name):
    if name in C.NAMES[:29]: return 64<<20
    if name == "retained/CURRENT_WORLD.bin": return 32<<20
    if name in LOGS+BOOT[1:]: return 8<<20
    if name in C.NAMES[30:] or name == "retained/MANIFEST.pending": return 4<<20
    return 1<<20


def owner_qualification(metadata, ack, expected, job, profile):
    """Success requires outer ACK, complete owned group and matching whole original files."""
    bootstrap = C.decode(metadata[BOOT[0]])
    if (bootstrap["schema"] != "hepta-upper-kaggle-bootstrap-v1"
            or bootstrap["request_id"] != expected["request_id"] or bootstrap["original_code"] != job["code"]
            or bootstrap["scientific_qualification_requires_final_console_ack"] is not True):
        raise ValueError("original bootstrap identity")
    for key in ("scientific_qualified", "cleanup_unknown", "aggregate_cost_complete"):
        if type(bootstrap[key]) is not bool or type(ack[key]) is not bool:
            raise ValueError("unambiguous success/unknown/cost observations")
    if ack["scientific_qualified"] is not True:
        # This authenticates a failed delivery, never supplies512 arrays to a science consumer.
        return False, bootstrap, None
    if (bootstrap["scientific_qualified"] is not True or bootstrap["cleanup_unknown"] is not False
            or bootstrap["aggregate_cost_complete"] is not True or bootstrap["owner_reaped"] is not True
            or not K.count(bootstrap["owner_exit_code"], 0) or bootstrap["owner_timed_out"] is not False
            or bootstrap["supervision_errors"] or bootstrap["export_tree_read_permitted"] is not True
            or ack["cleanup_unknown"] is not False or ack["aggregate_cost_complete"] is not True
            or C.number(ack["waited_cpu_prefix_seconds"]) > 480
            or C.number(ack["wall_before_final_print_seconds"]) > 595
            or C.number(bootstrap["waited_owner_cpu_seconds"]) > ack["waited_cpu_prefix_seconds"]
            or C.number(bootstrap["wall_before_manifest"]) > ack["wall_before_final_print_seconds"]):
        raise ValueError("final independent bootstrap/ACK cost and termination")
    config, launch, observed, process, owner = (C.decode(metadata[n]) for n in OWNER)
    expected_config = dict(mode="FROZEN_ORIGINAL", request_id=expected["request_id"],
        ordinal=expected["ordinal"], original_code=job["code"],
        scientific_protocol_sha256=profile["scientific_protocol_sha256"])
    if K.canonical(config) != K.canonical(expected_config):
        raise ValueError("exact original owner request, not a manufactured mode")
    if (launch["schema"] != "hepta-upper-kaggle-owned-launch-v1" or launch["provider"] != "kaggle"
            or launch["request_sha256"] != C.pin(metadata[OWNER[0]])["sha256"]
            or launch["original_code"] != job["code"] or launch["no_automatic_retry"] is not True
            or process["launch_sha256"] != C.pin(metadata[OWNER[1]])["sha256"]
            or process["schema"] != "hepta-upper-kaggle-owned-process-result-v1"
            or process["terminal"] != "SUCCEEDED" or not K.count(process["child_exit_code"], 0)
            or process["child_signal"] is not None or process["child_reaped"] is not True
            or process["cleanup_certain"] is not True or process["process_group_terminated"] is not True
            or process["scientific_cost_complete"] is not True or process["group_confirmed"] is not True
            or process["error"] is not None or process["cleanup_error"] is not None
            or process["close_errors"] or process["orphan_receipts"]
            or C.number(process["scientific_cpu_seconds"]) > 480
            or C.number(process["scientific_wall_seconds"]) > 540):
        raise ValueError("whole scientific group exit/reap/cleanup and actual costs")
    pid = process["pid"]
    if (not K.count(pid) or pid <= 0 or observed != dict(pid=pid, pgid=pid,
            pidfd_open=True, group_confirmed=True, handshake=dict(pid=pid, pgid=pid))):
        raise ValueError("original child-owned process group handshake")
    if (owner["schema"] != "hepta-upper-kaggle-owner-v1" or owner["mode"] != "FROZEN_ORIGINAL"
            or owner["request_id"] != expected["request_id"] or owner["ordinal"] != expected["ordinal"]
            or owner["original_code"] != job["code"]
            or owner["scientific_protocol_sha256"] != profile["scientific_protocol_sha256"]
            or owner["process"] != process or owner["owner_qualified"] is not True
            or owner["scientific_complete"] is not True or owner["delivery_error"] is not None
            or C.number(owner["whole_cpu_seconds"]) > 480
            or C.number(owner["owner_wall_before_receipt_seconds"]) > 585):
        raise ValueError("original complete owner source and delivery chain")
    return True, bootstrap, owner


def science_logs(metadata, job):
    stdout = [C.decode(x) for x in metadata[LOGS[0]].splitlines() if x]
    exits = [C.decode(x) for x in metadata[LOGS[1]].splitlines()
             if x.startswith(b'{"bootstrap_exit_observed"')]
    if len(stdout) != 1 or len(exits) != 1:
        raise ValueError("one original scientific body/exit observation")
    body, tail = stdout[0], exits[0]
    if (body["schema"] != "hepta-upper-cloud-body-result-v1" or body["body_completed"] is not True
            or (body["fit"], body["domain"]) != (job["fit"], job["domain"])
            or not K.count(body["complete_worlds"], 512) or tail["bootstrap_exit_observed"] is not True
            or tail["error"] is not None or C.number(tail["cpu_seconds"]) > 480
            or C.number(tail["wall_seconds"]) > 540
            or C.number(body["cpu_prefix_seconds"]) > tail["cpu_seconds"]
            or C.number(body["wall_prefix_seconds"]) > tail["wall_seconds"]):
        raise ValueError("original512 scientific completion and final source clock")
    return body, tail


def collect_local(directory, originals, expected, profile_raw, job, consume, work,
                  budget=lambda:None, prefix=None):
    """Only the externally authenticated launcher can vouch for these original response bytes.

    A false ACK returns a complete hash-only failure prefix, with zero consumer calls.
    A true ACK supplies verified original files once, in the unchanged RetainedBatch order.
    Caller-owned prefix is updated before each budget checkpoint; no files are written here.
    """
    prefix = {} if prefix is None else prefix
    prefix.update(verified_files={}, callbacks_completed=0, completed=False,
                  provider_authentication_performed_here=False)
    bound = K.bind(originals, expected, profile_raw, job, work, budget)
    records, files = bound["records"], bound["files"]
    ack, console_pin = K.console(originals["logs"], expected["log_receipts"], records["status"], work, budget)
    prefix.update(final_ack=ack, provider_console=console_pin)
    root = Path(directory)
    if not root.is_absolute() or root.is_symlink() or root.resolve() != root or records["download"]["directory"] != str(root):
        raise ValueError("original immutable formal download directory")
    allowed = set(C.NAMES+OWNER+BOOT+LOGS+(K.MANIFEST, "retained/MANIFEST.pending"))
    if not set(files) <= allowed:
        raise ValueError("unexpected producer output, never silently omitted")
    total = 0
    def read(name):
        nonlocal total
        budget()
        raw = C.read_entry(root/name, files[name], limit(name), work, lambda: None)
        prefix["verified_files"][name] = files[name]; total += len(raw)
        if total > 512<<20: raise ValueError("complete output512MiB ceiling")
        budget()
        return raw
    manifest_raw = read(K.MANIFEST); manifest = C.decode(manifest_raw)
    entries = manifest["files"]
    if (manifest["schema"] != "hepta-artifact-manifest-v1" or manifest["request_id"] != expected["request_id"]
            or not isinstance(entries, list) or len(entries) != len(files)-1):
        raise ValueError("complete producer manifest identity")
    declared = {}
    for row in entries:
        name = K.path_name(row["path"])
        if name in declared: raise ValueError("duplicate producer manifest path")
        declared[name] = K.valid_pin({k:row[k] for k in ("bytes", "sha256")})
    if (declared != {k:v for k,v in files.items() if k != K.MANIFEST}
            or ack["delivery_manifest_written"] is not True or ack["artifact_manifest"] != C.pin(manifest_raw)
            or not K.count(ack["output_count"], len(files)) or not K.count(ack["retained_bytes"], records["download"]["total_bytes"])):
        raise ValueError("provider HTTP files, producer manifest and final console agree exactly")
    metadata = {name:read(name) for name in sorted(set(files)-set(C.NAMES)-{K.MANIFEST, "retained/MANIFEST.pending"})}
    if sum(len(metadata.get(n,b"")) for n in LOGS) > 8<<20:
        raise ValueError("whole scientific stdout/stderr allowance")
    qualified, bootstrap, owner = owner_qualification(metadata, ack, expected, job, bound["profile"])
    if qualified and set(files) != set(C.NAMES+OWNER+BOOT+LOGS+(K.MANIFEST,)):
        raise ValueError("successful original delivery must contain every32 scientific files")
    body, tail = science_logs(metadata, job) if qualified else (None, None)
    pins = {}; groups = declared_bytes = 0
    for name in C.NAMES[29:]+C.NAMES[:29]+("retained/MANIFEST.pending",):
        if name not in files: continue
        raw = read(name); declared_bytes += len(raw)
        if name.endswith(".frames"): groups += len(raw)
        if groups > 448<<20 or declared_bytes > (492 if not qualified else 488)<<20:
            raise ValueError("original group/declared capacity, including explicit failure pending file")
        if qualified:
            if owner["retention"][name.removeprefix("retained/")] != files[name]:
                raise ValueError("complete owner retention differs from final whole bytes")
            C.tick(work, budget, "retained_callbacks_attempted"); consume(name, raw)
            prefix["callbacks_completed"] += 1; C.tick(work, budget, "retained_callbacks_completed")
            pins[name] = files[name]
    if total != records["download"]["total_bytes"] or prefix["verified_files"] != files:
        raise ValueError("every formal whole object must be read and authenticated")
    commitments = dict(receipts=expected["receipts"], log_receipts=expected["log_receipts"], profile=K.PROFILE_PIN)
    result = dict(schema="hepta-upper-kaggle-collected-local-v1", record_sha256=K.hashed(commitments),
        status="COMPLETE_FOR_ORIGINAL_SEMANTIC_READBACK" if qualified else "FAILED_SCIENCE_PREFIX_VERIFIED",
        artifacts=pins, body=body, bootstrap_exit=tail, local_consistency_complete=qualified,
        original_provider_authenticity_checked_here=False, provider_terminal="COMPLETE",
        original_receipts=commitments, complete_download_files=files, provider_console=console_pin,
        final_console_ack=ack, owner_bootstrap=bootstrap, scientific_qualified=qualified,
        completed_worlds_not_inferred_from_provider_COMPLETE=True,
        semantic512_verification_performed_here=False, next_batch_authorized=False,
        model_calls=0, graph_builds=0, policy_DPs=0, entropy_draws=0, production_adoptions=0)
    C.tick(work, budget, "kaggle_complete_local_collections_verified")
    prefix["completed"] = True
    return result
