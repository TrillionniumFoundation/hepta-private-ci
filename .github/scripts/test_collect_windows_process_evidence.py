#!/usr/bin/env python3
"""Exercise evidence rejection without executing Bazel or a Windows test."""

import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("collect_windows_process_evidence.py")
SPEC = importlib.util.spec_from_file_location("process_evidence", SCRIPT)
evidence = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(evidence)


class ProcessEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.base = self.root / "output-base"
        self.output = self.root / "evidence"
        self.output.mkdir()
        self.expected = {
            "workspace": str(self.root),
            "invocation": "624daac6-bdba-4b61-8ee9-30c572d25b43",
            "source": {"head": "1" * 40},
        }
        self.events = [
            {
                "id": {"started": {}},
                "started": {
                    "uuid": self.expected["invocation"],
                    "command": "test",
                    "workspaceDirectory": str(self.root),
                    "startTimeMillis": "1000",
                },
            },
            {
                "id": {"buildMetadata": {}},
                "buildMetadata": {"metadata": {"COMMIT_SHA": "1" * 40}},
            },
        ]
        for label, (relative, required) in evidence.TARGETS.items():
            directory = (
                self.base
                / "execroot"
                / "_main"
                / "bazel-out"
                / "x64_windows-fastbuild"
                / "testlogs"
                / relative
            )
            directory.mkdir(parents=True)
            ignored = ("original_ignored_child",) if "git-utils" in label else ()
            log = "".join(f"test {name} ... ok\n" for name in required)
            log += "".join(f"test {name} ... ignored\n" for name in ignored)
            log += f"test result: ok. {len(required)} passed; 0 failed; {len(ignored)} ignored; 0 measured; 0 filtered out; finished in 0.1s\n"
            (directory / "test.log").write_text(log, encoding="utf-8")
            (directory / "test.xml").write_text(
                '<testsuites><testsuite tests="1" failures="0" errors="0"><testcase name="original-wrapper"/></testsuite></testsuites>',
                encoding="utf-8",
            )
            identity = {
                "label": label,
                "configuration": {"id": "configured-msvc"},
                "run": 1,
                "shard": 1,
                "attempt": 1,
            }
            self.events.append(
                {
                    "id": {"testResult": identity},
                    "testResult": {
                        "status": "PASSED",
                        "testAttemptStartMillisEpoch": "1001",
                        "executionInfo": {"strategy": "local"},
                        "testActionOutput": [
                            {"name": name, "uri": (directory / name).as_uri()}
                            for name in evidence.NAMES
                        ],
                    },
                }
            )
            self.events.append(
                {
                    "id": {
                        "testSummary": {
                            "label": label,
                            "configuration": {"id": "configured-msvc"},
                        }
                    },
                    "testSummary": {
                        "overallStatus": "PASSED",
                        "totalRunCount": 1,
                        "runCount": 1,
                        "attemptCount": 1,
                    },
                }
            )
        self.events.append(
            {"id": {"buildFinished": {}}, "finished": {"exitCode": {"name": "SUCCESS"}}}
        )
        self.inventory, self.artifacts = evidence.collect_artifacts(
            self.base, self.output
        )

    def validate(self, events=None):
        return evidence.validate_events(
            events or self.events, self.expected, self.artifacts
        )

    def results(self, events):
        return [event for event in events if "testResult" in event]

    def test_exact_two_actions_and_four_reports_accept_original_ignored_child(self):
        self.assertEqual(len(self.artifacts), 4)
        self.assertEqual(len(self.validate()), 2)
        for label in evidence.TARGETS:
            result = evidence.check_reports(label, self.artifacts)
            self.assertGreater(result["passed"], 0)
        git_label = next(iter(evidence.TARGETS))
        self.assertEqual(
            evidence.check_reports(git_label, self.artifacts)["ignored"], 1
        )

    def test_zero_action_success_and_skipped_target_are_rejected(self):
        for count in (0, 1):
            with self.subTest(actions=count):
                events = copy.deepcopy(self.events)
                labels = set(list(evidence.TARGETS)[:count])
                events = [
                    event
                    for event in events
                    if not (
                        (
                            "testResult" in event
                            and event["id"]["testResult"]["label"] not in labels
                        )
                        or (
                            "testSummary" in event
                            and event["id"]["testSummary"]["label"] not in labels
                        )
                    )
                ]
                with self.assertRaisesRegex(RuntimeError, "both targets"):
                    self.validate(events)

    def test_local_remote_and_summary_cache_hits_are_rejected(self):
        for kind in ("local", "remote", "summary"):
            with self.subTest(kind=kind):
                events = copy.deepcopy(self.events)
                result = self.results(events)[0]["testResult"]
                if kind == "local":
                    result["cachedLocally"] = True
                elif kind == "remote":
                    result["executionInfo"]["cachedRemotely"] = True
                else:
                    next(
                        event["testSummary"]
                        for event in events
                        if "testSummary" in event
                    )["totalNumCached"] = 1
                with self.assertRaises(RuntimeError):
                    self.validate(events)

    def test_remote_strategy_or_missing_execution_metadata_is_rejected(self):
        for execution in ({"strategy": "remote"}, {}):
            with self.subTest(execution=execution):
                events = copy.deepcopy(self.events)
                self.results(events)[0]["testResult"]["executionInfo"] = execution
                with self.assertRaisesRegex(RuntimeError, "native local"):
                    self.validate(events)

    def test_second_attempt_or_extra_test_action_is_rejected(self):
        events = copy.deepcopy(self.events)
        self.results(events)[0]["id"]["testResult"]["attempt"] = 2
        with self.assertRaisesRegex(RuntimeError, "retry/run/shard"):
            self.validate(events)
        events = copy.deepcopy(self.events)
        events.append(copy.deepcopy(self.results(events)[0]))
        with self.assertRaisesRegex(RuntimeError, "both targets"):
            self.validate(events)

    def test_other_invocation_source_configuration_and_old_time_are_rejected(self):
        for field in ("invocation", "source", "configuration", "time"):
            with self.subTest(field=field):
                events = copy.deepcopy(self.events)
                if field == "invocation":
                    events[0]["started"]["uuid"] = (
                        "00000000-0000-0000-0000-000000000000"
                    )
                elif field == "source":
                    events[1]["buildMetadata"]["metadata"]["COMMIT_SHA"] = "2" * 40
                elif field == "configuration":
                    next(event for event in events if "testSummary" in event)["id"][
                        "testSummary"
                    ]["configuration"]["id"] = "other"
                else:
                    self.results(events)[0]["testResult"][
                        "testAttemptStartMillisEpoch"
                    ] = "999"
                with self.assertRaises(RuntimeError):
                    self.validate(events)

    def test_bep_must_reference_the_same_original_report(self):
        events = copy.deepcopy(self.events)
        self.results(events)[0]["testResult"]["testActionOutput"][0]["uri"] = (
            SCRIPT.as_uri()
        )
        with self.assertRaisesRegex(RuntimeError, "does not own"):
            self.validate(events)

    def test_absent_or_duplicate_bep_report_is_rejected(self):
        for duplicate in (False, True):
            with self.subTest(duplicate=duplicate):
                events = copy.deepcopy(self.events)
                outputs = self.results(events)[0]["testResult"]["testActionOutput"]
                outputs.pop()
                if duplicate:
                    outputs.append(copy.deepcopy(outputs[0]))
                with self.assertRaisesRegex(
                    RuntimeError, "missing/duplicate BEP report"
                ):
                    self.validate(events)

    def test_prior_output_files_fail_freshness_admission(self):
        with self.assertRaisesRegex(RuntimeError, "pre-existing"):
            evidence.require_fresh_outputs(self.base)
        evidence.require_fresh_outputs(self.root / "fresh-output-base")

    def test_ambiguous_and_missing_artifacts_cannot_complete_four_file_set(self):
        first = next(iter(self.artifacts.values()))
        original = Path(first["original"]["path"])
        duplicate = Path(str(original).replace("x64_windows-fastbuild", "other-config"))
        duplicate.parent.mkdir(parents=True)
        duplicate.write_bytes(original.read_bytes())
        output = self.root / "ambiguous"
        output.mkdir()
        inventory, artifacts = evidence.collect_artifacts(self.base, output)
        self.assertTrue(any(len(found) == 2 for found in inventory.values()))
        self.assertEqual(len(artifacts), 3)
        original.unlink()
        duplicate.unlink()
        output = self.root / "missing"
        output.mkdir()
        inventory, artifacts = evidence.collect_artifacts(self.base, output)
        self.assertTrue(any(not found for found in inventory.values()))
        self.assertEqual(len(artifacts), 3)

    def test_required_identity_ignored_filtered_or_xml_skipped_is_rejected(self):
        label = next(iter(evidence.TARGETS))
        log = Path(self.artifacts[label + "/test.log"]["copy"]["path"])
        xml = Path(self.artifacts[label + "/test.xml"]["copy"]["path"])
        original = log.read_text()
        log.write_text(original.replace(" ... ok", " ... ignored", 1))
        with self.assertRaisesRegex(RuntimeError, "required original identity"):
            evidence.check_reports(label, self.artifacts)
        log.write_text(original.replace("0 filtered out", "1 filtered out"))
        with self.assertRaisesRegex(RuntimeError, "partial/filtered"):
            evidence.check_reports(label, self.artifacts)
        log.write_text(original)
        xml.write_text(
            '<testsuite><testcase name="wrapper"><skipped/></testcase></testsuite>'
        )
        with self.assertRaisesRegex(RuntimeError, "failed/skipped XML"):
            evidence.check_reports(label, self.artifacts)

    def test_uploaded_execution_projection_omits_auth_options(self):
        events = copy.deepcopy(self.events)
        events[0]["started"]["optionsDescription"] = (
            "--remote_header=x-buildbuddy-api-key=fixture-secret"
        )
        events[1]["buildMetadata"]["metadata"]["UNRELATED"] = "fixture-secret"
        events.append({"optionsParsed": {"cmdLine": ["fixture-secret"]}})
        projection = evidence.execution_evidence(events)
        self.assertNotIn("fixture-secret", json.dumps(projection))
        self.assertEqual(len(self.validate(projection)), 2)

    def test_failed_bazel_finish_cannot_be_replaced_by_passed_target_results(self):
        events = copy.deepcopy(self.events)
        events[-1]["finished"]["exitCode"]["code"] = 3
        with self.assertRaisesRegex(RuntimeError, "did not finish"):
            self.validate(events)


if __name__ == "__main__":
    unittest.main()
