"""Fixed native corpus comparison, injected into reviewed ABI admission.

The caller must admit the exact native artifact and original-only result first.
This module neither loads a library nor compiles or launches any executable.
"""
import ctypes
import json

from intuition_request_admission_cases import INVALID, SHORT, U64_MAX, WIDE_COUNTS, WORKSPACE
from intuition_request_admission_cases import inventory, protocol_cases, request_cases

GUARD = 32


class Guarded:
    def __init__(self, payload, guard):
        self.length = len(payload)
        self.guard = bytes([guard]) * GUARD
        initial = self.guard + bytes(payload) + self.guard
        self.storage = (ctypes.c_ubyte * len(initial)).from_buffer_copy(initial)
        self.before = bytes(self.storage)

    @property
    def pointer(self):
        return ctypes.cast(ctypes.byref(self.storage, GUARD), ctypes.POINTER(ctypes.c_ubyte))

    def payload(self):
        return bytes(self.storage)[GUARD:GUARD + self.length]

    def check_guards(self, label):
        actual = bytes(self.storage)
        if actual[:GUARD] != self.guard or actual[-GUARD:] != self.guard:
            raise AssertionError(f"{label}: guard bytes changed")


def invoke(entry, label, source, output_length, workspace_length, expected, fill=0x6D):
    src = Guarded(source, 0xC3)
    out = Guarded(bytes([0xA5]) * output_length, 0xD6)
    work = Guarded(bytes([fill]) * workspace_length, 0xE7)
    written = entry(src.pointer, len(source), out.pointer, output_length,
                    work.pointer, workspace_length)
    src.check_guards(label)
    out.check_guards(label)
    work.check_guards(label)
    if bytes(src.storage) != src.before:
        raise AssertionError(f"{label}: source mutated")
    if isinstance(expected, int):
        if expected not in (INVALID, SHORT) or written != expected:
            raise AssertionError(f"{label}: refusal status differs: {written}")
        if bytes(out.storage) != out.before or bytes(work.storage) != work.before:
            raise AssertionError(f"{label}: refused call mutated a buffer")
    else:
        if written != len(expected):
            raise AssertionError(f"{label}: exact reply length differs: {written}")
        actual = out.payload()
        if actual != expected + bytes([0xA5]) * (output_length - len(expected)):
            raise AssertionError(f"{label}: full original reply or untouched output tail differs")
        actual_work = work.payload()
        if (actual_work[:320] != bytes([fill]) * 320
                or actual_work[608:640] != bytes([fill]) * 32):
            raise AssertionError(f"{label}: reserved workspace bytes changed")


def compare_reviewed(entry, vectors_path, original_result):
    """Run only after the caller's source/artifact/budget gates admit `entry`."""
    if original_result.get("original_rust_profiles_agree") is not True:
        raise ValueError("independent original profiles have not agreed")
    plan = inventory()
    expected_cases = list(request_cases())
    labels = [case.label for case in expected_cases]
    with open(vectors_path, encoding="ascii") as stream:
        vectors = [json.loads(line) for line in stream]
    if ([vector["label"] for vector in vectors] != labels
            or len(vectors) != plan["request_cases_planned"]):
        raise ValueError("reviewed original vectors do not match this case plan")
    # Artifact and file hashes are the outer admission's responsibility. This
    # helper independently checks source widths, labels, and complete replies.
    entry.argtypes = [ctypes.POINTER(ctypes.c_ubyte), ctypes.c_uint64] * 3
    entry.restype = ctypes.c_uint64
    calls = 0
    for vector in vectors:
        source = bytes.fromhex(vector["source_hex"])
        reply = bytes.fromhex(vector["reply_hex"])
        if len(source) > 28416 or len(reply) != len(source) + 80:
            raise ValueError("reviewed original vector width differs")
        invoke(entry, vector["label"], source, len(reply) + 31, WORKSPACE, reply)
        calls += 1
    for case in protocol_cases():
        invoke(entry, case.label, case.source, case.output_length, case.workspace_length,
               case.expected_return)
        calls += 1
    helpers = original_result.get("wide_count_helper_results", [])
    if helpers != [{"count": count, "status": 1, "detail": U64_MAX} for count in WIDE_COUNTS]:
        raise ValueError("the seven separate actual original count-helper outcomes are missing")
    # These seven original helper outcomes are separately corroborated only.
    # They are neither full-request equivalence nor native ABI call evidence.
    repeated = {"count-valid-1", "count-valid-128", "maximum-canonical-preimage-25391"}
    for vector in vectors:
        if vector["label"] in repeated:
            source, reply = bytes.fromhex(vector["source_hex"]), bytes.fromhex(vector["reply_hex"])
            for fill in (0, 255):
                invoke(entry, f"{vector['label']}-work-{fill}", source,
                       len(reply) + 31, WORKSPACE, reply, fill)
                calls += 1
    expected_calls = plan["request_cases_planned"] + plan["protocol_refusal_cases_planned"] + 6
    if calls != expected_calls:
        raise AssertionError("fixed native call count differs")
    return {
        "request_comparisons": plan["request_cases_planned"],
        "protocol_refusals": plan["protocol_refusal_cases_planned"],
        "original_count_helper_only": 7,
        "native_calls_from_count_helpers": 0,
        "additional_workspace_initializations": 6,
        "native_calls": calls,
        "consumer_tests_run": False,
        "whole_product_qualified": False,
    }
