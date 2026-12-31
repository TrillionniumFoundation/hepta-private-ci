#!/usr/bin/env python3
"""Both real exports: transport/state-continuation checks, not a policy oracle.

The independent semantic authority is the six whole-Rust object executions.
No allocated u64::MAX collection is claimed by the scalar continuation cases.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import sys
import threading

from test_automation_interval_math_abi import Guard

MAGIC = 0x45585631
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
U64_MAX = (1 << 64) - 1
RESPONSE = 352


def frame(state, event, arguments=(0, 0, 0, 0)):
    assert len(state) == 16 and len(arguments) == 4
    return struct.pack("<24Q", 1, event, *state, *arguments, 0, 0)


class ObservedExport:
    def __init__(self, library, symbol, output):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.symbol = symbol
        self.output = output
        self.lock = threading.Lock()
        self.attempted = Counter()
        self.verified = Counter()

    def call(self, source_bytes, label, expected_code=RESPONSE, capacity=RESPONSE, workspace=b""):
        source = Guard(source_bytes)
        output = Guard(b"\x6d" * capacity)
        scratch = Guard(workspace)
        code = self.function(source.pointer, len(source_bytes), output.pointer,
                             capacity, scratch.pointer, len(workspace))
        body = bytes(output.raw)[33:33 + capacity]
        row = dict(label=label, symbol=self.symbol, source_hex=source_bytes.hex(),
                   workspace_hex=workspace.hex(), capacity=capacity, returned=code,
                   expected_transport_status=expected_code, output_hex=body.hex())
        category = label.split("/", 1)[0]
        with self.lock:
            self.attempted[category] += 1
            self.output.write(json.dumps(row, sort_keys=True) + "\n")
        assert code == expected_code, row
        source.verify(source_bytes)
        scratch.verify(workspace)
        if code == RESPONSE:
            assert body[:192] == source_bytes
            output.verify(body[:RESPONSE] + output.data[RESPONSE:])
            words = struct.unpack("<20Q", body[192:RESPONSE])
            assert words[0] == MAGIC and words[12:16] == (0,) * 4
            assert words[1] in range(1, 13)
            assert words[16] == (0 if words[1] == 12 else words[1])
            assert words[17] == words[3] and words[19] == 0
            operand = words[5] if words[1] == 2 else (
                words[7] if words[1] in (4, 9) else (
                    words[9] if words[1] in (5, 6) else (words[11] if words[1] == 8 else 0)))
            assert words[18] == operand
        else:
            output.verify(output.data)
        with self.lock:
            self.verified[category] += 1
        return code, body[:RESPONSE] if code == RESPONSE else body


def run(directory, output_path):
    transcripts = []
    probes = []
    report = dict(schema="codex.hia.example-validation-raw.v1", passed=False,
                  independent_semantic_oracle="actual complete original Rust owner, separate gate section",
                  cross_export_equality_is_not_a_replacement_oracle=True,
                  scalar_u64_max_is_not_an_allocated_collection=True, symbols=[])
    try:
        for filename, symbol in (("example_validation.so", "f0"),
                                 ("libcodex_hia_example_validation.so", "codex_hia_example_validation")):
            transcript = output_path.with_name(output_path.stem + "-" + symbol + ".jsonl")
            stream = transcript.open("x")
            transcripts.append((transcript, stream))
            probes.append(ObservedExport(directory / filename, symbol, stream))
        valid_samples = []

        def both(raw, label, expected=RESPONSE, capacity=RESPONSE, workspace=b""):
            first = probes[0].call(raw, label, expected, capacity, workspace)
            second = probes[1].call(raw, label, expected, capacity, workspace)
            assert first == second, (label, "native exports disagree")
            return first[1]

        terminals = set()
        scenarios = []
        for groups in (0, 1, 3):
            for rules in (0, 1, 3):
                for negatives in (0, 1, 3):
                    for positives in (0, 1, 3):
                        for seed in range(3):
                            scenarios.append(([(rules, negatives, positives)] * groups, seed))
        scenarios.append(([(257, 257, 257)], 2))
        scenarios.append(([(1, 0, 0)] * 257, 0))
        for number, (groups, seed) in enumerate(scenarios):
            raw = frame([0] * 16, 0, (len(groups), 0, 0, 0))
            maximum_frames = 1 + sum(8 + 2 * rules + negatives + 2 * positives
                                     for rules, negatives, positives in groups)
            for step in range(maximum_frames):
                body = both(raw, f"continuation/{number}/{step}")
                if len(valid_samples) < 32:
                    valid_samples.append((raw, body))
                state = list(struct.unpack("<16Q", body[192:320]))
                phase = state[1]
                if phase in (9, 10, 12):
                    terminals.add(phase)
                    break
                if phase == 1:
                    raw = frame(state, 1, (*groups[state[3]], 0))
                elif phase == 2:
                    raw = frame(state, 2, (state[5], 0, 0, 0))
                elif phase == 3:
                    raw = frame(state, 3)
                elif phase == 4:
                    observed = int(seed == 0 and (state[7] + state[3]) % 3 == 0)
                    raw = frame(state, 4, (state[7], observed, 0, 0))
                elif phase == 5:
                    observed = int(seed == 2 or (state[9] + state[3]) % 3 == 0)
                    raw = frame(state, 5, (state[9], observed, 0, 0))
                elif phase == 6:
                    raw = frame(state, 6, (state[9], state[10] + 1, 0, 0))
                elif phase == 7:
                    raw = frame(state, 7)
                elif phase == 8:
                    raw = frame(state, 8, (state[11], 0, 0, 0))
                elif phase == 11:
                    raw = frame(state, 11, (state[3], 0, 0, 0))
                else:
                    raise AssertionError(("unrecognized continuation", phase))
            else:
                raise AssertionError(("continuation exceeded complete script-derived event bound", number))
        assert terminals == {9, 10, 12}, terminals
        report["continuation_scenarios"] = len(scenarios)
        report["terminal_phases"] = sorted(terminals)

        def state(phase, groups=U64_MAX, group=U64_MAX - 1, rules=U64_MAX,
                  rule=U64_MAX, negatives=U64_MAX, negative=U64_MAX,
                  positives=U64_MAX, positive=0, misses=0, debug=0):
            return [MAGIC, phase, groups, group, rules, rule, negatives, negative,
                    positives, positive, misses, debug, 0, 0, 0, 0]

        boundaries = [0, 1, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, U64_MAX - 1, U64_MAX]
        for index, value in enumerate(boundaries):
            both(frame([0] * 16, 0, (value, 0, 0, 0)), f"scalar-begin/{index}")
            empty = [MAGIC, 1, 1, 0, *([0] * 12)]
            both(frame(empty, 1, (value, value, value, 0)), f"scalar-metadata/{index}")
        scalars = [
            (state(2, rule=U64_MAX - 1, negative=0), 2, (U64_MAX - 1, 0, 0, 0)),
            (state(3, negative=0), 3, (0, 0, 0, 0)),
            (state(4, negative=U64_MAX - 1), 4, (U64_MAX - 1, 0, 0, 0)),
            (state(4, negative=U64_MAX - 1), 4, (U64_MAX - 1, 1, 0, 0)),
            (state(5, positive=U64_MAX - 1, misses=U64_MAX - 1), 5, (U64_MAX - 1, 1, 0, 0)),
            (state(5, positive=U64_MAX - 1, misses=U64_MAX - 1), 5, (U64_MAX - 1, 0, 0, 0)),
            (state(6, positive=U64_MAX - 1, misses=U64_MAX - 1), 6, (U64_MAX - 1, U64_MAX, 0, 0)),
            (state(7, positive=U64_MAX, misses=U64_MAX), 7, (0, 0, 0, 0)),
            (state(8, positive=U64_MAX, misses=U64_MAX, debug=U64_MAX - 1), 8, (U64_MAX - 1, 0, 0, 0)),
            (state(11, positive=U64_MAX), 11, (U64_MAX - 1, 0, 0, 0)),
        ]
        for index, (before, event, arguments) in enumerate(scalars):
            raw = frame(before, event, arguments)
            body = both(raw, f"scalar-transition/{index}")
            valid_samples.append((raw, body))
        report["scalar_transition_cases"] = len(scalars) + len(boundaries) * 2

        begin = frame([0] * 16, 0, (0, 0, 0, 0))
        for capacity in range(RESPONSE):
            both(begin, f"short-output/{capacity}", SHORT, capacity)
        for capacity in (RESPONSE, RESPONSE + 1, RESPONSE + 17, RESPONSE + 129):
            for size in (0, 1, 8, 33):
                both(begin, f"unused-workspace-and-tail/{capacity}/{size}",
                     capacity=capacity, workspace=b"W" * size)
        malformed = [(f"length-{size}", (begin + b"\0" * max(0, size - len(begin)))[:size])
                     for size in (0, 1, 8, 191, 193, 384)]
        words = list(struct.unpack("<24Q", begin))
        for word in (0, 1, *range(2, 18), 19, 20, 21, 22, 23):
            for value in ((0, 2, U64_MAX) if word == 0 else (U64_MAX,)):
                mutated = words.copy()
                mutated[word] = value
                malformed.append((f"begin-word-{word}-{value}", struct.pack("<24Q", *mutated)))
        active = state(4, groups=2, group=0, rules=2, rule=2, negatives=2,
                       negative=0, positives=3, positive=0)
        active_frame = frame(active, 4, (0, 0, 0, 0))
        active_words = list(struct.unpack("<24Q", active_frame))
        for word, value in ((2, 0), (3, 0), (3, 9), (3, 10), (3, 12),
                            (5, 2), (7, 3), (9, 2), (11, 4), (12, 1),
                            (13, 1), (14, 1), (15, 1), (16, 1), (17, 1),
                            (18, 1), (19, 2), (20, 1), (21, 1)):
            mutated = active_words.copy()
            mutated[word] = value
            malformed.append((f"active-word-{word}-{value}", struct.pack("<24Q", *mutated)))
        for label, raw in malformed:
            for capacity in (0, RESPONSE - 1, RESPONSE, RESPONSE + 17):
                both(raw, "invalid/" + label + "/" + str(capacity), INVALID, capacity)
        for terminal in (9, 10, 12):
            s = ([MAGIC, 12, 0, 0, *([0] * 12)] if terminal == 12 else
                 state(terminal, positive=U64_MAX if terminal == 10 else 0,
                       negative=U64_MAX - 1 if terminal == 9 else U64_MAX,
                       misses=1 if terminal == 10 else 0,
                       debug=U64_MAX if terminal == 10 else 0))
            both(frame(s, 0), f"terminal-resume/{terminal}", INVALID)

        def concurrent(index):
            raw, expected = valid_samples[index * 17 % len(valid_samples)]
            body = both(raw, f"concurrent/{index}")
            assert body == expected
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(concurrent, range(256)))
        report["concurrent_calls_per_symbol"] = 256
        report["passed"] = True
    finally:
        for probe, (path, stream) in zip(probes, transcripts):
            stream.flush()
            stream.close()
            entry = dict(symbol=probe.symbol, attempted=dict(probe.attempted),
                         verified=dict(probe.verified), transcript=str(path),
                         bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            report["symbols"].append(entry)
            if entry["attempted"] != entry["verified"]:
                report["passed"] = False
        report["native_calls"] = sum(sum(item["verified"].values()) for item in report["symbols"])
        with output_path.open("x") as out:
            json.dump(report, out, indent=2, sort_keys=True)
            out.write("\n")
    assert report["passed"]
    return report


if __name__ == "__main__":
    assert len(sys.argv) == 3
    report = run(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]))
    print(json.dumps({"passed": report["passed"], "native_calls": report["native_calls"]}))
