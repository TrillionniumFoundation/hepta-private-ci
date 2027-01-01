"""SOURCE_ONLY V2 storage menu with caller-owned actual-byte failure prefixes.

The twelve cases and bank algorithm are unchanged. Returned bank/token bytes are
retained before assertions. Fixture bytes are never relabeled as actual outputs.
"""
from dataclasses import FrozenInstanceError
import hashlib
import struct
from frozen_input_bank import FrozenInputBank


def _pack(values):
    return struct.pack("<" + "d" * len(values), *values)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run_storage_cases(journal, retained):
    if type(journal) is not list or journal or type(retained) is not dict or retained:
        raise ValueError("fresh caller-retained journal and evidence dictionary")
    work = dict(factory_started=0, factory_returned=0, tokens_started=0, tokens_returned=0)
    retained.update(schema="hepta.input-bank.storage-retained.v2", status="STARTED",
                    first_error=None, current_case=None, fixtures={}, actual_cases={},
                    work=work, complete_actual_prefix=False)
    banks = {}

    def record_exception(record, field, error):
        try:
            record.update(**{field: "RAISED"},
                          exception=dict(type=type(error).__name__, message=str(error)))
        except BaseException as recording_error:
            try:
                error.add_note("additional exception-recording failure: " + repr(recording_error))
            except BaseException:
                pass

    def factory(case_id):
        fixture = retained["fixtures"][case_id]
        record = dict(factory_outcome="STARTED_OUTCOME_UNKNOWN", bank_words=None,
                      bank_manifest=None, token_attempts=[])
        retained["actual_cases"][case_id] = record
        work["factory_started"] += 1
        try:
            value = FrozenInputBank.from_normalized_words(
                fixture["kind"], fixture["original_words"], fixture["valid_length"],
                fixture["expected_input_sha256"])
        except BaseException as error:
            record_exception(record, "factory_outcome", error)
            raise
        record["factory_outcome"] = "RETURNED_CAPTURE_INCOMPLETE"
        work["factory_returned"] += 1
        record["bank_words"] = value.payload_le
        record["factory_outcome"] = "RETURNED_RAW_RETAINED"
        return value

    def token(case_id, bank, index):
        record = retained["actual_cases"].setdefault(
            case_id, dict(factory_outcome="NOT_CALLED", bank_words=None,
                          bank_manifest=None, token_attempts=[]))
        attempt = dict(requested_ordinal=index, outcome="STARTED_OUTCOME_UNKNOWN",
                       words=None, descriptor=None)
        record["token_attempts"].append(attempt)
        work["tokens_started"] += 1
        try:
            value = bank.token(index)
        except BaseException as error:
            record_exception(attempt, "outcome", error)
            raise
        attempt["outcome"] = "RETURNED_CAPTURE_INCOMPLETE"
        work["tokens_returned"] += 1
        attempt["words"] = value.words_le
        attempt["descriptor"] = value.descriptor()
        attempt["outcome"] = "RETURNED_RAW_RETAINED"
        return value

    try:
        valid = [
            ("B0", "image", _pack([(i % 257) / 256 for i in range(784)]), 784, 25),
            ("B1", "speech", _pack([-.5] + [0.] * 4095), 1, 1),
            ("B2", "speech", _pack([-0.] + [((i % 31) - 15) / 16 for i in range(1, 33)] +
                                  [0.] * (4096 - 33)), 33, 2),
            ("B3", "speech", _pack([-1. if i % 2 == 0 else 32767 / 32768
                                   for i in range(4096)]), 4096, 128),
        ]
        tail_bad = [0.] * 4096
        tail_bad[33] = .5
        malformed = [
            ("B4", "image", valid[0][2], 784, "0" * 64),
            ("B5", "image", _pack([float("nan")] + [0.] * 783), 784, None),
            ("B6", "image", _pack([1.25] + [0.] * 783), 784, None),
            ("B7", "speech", valid[1][2], 0, None),
            ("B8", "speech", _pack(tail_bad), 33, None),
            ("B9", "image", valid[0][2][:-8], 784, None),
        ]
        for case_id, kind, raw, length, _ in valid:
            retained["fixtures"][case_id] = dict(
                kind=kind, original_words=raw, valid_length=length,
                expected_input_sha256=_sha(raw))
        for case_id, kind, raw, length, sha in malformed:
            retained["fixtures"][case_id] = dict(
                kind=kind, original_words=raw, valid_length=length,
                expected_input_sha256=_sha(raw) if sha is None else sha)

        for case_id, kind, raw, length, reads in valid:
            retained["current_case"] = case_id
            row = dict(case_id=case_id, status="STARTED")
            journal.append(row)
            bank = factory(case_id)
            banks[case_id] = bank
            if bank.required_reads != reads or bank.recover_original_words_for_storage_audit() != raw:
                raise AssertionError("exact normalized-word recovery and complete coverage")
            pieces = []
            for i in range(reads):
                value = token(case_id, bank, i)
                pieces.append(value)
            if [p.ordinal for p in pieces] != list(range(reads)):
                raise AssertionError("complete position sequence")
            if sum(p.valid_coordinates for p in pieces) != length:
                raise AssertionError("each valid coordinate appears exactly once")
            actual = b"".join(p.words_le for p in pieces)
            if actual[:8 * length] != raw[:8 * length]:
                raise AssertionError("all valid input words reach the token read port unchanged")
            if kind == "image" and (actual[8 * 784:] != bytes(16 * 8) or len(actual) != 6400):
                raise AssertionError("only the sixteen declared image padding words are appended")
            if case_id == "B2" and actual[:8] != struct.pack("<d", -0.):
                raise AssertionError("valid negative-zero word is preserved exactly")
            if bank.covered_coordinates(0) != 0 or bank.covered_coordinates(reads) != length:
                raise AssertionError("coverage endpoints")
            manifest = bank.manifest()
            retained["actual_cases"][case_id]["bank_manifest"] = manifest
            row.update(status="SUCCEEDED", manifest=manifest,
                       token_rows=[t["descriptor"] for t in retained["actual_cases"][case_id]["token_attempts"]])

        rejected = [
            ("B4", lambda: factory("B4"), ValueError),
            ("B5", lambda: factory("B5"), ValueError),
            ("B6", lambda: factory("B6"), ValueError),
            ("B7", lambda: factory("B7"), ValueError),
            ("B8", lambda: factory("B8"), ValueError),
            ("B9", lambda: factory("B9"), ValueError),
            ("B10", lambda: token("B10", banks["B1"], 1), ValueError),
            ("B11", lambda: setattr(banks["B0"], "payload_le", b""), FrozenInstanceError),
        ]
        for case_id, call, expected in rejected:
            retained["current_case"] = case_id
            row = dict(case_id=case_id, status="STARTED")
            journal.append(row)
            try:
                call()
            except expected as error:
                row.update(status="EXPECTED_REJECTION", error_type=type(error).__name__, error=str(error))
            else:
                raise AssertionError("expected exact structural rejection: " + case_id)
        if banks["B0"].recover_original_words_for_storage_audit() != valid[0][2]:
            raise AssertionError("rejected field mutation left original words unchanged")
        if tuple(work[k] for k in ("factory_started", "factory_returned",
                                   "tokens_started", "tokens_returned")) != (10, 4, 157, 156):
            raise AssertionError("fixed actual call prefix counts")
        retained.update(status="PASSED", current_case=None, complete_actual_prefix=True)
        return dict(status="PASSED", cases=12, successful_factories=4,
                    expected_rejections=8, **work, model_calls=0, risk_calls=0, H_calls=0,
                    retained_evidence=retained, retained_evidence_is_caller_owned=True)
    except BaseException as error:
        try:
            retained.update(status="FAILED",
                            first_error=dict(type=type(error).__name__, message=str(error)))
            if journal:
                journal[-1].update(
                    status="FAILED", error_type=type(error).__name__, error=str(error),
                    failure_prefix=dict(work))
        except BaseException as recording_error:
            try:
                error.add_note("additional retained-prefix recording failure: " + repr(recording_error))
            except BaseException:
                pass
        raise
