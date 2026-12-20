#!/usr/bin/env python3
"""Mac-only dedicated key enrollment and exact-intent, one-request authorization.

No SSH or other existing key is opened. Enrollment is create-only. A signing
command must name the exact SHA-256 of the reviewed intent bytes; the signed
scope contains one new request, one registered target and finite budgets.
The private key remains in this fixed Mac directory and is never exported.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
from pathlib import Path
import re
import subprocess
import sys

from adoption_security import (AUTHORITY_SCHEMA, GRANT_SCHEMA, CONTROLLER_ID, MAC_CONFIG,
    MAC_CONFIG_SHA256, MAC_STATE, canonical, sha, failure, valid_id, read_private,
    json_private, create_private, mkdir_private, load_authority, verify_signed_grant)
from kaggle_adoption_target import registered_cpu08, validate_grant_scope
from kaggle_transport import AdapterError

KEY_ROOT = Path("/Users/qianqi/.config/hepta-kaggle-adoption")
KEY_PATH = KEY_ROOT / "dedicated-ed25519-private.key"
AUTHORITY_PATH = KEY_ROOT / "authority.json"
ISSUED_ROOT = KEY_ROOT / "issued-authorizations"
TARGET_BINDINGS = KEY_ROOT / "permanent-target-bindings"


def dependency():
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives import serialization
        import cryptography
    except ImportError:
        failure("ADOPTION_SIGNATURE_DEPENDENCY_MISSING")
    return Ed25519PrivateKey, serialization, cryptography


def mac_context():
    if sys.platform != "darwin" or os.geteuid() != 501:
        failure("ADOPTION_CURRENT_MAC_CONTROLLER_REQUIRED")
    if sha(read_private(Path(MAC_CONFIG), limit=4 * 1024 * 1024)) != MAC_CONFIG_SHA256:
        failure("ADOPTION_MAC_CONTROLLER_CONFIG_CHANGED")
    try:
        observed = subprocess.run(["/bin/launchctl", "print", CONTROLLER_ID],
            capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        failure("ADOPTION_MAC_CONTROLLER_UNAVAILABLE")
    running = re.search(r"(?m)^\s*state\s*=\s*running\s*$", observed.stdout)
    pid = re.search(r"(?m)^\s*pid\s*=\s*([1-9][0-9]*)\s*$", observed.stdout)
    if observed.returncode != 0 or not running or not pid:
        failure("ADOPTION_MAC_CONTROLLER_UNAVAILABLE")
    return {"controller_id":CONTROLLER_ID, "runtime_pid":int(pid.group(1)),
            "config_sha256":MAC_CONFIG_SHA256, "identity_scope":"current_controller_authorization_not_historical_creator"}


def initialize_authority():
    context = mac_context()
    Ed25519PrivateKey, serialization, library = dependency()
    mkdir_private(KEY_ROOT)
    if KEY_PATH.exists() or AUTHORITY_PATH.exists():
        failure("ADOPTION_AUTHORITY_ALREADY_EXISTS_OR_PARTIAL")
    key = Ed25519PrivateKey.generate()
    secret = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                               serialization.NoEncryption())
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    authority = {"schema":AUTHORITY_SCHEMA, "controller_id":CONTROLLER_ID,
        "public_key_hex":public.hex(), "mac_config_path":MAC_CONFIG,
        "mac_config_sha256":MAC_CONFIG_SHA256, "mac_state_path":MAC_STATE,
        "purpose":"single-request-completed-test-target-adoption"}
    create_private(KEY_PATH, secret)
    authority_bytes = canonical(authority) + b"\n"
    create_private(AUTHORITY_PATH, authority_bytes)
    mkdir_private(ISSUED_ROOT)
    mkdir_private(TARGET_BINDINGS)
    return {"schema":"hepta-kaggle-adoption-authority-enrollment-v1", "context":context,
            "authority_public_file":str(AUTHORITY_PATH), "authority_sha256":sha(authority_bytes),
            "public_key_sha256":sha(public), "private_key_exported":False,
            "authorization_issued":False, "cryptography_version":library.__version__}


def sign_exact_intent(intent_path, expected_intent_sha256, grant_id, *, lifetime_seconds=900):
    context = mac_context()
    if not valid_id(grant_id) or not re.fullmatch(r"[0-9a-f]{64}", expected_intent_sha256 or ""):
        failure("ADOPTION_EXACT_AUTHORIZATION_INPUT_REQUIRED")
    if type(lifetime_seconds) is not int or not 60 <= lifetime_seconds <= 3600:
        failure("ADOPTION_AUTHORIZATION_TIME_INVALID")
    raw = read_private(Path(intent_path), limit=65536)
    if sha(raw) != expected_intent_sha256:
        failure("ADOPTION_REVIEWED_INTENT_HASH_MISMATCH")
    from adoption_security import strict_json
    intent = strict_json(raw)
    if (not isinstance(intent, dict) or set(intent) != {"schema", "controller_id", "authority_sha256",
            "request_id", "target", "intent", "router_binding", "authorization_issued"} or
            intent.get("schema") != "hepta-kaggle-adoption-signing-intent-v1" or
            intent.get("authorization_issued") is not False):
        failure("ADOPTION_SIGNING_INTENT_INVALID")
    authority = load_authority(AUTHORITY_PATH)
    if intent.get("controller_id") != authority.controller_id or intent.get("authority_sha256") != authority.record_sha256:
        failure("ADOPTION_SIGNING_AUTHORITY_MISMATCH")
    now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    grant = {"schema":GRANT_SCHEMA, "controller_id":authority.controller_id,
             "authority_sha256":authority.record_sha256,
             "purpose":"adopt-one-completed-hepta-test-target-for-one-frozen-request",
             "grant_id":grant_id, "request_id":intent.get("request_id"),
             "issued_unix":now, "expires_unix":now + lifetime_seconds,
             "target":intent.get("target"), "intent":intent.get("intent"),
             "router_binding":intent.get("router_binding")}
    validate_grant_scope(grant, registered_cpu08())
    if not valid_id(grant["request_id"]): failure("ADOPTION_NEW_REQUEST_REQUIRED")
    issued = ISSUED_ROOT / (grant_id + ".json")
    binding_path = TARGET_BINDINGS / ("kernel-" + str(grant["target"]["notebook_id"]) + ".json")
    binding = {"schema":"hepta-kaggle-mac-permanent-target-authorization-v1",
        "controller_id":authority.controller_id, "authority_sha256":authority.record_sha256,
        "notebook_id":grant["target"]["notebook_id"], "request_id":grant["request_id"],
        "grant_id":grant_id, "reviewed_intent_sha256":expected_intent_sha256,
        "intent_sha256":sha(canonical(grant["intent"])), "registration_sha256":grant["target"]["registration_sha256"]}
    if binding_path.exists() or binding_path.is_symlink():
        previous, _ = json_private(binding_path)
        if previous != binding:
            failure("ADOPTION_MAC_TARGET_PERMANENTLY_ASSIGNED")
        if not issued.exists():
            failure("ADOPTION_MAC_ISSUED_EVIDENCE_MISSING")
        original, original_sha = json_private(issued)
        original_grant = verify_signed_grant(original, authority, allow_expired=True)
        if (original_grant["request_id"] != grant["request_id"] or original_grant["grant_id"] != grant_id or
                original_grant["target"] != grant["target"] or original_grant["intent"] != grant["intent"]):
            failure("ADOPTION_MAC_ISSUED_EVIDENCE_MISMATCH")
        return {"schema":"hepta-kaggle-adoption-authorization-issued-v1", "context":context,
                "grant_id":grant_id, "request_id":original_grant["request_id"],
                "reviewed_intent_sha256":expected_intent_sha256, "authorization_file":str(issued),
                "authorization_sha256":original_sha, "expires_unix":original_grant["expires_unix"],
                "private_key_exported":False, "scope":"one_target_one_new_frozen_request",
                "reused_original_authorization":True, "authorization_renewed":False}
    if ISSUED_ROOT.is_symlink() or TARGET_BINDINGS.is_symlink():
        failure("ADOPTION_MAC_AUTHORIZATION_PATH_UNSAFE")
    # V1 registers one target. Any issued residue with a missing independent
    # target record is evidence loss, including a caller choosing a new ID.
    if issued.exists() or any(ISSUED_ROOT.iterdir()):
        failure("ADOPTION_MAC_TARGET_BINDING_MISSING")
    Ed25519PrivateKey, serialization, _ = dependency()
    secret = read_private(KEY_PATH, limit=32)
    if len(secret) != 32: failure("ADOPTION_DEDICATED_KEY_INVALID")
    key = Ed25519PrivateKey.from_private_bytes(secret)
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    if public.hex() != authority.data["public_key_hex"]:
        failure("ADOPTION_DEDICATED_KEY_MISMATCH")
    envelope = {"payload":grant, "signature_hex":key.sign(canonical(grant)).hex()}
    verify_signed_grant(envelope, authority)
    # This independent Mac record prevents cross-request reauthorization when
    # an ROG claim is lost. A partial issue is never silently recreated.
    create_private(binding_path, canonical(binding) + b"\n")
    create_private(issued, canonical(envelope) + b"\n")
    return {"schema":"hepta-kaggle-adoption-authorization-issued-v1", "context":context,
            "grant_id":grant_id, "request_id":grant["request_id"],
            "reviewed_intent_sha256":expected_intent_sha256,
            "authorization_file":str(issued), "authorization_sha256":sha(canonical(envelope) + b"\n"),
            "expires_unix":grant["expires_unix"], "private_key_exported":False,
            "scope":"one_target_one_new_frozen_request"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("initialize-authority")
    cmd = sub.add_parser("authorize")
    cmd.add_argument("--intent-file", required=True, type=Path)
    cmd.add_argument("--intent-sha256", required=True)
    cmd.add_argument("--grant-id", required=True)
    cmd.add_argument("--lifetime-seconds", type=int, default=900)
    args = parser.parse_args(argv)
    try:
        out = initialize_authority() if args.command == "initialize-authority" else sign_exact_intent(
            args.intent_file, args.intent_sha256, args.grant_id, lifetime_seconds=args.lifetime_seconds)
        print(canonical({"ok":True, "result":out}).decode())
        return 0
    except AdapterError as exc:
        print(canonical({"ok":False, "error":exc.as_dict()}).decode())
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
