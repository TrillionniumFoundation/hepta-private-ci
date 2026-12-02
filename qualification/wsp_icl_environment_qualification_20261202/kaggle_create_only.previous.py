"""Targetless Kaggle creation: no existing notebook ID/slug is sent.

Original full-list submission remains byte-identical in kaggle_jobs. New CLI
requests use a distinct no-target SaveKernel protocol, proven by an actual
private QuickSave creation with version 1. Lost acknowledgements remain UNKNOWN
and are never repeated, even when the generated ref is not found. Legacy
records remain readable under their original identities.
"""
from kaggle_jobs import *

PROTOCOL = "SaveKernel.targetless-new-title.v1"
GPU_IMAGE = 'gcr.io/kaggle-gpu-images/python@sha256:de153e6d303881930c51286216393d56f56b26458d0661350305a1e8144eea01'


def create_only_preflight(record):
    username=record["account"].get("username")
    if record["account"].get("authenticated") is not True or not isinstance(username,str) or not re.fullmatch(r"[A-Za-z0-9_-]+",username):
        raise AdapterError("ACCOUNT_UNVERIFIED","An introspected account is required.")
    if not re.fullmatch(re.escape(username)+r"/hepta-[a-z0-9-]+",record["notebook_ref"]):
        raise AdapterError("CREATE_ONLY_REF_INVALID","Targetless title must be bound to the selected owner.")
    if record.get("creation_protocol") != PROTOCOL or not re.fullmatch(r"[a-f0-9]{32}",record.get("request_nonce","")):
        raise AdapterError("CREATE_ONLY_PROTOCOL_UNBOUND","New requests require their original nonce and protocol.")
    return {"method":PROTOCOL,"existing_notebook_id_sent":False,"existing_notebook_slug_sent":False,
        "full_inventory_used":False,"all_pages_completed":False,"atomic_create_only":False,
        "server_must_ack_version":1,"random_title_nonce_bits":96}


def submission_readiness(transport, *, request_id=None):
    if request_id is not None: checked_request_id(request_id)
    result={"schema":"hepta-kaggle-readiness-v1","provider":"kaggle","observed_at":now(),
        "ready":False,"request_id":request_id,"request_id_is_correlation_only":True,
        "authorization_verified":False,"readiness_scope":"authentication_and_targetless_creation_protocol",
        "creation_protocol":PROTOCOL,"inventory_verified":False,"quota_checked":False,
        "cloud_mutation_performed":False,"allocation_guaranteed":False,"submission_must_recheck":True,
        "new_notebook_only":True,"existing_notebook_update_supported":False}
    try:
        account=transport.account();result["account"]=account
        result["authorization_verified"]=account.get("authenticated") is True
        username=account.get("username")
        if not result["authorization_verified"] or not isinstance(username,str) or not re.fullmatch(r"[A-Za-z0-9_-]+",username):
            raise AdapterError("ACCOUNT_UNVERIFIED","Provider authentication is not confirmed.")
        result["ready"]=True
    except AdapterError as exc:result["error"]=exc.as_dict()
    return scrub(result)


def typed_not_found(error, action):
    return (error.status == 404 and error.details.get("api_error_code") == 404
            and error.details.get("api_error_status") == "NOT_FOUND"
            and error.details.get("rpc_action") == action)




def canonical_explicit_session(response):
    """Require all explicit session-ID spellings in one response to agree."""
    ids = []
    for key in ("kernelSessionId", "kernel_session_id"):
        value = response.get(key)
        if value is not None:
            session_id = positive_int(value)
            if session_id is None:
                raise AdapterError("CANONICAL_TITLE_SESSION_INVALID", "Explicit session ID is not positive.")
            ids.append(session_id)
    nested = response.get("kernelSession")
    if nested is not None:
        if not isinstance(nested, dict):
            raise AdapterError("CANONICAL_TITLE_SESSION_INVALID", "Nested session identity is malformed.")
        value = nested.get("id")
        if value is not None:
            session_id = positive_int(value)
            if session_id is None:
                raise AdapterError("CANONICAL_TITLE_SESSION_INVALID", "Nested session ID is not positive.")
            ids.append(session_id)
    if len(set(ids)) > 1:
        raise AdapterError("SESSION_IDENTITY_CONFLICT", "Explicit session identities disagree.")
    return ids[0] if ids else None


def canonical_title_ack(record, receipts):
    """Resolve only the known truncated-stem boundary using original SaveKernel ACKs.

    This does not normalize an arbitrary reference, inspect a latest version, or
    infer a remote object from its source alone. No original receipt means no
    recovery, and every retained response must prove the same original identity.
    """
    if record.get("creation_protocol") != PROTOCOL or record.get("submission_state") not in {"UNKNOWN", "SUBMITTING"}:
        return None
    create_only_preflight(record)
    request_id = checked_request_id(record.get("request_id"))
    username, nonce = record["account"]["username"], record["request_nonce"]
    stem = re.sub(r"[^a-z0-9]+", "-", request_id.lower()).strip("-")[:18]
    # Slicing an already normalized stem is the sole source of this boundary.
    if len(stem) != 18 or not stem.endswith("-"):
        return None
    requested = username + "/hepta-" + stem + "-" + nonce[:24]
    actual = username + "/hepta-" + stem[:-1] + "-" + nonce[:24]
    if record["notebook_ref"] != requested:
        raise AdapterError("CANONICAL_TITLE_ORIGINAL_TARGET_MISMATCH", "Record is not the original generated title.")
    if (record.get("provider") != "kaggle" or record.get("remote_submission_state") != "MAY_HAVE_BEEN_SENT"
            or record.get("remote_effect_unknown") is not True
            or any(record.get(k) is not None for k in ("notebook_version", "kernel_id", "kernel_session_id"))):
        raise AdapterError("CANONICAL_TITLE_RECORD_NOT_UNBOUND", "Only an original unbound targetless submission can be recovered.")
    intent = record.get("intent", {})
    if (positive_int(record["account"].get("user_id")) is None or intent.get("is_private") is not True
            or not re.fullmatch(r"[a-f0-9]{64}", str(intent.get("source_sha256", "")))
            or digest(intent) != record.get("input_digest")):
        raise AdapterError("CANONICAL_TITLE_INTENT_MISMATCH", "The original intent digest is not intact.")
    proven, sessions = [], set()
    for sequence, payload in receipts:
        if not isinstance(payload, dict) or positive_int(sequence) is None:
            raise AdapterError("CANONICAL_TITLE_ACK_INVALID", "Durable response identity is malformed.")
        for camel, snake in (("versionNumber", "version_number"), ("kernelId", "kernel_id"),
                             ("kernelSessionId", "kernel_session_id")):
            if camel in payload and snake in payload and positive_int(payload[camel]) != positive_int(payload[snake]):
                raise AdapterError("CANONICAL_TITLE_ACK_CONFLICT", "Response aliases disagree.")
        version = positive_int(attr(payload, "versionNumber", "version_number"))
        kernel_id = positive_int(attr(payload, "kernelId", "kernel_id"))
        if (payload.get("error") or version != 1 or kernel_id is None
                or bound_response_ref(payload.get("ref"), actual) != actual
                or ("url" in payload and payload["url"] != "https://www.kaggle.com/code/" + actual)):
            raise AdapterError("CANONICAL_TITLE_ACK_CONFLICT", "Original response does not prove the exact account, nonce and first version.")
        session_id = canonical_explicit_session(payload)
        if session_id is not None:
            sessions.add(session_id)
        proven.append((actual, sequence, payload, kernel_id))
    if len(sessions) > 1:
        raise AdapterError("SESSION_IDENTITY_CONFLICT", "Original SaveKernel responses identify different sessions.")
    if not proven:
        return None
    if len({row[3] for row in proven}) != 1:
        raise AdapterError("SUBMISSION_RECEIPT_CONFLICT", "Durable original responses identify different notebook IDs.")
    return proven[0]


class CreateOnlyKaggleAdapter(KaggleAdapter):
    def reservation_absence(self, request_id):
        """Observe the exact original target; do not alter the provider ledger."""
        with self.ledger.locked(request_id):
            record = self.ledger.load(request_id)
            account = self._account_for(record)
            create_only_preflight(record)
            stem = re.sub(r"[^a-z0-9]+", "-", request_id.lower()).strip("-")[:18]
            target = account["username"] + "/hepta-" + stem + "-" + record["request_nonce"][:24]
            if record["notebook_ref"] != target or record.get("request_id") != request_id:
                raise AdapterError("RETIREMENT_TARGET_MISMATCH", "The ledger does not identify the original target.")
            if (record.get("submission_state") not in {"SUBMITTING", "UNKNOWN"}
                    or record.get("remote_submission_state") != "MAY_HAVE_BEEN_SENT"
                    or record.get("notebook_version") is not None or record.get("kernel_id") is not None
                    or record.get("kernel_session_id") is not None or self.ledger.submission_responses(request_id)):
                raise AdapterError("RETIREMENT_SUBMISSION_NOT_ELIGIBLE", "An acknowledged version must remain collectible.")

            params = self.ref_params(record, pinned=False)
            try:
                self.transport.call("status", params)
            except RemoteError as exc:
                if not typed_not_found(exc, "status"):
                    raise
            else:
                raise AdapterError("RETIREMENT_SESSION_PRESENT", "The original target still has a provider status.")

            try:
                self.transport.call("get", params)
            except RemoteError as exc:
                if typed_not_found(exc, "get"):
                    notebook_lookup = "typed_not_found"
                elif (exc.status == 403 and exc.details.get("api_error_status") == "PERMISSION_DENIED"
                      and exc.details.get("denied_permission") == "kernelSessions.get"):
                    # A masked lookup is not evidence of notebook absence.
                    original = record.get("last_error") or {}
                    details = original.get("details") or {}
                    if (original.get("code") != "HTTP_ERROR" or details.get("rpc_action") != "submit"
                            or details.get("http_status") != 400 or details.get("api_error_code") != 400
                            or details.get("api_error_status") != "INVALID_ARGUMENT"):
                        raise AdapterError("RETIREMENT_NOTEBOOK_VISIBILITY_UNVERIFIED",
                                           "A masked target with an ambiguous submission cannot be retired.")
                    notebook_lookup = "masked_with_original_validation_rejection"
                else:
                    raise
            else:
                raise AdapterError("RETIREMENT_NOTEBOOK_PRESENT", "The original notebook still exists.")

            inventory = verified_owned_notebook_inventory(self.transport, account, target=target, observe_redacted=True)
            return {"schema": "hepta-kaggle-reservation-absence-v1", "request_id": request_id,
                    "account": account, "notebook_ref": target, "observed_at": now(),
                    "source_sha256": record["intent"]["source_sha256"],
                    "timeout_seconds": record["intent"]["timeout_seconds"],
                    "session_lookup": "typed_not_found", "notebook_lookup": notebook_lookup, "inventory": inventory}

    def receipt(self,record,**extra):
        result=super().receipt(record,**extra)
        if "creation_protocol"in record:result["creation_protocol"]=record["creation_protocol"]
        if "canonical_title_binding" in record:
            result["canonical_title_binding"] = record["canonical_title_binding"]
        return result

    def resume(self, request_id):
        # Keep original legacy reconciliation. No remote write is reachable here.
        with self.ledger.locked(request_id):
            record = self.ledger.load(request_id)
            if record.get("creation_protocol") == PROTOCOL:
                receipts = self.ledger.submission_responses(request_id)
                for _, payload in receipts:
                    if positive_int(attr(payload, "versionNumber", "version_number")) not in (None, 1):
                        raise AdapterError("CREATE_ONLY_ACK_VERSION_CONFLICT", "Original targetless response did not prove a first version.")
                recovered = canonical_title_ack(record, receipts)
                if recovered is not None:
                    account = self._account_for(record)
                    if (account.get("authenticated") is not True
                            or positive_int(account.get("user_id")) != positive_int(record["account"].get("user_id"))):
                        raise AdapterError("ACCOUNT_MISMATCH", "Original introspected account ID is not confirmed.")
                    actual_ref, sequence, acknowledged, kernel_id = recovered
                    source = self.ledger.source(request_id)
                    if hash_file(source, max_bytes=MAX_SOURCE)["sha256"] != record["intent"]["source_sha256"]:
                        raise AdapterError("SOURCE_IDENTITY_MISMATCH", "Retained original source differs from its intent.")
                    candidate = dict(record, notebook_ref=actual_ref, notebook_version=1, kernel_id=kernel_id)
                    pinned = self.transport.call("get", self.ref_params(candidate))
                    self._check_source_identity(candidate, pinned)
                    canonical_explicit_session(pinned)
                    for _, original_response in receipts:
                        self._bind_explicit_session(candidate, original_response, "SaveKernel.all_durable_responses")
                    self._bind_explicit_session(candidate, pinned, "GetKernel.pinned.response")
                    original_ref = record["notebook_ref"]
                    invalid = {k: v for k, v in acknowledged.items() if k.startswith("invalid") and v}
                    candidate["submission_state"] = "ACCEPTED_WITH_INVALID_INPUTS" if invalid else "ACCEPTED"
                    candidate["remote_submission_state"] = "ACKNOWLEDGED"
                    candidate["remote_effect_unknown"] = False
                    candidate.pop("last_error", None)
                    if invalid:
                        candidate["invalid_inputs"] = scrub(invalid)
                    candidate["canonical_title_binding"] = {
                        "protocol": "SaveKernel.targetless-truncated-stem-boundary.v1",
                        "original_requested_reference": original_ref,
                        "provider_acknowledged_reference": actual_ref,
                        "original_request_id": request_id,
                        "original_nonce": record["request_nonce"],
                        "original_input_digest": record["input_digest"],
                        "original_source_sha256": record["intent"]["source_sha256"],
                        "original_submit_receipt_sequence": sequence,
                        "original_submit_receipt_sequences": [number for number, _ in receipts],
                        "all_submit_responses_sha256": digest(receipts),
                        "submit_response_sha256": digest(acknowledged),
                        "pinned_response_sha256": digest(pinned),
                        "remote_submission_replayed": False,
                    }
                    self.ledger.event(candidate, "original_targetless_title_identity_reconciled",
                                      candidate["canonical_title_binding"])
                    result = self._status(candidate)
                    result.update(remote_submission_replayed=False, reconciled=True,
                                  canonical_title_binding=candidate["canonical_title_binding"])
                    return result
        return super().resume(request_id)

    def submit(self, *, request_id, source, timeout=300, accelerator="cpu", internet=False,
               kernel_type="script", dataset_sources=(), kernel_sources=(), model_sources=(), competition_sources=()):
        checked_request_id(request_id)
        if kernel_type not in {"script", "notebook"}: raise AdapterError("INVALID_KERNEL_TYPE", "Only Python scripts and notebooks are supported.")
        if isinstance(timeout, bool) or not 1 <= timeout <= 43200:
            raise AdapterError("INVALID_TIMEOUT", "Remote runtime limit must be between 1 and 43200 seconds.")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", accelerator):
            raise AdapterError("INVALID_ACCELERATOR", "Accelerator identifier has an invalid format.")
        code = read_source(Path(source), kernel_type)
        intent = {"source_sha256": hashlib.sha256(code.encode()).hexdigest(), "timeout_seconds": timeout,
                  "accelerator": accelerator, "internet": bool(internet), "kernel_type": kernel_type,
                  "language": "python", "is_private": True, "dataset_sources": list(dataset_sources),
                  "kernel_sources": list(kernel_sources), "model_sources": list(model_sources),
                  "competition_sources": list(competition_sources)}
        for key in ("dataset_sources", "kernel_sources", "model_sources", "competition_sources"):
            if len(intent[key]) > 50 or any(not isinstance(v, str) or len(v) > 512 or "\n" in v for v in intent[key]):
                raise AdapterError("INVALID_INPUT_REFERENCE", "Data source references exceed their bounds.")
        fingerprint = digest(intent)
        with self.ledger.locked(request_id):
            existing = self.ledger.load(request_id, required=False)
            if existing:
                # Preserve the exact image selection of every original request.
                for key in ("docker_image", "docker_image_pinning_type"):
                    if key in existing.get("intent", {}):
                        intent[key] = existing["intent"][key]
                fingerprint = digest(intent)
                if existing["input_digest"] != fingerprint:
                    raise AdapterError("IDEMPOTENCY_CONFLICT", "Request ID is already bound to different code, inputs or settings.")
                self._account_for(existing)
                if existing["submission_state"] == "SUBMITTING":
                    existing["submission_state"] = "UNKNOWN"
                    self.ledger.event(existing, "interrupted_submission_observed")
                # Deliberately never resubmit, including UNKNOWN and REJECTED.
                return self.receipt(existing, reused=True, remote_submission_replayed=False)
            if accelerator.lower() != "cpu" and not accelerator.lower().startswith("tpu"):
                intent.update(docker_image=GPU_IMAGE, docker_image_pinning_type="original")
                fingerprint = digest(intent)
            account = self.transport.account()
            username = account.get("username", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]+", username):
                raise AdapterError("ACCOUNT_UNVERIFIED", "Authenticated username is not available.")
            stem = re.sub(r"[^a-z0-9]+", "-", request_id.lower()).strip("-")[:18]
            nonce = secrets.token_hex(16)
            slug = "hepta-" + stem + "-" + nonce[:24]
            ref = username + "/" + slug
            record = {"schema": SCHEMA, "provider": "kaggle", "request_id": request_id,
                      "input_digest": fingerprint, "account": account, "intent": intent, "request_nonce": nonce,
                      "notebook_ref": ref, "notebook_version": None, "kernel_id": None,
                      "kernel_session_id": None, "submission_state": "PREPARED", "remote_state": "UNKNOWN",
                      "remote_submission_state": "NOT_SENT", "remote_effect_unknown": False,
                      "created_at": now(), "identity_verified": False, "creation_protocol": PROTOCOL}
            self.ledger.write_source(request_id, code)
            self.ledger.event(record, "intent_persisted")
            try:
                collision_check = create_only_preflight(record)
                self.ledger.event(record, "targetless_create_only_preflight", collision_check)
            except BaseException as exc:
                record["submission_state"] = "REJECTED"
                record["last_error"] = exc.as_dict() if isinstance(exc, AdapterError) else {"code": "PREFLIGHT_INCOMPLETE", "type": type(exc).__name__}
                self.ledger.event(record, "preflight_failed", record["last_error"])
                raise
            values = {"new_title": slug, "text": code, "language": "python", "kernel_type": kernel_type,
                      "is_private": True, "enable_gpu": accelerator.lower() != "cpu" and not accelerator.lower().startswith("tpu"),
                      "enable_tpu": accelerator.lower().startswith("tpu"), "enable_internet": bool(internet),
                      "session_timeout_seconds": timeout, "kernel_execution_type": "SAVE_AND_RUN_ALL",
                      "dataset_data_sources": list(dataset_sources), "kernel_data_sources": list(kernel_sources),
                      "model_data_sources": list(model_sources), "competition_data_sources": list(competition_sources)}
            if accelerator.lower() != "cpu": values["machine_shape"] = accelerator
            for key in ("docker_image", "docker_image_pinning_type"):
                if key in intent:
                    values[key] = intent[key]
            assert "id" not in values and "slug" not in values
            record["submission_state"] = "SUBMITTING"
            # Persist uncertainty before dispatch. This does not claim that bytes
            # necessarily reached Kaggle; it prevents false rollback assumptions.
            record["remote_submission_state"] = "MAY_HAVE_BEEN_SENT"
            record["remote_effect_unknown"] = True
            self.ledger.event(record, "remote_submit_intent", {"rpc": "SaveKernel", "payload_sha256": digest(values)})
            try:
                response = self.transport.call("submit", values, mutation=True)
            except BaseException as exc:
                record["submission_state"] = "UNKNOWN"
                if isinstance(exc, AdapterError):
                    exc.details["remote_effect_unknown"] = True
                    if isinstance(exc, RemoteError): exc.ambiguous = True
                record["last_error"] = exc.as_dict() if isinstance(exc, AdapterError) else {"code": "INTERRUPTED_OR_UNCERTAIN", "type": type(exc).__name__}
                self.ledger.event(record, "remote_submit_incomplete", record["last_error"])
                raise
            self.ledger.event(record, "remote_submit_response", response)
            if response.get("error"):
                record["submission_state"] = "UNKNOWN"
                record["last_error"] = {"code": "PROVIDER_REJECTED", "message": scrub(str(response["error"]))[:1000]}
                self.ledger.event(record, "remote_submit_rejected")
                return self.receipt(record, reused=False)
            version = positive_int(attr(response, "versionNumber", "version_number"))
            actual_ref = bound_response_ref(response.get("ref"), ref)
            kernel_id = positive_int(attr(response, "kernelId", "kernel_id"))
            if actual_ref != ref or version != 1 or kernel_id is None:
                record["submission_state"] = "UNKNOWN"
                record["last_error"] = {"code": "SUBMIT_IDENTITY_INCOMPLETE", "message": "SaveKernel did not confirm the intended reference, notebook ID and exact version."}
                self.ledger.event(record, "remote_submit_identity_unknown")
                return self.receipt(record, reused=False)
            record["notebook_version"] = version
            record["kernel_id"] = kernel_id
            self._bind_explicit_session(record, response, "SaveKernel.response")
            invalid = {k: v for k, v in response.items() if k.startswith("invalid") and v}
            record["submission_state"] = "ACCEPTED_WITH_INVALID_INPUTS" if invalid else "ACCEPTED"
            record["remote_submission_state"] = "ACKNOWLEDGED"
            record["remote_effect_unknown"] = False
            if invalid: record["invalid_inputs"] = scrub(invalid)
            self.ledger.event(record, "remote_identity_bound", {"invalid_inputs": invalid})
            return self.receipt(record, reused=False)

    def _artifact_catalog(self, record, manifest_name, max_bytes):
        # Preserve the deployed targetless adapter's fixed-session full-path
        # catalog authority. Ambiguous provider display basenames are warnings;
        # only the exact output catalog plus fresh execution manifest bind files.
        if not manifest_name:
            return super()._artifact_catalog(record, manifest_name, max_bytes)
        sizes, items, display_duplicates = {}, {}, set()
        for page in self._pages(record, "files"):
            for item in page.get("files") or []:
                name = safe_name(item.get("name"))
                if name == ".hepta-download-receipt.json":
                    raise AdapterError("RESERVED_OUTPUT_NAME", "Provider output conflicts with the adapter's reserved receipt filename.")
                if name in sizes: display_duplicates.add(name)
                raw_size = item.get("size", 0)
                size = int(raw_size) if isinstance(raw_size, (str, int)) and str(raw_size).isdigit() else None
                if size is None: raise AdapterError("INVALID_OUTPUT_SIZE", "Provider returned an invalid file size.")
                sizes[name] = None if name in display_duplicates else size
        if not manifest_name and sum(sizes.values()) > max_bytes: raise AdapterError("ARTIFACT_BUDGET", "Provider output exceeds the download budget.")
        for page in self._pages(record, "output"):
            for item in page.get("files") or []:
                name = safe_name(attr(item, "fileName", "file_name"))
                if name in items: raise AdapterError("DUPLICATE_OUTPUT", "Provider lists the same output URL more than once.")
                url = item.get("url")
                if not isinstance(url, str): raise AdapterError("INVALID_OUTPUT_URL", "Provider omitted an output URL.")
                items[name] = url
        listing_warning = ([{"code":"PROVIDER_AMBIGUOUS_DISPLAY_BASENAMES",
            "display_names":sorted(display_duplicates),
            "verification_authority":"pinned_session_output_and_execution_manifest"}]
            if display_duplicates else [])
        if set(sizes) != set(items):
            # ListKernelFiles loses parent paths and reports unreliable
            # display sizes. Only explicit manifest mode can use the exact
            # pinned-session URL catalog as the file identity authority.
            listing_warning += [{"code": "PROVIDER_OUTPUT_CATALOG_CONFLICT",
                "display_names": sorted(sizes), "pinned_output_names": sorted(items),
                "verification_authority": "pinned_session_output_and_execution_manifest"}]
            sizes = {name: sizes.get(name, sizes.get(Path(name).name)) for name in items}
        if manifest_name and manifest_name not in items: raise AdapterError("REMOTE_MANIFEST_MISSING", "Execution did not produce the required hash manifest.")
        return sizes, items, listing_warning
