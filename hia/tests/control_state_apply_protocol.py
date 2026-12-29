#!/usr/bin/env python3
"""Fixed transport for complete original Control apply results; no semantic oracle."""
import struct

REQUEST_BYTES = 288
REPLY_BYTES = 576
WORKSPACE_BYTES = 608
PROTOCOL_VERSION = 1
MAX_U64 = (1 << 64) - 1
SOURCE_REFERENCE = "7e4ae290799028ae52a9c34469001c7920d33fc2"
SOURCE_TREE = "49c8443cccb2a31860356492bc208c5aae29b21f"

def request(case):
    """Encode typed inputs only. The original Rust implementation decides the result."""
    fields = ("revision", "authority_epoch", "mode", "expected_revision",
              "expected_authority_epoch", "action")
    scalars = [case[name] for name in fields]
    if any(type(value) is not int or not 0 <= value <= MAX_U64 for value in scalars):
        raise ValueError("typed input scalar outside u64")
    revision, epoch, mode, expected_revision, expected_epoch, action = scalars
    if revision == 0 or expected_revision == 0 or mode > 3 or action > 3:
        raise ValueError("noncanonical typed input")
    operation_id = case["operation_id"].encode("ascii")
    if not 1 <= len(operation_id) <= 128:
        raise ValueError("typed StableId length")
    if any(not (48 <= byte <= 57 or 65 <= byte <= 90 or 97 <= byte <= 122
                or byte in b"._-:") for byte in operation_id):
        raise ValueError("typed StableId grammar")
    configuration = case["configuration_digest"]
    payload = case["payload_digest"]
    if type(configuration) is not bytes or len(configuration) != 32:
        raise ValueError("configuration digest extent")
    if type(payload) is not bytes or len(payload) != 32:
        raise ValueError("payload digest extent")
    encoded = (struct.pack("<8Q", PROTOCOL_VERSION, revision, epoch, mode,
                           expected_revision, expected_epoch, action, len(operation_id))
               + configuration + payload + operation_id
               + bytes(128 - len(operation_id)) + bytes(32))
    assert len(encoded) == REQUEST_BYTES
    return encoded

def split_requests(data):
    if len(data) % REQUEST_BYTES:
        raise ValueError("incomplete request stream")
    return [data[i:i+REQUEST_BYTES] for i in range(0, len(data), REQUEST_BYTES)]

def split_replies(data):
    if len(data) % REPLY_BYTES:
        raise ValueError("incomplete complete-result stream")
    return [data[i:i+REPLY_BYTES] for i in range(0, len(data), REPLY_BYTES)]
