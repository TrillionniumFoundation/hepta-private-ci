#!/usr/bin/env python3
"""Check native response decisions against the original response-owner semantics.

The literal behavioral cases below come from the pinned Rust owner, independently
of the HIA implementation. This raw gate covers classification and field presence;
the ordinary codex-api tests retain responsibility for serde, payloads and effects.
"""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import threading

from test_network_host_abi import native_inputs, recheck_inputs, profile_module_count


ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = "84bd4e794cc0a95d8a3caed2eaee9ad65b16d360"
OWNER = "codex-rs/codex-api/src/sse/responses.rs"
OWNER_SHA = "e5bdeb7325bb5b659cd09422905220c1201d86dabc1d24bc670326de62a72b50"
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
SOURCE_BYTES, RESULT_BYTES = 112, 128
GUARD = bytes(range(1, 34))
ITEM, DELTA, ITEM_ID, CALL_ID, SUMMARY, TEXT, CONTENT, RESPONSE = (1 << n for n in range(8))

# Expected commands encode the old owner's externally relevant dispatch choices.
# They deliberately do not import a generated table or inspect the HIA source.
EVENTS = {
    b"response.output_item.done": (1, ITEM),
    b"response.output_text.delta": (2, DELTA),
    b"response.custom_tool_call_input.delta": (3, DELTA | ITEM_ID),
    b"response.reasoning_summary_text.delta": (5, DELTA | SUMMARY),
    b"response.reasoning_summary_text.done": (6, ITEM_ID | TEXT | SUMMARY),
    b"response.reasoning_text.delta": (7, DELTA | CONTENT),
    b"response.created": (8, RESPONSE),
    b"response.failed": (9, RESPONSE),
    b"response.incomplete": (11, 0),
    b"response.completed": (12, RESPONSE),
    b"response.output_item.added": (13, ITEM),
    b"response.reasoning_summary_part.added": (14, SUMMARY),
}
IGNORED = (
    b"codex.response.metadata", b"response.content_part.added",
    b"response.content_part.done", b"response.custom_tool_call_input.done",
    b"response.function_call_arguments.delta", b"response.function_call_arguments.done",
    b"response.in_progress", b"response.metadata", b"response.output_text.done",
    b"response.reasoning_summary_part.done", b"responsesapi.websocket_timing",
)
ERRORS = {
    b"context_length_exceeded": 100, b"insufficient_quota": 101,
    b"usage_not_included": 102, b"cyber_policy": 103,
    b"misalignment_policy_violation": 104,
    b"invalid_prompt": 105, b"bio_policy": 105,
    b"server_is_overloaded": 106, b"slow_down": 106,
    b"rate_limit_exceeded": 107,
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def frame(text, fields=0, *, operation=0, present=1):
    require(type(text) is bytes, "test fixture must preserve exact bytes")
    return (struct.pack("<6Q", 1, operation, len(text), fields, present, 0)
            + text[:48].ljust(48, b"\0") + text[-6:].ljust(6, b"\0")
            + b"\0" * 10)


def original_event_action(kind, fields):
    if kind == b"response.custom_tool_call_input.delta":
        if fields & DELTA and fields & ITEM_ID:
            return 3
        return 4 if fields & DELTA and fields & CALL_ID else 0
    if kind == b"response.failed":
        return 9 if fields & RESPONSE else 10
    if kind in EVENTS:
        action, needed = EVENTS[kind]
        return action if fields & needed == needed else 0
    if kind in IGNORED:
        return 15
    return 16 if kind.endswith(b".delta") else 17


class Probe:
    def __init__(self, path):
        self.library = ctypes.CDLL(str(path))
        self.function = self.library.codex_hia_responses_dispatch
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, raw, action, label, *, capacity=128, workspace=b"", returned=128):
        source = bytearray(GUARD + raw + GUARD)
        output = bytearray(GUARD + b"\xa5" * capacity + GUARD)
        scratch = bytearray(GUARD + workspace + GUARD)
        before = tuple(bytes(value) for value in (source, output, scratch))
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value)
                  for value in (source, output, scratch)]
        ptrs = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p)
                for value in arrays]
        result = self.function(ptrs[0], len(raw), ptrs[1], capacity, ptrs[2], len(workspace))
        expected = bytearray(before[1])
        if returned == RESULT_BYTES:
            require(capacity >= RESULT_BYTES, "invalid successful test fixture")
            payload = raw + struct.pack("<2Q", action, 0)
            expected[len(GUARD):len(GUARD) + RESULT_BYTES] = payload
        with self.lock:
            self.counts["calls"] += 1
            self.counts[label.split("/")[0]] += 1
            self.counts["success" if result == RESULT_BYTES else "refusal"] += 1
        require(result == returned and source == before[0] and output == expected
                and scratch == before[2], json.dumps({
                    "label": label, "source_hex": raw.hex(), "capacity": capacity,
                    "expected_return": returned, "actual_return": result,
                    "expected_output_hex": bytes(expected).hex(),
                    "actual_output_hex": bytes(output).hex(),
                    "source_unchanged": source == before[0],
                    "workspace_unchanged": scratch == before[2],
                }))

    def event(self, kind, fields, label):
        self.call(frame(kind, fields), original_event_action(kind, fields), label)

    def error(self, code, label):
        self.call(frame(code or b"", operation=1, present=int(code is not None)),
                  ERRORS.get(code, 108), label)

    def reject(self, raw, label):
        for capacity in (0, RESULT_BYTES - 1, RESULT_BYTES):
            self.call(raw, None, f"{label}/{capacity}", capacity=capacity, returned=INVALID)


def semantic_cases(probe):
    for kind in (*EVENTS, *IGNORED, b"", b"response.new_tool_event", b"response.refusal.delta"):
        for fields in range(256):
            probe.event(kind, fields, "presence/" + kind.decode() + "/" + str(fields))
    for code in (None, b"", *ERRORS, b"unknown_error"):
        probe.error(code, "error/" + repr(code))
    for kind in (*EVENTS, *IGNORED):
        for index in range(len(kind)):
            changed = kind[:index] + bytes([kind[index] ^ 32]) + kind[index + 1:]
            probe.event(changed, 255, f"case-sensitive/{index}/{kind!r}")
        for changed in (kind + b"\0", b"\0" + kind, kind + b" ", kind + b".delta",
                        kind.upper(), kind[:-1], kind + b"x"):
            probe.event(changed, 255, "near-event/" + repr(changed))
    for code in ERRORS:
        for changed in (code + b"\0", b"\0" + code, code + b" ", code.upper(), code[:-1]):
            probe.error(changed, "near-error/" + repr(changed))
    for count in (0, 1, 5, 6, 7, 47, 48, 49, 50, 51, 52, 53, 54, 55, 127,
                  128, 1024, 65536, 1048577):
        for suffix in (b"", b".delta", b".Delta", b".delta\0"):
            value = b"x" * count + suffix
            probe.event(value, 255, f"length/{count}/{suffix!r}")
    for value in ("é", "汉字", "😀", "a\0b", "\ufeffresponse.created", "响应.delta",
                  "😀" * 13 + ".delta", "a" * 47 + "汉.delta", "é" * 24 + ".delta"):
        probe.event(value.encode(), 255, "unicode-event/" + repr(value))
        probe.error(value.encode(), "unicode-error/" + repr(value))
    # Raw admission promises bytes, not Unicode validation. Rust callers supply
    # valid Strings; split UTF-8 fragments and arbitrary raw bytes must stay safe.
    for value in (b"\xff", b"\xc0\xaf.delta", b"\x80" * 49, b"\0" * 53 + b".delta"):
        probe.event(value, 255, "raw-bytes/" + value.hex())
    rng = random.Random(8043)
    for index in range(512):
        value = bytes(rng.randrange(256) for _ in range(rng.randrange(180)))
        if index % 4 == 0:
            value += b".delta"
        probe.event(value, rng.randrange(256), f"random/{index}")
        probe.error(value, f"random-error/{index}")
    # The request carries a complete u64 length, never a narrowing cast.
    for size in (2**32 - 1, 2**32, 2**63, MAX):
        for suffix, action in ((b".delta", 16), (b"tailxx", 17)):
            raw = bytearray(frame(b"x" * 64 + suffix, 255))
            struct.pack_into("<Q", raw, 16, size)
            probe.call(bytes(raw), action, f"u64-length/{size}/{action}")


def refusal_cases(probe):
    good = frame(b"response.created", RESPONSE)
    for size in (*range(SOURCE_BYTES), *range(SOURCE_BYTES + 1, SOURCE_BYTES + 17)):
        probe.reject((good + b"\0" * 17)[:size], f"source-extent/{size}")
    for offset, values in ((0, (0, 2, MAX)), (8, (2, 3, MAX)),
                           (24, (256, 1 << 31, 1 << 63, MAX)), (32, (0, 2, MAX))):
        for value in values:
            bad = bytearray(good)
            struct.pack_into("<Q", bad, offset, value)
            probe.reject(bytes(bad), f"header/{offset}/{value}")
    for offset in (*range(40, 48), *range(102, 112)):
        for value in (1, 0x80, 0xFF):
            bad = bytearray(good)
            bad[offset] = value
            probe.reject(bytes(bad), f"reserved/{offset}/{value}")
    for size in range(55):
        valid = frame(bytes((n % 251) + 1 for n in range(size)))
        # Each zero-pad byte is independently constrained, including empty text.
        for offset in (*range(48 + min(size, 48), 96), *range(96 + min(size, 6), 102)):
            bad = bytearray(valid)
            bad[offset] = 0xA7
            probe.reject(bytes(bad), f"padding/{size}/{offset}")
        # Prefix and tail overlap through length 53; all shared bytes must agree.
        for index in range(min(size, 6)):
            original_index = max(0, size - 6) + index
            if original_index < 48:
                bad = bytearray(valid)
                bad[96 + index] ^= 0x80
                probe.reject(bytes(bad), f"overlap/{size}/{index}")
    for fields in (1, 2, 128, 255, 256, MAX):
        probe.reject(frame(b"slow_down", fields, operation=1), f"error-fields/{fields}")
    for presence in (2, MAX):
        probe.reject(frame(b"", operation=1, present=presence), f"error-presence/{presence}")
    for value in (b"x", b"\0", b"rate_limit_exceeded"):
        probe.reject(frame(value, operation=1, present=0), "absent-code/" + repr(value))
    for capacity in range(RESULT_BYTES):
        probe.call(good, None, f"short-output/{capacity}", capacity=capacity, returned=SHORT)
    for capacity in (RESULT_BYTES, RESULT_BYTES + 1, 257):
        for length in (0, 1, 7, 64, 257):
            scratch = bytes((n * 37 + 19) % 256 for n in range(length))
            probe.call(good, 8, f"guards/{capacity}/{length}", capacity=capacity, workspace=scratch)


def verify(args, report):
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    expected_count = profile_module_count(ROOT / "hia/network_host.hepta", args.build_profile)
    require(report["native_build"]["profile"] == args.build_profile
            and report["native_build"]["module_count"] == expected_count,
            "complete requested native build required")
    contract_path = ROOT / "hia/responses_dispatch.buffer_contract.json"
    contract_raw = contract_path.read_bytes()
    contract = json.loads(contract_raw)
    source = ROOT / "hia/responses_dispatch.hepta"
    require(contract["schema"] == "codex.hia.responses-dispatch-buffer-contract.v1"
            and contract["source_sha256"] == digest(source.read_bytes())
            and contract["source_bytes"] == source.stat().st_size, "native contract/source differs")
    original = subprocess.check_output(["git", "show", ORIGINAL + ":" + OWNER], cwd=ROOT, timeout=30)
    require(len(original) == 68819 and digest(original) == OWNER_SHA,
            "original response owner differs from the declared behavioral authority")
    report["original_owner"] = dict(revision=ORIGINAL, path=OWNER, bytes=len(original), sha256=OWNER_SHA)
    for path, raw in ((Path(__file__), Path(__file__).read_bytes()), (contract_path, contract_raw)):
        report["inputs"][str(path.resolve())] = digest(raw)
    library = directory / "libcodex_hia_responses_dispatch.so"
    require(str(library) in report["inputs"], "native library was not admitted")
    require(recheck_inputs(report), "native inputs changed before invocation")
    probe = Probe(library)
    semantic_cases(probe)
    refusal_cases(probe)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda n: probe.event(b"response.custom_tool_call_input.delta", n % 256,
                                           f"concurrent/{n}"), range(512)))
    report["counts"] = dict(sorted(probe.counts.items()))
    report["native_calls"] = probe.counts["calls"]
    require(recheck_inputs(report), "native inputs changed during qualification")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["full-native41", "full-native42", "full-native43", "full-native44", "current-locked"], default="full-native41")
    args = parser.parse_args()
    require(not args.report.exists(), "use a fresh report path")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.responses-dispatch-abi.v1", passed=False, skipped=0,
                  scope="Native byte classifier, all field-presence combinations, ABI rejection and memory guards; serde/payload/public-call qualification is separate.")
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "native_calls", "skipped")}))


if __name__ == "__main__":
    main()
