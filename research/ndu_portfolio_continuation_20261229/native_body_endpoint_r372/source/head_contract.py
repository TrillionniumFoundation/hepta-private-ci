"""Frozen single-model data contract. This module never runs a native model."""
from pathlib import Path
import hashlib
import struct
from head_math import lift_bits, f32_to_f64_bits

NATIVE_SHA = "dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28"
FIXTURES = {
    "trained_raw.hcsnq": (1526, "143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299"),
    "development_inputs.bin": (240715, "ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6"),
    "holdout16.golden": (116400, "e6d801736a500968ce56614589357055295d47011ea5cc9ec6c7beed1f13fb86"),
}
IDS = ("dev_0000_a", "dev_1494_a", "dev_0000_b", "dev_1494_b",
       "teacher_input_0", "teacher_input_1")
TICKS = (80, 80, 80, 80, 16, 16)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def read_fixtures(root):
    answer = {}
    for name, (size, digest) in FIXTURES.items():
        raw = (Path(root)/name).read_bytes()
        if len(raw) != size or sha(raw) != digest:
            raise ValueError("fixed fixture identity: "+name)
        answer[name] = raw
    return answer


def model_words(raw):
    if len(raw) != 1526 or raw[:8] != b"HCSNQ001":
        raise ValueError("native model shape")
    words = [format(int.from_bytes(raw[198+8*j:206+8*j], "little"), "016x")
             for j in range(166)]
    for word in words:
        lift_bits(word)
    return words


def require_head_only(before, after):
    model_words(before)
    model_words(after)
    if before[:806] != after[:806]:
        raise ValueError("header or first 76 native parameters changed")


def frozen_inputs(fixtures):
    dev, teacher = fixtures["development_inputs.bin"], fixtures["holdout16.golden"]
    if dev[:8] != b"HCSNI01\0" or struct.unpack_from(">III", dev, 8) != (1495, 8, 10):
        raise ValueError("development input header")
    if teacher[:8] != b"HCSNQT01" or struct.unpack_from(">II", teacher, 8) != (2, 16):
        raise ValueError("teacher input header")
    cases = []
    for sample in (0, 1494, 0, 1494):
        rows = []
        for t in range(80):
            row = []
            for j in range(5):
                pos = 20+4*((sample*8+t//10)*5+j)
                word = f32_to_f64_bits(dev[pos:pos+4])
                row.append(word)
            rows.append(row)
        cases.append(rows)
    for sample in range(2):
        base = 16+sample*(16*5+16*448+26)*8
        rows = [[format(int.from_bytes(teacher[base+8*(5*t+j):base+8*(5*t+j+1)],
                         "little"), "016x") for j in range(5)] for t in range(16)]
        cases.append(rows)
    for rows in cases:
        for row in rows:
            for word in row:
                lift_bits(word)
    if cases[0] != cases[2] or cases[1] != cases[3]:
        raise ArithmeticError("declared input duplicates")
    return cases


def pack_inputs(cases):
    if len(cases) != 6 or tuple(map(len, cases)) != TICKS:
        raise ValueError("six fixed input lengths")
    raw = bytearray(b"HEADIN01")
    for ticks in TICKS:
        raw.extend(ticks.to_bytes(4, "big"))
    for rows in cases:
        for row in rows:
            if len(row) != 5:
                raise ValueError("five input features")
            for word in row:
                lift_bits(word)
                raw.extend(int(word, 16).to_bytes(8, "little"))
    if len(raw) != 14112:
        raise ArithmeticError("packed input size")
    return bytes(raw)


def validate_capture(capture, raw_model, cases):
    if capture.get("schema") != "hepta.native_head.capture.v1":
        raise ValueError("capture schema")
    if capture.get("native_source_sha256") != NATIVE_SHA:
        raise ValueError("native source identity")
    if capture.get("parameters_bits") != model_words(raw_model):
        raise ValueError("capture model differs from the one shared native head")
    records = capture.get("cases")
    if not isinstance(records, list) or len(records) != 6:
        raise ValueError("six complete native cases")
    for j, record in enumerate(records):
        if record.get("case_id") != IDS[j] or record.get("ticks") != TICKS[j]:
            raise ValueError("case order or ticks")
        if record.get("input_bits") != cases[j] or record.get("status") != "OK":
            raise ValueError("complete input identity or native success")
        for key, size in (("features_bits", 8), ("logits_bits", 10)):
            words = record.get(key)
            if not isinstance(words, list) or len(words) != size:
                raise ValueError("capture field shape")
            for word in words:
                lift_bits(word)
    if (capture.get("successful_forward_calls") != 6
            or capture.get("failed_partial_ticks_unknown") is not False):
        raise ValueError("contradictory successful/partial native status")
    if capture.get("native_forward_calls") != 6 or capture.get("native_ticks") != 352:
        raise ValueError("complete native work counts")
    return records


def require_same_features(before, after):
    if len(before) != 6 or len(after) != 6:
        raise ValueError("six endpoint records")
    for old, new in zip(before, after):
        if old["features_bits"] != new["features_bits"]:
            raise ValueError("features drifted under a head-only update")
