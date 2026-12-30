"""Lossless ID dictionary codec for the frozen allocated-role peer protocol.

The caller supplies the original peer module and an independently trusted
common-contract digest. SHA binding is not evidence that moments are true.
See PROTOCOL.zh-CN.md for the exact canonical-byte domain and trust boundary.
"""

import copy
import hashlib
import json


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _is_sha256(value):
    return (isinstance(value, str) and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))


def _check_trusted_common(peer, common, expected_common_sha256):
    if (not isinstance(common, dict) or not _is_sha256(expected_common_sha256)
            or peer.digest(common) != expected_common_sha256):
        raise ValueError("trusted common digest mismatch")
    peer.check_common(common)


def _parse_canonical(peer, data, label):
    if not isinstance(data, bytes):
        raise ValueError(f"{label} must be bytes")
    try:
        value = json.loads(data)
    except (ValueError, UnicodeError) as error:
        raise ValueError(f"invalid {label} JSON") from error
    if peer.canonical(value) != data:
        raise ValueError(f"noncanonical {label} bytes")
    return value


def encode_allocated_ids_v1(peer, common, expected_common_sha256, full_packet_bytes):
    """Validate and remove only IDs fixed by the trusted allocation dictionary.

    No paths or participant seeds are accepted. The return value is canonical
    compact wire bytes, with the SHA256 of the original complete wire bytes.
    """
    _check_trusted_common(peer, common, expected_common_sha256)
    packet = _parse_canonical(peer, full_packet_bytes, "full packet")
    peer.validate_packet(common, packet)
    body = copy.deepcopy(packet["body"])
    del body["sample_ids"]
    return peer.canonical({
        "body": body,
        "original_packet_sha256": _sha256(full_packet_bytes),
    })


def decode_allocated_ids_v1(peer, common, expected_common_sha256, compact_bytes):
    """Restore the original complete packet and run the original validator.

    Success preserves the original validator's semantics. It does not imply
    authenticated worker identity, sample existence, or honest statistics.
    """
    _check_trusted_common(peer, common, expected_common_sha256)
    compact = _parse_canonical(peer, compact_bytes, "compact packet")
    if (not isinstance(compact, dict)
            or set(compact) != {"body", "original_packet_sha256"}
            or not isinstance(compact["body"], dict)
            or "sample_ids" in compact["body"]
            or not _is_sha256(compact["original_packet_sha256"])):
        raise ValueError("compact packet structure")
    body = copy.deepcopy(compact["body"])
    role = body.get("role")
    if not isinstance(role, str) or role not in common["roles"]:
        raise ValueError("compact packet role")
    body["sample_ids"] = peer.ids_for(common, role)
    full_packet = {"body": body, "body_sha256": peer.digest(body)}
    full_bytes = peer.canonical(full_packet)
    if _sha256(full_bytes) != compact["original_packet_sha256"]:
        raise ValueError("reconstructed original packet digest mismatch")
    peer.validate_packet(common, full_packet)
    return full_bytes
