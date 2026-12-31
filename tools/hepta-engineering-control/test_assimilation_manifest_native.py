"""Host boundary regressions; real native equivalence lives in the ABI gate."""

from dataclasses import replace
import contextlib
import io
import json
import struct
import unittest

from assimilation.contracts import (
    ProposalError,
    build_assimilation_proposal,
    build_assimilation_proposal_native,
)
from assimilation.contracts import _manifest_encoding_checks as checks
from assimilation.contracts import _manifest_wire as wire
from assimilation.contracts.proposal import EVIDENCE_FIELDS, _encode
from assimilation.discovery import cli
import test_assimilation_discovery as discovery_fixture


class _PoisonedText(str):
    def __len__(self):
        raise AssertionError("instance length must not be used for encoding")

    def __iter__(self):
        raise AssertionError("instance iterator must not be used for encoding")

    def __getitem__(self, key):
        raise AssertionError("instance subscription must not be used for encoding")

    def encode(self, *args, **kwargs):
        raise AssertionError("instance encode must not be used for encoding")

    def __str__(self):
        raise AssertionError("instance str must not be used for encoding")


class _ObservedText(_PoisonedText):
    def __len__(self):
        return 1

    def replace(self, *args, **kwargs):
        return "1970-01-01T00:00:00.000009+00:00"


def _manifest(observed_at="plain"):
    # Use a deliberately different input order. Only the native kernel emits
    # bytes; this helper supplies input and isolated validator counterexamples.
    return {
        key: observed_at if key == "observedAt" else "value"
        for key in reversed(checks.FIELDS)
    }


def _begin_reply(value):
    rows = checks.capture_rows(value)
    indices = tuple(next(i for i, row in enumerate(rows) if row[0] == key)
                    for key in checks.FIELDS)
    lengths = tuple(len(rows[i][1]) for i in indices)
    state = struct.pack("<32Q", 1, 0, 0, 12, 0, 0, 0, 0, *indices, *lengths)
    return (struct.pack("<8Q", 1, 0, 0, indices[0], 0, 0, 1, 0)
            + state + b"{"), rows


def _replace_word(raw, offset, value):
    changed = bytearray(raw)
    struct.pack_into("<Q", changed, offset, value)
    return bytes(changed)


class ManifestHostBoundaryTests(unittest.TestCase):
    def test_base_str_capture_matches_original_json_without_overrides(self):
        value = _PoisonedText('x/\\\"\b\f\n\r\t\x00\x1f\x7f\u0080\ud800\udfff\U0001f642')
        rows = checks.capture_rows(_manifest(value))
        captured = dict(rows)["observedAt"]
        self.assertIs(type(captured), str)
        self.assertEqual(json.dumps(value, ensure_ascii=True),
                         json.dumps(captured, ensure_ascii=True))
        checks.validate_complete(_encode(_manifest(value)), rows)

    def test_full_original_unicode_and_surrogate_spelling(self):
        points = [0, 8, 9, 10, 12, 13, 31, 32, 34, 47, 92, 126, 127, 128,
                  0x7FF, 0x800, 0xD7FF, 0xD800, 0xDFFF, 0xE000, 0xFFFF,
                  0x10000, 0x1F642, 0x10FFFF]
        for point in points:
            with self.subTest(point=point):
                value = _manifest(chr(point))
                checks.validate_complete(_encode(value), checks.capture_rows(value))
        explicit_pair = _manifest("\ud83d\ude42")
        checks.validate_complete(_encode(explicit_pair), checks.capture_rows(explicit_pair))

    def test_capture_adds_no_string_domain_limit(self):
        for length in (4095, 4096, 4097, 65_537):
            value = _manifest(_PoisonedText("x" * length))
            rows = checks.capture_rows(value)
            self.assertEqual(len(dict(rows)["observedAt"]), length)
            checks.validate_complete(_encode(value), rows)

    def test_canonical_validator_rejects_semantic_or_spelling_mutations(self):
        value = _manifest("a/b")
        raw = _encode(value)
        variants = [
            raw.replace(b"a/b", b"a\\/b"),
            raw.replace(b"a/b", b"\\u0061/b"),
            raw.replace(b"a/b", b"a\\u002fb"),
            raw.replace(b"a/b", b"a/c"),
            raw.replace(b":", b": ", 1),
            raw + b" ",
            raw[:-1],
            raw.replace(b'"systemId":"value"', b'"systemId":null'),
            raw.replace(b'"observedAt":"a/b"', b'"observedAt":"a/b","observedAt":"a/b"'),
        ]
        for changed in variants:
            with self.subTest(changed=changed):
                with self.assertRaises(checks.NativeManifestError):
                    checks.validate_complete(changed, checks.capture_rows(value))

    def test_return_state_rejects_omission_reorder_and_inconsistent_header(self):
        raw, rows = _begin_reply(_manifest())
        wire._decode_reply(raw, 0, rows)
        variants = [
            raw[:319],
            raw[:-1],
            raw + b"garbage",
            _replace_word(raw, 0, 2),
            _replace_word(raw, 8, 1),
            _replace_word(raw, 40, 1),
            _replace_word(raw, 56, 1),
            _replace_word(raw, 64 + 48, 1),
            _replace_word(raw, 64 + 64 + 8, 11),
            _replace_word(raw, 64 + 160, 1),
            _replace_word(raw, 64 + 32, 1),
        ]
        for changed in variants:
            with self.subTest(changed=changed[:64]):
                with self.assertRaises(checks.NativeManifestError):
                    wire._decode_reply(changed, 0, rows)

    def test_wrong_feed_or_finish_cannot_complete_a_chain(self):
        raw, rows = _begin_reply(_manifest())
        begin = wire._decode_reply(raw, 0, rows)
        with self.assertRaises(checks.NativeManifestError):
            wire._decode_reply(_replace_word(raw, 8, 2), 2, rows, begin)
        with self.assertRaises(checks.NativeManifestError):
            wire._decode_reply(_replace_word(raw, 8, 1), 1, rows, begin, 1)

    def test_generic_encoder_still_handles_original_nonstring_values(self):
        for value in (False, True, None, 0, 1, -1, [], [False, None, 1, {"z": "🙂"}]):
            self.assertEqual(
                _encode(value),
                json.dumps(value, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True, allow_nan=False).encode(),
            )


class ManifestProposalBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.fixture = discovery_fixture.DiscoveryTests()
        self.fixture.setUp()
        self.candidate = self.fixture.run_discovery()
        self.options = {
            "system_id": "3" * 32,
            "proposal_id": "4" * 32,
            "objective_digest": "5" * 64,
            "owner_identity": "fixture-owner",
            "observed_at": "1970-01-01T00:00:00.000009Z",
            "evidence": {name: name.encode() for name in EVIDENCE_FIELDS},
        }

    def tearDown(self):
        self.fixture.tearDown()

    def test_pending_native_package_fails_without_a_partial_proposal(self):
        with self.assertRaisesRegex(ProposalError, "^native_manifest_boundary$"):
            build_assimilation_proposal_native(
                self.candidate, native_package="/nonexistent-native-package",
                **self.options,
            )

    def test_invalid_original_arguments_are_rejected_before_native_admission(self):
        invalid = (False, True, None, 0, 1, [], ["x"], {})
        for key in ("system_id", "proposal_id", "objective_digest",
                    "owner_identity", "observed_at"):
            for value in invalid:
                options = {**self.options, key: value}
                with self.subTest(key=key, value=value):
                    with self.assertRaises(ProposalError) as expected:
                        build_assimilation_proposal(self.candidate, **options)
                    with self.assertRaises(ProposalError) as actual:
                        build_assimilation_proposal_native(
                            self.candidate, native_package="/nonexistent-native-package",
                            **options,
                        )
                    self.assertEqual(str(actual.exception), str(expected.exception))

    def test_original_digest_failure_precedes_pending_native_selection(self):
        candidate = replace(self.candidate, payload=self.candidate.payload + b" ")
        with self.assertRaisesRegex(ProposalError, "^discovery_digest_mismatch$"):
            build_assimilation_proposal_native(
                candidate, native_package="/nonexistent-native-package", **self.options,
            )

    def test_original_proposal_accepts_large_overridden_time_string(self):
        options = {**self.options, "observed_at": _ObservedText("x" * 65_537)}
        bundle = build_assimilation_proposal(self.candidate, **options)
        self.assertEqual(len(json.loads(bundle.payload)["manifest"]["observedAt"]), 65_537)


class ManifestNativeCliTests(unittest.TestCase):
    def _assert_empty_native_option_rejected(self, option):
        for with_config in (False, True):
            with self.subTest(option=option, with_config=with_config):
                argv = [
                    "--root", "/hia-manifest-cli-must-not-read/root",
                    "--scope-receipt", "/hia-manifest-cli-must-not-read/scope.json",
                    "--unit", "lib/systemd/system/a.service",
                    *option,
                ]
                if with_config:
                    argv.extend([
                        "--proposal-config",
                        "/hia-manifest-cli-must-not-read/proposal.json",
                    ])
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    status = cli.main(argv)
                self.assertEqual(
                    (status, json.loads(stdout.getvalue()), stderr.getvalue()),
                    (
                        2,
                        {
                            "activation": False,
                            "authorityGranted": False,
                            "error": {"code": "invalid_native_manifest_package"},
                            "partialCandidate": False,
                            "schema": cli.RESULT_SCHEMA,
                            "status": "REJECTED",
                        },
                        "hepta-assimilation-discovery: invalid_native_manifest_package\n",
                    ),
                )

    def test_separate_empty_native_option_is_rejected_before_discovery(self):
        self._assert_empty_native_option_rejected(["--native-manifest-package", ""])

    def test_equals_empty_native_option_is_rejected_before_discovery(self):
        self._assert_empty_native_option_rejected(["--native-manifest-package="])


if __name__ == "__main__":
    unittest.main()
