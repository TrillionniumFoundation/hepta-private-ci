"""Bounded ERROR-only collection over the unchanged selected-account transport."""
from __future__ import annotations
import copy
import json
import os
from pathlib import Path
import types

from diagnostic_core import (BUNDLE, LIMIT, MANIFEST, MANIFEST_NAME, WORKER_SHA,
                             Refusal, encoded, pin, read_regular, require)


def transport_for(account, original, modules, record, evidence):
    T, J = modules["kaggle_transport"], modules["kaggle_jobs"]
    params = J.KaggleAdapter.ref_params(record)
    require(params.get("version_label") == "v1", "PINNED_VERSION_REQUIRED")
    expected = {name: dict(params) for name in ("get", "status", "files", "output")}
    expected["files"]["page_size"] = 32
    expected["output"]["page_size"] = 32
    for name in ("KAGGLE_API_TOKEN", "KAGGLE_USERNAME", "KAGGLE_KEY", "KAGGLE_CONFIG_DIR"):
        os.environ.pop(name, None)

    class ErrorOnlyTransport(T.KaggleTransport):
        def _request(self, action, values, *, mutation=False):
            auth = action in {"refresh", "introspect"}
            if auth:
                require((action == "refresh" and mutation is True)
                        or (action == "introspect" and mutation is False),
                        "AUTH_METHOD_SCOPE")
            else:
                require(action in expected and mutation is False
                        and values == expected[action], "READ_ONLY_RPC_SCOPE")
            require(evidence.rpc_attempts.get(action, 0) == 0, "RPC_ALREADY_ATTEMPTED")
            evidence.checkpoint()
            evidence.rpc_attempts[action] = 1
            # Never retain authentication arguments, headers, tokens or raw results.
            evidence.event("rpc_attempt", action=action, auth_values_omitted=auth,
                           **({} if auth else {"parameters": values}))
            try:
                value = super()._request(action, values, mutation=mutation)
            except BaseException:
                evidence.event("rpc_did_not_return", action=action,
                               raw_HTTP_error_body_exposed_by_original_transport=False)
                raise
            evidence.rpc_completed[action] = 1
            if not auth:
                evidence.response(action, value)
            evidence.event("rpc_returned", action=action, auth_values_omitted=auth)
            evidence.checkpoint()
            return value

    transport = ErrorOnlyTransport(timeout=45, credentials_file=account["credentials_file"],
                                   expected_username=account["username"])
    transport._load_credentials = types.MethodType(original.isolated_oauth_load, transport)
    return transport, expected


def require_page(value, J):
    require(isinstance(value, dict), "RPC_RESPONSE_OBJECT")
    token = J.attr(value, "nextPageToken", "next_page_token")
    require(token in (None, ""), "SINGLE_PAGE_LIMIT")
    rows = value.get("files")
    require(isinstance(rows, list) and len(rows) <= 32
            and all(isinstance(row, dict) for row in rows), "OUTPUT_COUNT_OR_SCHEMA")


def collect(account, original, modules, record, payload_ack, evidence):
    T = modules["kaggle_transport"]
    J = modules["kaggle_jobs"]
    A = modules["kaggle_create_only"]
    transport, params = transport_for(account, original, modules, record, evidence)
    active = J.KaggleAdapter._account_for(types.SimpleNamespace(transport=transport), record)
    require(active.get("authenticated") is True and active.get("method") == "oauth"
            and transport.basic is None, "ISOLATED_OAUTH_REQUIRED")
    evidence.write("ACCOUNT.private.json", encoded(active))
    observed = copy.deepcopy(record)
    fetched = transport.call("get", params["get"])
    J.KaggleAdapter._check_source_identity(None, observed, fetched)
    J.KaggleAdapter._bind_explicit_session(None, observed, fetched, "diagnostic.GetKernel")
    status = transport.call("status", params["status"])
    J.KaggleAdapter._bind_explicit_session(None, observed, status, "diagnostic.Status")
    evidence.current_remote_state = J.status_name(status)
    require(evidence.current_remote_state == "ERROR", "DIAGNOSTIC_REQUIRES_CURRENT_ERROR")
    evidence.event("current_original_identity_verified", notebook_version=1,
                   input_digest=record["input_digest"], original_remote_state="ERROR",
                   bound_kernel_session_id=observed.get("kernel_session_id"))

    pages = {}
    for action in ("files", "output"):
        pages[action] = transport.call(action, params[action])
        require_page(pages[action], J)
        J.KaggleAdapter._bind_explicit_session(None, observed, pages[action],
                                             "diagnostic." + action)
    # Reuse the exact original full-path catalog logic, but give it already
    # recorded single pages. No adapter or Ledger instance is constructed.
    receiver = types.SimpleNamespace(_pages=lambda _record, action: (pages[action],))
    sizes, items, warnings = A.CreateOnlyKaggleAdapter._artifact_catalog(
        receiver, observed, MANIFEST_NAME, LIMIT)
    require(1 <= len(items) <= 32, "OUTPUT_COUNT")
    names = sorted(items)
    for i, name in enumerate(names):
        require(all(not other.startswith(name + "/") for other in names[i + 1:]),
                "OUTPUT_FILE_DIRECTORY_COLLISION")
        require(isinstance(items[name], str) and items[name], "OUTPUT_URL")
    evidence.write("CATALOG.private.json", encoded({
        "files": names, "provider_display_sizes": sizes, "warnings": warnings,
        "authority": "original-version Output full paths; payload membership from pinned manifest",
        "page_count_per_method": 1,
    }))

    def download(name, role, wanted=None):
        evidence.checkpoint()
        require(evidence.download_attempts < 32, "DOWNLOAD_ATTEMPT_LIMIT")
        evidence.download_attempts += 1
        target = evidence.root / "files" / J.safe_name(name)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        evidence.event("download_attempt", name=name, role=role, expected=wanted)
        budget = evidence.remaining()
        require(budget > 0 and (wanted is None or wanted["bytes"] <= budget),
                "DIAGNOSTIC_RETENTION_LIMIT")
        info = None
        entry = {"path": name, "role": role, "whole_http_verified": False,
                 "payload_manifest_verified": False}
        evidence.outputs.append(entry)
        try:
            info = T.KaggleTransport.download(
                transport, items[name], target, expected_size=None if wanted is None else wanted["bytes"],
                max_bytes=budget, require_content_length=True)
        finally:
            # Preserve and count a failed partial file; never delete or retry it.
            if target.exists():
                actual = J.hash_file(target, max_bytes=budget)
                evidence.used += actual["bytes"]
                entry.update(actual, retained=True,
                             transfer_returned=info is not None,
                             complete_transfer_claimed=False if info is None else True)
            else:
                actual = None
                entry.update(retained=False, transfer_returned=False)
        require(actual is not None and info is not None, "DOWNLOAD_DID_NOT_RETURN")
        require({"bytes": info.get("bytes"), "sha256": info.get("sha256")} == actual,
                "DOWNLOAD_HASH_MISMATCH")
        J.KaggleAdapter._require_http_length(info, actual)
        entry.update(whole_http_verified=True, http_receipt=info)
        # A wrong manifest/hash remains a whole retained diagnostic file, not an
        # authenticated member. The next check may fail without deleting it.
        require(wanted is None or actual == wanted, "PAYLOAD_MEMBER_WHOLE_PIN")
        entry["payload_manifest_verified"] = role == "payload_member"
        evidence.event("download_verified", name=name, role=role, actual=actual,
                       payload_manifest_verified=entry["payload_manifest_verified"])
        evidence.checkpoint()
        return actual

    download(MANIFEST_NAME, "pinned_execution_manifest", MANIFEST)
    folder = evidence.root / "files"
    declared = J.KaggleAdapter._manifest_entries(folder, record["request_id"], MANIFEST_NAME)
    manifest = json.loads(read_regular(folder / MANIFEST_NAME, MANIFEST["bytes"]))
    require(MANIFEST_NAME not in declared and 1 <= len(declared) <= 31
            and set(declared).issubset(items), "MANIFEST_CATALOG_COVERAGE")
    require(manifest.get("worker_protocol_sha256") == WORKER_SHA
            and manifest.get("closure") == "all regular working-directory files after proved worker reaping"
            and type(manifest.get("whole_payload_bytes")) is int
            and manifest["whole_payload_bytes"] == sum(x["bytes"] for x in declared.values())
            and declared.get("SOURCE_BUNDLE.zip") == BUNDLE
            and "PAYLOAD_RESULT.json" in declared, "MANIFEST_SOURCE_AND_CLOSURE")
    require(sum(x["bytes"] for x in declared.values()) <= evidence.remaining(),
            "MANIFEST_EXCEEDS_REMAINING_CAP")
    extra = sorted(set(items) - set(declared) - {MANIFEST_NAME})
    evidence.write("MEMBERSHIP.private.json", encoded({
        "manifest": MANIFEST, "payload_members": declared, "provider_extras": extra,
        "provider_extras_are_payload_scientific_evidence": False,
    }))
    for name in sorted(declared):
        download(name, "payload_member", declared[name])
    payload_raw = read_regular(folder / "PAYLOAD_RESULT.json", LIMIT)
    payload = json.loads(payload_raw)
    expected_payload = {k: v for k, v in payload_ack.items() if k != "manifest"}
    require(payload == expected_payload, "PAYLOAD_FAILED_RECEIPT_VS_ORIGINAL_LOG")
    # The original exact-coverage verifier sees only manifest+payload files.
    scientific_subset = [row for row in evidence.outputs if row["role"] != "provider_extra"]
    J.KaggleAdapter._verify_manifest(folder, scientific_subset,
                                    record["request_id"], MANIFEST_NAME)
    for name in extra:
        download(name, "provider_extra")
    require(set(names) == {row["path"] for row in evidence.outputs}
            and all(row["whole_http_verified"] for row in evidence.outputs),
            "DIAGNOSTIC_WHOLE_CATALOG_NOT_COMPLETE")
    evidence.event("error_catalog_collected", payload_member_count=len(declared),
                   provider_extra_count=len(extra), scientific_complete=False,
                   original_remote_state="ERROR", original_artifacts_receipt_written=False)
    return {"payload_member_count": len(declared), "provider_extra_count": len(extra)}
