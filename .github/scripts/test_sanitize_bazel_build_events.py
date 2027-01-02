#!/usr/bin/env python3
"""Behavioral checks for credential-safe BEP publication."""

import json
import unittest

from sanitize_bazel_build_events import sanitize_events


class BuildEventSanitizationTests(unittest.TestCase):
    def test_redacts_all_command_encodings_and_preserves_test_bytes(self):
        secret = "fixture-buildbuddy-credential"
        command_events = [
            {
                "started": {
                    "optionsDescription": "--remote_header=x-buildbuddy-api-key="
                    + secret
                }
            },
            {
                "optionsParsed": {
                    "cmdLine": ["--remote_header=x-buildbuddy-api-key=" + secret]
                }
            },
            {
                "unstructuredCommandLine": {
                    "args": ["--remote_header", "x-buildbuddy-api-key=" + secret]
                }
            },
            {
                "structuredCommandLine": {
                    "sections": [
                        {
                            "optionList": {
                                "option": [
                                    {
                                        "optionName": "remote_header",
                                        "optionValue": "x-buildbuddy-api-key=" + secret,
                                        "combinedForm": "--remote_header=x-buildbuddy-api-key="
                                        + secret,
                                    }
                                ]
                            }
                        }
                    ]
                }
            },
        ]
        command_bytes = b"".join(
            (json.dumps(event) + "\n").encode() for event in command_events
        )
        original_test_bytes = (
            b'{"id":{"testResult":{"label":"//unit","run":1,"shard":3,"attempt":1}},'
            b' "testResult":{"status":"PASSED","testActionOutput":[{"uri":"file:///test.log"}]}}\n'
            b'{"testSummary":{"overallStatus":"PASSED","totalRunCount":1}}\n'
            b'{"finished":{"exitCode":{"code":38,"name":"PUBLISH_ERROR"}}}\n'
        )
        published, manifest = sanitize_events(
            command_bytes + original_test_bytes, secret
        )
        self.assertNotIn(secret.encode(), published)
        self.assertEqual(published[-len(original_test_bytes) :], original_test_bytes)
        self.assertEqual(manifest["redacted_occurrences"], 5)
        self.assertEqual(manifest["redacted_command_metadata_events"], 4)
        self.assertEqual(manifest["unchanged_test_or_terminal_events"], 3)
        self.assertEqual(manifest["event_count"], 7)
        self.assertNotEqual(manifest["raw_sha256"], manifest["published_sha256"])

    def test_refuses_credential_in_a_test_event_without_modifying_it(self):
        raw = b'{"testResult":{"status":"FAILED","details":"fixture-credential"}}\n'
        with self.assertRaisesRegex(ValueError, "outside command metadata"):
            sanitize_events(raw, "fixture-credential")

    def test_preserves_noncredential_events_byte_for_byte(self):
        raw = b'{"started": {"uuid": "fixture"}}\n\n{"buildMetadata":{"metadata":{"COMMIT_SHA":"abc"}}}\n'
        published, manifest = sanitize_events(raw, "fixture-credential")
        self.assertEqual(published, raw)
        self.assertEqual(manifest["redacted_occurrences"], 0)
        self.assertEqual(manifest["raw_sha256"], manifest["published_sha256"])

    def test_requires_credential_and_well_formed_events(self):
        for raw, secret in [(b"{}", ""), (b"{bad", "fixture"), (b"[]", "fixture")]:
            with self.subTest(raw=raw, secret=secret), self.assertRaises(ValueError):
                sanitize_events(raw, secret)


if __name__ == "__main__":
    unittest.main()
