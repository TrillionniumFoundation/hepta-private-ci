"""Executed by the official SDK inside the selected cloud kernel.

The adapter prepends an immutable _HEPTA_PAYLOAD dictionary. This file alone
has no entry point and never authenticates or allocates a Colab runtime.
"""


def _hepta_phase_capture(payload):
    """New release identity: preserve a bound observational context only.

    Existing dispatcher routing continues to use unique runner source hashes.
    This context never changes resource, authentication or terminal authority.
    """
    capture = payload.get("phase_capture")
    if payload.get("private_inputs") is None:
        if capture is not None:
            raise ValueError("capture_without_private_inputs")
        return None
    if (not isinstance(capture, dict) or set(capture) != {
            "schema", "adapter_source_sha256", "sink_source_sha256"}
            or capture.get("schema") != "hepta-colab-stage-receipts-v1"
            or any(not isinstance(capture.get(key), str) or len(capture[key]) != 64
                   or any(c not in "0123456789abcdef" for c in capture[key])
                   for key in ("adapter_source_sha256", "sink_source_sha256"))):
        raise ValueError("invalid_phase_capture_context")
    return dict(capture)


def _hepta_chunk_transport_context(payload, capture):
    """Validate a source-bound declaration; this is not an observed PUT receipt.

    The unchanged normal adapter and private protocol remain responsible for
    authenticated transfer, complete archive readback and child input bytes.
    This runner declares its real multipart contract and binds the input
    manifest/archive and router identity to its own retained status receipts.
    """
    if payload.get("private_inputs") is None:
        return None
    if (not isinstance(capture, dict)
            or capture.get("schema") != "hepta-colab-stage-receipts-v1"
            or capture.get("adapter_source_sha256") !=
            "9a6570cbcf6cc08649dd1175fce23194b06b7b00133bd8331d24a36a6cdcce13"
            or capture.get("sink_source_sha256") !=
            "0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4"):
        raise ValueError("private_chunk_source_binding_mismatch")

    def hex_digest(value):
        return (isinstance(value, str) and len(value) == 64
                and all(c in "0123456789abcdef" for c in value))

    private = payload["private_inputs"]
    protocols = {
        "hepta-colab-private-inputs-v1":
            "c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae",
        "hepta-colab-private-inputs-cpu600-v1":
            "1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9",
    }
    if (not isinstance(private, dict)
            or private.get("schema") not in protocols
            or private.get("protocol_sha256") != protocols[private["schema"]]
            or not hex_digest(private.get("manifest_sha256"))):
        raise ValueError("private_chunk_protocol_or_manifest_binding")
    archive = private.get("archive")
    if (not isinstance(archive, dict) or set(archive) != {"bytes", "sha256"}
            or type(archive["bytes"]) is not int
            or not 0 < archive["bytes"] <= 9 << 20
            or not hex_digest(archive["sha256"])):
        raise ValueError("private_chunk_archive_declaration")
    binding = private.get("router_binding")
    if (not isinstance(binding, dict)
            or set(binding) != {"task_id", "intent_sha256", "account_identity_sha256"}
            or not isinstance(binding["task_id"], str) or not binding["task_id"]
            or not hex_digest(binding["intent_sha256"])
            or not hex_digest(binding["account_identity_sha256"])):
        raise ValueError("private_chunk_router_binding")
    chunk_bytes = 1 << 18
    count = (archive["bytes"] + chunk_bytes - 1) // chunk_bytes
    markers = [None] if count == 1 else list(range(1, count)) + [-1]
    return {
        "schema": "hepta-colab-private-archive-chunk-declaration-v1",
        "scope": "source_bound_declared_transport_not_observed_transfer",
        "adapter_source_sha256": capture["adapter_source_sha256"],
        "sink_source_sha256": capture["sink_source_sha256"],
        "private_protocol_sha256": private["protocol_sha256"],
        "manifest_sha256": private["manifest_sha256"],
        "archive": dict(archive), "router_binding": dict(binding),
        "transport": "authenticated_jupyter_contents",
        "chunk_bytes": chunk_bytes, "maximum_put_attempts": count,
        "expected_chunk_markers": markers,
        "single_block_omits_chunk_field": count == 1,
        "automatic_chunk_retry": False,
        "whole_archive_readback_required": True,
        "observed_chunk_success_claimed": False,
    }


def _hepta_public_resource_contract(payload):
    """Validate the fixed public work-file contract before claim or child."""
    if not {"resource_contract", "max_work_file_bytes"}.intersection(payload):
        return None
    if payload.get("private_inputs") is not None:
        raise ValueError("public_resource_private_inputs_forbidden")
    import hashlib
    import json
    value = {"schema": "hepta-colab-resource-v2",
             "name": "public-ml-600s-work1g-art32m-v1",
             "limits": {"max_wall_seconds": 600,
                        "max_artifact_bytes": 32 << 20,
                        "max_output_bytes": 8 << 20,
                        "max_work_file_bytes": 1 << 30}}
    canonical = lambda item: json.dumps(item, sort_keys=True, separators=(",", ":"),
                                        allow_nan=False).encode()
    expected = value | {"sha256": hashlib.sha256(canonical(value)).hexdigest()}
    if (not isinstance(payload.get("resource_contract"), dict)
            or canonical(payload["resource_contract"]) != canonical(expected)):
        raise ValueError("public_resource_contract_mismatch")
    for name in ("max_artifact_bytes", "max_output_bytes", "max_work_file_bytes"):
        if type(payload.get(name)) is not int or payload[name] != value["limits"][name]:
            raise ValueError("public_resource_limit_mismatch")
    if type(payload.get("wall_seconds")) is not int or not 1 <= payload["wall_seconds"] <= 600:
        raise ValueError("public_resource_wall_limit")
    return expected


def _hepta_private600_resource_contract(payload):
    """One explicit private600 pair, with unchanged private byte caps."""
    import json
    expected = {"schema":"hepta-colab-resource-private-v1","name":"private-ml-cpu600-as16g-art96m-v1","limits":{"max_wall_seconds":600,"max_artifact_bytes":100663296,"max_output_bytes":8388608,"max_work_file_bytes":4194304},"sha256":"5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625"}
    canonical = lambda item: json.dumps(item, sort_keys=True, separators=(",", ":"),
                                        allow_nan=False).encode()
    declaration = payload.get("private_inputs")
    if (not isinstance(declaration, dict)
            or declaration.get("schema") != "hepta-colab-private-inputs-cpu600-v1"
            or declaration.get("protocol_sha256") != "1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9"
            or canonical(payload.get("resource_contract")) != canonical(expected)):
        raise ValueError("private600_resource_protocol_pair_mismatch")
    if type(payload.get("wall_seconds")) is not int or payload["wall_seconds"] != 600:
        raise ValueError("private600_resource_wall_limit")
    for name in ("max_artifact_bytes", "max_output_bytes", "max_work_file_bytes"):
        if type(payload.get(name)) is not int or payload[name] != expected["limits"][name]:
            raise ValueError("private600_resource_limit_mismatch")
    return expected


def _hepta_validate_resources(payload):
    """Reject malformed resource payloads before any remote claim or child."""
    for name, maximum in (("wall_seconds", 3600),
                          ("max_artifact_bytes", 128 << 20),
                          ("max_output_bytes", 128 << 20)):
        value = payload.get(name)
        if type(value) is not int or not 1 <= value <= maximum:
            raise ValueError("invalid_resource_" + name)
    if payload["max_output_bytes"] > payload["max_artifact_bytes"]:
        raise ValueError("output_budget_exceeds_artifact_budget")
    if (isinstance(payload.get("private_inputs"), dict)
            and payload["private_inputs"].get("schema") == "hepta-colab-private-inputs-cpu600-v1"):
        return _hepta_private600_resource_contract(payload)
    return _hepta_public_resource_contract(payload)


def _hepta_main(payload):
    resource_contract = _hepta_validate_resources(payload)
    capture = _hepta_phase_capture(payload)
    transport = _hepta_chunk_transport_context(payload, capture)
    import hashlib
    import json
    import os
    from pathlib import Path, PurePosixPath
    import signal
    import stat
    import subprocess
    import sys
    import time
    import traceback

    identity = {k: payload[k] for k in (
        "job_id", "payload_sha256", "endpoint", "kernel_id", "session_id"
    )}
    receipt_context = {"phase_capture": capture, "private_archive_transport": transport} if capture is not None else {}
    resource_context = {"resource_contract": resource_contract} if resource_contract is not None else {}
    receipt_context.update(resource_context)
    root = Path(payload["remote_dir"])
    # Refuse every symlink ancestor before and after creating the owned root.
    for candidate in (root, *root.parents):
        if candidate.is_symlink():
            raise RuntimeError("receipt_path_is_symlink")
    root.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    for candidate in (root, *root.parents):
        if candidate.is_symlink():
            raise RuntimeError("receipt_path_is_symlink")
    try:
        root.mkdir(mode=0o700)
    except FileExistsError:
        # A duplicate dispatch can only inspect the original receipt. Even if
        # it crashed before request.json appeared, it must never run again.
        existing = root / "request.json"
        if not existing.is_file():
            raise RuntimeError("claim_exists_without_request")
        observed = json.loads(existing.read_text())
        if any(observed.get(k) != v for k, v in identity.items()):
            raise RuntimeError("remote_claim_identity_mismatch")
        if resource_contract is not None and observed.get("resource_contract") != resource_contract:
            raise RuntimeError("remote_claim_resource_contract_mismatch")
        if observed.get("phase_capture") != capture:
            raise RuntimeError("remote_claim_capture_mismatch")
        if transport is not None and observed.get("private_archive_transport") != transport:
            raise RuntimeError("remote_claim_transport_context_mismatch")
        print(json.dumps({**identity, "duplicate_claim": True}))
        return

    def atomic_json(name, value):
        target = root / name
        tmp = root / (name + ".tmp")
        with open(tmp, "x", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, target)

    def group_live(pgid):
        # Signal 0 is resolved in this process's PID namespace, unlike a
        # potentially inherited /proc mount. A missing group is decisive.
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        try:
            if int(Path("/proc/self").resolve().name) != os.getpid():
                return True  # Cannot safely interpret a foreign /proc mount.
        except (OSError, ValueError):
            return True
        # In the matching namespace, zombies cannot do further computation.
        for proc in Path("/proc").iterdir():
            if not proc.name.isdigit():
                continue
            try:
                fields = (proc / "stat").read_text().rsplit(")", 1)[1].split()
                if int(fields[2]) == pgid and fields[0] != "Z":
                    return True
            except (FileNotFoundError, ProcessLookupError, PermissionError,
                    ValueError, IndexError):
                continue
        return False

    def stop_group(proc):
        for sig, grace in ((signal.SIGTERM, 3.0), (signal.SIGKILL, 3.0)):
            if proc.poll() is None or group_live(proc.pid):
                try:
                    os.killpg(proc.pid, sig)
                except ProcessLookupError:
                    pass
            deadline = time.monotonic() + grace
            while time.monotonic() < deadline:
                proc.poll()
                if proc.returncode is not None and not group_live(proc.pid):
                    return True
                time.sleep(0.05)
        proc.poll()
        return proc.returncode is not None and not group_live(proc.pid)

    def digest_file(path):
        h = hashlib.sha256()
        size = 0
        with open(path, "rb") as stream:
            while chunk := stream.read(1024 * 1024):
                h.update(chunk)
                size += len(chunk)
        return h.hexdigest(), size

    atomic_json("request.json", {**identity, **receipt_context,
        "code_sha256": payload["code_sha256"], "created_at": time.time()})
    work = root / "work"
    work.mkdir(mode=0o700)
    script = root / "code.py"
    encoded = payload["code"].encode("utf-8")
    if hashlib.sha256(encoded).hexdigest() != payload["code_sha256"]:
        raise RuntimeError("code_hash_mismatch")
    if (resource_contract is not None
            and resource_contract["name"] == "private-ml-cpu600-as16g-art96m-v1"):
        code_fd = os.open(script, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(code_fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
    else:
        with open(script, "xb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
    initial = {**identity, **receipt_context, "state": "starting", "started_at": time.time(),
        "cloud_execution_stopped": False, "execution_started": False}
    atomic_json("status.json", initial)
    proc = None
    reason = None
    state = "failed"
    stopped = True
    exit_code = None
    private_inputs = None
    with open(root / "stdout.bin", "xb", buffering=0) as stdout, \
         open(root / "stderr.bin", "xb", buffering=0) as stderr:
        try:
            work_file_limit = (payload["max_work_file_bytes"] if resource_contract is not None
                               else payload["max_artifact_bytes"])
            bootstrap = ("import resource,runpy,sys; "
                f"resource.setrlimit(resource.RLIMIT_FSIZE, ({work_file_limit}, "
                f"{work_file_limit})); "
                "runpy.run_path(sys.argv[1], run_name='__main__')")
            if payload.get('private_inputs') is not None:
                private_inputs = stage_before_child(payload, work)
                bootstrap = child_bootstrap(payload, work, private_inputs)
            proc = subprocess.Popen([sys.executable, "-u", "-c", bootstrap, str(script)],
                cwd=work, stdout=stdout, stderr=stderr, start_new_session=True)
            initial.update(state="running", execution_started=True,
                           cloud_pid=proc.pid, cloud_process_group=proc.pid)
            atomic_json("status.json", initial)
            print(json.dumps({**identity, "state": "running"}), flush=True)
            deadline = time.monotonic() + payload["wall_seconds"]
            while proc.poll() is None:
                cancel_path = root / "cancel.request.json"
                if cancel_path.is_file():
                    try:
                        cancellation = json.loads(cancel_path.read_text())
                    except (OSError, ValueError):
                        cancellation = None
                    if cancellation and all(cancellation.get(k) == v
                                            for k, v in identity.items()):
                        reason = "cancel_requested"
                        break
                if time.monotonic() >= deadline:
                    reason = "wall_time_limit"
                    break
                if max(os.fstat(stdout.fileno()).st_size,
                       os.fstat(stderr.fileno()).st_size) > payload["max_output_bytes"]:
                    reason = "output_size_limit"
                    break
                time.sleep(0.1)
            if reason or group_live(proc.pid):
                stopped = stop_group(proc)
            else:
                proc.wait()
                stopped = not group_live(proc.pid)
            exit_code = proc.returncode
            # A short-lived child can exit between polls, and descendants can
            # write while their group is stopping. Validate the final sizes
            # before a zero exit code is allowed to become success.
            if reason is None and max(os.fstat(stdout.fileno()).st_size,
                                      os.fstat(stderr.fileno()).st_size) > payload["max_output_bytes"]:
                reason = "output_size_limit"
            if not stopped:
                state = "unknown"
                reason = "process_group_still_live"
            elif reason == "cancel_requested":
                state = "cancelled"
            elif reason == "wall_time_limit":
                state = "timed_out"
            elif reason == "output_size_limit":
                state = "failed"
            else:
                state = "succeeded" if exit_code == 0 else "failed"
        except KeyboardInterrupt:
            reason = "kernel_interrupt"
            stopped = stop_group(proc) if proc is not None else True
            exit_code = proc.returncode if proc is not None else None
            state = "cancelled" if stopped else "unknown"
        except BaseException as exc:
            # Details belong to the user's raw stderr, not local transport logs.
            stderr.write(traceback.format_exc().encode("utf-8"))
            stopped = stop_group(proc) if proc is not None else True
            exit_code = proc.returncode if proc is not None else None
            reason = type(exc).__name__
            state = "failed" if stopped else "unknown"
        finally:
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())

    if private_inputs is not None and stopped:
        try:
            stage_after_child(payload, work, private_inputs)
        except BaseException:
            state, reason = 'failed', 'private_inputs_or_attestation_changed'
    entries = {}
    artifact_errors = []
    for name, file_path in (("stdout", root / "stdout.bin"),
                            ("stderr", root / "stderr.bin")):
        sha, size = digest_file(file_path)
        entries[name] = {"remote_path": str(file_path), "sha256": sha, "size": size}
    for name in payload["artifacts"]:
        relative = PurePosixPath(name)
        path = work.joinpath(*relative.parts)
        try:
            if relative.is_absolute() or any(p in ("", ".", "..") for p in relative.parts):
                raise ValueError("invalid_artifact_path")
            cursor = work
            for part in relative.parts:
                cursor = cursor / part
                if cursor.is_symlink():
                    raise ValueError("artifact_symlink")
            info = path.stat()
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("artifact_not_regular")
            if info.st_size > payload["max_artifact_bytes"]:
                raise ValueError("artifact_too_large")
            sha, size = digest_file(path)
            entries[name] = {"remote_path": str(path), "sha256": sha, "size": size}
        except (OSError, ValueError) as exc:
            artifact_errors.append({"artifact": name, "error": type(exc).__name__})
    if artifact_errors and state == "succeeded":
        state, reason = "failed", "artifact_contract_failed"
    manifest = {**identity, **resource_context, "entries": entries, "errors": artifact_errors}
    atomic_json("artifacts.json", manifest)
    manifest_sha, manifest_size = digest_file(root / "artifacts.json")
    final = {**initial, "state": state, "reason": reason,
        "finished_at": time.time(), "exit_code": exit_code,
        "cloud_execution_stopped": bool(stopped),
        "cloud_process_group_alive": not bool(stopped),
        "artifact_manifest_sha256": manifest_sha,
        "artifact_manifest_size": manifest_size}
    atomic_json("status.json", final)
    print(json.dumps({**identity, "state": state,
                      "cloud_execution_stopped": bool(stopped)}), flush=True)


if "_HEPTA_PAYLOAD" in globals():
    _hepta_main(_HEPTA_PAYLOAD)

