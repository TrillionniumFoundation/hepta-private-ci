#!/usr/bin/env python3
"""Check the current AuthBus capability surface and generate its inventory.

This bounded source check complements Rust privacy and native tests. It reads
only the enumerated AuthBus definition files; it is not a whole-workspace scan
or proof of runtime authorization. Legacy issuer data remains constructible.
"""

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "docs/modules/auth.authbus/PUBLIC_API_INVENTORY.json"
AUTHBUS = ROOT / "codex-rs/hepta-authbus/src"
SOURCE_FILES = [
    "lib.rs",
    "owner.rs",
    "owner_queue.rs",
    "owner_observation.rs",
    "owner_maintenance.rs",
    "owner_health.rs",
    "registry_owner.rs",
    "verified_issuer.rs",
    "registry.rs",
    "worker.rs",
    "authority_store.rs",
    "host.rs",
]
EXPECTED_OPERATIONS = {
    "AuthBusAuthorityOwner": [
        "admin",
        "bootstrap_new",
        "bootstrap_new_pq",
        "close",
        "effects",
        "mutation_observation",
        "open",
        "open_pq",
        "read",
    ],
    "AuthBusAdminPort": [
        "compact_terminal_reservations",
        "create_policy",
        "create_quota",
        "enroll_issuer",
        "maintenance_tick",
        "replace_policy",
        "replace_quota",
        "retire_issuer_epoch",
        "retire_policy",
        "revoke_issuer",
        "revoke_policy",
        "rotate_issuer",
        "run_maintenance",
        "run_maintenance_with_health",
        "run_signed_maintenance",
        "sweep_expired_reservations",
        "sync_checkpoint",
    ],
    "AuthBusEffectPort": [
        "authorize",
        "cancel_reservation",
        "claim_dispatch_attempt",
        "mark_dispatch_attempted",
        "mark_indeterminate",
        "observe_trusted_time_attestation",
        "reconcile_expired_reservation",
        "reserve",
        "seal_unreserved_operation",
        "settle",
        "trusted_time_challenge",
    ],
    "AuthBusReadPort": [
        "health_snapshot",
        "issuer_record",
        "maintenance_snapshot",
        "message_issuer",
        "operational_snapshot",
        "owner_diagnostics",
        "quota_snapshot",
        "reservation",
        "reservation_by_operation",
        "verified_message_issuer",
    ],
    "AuthBusMutationObservation": ["scope", "snapshot"],
    "VerifiedIssuerHandle": [
        "is_active",
        "is_revoked",
        "issuer_id",
        "key_epoch",
        "purpose",
        "registry_digest",
        "registry_revision",
        "signing_identity_digest",
        "state",
        "verifying_key",
        "verifying_key_bytes",
    ],
    "MessageIssuerRegistrySnapshot": [
        "document_digest",
        "from_retained_file",
        "issuer",
        "load",
        "owner_id",
        "permits_route",
        "route_ids",
    ],
    "RoleIssuerRegistrySnapshot": [
        "active_bindings",
        "configured_roles",
        "document_digest",
        "issuer_for",
        "load",
        "owner_id",
    ],
    "AuthBusAuthorityWorker": ["new", "run_once", "run_until_shutdown"],
}
CAPABILITY_DEFINITIONS = {
    "AuthBusAuthorityOwner": "owner.rs",
    "AuthBusAdminPort": "owner.rs",
    "AuthBusEffectPort": "owner.rs",
    "AuthBusReadPort": "owner.rs",
    "AuthBusMutationObservation": "owner_observation.rs",
    "VerifiedIssuerHandle": "verified_issuer.rs",
    "MessageIssuerRegistrySnapshot": "registry.rs",
    "RoleIssuerRegistrySnapshot": "registry.rs",
    "AuthBusAuthorityWorker": "worker.rs",
}


def read_sources() -> dict[str, str]:
    return {name: (AUTHBUS / name).read_text(encoding="utf-8") for name in SOURCE_FILES}


def public_operations(sources: dict[str, str]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    # The enumerated inherent impls close at column zero; function bodies are
    # indented. This intentionally checks these source definitions, not arbitrary
    # generated Rust, aliases, traits or conditional reachability.
    for type_name in EXPECTED_OPERATIONS:
        names: set[str] = set()
        pattern = re.compile(
            r"^impl(?:<[^>\n]*>)?\s+"
            + re.escape(type_name)
            + r"(?:<[^>\n]*>)?\s*\{(.*?)^\}",
            flags=re.MULTILINE | re.DOTALL,
        )
        for text in sources.values():
            for block in pattern.finditer(text):
                names.update(
                    re.findall(
                        r"^\s*pub (?:async )?fn\s+([a-z][a-z0-9_]*)\b",
                        block.group(1),
                        flags=re.MULTILINE,
                    )
                )
        result[type_name] = sorted(names)
    return result


def verify_boundaries(sources: dict[str, str] | None = None) -> list[str]:
    sources = read_sources() if sources is None else sources
    errors: list[str] = []
    missing_files = sorted(set(SOURCE_FILES) - sources.keys())
    if missing_files:
        return ["missing definition files: " + ", ".join(missing_files)]
    lib = sources["lib.rs"]
    for module, type_name in [
        ("authority_store", "AuthBusAuthorityStore"),
        ("host", "AuthBusAuthorityHost"),
    ]:
        if not re.search(r"^mod " + module + r";$", lib, flags=re.MULTILINE):
            errors.append("raw owner module is not private: " + module)
        expected = "pub(crate) use " + module + "::" + type_name + ";"
        if expected not in lib:
            errors.append("missing crate-private raw owner export: " + type_name)
        if re.search(r"^pub use " + module + r"::", lib, flags=re.MULTILINE):
            errors.append("public raw owner re-export: " + module)
        declaration = re.search(
            r"^pub(?:\(crate\))? struct " + type_name + r"\s*\{",
            sources[module + ".rs"],
            flags=re.MULTILINE,
        )
        if declaration is None:
            errors.append("missing raw owner definition: " + type_name)

    for type_name, name in CAPABILITY_DEFINITIONS.items():
        definition = re.search(
            r"^pub struct "
            + re.escape(type_name)
            + r"(?:<[^>\n]*>)?\s*\{(?P<body>.*?)^\}",
            sources[name],
            flags=re.MULTILINE | re.DOTALL,
        )
        if definition is None:
            errors.append("missing capability definition: " + type_name)
        elif re.search(
            r"^\s*pub\s+\w+\s*:", definition.group("body"), flags=re.MULTILINE
        ):
            errors.append("externally writable capability field: " + type_name)
    verified = sources["verified_issuer.rs"]
    if re.search(r"\bimpl\b[^\{]*\bDerefMut\b[^\{]*\bVerifiedIssuerHandle\b", verified):
        errors.append("verified issuer exposes mutable dereference")
    for constructor in ["from_record", "from_registry_entry"]:
        if not re.search(
            r"^\s*pub\(crate\) fn " + constructor + r"\(",
            verified,
            flags=re.MULTILINE,
        ):
            errors.append(
                "verified issuer constructor is not crate-private: " + constructor
            )
    for legacy_export in [
        "pub use signed::IssuerRegistration;",
        "pub use trust::IssuerRecord;",
    ]:
        if legacy_export not in lib:
            errors.append(
                "legacy inert data compatibility export is missing: " + legacy_export
            )

    actual = public_operations(sources)
    for type_name, expected in EXPECTED_OPERATIONS.items():
        missing = sorted(set(expected) - set(actual[type_name]))
        extra = sorted(set(actual[type_name]) - set(expected))
        if missing:
            errors.append(
                type_name + " missing public operations: " + ", ".join(missing)
            )
        if extra:
            errors.append(
                type_name + " unexpected public operations: " + ", ".join(extra)
            )
    return errors


def inventory() -> dict[str, object]:
    return {
        "schema": "hepta.authbus.public-api-inventory.v2",
        "module": "auth.authbus",
        "activation": False,
        "scope": {
            "kind": "enumerated_capability_definitions",
            "sourceFiles": [
                "codex-rs/hepta-authbus/src/" + name for name in SOURCE_FILES
            ],
            "wholeWorkspaceAudit": False,
            "runtimeAuthorizationEvidence": False,
        },
        "writer": {
            "publicMutationOwner": "AuthBusAuthorityOwner",
            "privateTypes": ["AuthBusAuthorityHost", "AuthBusAuthorityStore"],
            "visibility": "private_modules_and_crate_private_reexports",
            "queueCapacity": 64,
            "acceptedCommandCancellation": "caller_cancellation_does_not_cancel_writer",
            "ordinaryDrop": "nonwaiting",
            "explicitClose": "drain_same_writer_then_checkpoint_and_close_pool",
            "staleWitnessRecovery": "explicit",
        },
        "verifiedIssuer": {
            "type": "VerifiedIssuerHandle",
            "fieldsExternallyWritable": False,
            "construction": ["current_owner_registry", "private_retained_registry"],
            "legacyInertData": ["IssuerRegistration", "IssuerRecord"],
        },
        "observation": {
            "type": "AuthBusMutationObservation",
            "authority": False,
            "ownerRetention": "weak",
            "binding": "first_same_owner_queue_entry",
            "mechanism": "tokio_task_local",
            "nestedScopes": "inner_shadows_outer_while_polled",
            "spawnInheritance": False,
            "returnedValue": "original_future_output",
        },
        "operationsByCapability": EXPECTED_OPERATIONS,
        "periodicOwner": "AuthBusAuthorityWorker",
    }


def encoded_inventory() -> str:
    return json.dumps(inventory(), indent=2, sort_keys=True) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--write", action="store_true")
    args = parser.parse_args()
    errors = verify_boundaries()
    if errors:
        raise SystemExit("capability inventory failed:\n" + "\n".join(errors))
    expected = encoded_inventory()
    if args.write:
        INVENTORY.write_text(expected, encoding="utf-8")
        return
    if not INVENTORY.exists() or INVENTORY.read_text(encoding="utf-8") != expected:
        raise SystemExit(
            "PUBLIC_API_INVENTORY.json is stale; run scripts/check-authbus-closed-world.py --write"
        )


if __name__ == "__main__":
    main()
