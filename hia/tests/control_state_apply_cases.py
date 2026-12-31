#!/usr/bin/env python3
"""Complete Control apply input corpus; all expected results come from original Rust."""
import hashlib
from control_state_apply_protocol import request

MAX_U64 = (1 << 64) - 1
EXPECTED_WHOLE_CASES = 6208
CORPUS_COUNTS = {"semantic_cross_product": 5184, "all_stable_id_lengths": 128,
                 "digest_bit_positions": 640, "deterministic_full_width": 256}
CONFIGURATION = bytes(range(1, 33))
PAYLOAD = bytes(range(33, 65))
ZERO = bytes(32)
PERMITTED_INPUTS = ((0, 0), (1, 1), (2, 3), (1, 2), (2, 2))
REVISION_PAIRS = ((1, 1), (2, 2), ((1 << 63)-1, (1 << 63)-1),
                  (1 << 63, 1 << 63), (MAX_U64-1, MAX_U64-1),
                  (MAX_U64, MAX_U64), (1, 2), (MAX_U64, 1), (1, MAX_U64))
EPOCH_PAIRS = ((1, 1), (7, 7), (1 << 63, 1 << 63), (MAX_U64, MAX_U64),
               (0, 0), (0, 7), (7, 0), (7, 8), (MAX_U64, MAX_U64-1))
IDS = ("x", "operation:1", ":._-AZaz09", "id." + "x"*125)

def _case(label, group, revision, epoch, mode, expected_revision, expected_epoch,
          action, operation_id, configuration=CONFIGURATION, payload=PAYLOAD):
    return {"label": label, "group": group, "revision": revision,
            "authority_epoch": epoch, "mode": mode, "expected_revision": expected_revision,
            "expected_authority_epoch": expected_epoch, "action": action,
            "operation_id": operation_id, "configuration_digest": configuration,
            "payload_digest": payload}

def whole_cases():
    result = []
    digests = ((CONFIGURATION, PAYLOAD), (ZERO, PAYLOAD), (CONFIGURATION, ZERO), (ZERO, ZERO))
    for mode in range(4):
        for action in range(4):
            for ri, (revision, expected_revision) in enumerate(REVISION_PAIRS):
                for ei, (epoch, expected_epoch) in enumerate(EPOCH_PAIRS):
                    for di, (configuration, payload) in enumerate(digests):
                        result.append(_case(
                            f"matrix-m{mode}-a{action}-r{ri}-e{ei}-d{di}",
                            "semantic_cross_product", revision, epoch, mode,
                            expected_revision, expected_epoch, action,
                            IDS[(mode + action + ri + ei + di) % len(IDS)],
                            configuration, payload))
    alphabet = "AZaz09._-:"
    for length in range(1, 129):
        mode, action = PERMITTED_INPUTS[(length-1) % len(PERMITTED_INPUTS)]
        identity = "".join(alphabet[i % len(alphabet)] for i in range(length))
        revision = (1 << 63) + length
        result.append(_case(f"id-length-{length}", "all_stable_id_lengths",
                            revision, MAX_U64, mode, revision, MAX_U64, action, identity))
    for position in range(32):
        for byte in (1, 128):
            varied = bytearray(32)
            varied[position] = byte
            for field in ("configuration", "payload"):
                for ti, (mode, action) in enumerate(PERMITTED_INPUTS):
                    configuration = bytes(varied) if field == "configuration" else CONFIGURATION
                    payload = bytes(varied) if field == "payload" else PAYLOAD
                    result.append(_case(f"digest-{field}-p{position}-v{byte}-t{ti}",
                        "digest_bit_positions", 1, (1 << 63)+position, mode, 1,
                        (1 << 63)+position, action, f"digest:{field}:{position}:{byte}:{ti}",
                        configuration, payload))
    for index in range(256):
        seed = hashlib.sha256(b"control-state-apply-input-v1:" + str(index).encode("ascii")).digest()
        revision = 1 + int.from_bytes(seed[:8], "little") % (MAX_U64-1)
        epoch = int.from_bytes(seed[8:16], "little")
        mode = seed[16] % 4
        action = seed[17] % 4
        expected_revision = revision if index % 4 else 1 + int.from_bytes(seed[18:26], "little") % MAX_U64
        expected_epoch = epoch if index % 3 else int.from_bytes(seed[24:32], "big")
        configuration = hashlib.sha256(b"configuration-input:" + seed).digest()
        payload = hashlib.sha256(b"payload-input:" + seed).digest()
        result.append(_case(f"full-width-{index}", "deterministic_full_width",
                            revision, epoch, mode, expected_revision, expected_epoch,
                            action, f"random:{index}:{seed.hex()}", configuration, payload))
    assert len(result) == EXPECTED_WHOLE_CASES
    assert len({case["label"] for case in result}) == EXPECTED_WHOLE_CASES
    assert {group: sum(case["group"] == group for case in result) for group in CORPUS_COUNTS} == CORPUS_COUNTS
    for case in result:
        request(case)
    return result
