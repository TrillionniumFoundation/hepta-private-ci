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
            "0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417"
            or capture.get("sink_source_sha256") !=
            "0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4"):
        raise ValueError("private_chunk_source_binding_mismatch")

    def hex_digest(value):
        return (isinstance(value, str) and len(value) == 64
                and all(c in "0123456789abcdef" for c in value))

    private = payload["private_inputs"]
    if (not isinstance(private, dict)
            or private.get("schema") != "hepta-colab-private-inputs-v1"
            or private.get("protocol_sha256") !=
            "c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae"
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
    chunk_bytes = 1 << 20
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
