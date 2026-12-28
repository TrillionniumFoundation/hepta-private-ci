"""Deterministic inputs only; every expected answer comes from the original Rust CLI.

Cases are yielded one at a time. This module does not implement a decoder,
calculate expected errors, or turn input construction into a qualification pass.
"""
from dataclasses import dataclass
import random

MAX_MESSAGE = 64 * 1024 * 1024
RECORD = 60 * 1024
WINDOW = 1024 * 1024


@dataclass(frozen=True)
class Case:
    identity: str
    operation: int
    length: int = 0
    initial: bytes = b""
    record: bytes = b""
    payload: bytes = b""
    source_test: str | None = None


def frame(payload):
    """Construct a test input; this is not the expected output of a decoder."""
    return len(payload).to_bytes(4, "big") + payload


def cases():
    lengths = {0, 1, 2, 3, 4, 255, 256, 257, RECORD - 1, RECORD, RECORD + 1,
               WINDOW - 1, WINDOW, WINDOW + 1, MAX_MESSAGE - 1, MAX_MESSAGE,
               MAX_MESSAGE + 1, 2**32 - 1, 2**32, 2**32 + 1, 2**63 - 1, 2**63,
               2**64 - 1}
    for width in range(1, 64):
        for delta in (-1, 0, 1):
            lengths.add((1 << width) + delta)
    for length in sorted(lengths):
        yield Case(f"prefix-{length}", 0, length=length)

    for size in (0, 1, 2, 3, 4, 17, 255, 256, RECORD - 4, RECORD,
                 WINDOW - 4, WINDOW, WINDOW + 1):
        yield Case(f"frame-payload-{size}", 2, payload=b"q" * size)

    for prefix_length in range(4):
        for prefix in (b"\0\0\0\0", b"\0\0\0\1", b"\x04\0\0\0", b"\xff" * 4):
            fragment = prefix[:prefix_length]
            for split in range(prefix_length + 1):
                yield Case(f"short-prefix-{prefix.hex()}-{prefix_length}-{split}", 1,
                           initial=fragment[:split], record=fragment[split:])

    for declared in (0, 1, 2, 3, RECORD, MAX_MESSAGE - 1, MAX_MESSAGE,
                     MAX_MESSAGE + 1, 2**32 - 1):
        header = declared.to_bytes(4, "big")
        payloads = (b"", b"a", b"abc", b"z" * 97)
        for index, payload in enumerate(payloads):
            raw = header + payload
            for split in range(5):
                yield Case(f"declared-{declared}-payload-{index}-split-{split}", 1,
                           initial=raw[:split], record=raw[split:])

    initial_states = (b"", b"\0", b"\0\0\0", b"\xff" * 4, frame(b"old"),
                      b"\0\0\0\5abcd")
    for index, initial in enumerate(initial_states):
        for size in (0, 1, 3, 4, RECORD - 1, RECORD, RECORD + 1, RECORD * 2 + 1):
            yield Case(f"record-admission-{index}-{size}", 1,
                       initial=initial, record=b"\x00" * size,
                       source_test="rejects_oversized_plaintext_record" if size > RECORD else None)
    yield Case("record-admission-64MiB-before-invalid-initial", 1,
               initial=b"\xff" * 4, record=b"r" * MAX_MESSAGE)
    yield Case("frame-maximum-plus-one-full-payload", 2,
               payload=b"v" * (MAX_MESSAGE + 1))

    for count in (1, 2, 63, 64, 65, 127, 128, 129, 4096, RECORD // 5):
        raw = frame(b"m") * count
        yield Case(f"many-frames-{count}", 1, record=raw,
                   source_test="reassembles_many_messages_from_one_record")
        yield Case(f"many-frames-late-invalid-{count}", 1,
                   initial=raw, record=b"\0\0\0\0")
        yield Case(f"many-frames-short-tail-{count}", 1,
                   initial=raw, record=b"\0\0\0")

    # A frame can cross the borrowed prefix. The real bytes remain in Rust's
    # full buffer, including payload bytes which HIA never needs to inspect.
    for size in (WINDOW - 8, WINDOW - 7, WINDOW - 6, WINDOW - 5, WINDOW - 4,
                 WINDOW - 3, WINDOW - 2, WINDOW - 1, WINDOW, WINDOW + 1,
                 WINDOW * 2 + 17):
        raw = frame(b"w" * size)
        for tail, suffix in (("empty", b""), ("short", b"\0\0\0"),
                             ("complete", frame(b"next")), ("invalid", b"\xff" * 4)):
            yield Case(f"window-{size}-{tail}", 1, initial=raw, record=suffix)
        yield Case(f"window-{size}-incomplete", 1, initial=raw[:-1])
        yield Case(f"window-{size}-completed-now", 1, initial=raw[:-1], record=raw[-1:])

    # Exact legal maximum and adjacent rejected values use a single live large
    # fixture at a time. No result is predetermined here.
    for size in (MAX_MESSAGE - 1, MAX_MESSAGE):
        payload = b"b" * size
        yield Case(f"frame-maximum-{size}", 2, payload=payload)
        raw = frame(payload)
        del payload
        yield Case(f"decode-maximum-{size}", 1, initial=raw[:-1], record=raw[-1:])
        yield Case(f"decode-maximum-{size}-late-invalid", 1, initial=raw, record=b"\0" * 4)
        yield Case(f"decode-maximum-{size}-next-complete", 1, initial=raw, record=frame(b"end"))
        del raw
    yield Case("declared-maximum-plus-one-no-payload", 1,
               record=(MAX_MESSAGE + 1).to_bytes(4, "big"),
               source_test="rejects_declared_message_length_above_limit_without_payload")
    yield Case("declared-u32-maximum-no-payload", 1, record=b"\xff" * 4)

    # Complete prefixes and arbitrary fragments exercise all original state
    # transitions. These are wire fixtures, with answers solely from Rust.
    rng = random.Random(0x4E4F495345)
    for case_number in range(256):
        parts = [frame(rng.randbytes(rng.randrange(1, 97)))
                 for _ in range(rng.randrange(0, 12))]
        wire = b"".join(parts)
        if case_number % 4 == 0:
            wire += rng.choice((b"\0", b"\0\0", b"\0\0\0", b"\xff" * 4,
                                b"\0\0\0\0", b"\0\0\x01\0x"))
        split = rng.randrange(len(wire) + 1)
        yield Case(f"deterministic-fragment-{case_number}", 1,
                   initial=wire[:split], record=wire[split:])

    # The four unchanged original Rust tests remain a separate actual-test
    # obligation. This byte-stream variant covers the large-record pattern.
    payload = b'noise-opaque-' + b"x" * (128 * 1024)
    wire = frame(payload)
    for split in range(RECORD, len(wire), RECORD):
        yield Case(f"large-original-pattern-fragment-{split}", 1,
                   initial=wire[:split], record=wire[split:split + RECORD],
                   source_test="fragments_and_reassembles_large_jsonrpc_message")


def metadata():
    return {"schema": "hepta.exec-noise-framing.inputs.v2",
            "oracle": "complete original Rust source and actual crate dependencies",
            "python_expected_decoder": False, "seed": 0x4E4F495345,
            "original_four_tests_separate": True}
