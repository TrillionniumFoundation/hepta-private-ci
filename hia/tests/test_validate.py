"""Behavioral tests for validation selection, execution and honest failure reports."""

import importlib.util
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SPEC = importlib.util.spec_from_file_location("hia_validate", Path(__file__).resolve().parents[1] / "validate.py")
validate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validate)


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hia-validation-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.output = self.root / "output"
        self.output.mkdir()
        self.run = validate.Run(self.output)

    def command(self, script):
        return [sys.executable, "-c", script]

    def test_failure_keeps_logs_and_does_not_stop_independent_work(self):
        failed = self.run.stage("first", self.command(
            "import sys; print('out'); print('err', file=sys.stderr); sys.exit(7)"),
            cwd=self.root)
        marker = self.root / "ran"
        passed = self.run.stage("second", self.command(
            "from pathlib import Path; Path('ran').write_text('executed')"), cwd=self.root)
        blocked = self.run.stage("dependent", self.command("raise RuntimeError('must not run')"),
                                 cwd=self.root, depends=(failed,))
        self.assertEqual([failed["status"], passed["status"], blocked["status"]],
                         ["failed", "passed", "blocked"])
        self.assertEqual((failed["returncode"], marker.read_text()), (7, "executed"))
        self.assertEqual(Path(failed["stdout"]).read_text(), "out\n")
        self.assertEqual(Path(failed["stderr"]).read_text(), "err\n")
        self.assertEqual(self.run.finish(), 1)
        self.assertEqual(json.loads((self.output / "summary.json").read_text())["status"], "failed")

    def test_command_zero_exit_cannot_hide_missing_zero_or_skipped_checks(self):
        for index, payload in enumerate((None, {"passed": True, "checks": 0},
                                        {"passed": True, "checks": 3, "skipped": 1},
                                        {"passed": False, "checks": 3})):
            with self.subTest(payload=payload):
                report = self.root / f"report-{index}.json"
                script = "pass" if payload is None else (
                    "from pathlib import Path; Path(" + repr(str(report)) + ").write_text(" +
                    repr(json.dumps(payload)) + ")")
                stage = self.run.stage(f"probe-{index}", self.command(script), cwd=self.root,
                    check=lambda _, p=report: validate.positive_report(p, "checks"))
                self.assertEqual((stage["returncode"], stage["status"]), (0, "failed"))


    def test_admission_record_list_counts_successful_rejections(self):
        report = self.root / "current-admission.json"
        value = {"schema": "codex.hia.current-build-admission.v1", "passed": True,
                 "skipped": 0, "checks": [
                     {"name": "current-complete-network-admission", "accepted": True},
                     {"name": "changed-B2-image", "accepted": False,
                      "reason": "native input identity mismatch"}]}
        report.write_text(json.dumps(value))
        self.assertEqual(validate.positive_report(report, "checks")["checks"], 2)
        for changes in ({"checks": []}, {"passed": False}, {"skipped": 1},
                        {"status": "failed"}, {"checks": ["unstructured"]}):
            with self.subTest(changes=changes):
                report.write_text(json.dumps({**value, **changes}))
                with self.assertRaises(ValueError):
                    validate.positive_report(report, "checks")

    def test_nonzero_exit_cannot_be_overridden_by_a_passing_report(self):
        report = self.root / "passing.json"
        report.write_text('{"passed": true, "checks": 2}')
        item = self.run.stage("reported-pass", self.command("raise SystemExit(8)"), cwd=self.root,
                              check=lambda _: validate.positive_report(report, "checks"))
        self.assertEqual((item["status"], item["returncode"], item["result"]["checks"]),
                         ("failed", 8, 2))

    def portfolio_report(self):
        # Exact count projection of both original CI reports from run 50540406537.
        # The complete reports remain immutable evidence; this fixture contains
        # only fields consumed by positive_report, not a new execution claim.
        return {"schema": "codex.hia.prompt-portfolio-selection-abi.v1",
                "passed": True, "skipped": 0, "native_call_total": 2364,
                "native_calls": {"case": 462, "continuation": 44, "cross-page": 18,
                                 "irrelevant-order": 4, "large-capacity": 12,
                                 "malformed": 88, "negative-setup": 8, "short": 1728}}

    def test_portfolio_native_call_breakdown_preserves_recorded_report(self):
        report = self.root / "portfolio.json"
        raw = json.dumps(self.portfolio_report()).encode()
        report.write_bytes(raw)
        self.assertEqual(validate.positive_report(report, "native_calls"),
                         {"report": str(report), "sha256": validate.sha(report),
                          "native_calls": 2364})
        self.assertEqual(report.read_bytes(), raw)

    def test_portfolio_native_call_breakdown_rejects_invalid_counts_and_totals(self):
        value = self.portfolio_report()
        counts = value["native_calls"]
        invalid = [
            ("missing total", {key: item for key, item in value.items()
                               if key != "native_call_total"}),
            ("missing counts", {key: item for key, item in value.items()
                                if key != "native_calls"}),
            ("missing group", {**value, "native_calls": {
                key: number for key, number in counts.items() if key != "short"},
                "native_call_total": 636}),
            ("unexpected group", {**value, "native_calls": {**counts, "unknown": 1},
                                  "native_call_total": 2365}),
            ("empty groups", {**value, "native_calls": {}, "native_call_total": 0}),
            ("no calls", {**value, "native_calls": dict.fromkeys(counts, 0),
                          "native_call_total": 0}),
        ]
        for number in (None, True, False, -1, 0, 2363, 2365, 2364.0, "2364", [], {}):
            invalid.append((f"total {number!r}", {**value, "native_call_total": number}))
        for number in (None, True, False, -1, 0, 462.0, "462", [], {}):
            broken = {**value, "native_calls": {**counts, "case": number}}
            # Keep the sum consistent when possible: zero/negative/non-integral
            # group counts must still fail despite a positive, matching total.
            if isinstance(number, (int, float)):
                broken["native_call_total"] = 1902 + number
            invalid.append((f"group {number!r}", broken))
        for shape in (None, True, False, 2364, [], [2364], "2364"):
            invalid.append((f"counts {shape!r}", {**value, "native_calls": shape}))
        report = self.root / "portfolio-invalid.json"
        for name, payload in invalid:
            with self.subTest(name=name):
                raw = json.dumps(payload).encode()
                report.write_bytes(raw)
                with self.assertRaises(ValueError):
                    validate.positive_report(report, "native_calls")
                self.assertEqual(report.read_bytes(), raw)

    def test_portfolio_native_call_breakdown_requires_matching_successful_schema(self):
        value = self.portfolio_report()
        report = self.root / "portfolio-status.json"
        for changes in ({"schema": None}, {"schema": "unreviewed-schema"},
                        {"schema": "hepta.prompt-selection-abi.v1"},
                        {"passed": False}, {"status": "failed"}, {"skipped": 1}):
            with self.subTest(changes=changes):
                report.write_text(json.dumps({**value, **changes}))
                with self.assertRaises(ValueError):
                    validate.positive_report(report, "native_calls")

    def test_integer_native_call_reports_keep_strict_positive_counts(self):
        report = self.root / "scalar-native-calls.json"
        report.write_text(json.dumps({"passed": True, "native_calls": 1}))
        self.assertEqual(validate.positive_report(report, "native_calls")["native_calls"], 1)
        for count in (None, True, False, 0, -1, 1.0, "1", {}, {"case": 1}, []):
            with self.subTest(count=count):
                report.write_text(json.dumps({"passed": True, "native_calls": count}))
                with self.assertRaises(ValueError):
                    validate.positive_report(report, "native_calls")

    def control_grouped_reports(self):
        # Exact consumed-field projections of original M8da AI395 reports.
        # Complete immutable reports retain these SHA256 identities; replaying
        # their fields is an admission regression, not a new native execution.
        # prepare-plan: 1f93353adb206f8ee5a0c54a4ce4b4334b3a39f63540e5049b4dbb6d03b4d98e
        # ndu-binding: 08f2dea2fec47e9f5555906870579e02e83fe50d8df9e4df77e92f52460e5bf1
        # collect-snapshot: 0647823652cc7df2db40ecafd13440af6249f798e854e604636912c1eafed3d6
        # finalize: 73635ef7a7be25850d5e266da9644d86dec8cf7664eee490adb06315aa3b975f
        # grant-requests: 9dc5162dadadbde98949880627c6d7c589333a5f8f065bd234848de8fe53eed0
        rows = (('prepare-plan',
          'raw_frame_cases',
          153,
          71,
          {'concurrent': 16,
           'full-capacity': 24,
           'malformed': 544,
           'original-frame': 306,
           'short-output': 40,
           'source-extent': 56,
           'workspace-extent': 40}),
         ('ndu-binding',
          'raw_frame_cases',
          159,
          134,
          {'concurrent': 16,
           'full-capacity': 6,
           'malformed': 208,
           'original-frame': 318,
           'output-extent': 2,
           'short-output': 10,
           'source-extent': 16,
           'workspace-extent': 12}),
         ('collect-snapshot',
          'raw_frame_cases',
          1000,
          467,
          {'concurrent': 16,
           'full-capacity': 6,
           'malformed': 224,
           'original-frame': 2000,
           'output-extent': 2,
           'short-output': 10,
           'source-extent': 16,
           'workspace-extent': 12}),
         ('finalize',
          'whole_object_cases',
          854,
          854,
          {'concurrent': 16,
           'full-capacity': 6,
           'malformed': 256,
           'original-whole-object': 1708,
           'output-extent': 2,
           'short-output': 10,
           'source-extent': 16,
           'workspace-extent': 10}),
         ('grant-requests',
          'whole_object_cases',
          680,
          680,
          {'concurrent': 16,
           'full-capacity': 6,
           'malformed': 412,
           'maximum-shape-rejections': 188,
           'original-whole-object': 1360,
           'output-extent': 2,
           'short-output': 10,
           'source-extent': 16,
           'workspace-extent': 12}))
        corpus_fields = {"prepare-plan": ("raw_cases", "plan_cases"),
                         "ndu-binding": ("raw_cases", "binding_cases"),
                         "collect-snapshot": ("raw_cases", "snapshot_cases"),
                         "finalize": ("whole_object_cases", "whole_object_cases"),
                         "grant-requests": ("whole_object_cases", "whole_object_cases")}
        for name, cases_field, cases, typed, counts in rows:
            source_field, typed_field = corpus_fields[name]
            total = sum(counts.values())
            yield {"schema": f"codex.hia.control-{name}-abi.v1", "passed": True,
                   "native_calls": counts, "native_call_total": total,
                   "verified_native_calls": total, "typed_cases": typed, cases_field: cases,
                   "corpus": {source_field: cases, typed_field: typed},
                   "raw_abi_passed": True, "machine_code_execution": True,
                   "original_profiles_equal": True, "skipped": 0, "retries": 0}

    def test_control_grouped_native_calls_preserve_complete_report_and_total(self):
        report = self.root / "control-grouped.json"
        for value in self.control_grouped_reports():
            with self.subTest(schema=value["schema"]):
                raw = json.dumps(value).encode()
                report.write_bytes(raw)
                self.assertEqual(validate.positive_report(report, "native_calls"),
                    {"report": str(report), "sha256": validate.sha(report),
                     "native_calls": value["native_call_total"]})
                self.assertEqual(report.read_bytes(), raw)

    def test_control_grouped_native_calls_reject_invalid_counts_and_totals(self):
        report = self.root / "control-grouped-invalid.json"
        for value in self.control_grouped_reports():
            counts = value["native_calls"]
            total = value["native_call_total"]
            invalid = []
            for key in ("native_calls", "native_call_total", "verified_native_calls"):
                invalid.append((f"missing {key}", {k: v for k, v in value.items() if k != key}))
            for group in counts:
                smaller = {key: number for key, number in counts.items() if key != group}
                invalid.append((f"missing group {group}", {**value, "native_calls": smaller,
                    "native_call_total": sum(smaller.values()),
                    "verified_native_calls": sum(smaller.values())}))
            invalid.append(("unexpected group", {**value, "native_calls": {**counts, "unknown": 2},
                "native_call_total": total + 2, "verified_native_calls": total + 2}))
            for number in (None, True, False, -1, 0, 2.0, "2", [], {}):
                broken = {**value, "native_calls": {**counts, "concurrent": number}}
                if isinstance(number, (int, float)):
                    broken.update(native_call_total=total - counts["concurrent"] + number,
                                  verified_native_calls=total - counts["concurrent"] + number)
                invalid.append((f"group value {number!r}", broken))
            for key in ("native_call_total", "verified_native_calls"):
                for number in (None, True, False, -1, 0, total - 1, total + 1,
                               float(total), str(total), [], {}):
                    invalid.append((f"{key} {number!r}", {**value, key: number}))
            for shape in (None, True, False, total, [], [total], str(total), {}):
                invalid.append((f"group shape {shape!r}", {**value, "native_calls": shape}))
            for name, payload in invalid:
                with self.subTest(schema=value["schema"], mutation=name):
                    raw = json.dumps(payload).encode()
                    report.write_bytes(raw)
                    with self.assertRaises(ValueError):
                        validate.positive_report(report, "native_calls")
                    self.assertEqual(report.read_bytes(), raw)

    def test_control_grouped_native_calls_require_complete_execution_and_cases(self):
        report = self.root / "control-grouped-evidence.json"
        for value in self.control_grouped_reports():
            cases = "whole_object_cases" if "whole_object_cases" in value else "raw_frame_cases"
            invalid = []
            for key in (cases, "typed_cases"):
                invalid.append((f"missing {key}", {k: v for k, v in value.items() if k != key}))
                for number in (None, True, False, -1, 0, 3.0, "3", [], {}):
                    invalid.append((f"{key} {number!r}", {**value, key: number}))
            corpus = value["corpus"]
            invalid.append(("missing corpus", {k: v for k, v in value.items() if k != "corpus"}))
            for shape in (None, True, False, 1, [], "corpus", {}):
                invalid.append((f"corpus shape {shape!r}", {**value, "corpus": shape}))
            for key, count in corpus.items():
                invalid.append((f"missing corpus {key}", {**value, "corpus": {
                    k: v for k, v in corpus.items() if k != key}}))
                for number in (None, True, False, -1, 0, count - 1, count + 1,
                               float(count), str(count), [], {}):
                    invalid.append((f"corpus {key} {number!r}",
                                    {**value, "corpus": {**corpus, key: number}}))
            invalid.append(("wrong both-export count", {**value, cases: 4}))
            if cases == "whole_object_cases":
                invalid.append(("typed count differs", {**value, "typed_cases": 4}))
            for key in ("raw_abi_passed", "machine_code_execution", "original_profiles_equal"):
                invalid.append((f"missing {key}", {k: v for k, v in value.items() if k != key}))
                for flag in (None, False, 0, 1, "true"):
                    invalid.append((f"{key} {flag!r}", {**value, key: flag}))
            for key in ("retries", "skipped"):
                invalid.append((f"missing {key}", {k: v for k, v in value.items() if k != key}))
                for number in (None, True, False, -1, 1, 0.0, "0", [], {}):
                    invalid.append((f"{key} {number!r}", {**value, key: number}))
            for name, payload in invalid:
                with self.subTest(schema=value["schema"], mutation=name):
                    report.write_text(json.dumps(payload))
                    with self.assertRaises(ValueError):
                        validate.positive_report(report, "native_calls")

    def test_control_grouped_native_calls_require_exact_successful_schema(self):
        report = self.root / "control-grouped-schema.json"
        for value in self.control_grouped_reports():
            for changes in ({"schema": None}, {"schema": []}, {"schema": {}},
                            {"schema": value["schema"].replace(".v1", ".v2")},
                            {"schema": "unreviewed-schema"}, {"passed": False},
                            {"status": "failed"}):
                with self.subTest(schema=value["schema"], changes=changes):
                    report.write_text(json.dumps({**value, **changes}))
                    with self.assertRaises(ValueError):
                        validate.positive_report(report, "native_calls")

    def counted_original_report_projections(self):
        # Exact consumed-field projections of the immutable D750 v5 reports.
        # Each tuple retains its original report SHA256; replaying these fields
        # tests admission and never claims a new native execution.
        rows = (
            ("codex.hia.compact-loss-accounting-abi.v1",
             "1ee57668a9955a0097f4f845420db91779263b6d96feca12dac8fa630422a2eb",
             3318, None, None,
             8122, 8122,
             {"concurrent": 512, "full-capacity": 12, "malformed": 72, "malformed-durable": 24, "original-whole-object": 6636, "output-extent": 2, "short-output": 320, "source-extent": 524, "workspace-extent": 20}),
            ("codex.hia.control-state-apply-abi.v1",
             "6615f7de5fdcde203f4b4d86e9705ac9b4cc30142149276eaa20c057b8b54ae6",
             6208, 6208, None,
             18730, 18730,
             {"capacity-before-domain": 28, "concurrent": 512, "full-capacity": 36, "malformed": 720, "original-whole-object": 12416, "output-extent": 2, "short-output": 1152, "source-extent": 1164, "widest-id-grammar": 256, "workspace-extent": 2444}),
            ("codex.hia.control-owner-set-digest-abi.v1",
             "9f1e9b4e6bdba69a5dd6f93efedc76886d84f23a904d42b5124bf98bc6e3b8a2",
             833, 60011, 833,
             122868, 122868,
             {"boundary-setup": 8, "capacity": 2, "concurrent-original": 188, "count-prefix": 10, "original-usize-prefix": 30, "original-whole-owner-set": 120022, "over-capacity": 10, "rejection": 2598}),
            ("codex.hia.control-grant-request-digest-abi.v1",
             "f7a7ac5798007793600f6f10d916d569ab03460d6c9dbea49be1666f645d44e0",
             1355, 43579, 1355,
             91170, 91170,
             {"boundary-setup": 8, "capacity": 2, "concurrent-original": 188, "count-prefix": 10, "original-count-projection": 30, "original-grant-requests": 87158, "over-capacity": 10, "rejection": 3764}),
            ("codex.hia.control-prepared-plan-digest-abi.v1",
             "cce8acae36c3935e0bd04483a096e499d8477ae4aa0b989a107b2fe1321a1eba",
             1533, 69091, 1533,
             142140, 142140,
             {"boundary-setup": 8, "capacity": 2, "concurrent-original": 128, "count-prefix": 10, "original-count-projection": 30, "original-prepared-plan": 138182, "over-capacity": 10, "rejection": 3770}),
            ("codex.hia.control-ndu-evaluation-digest-abi.v1",
             "fbebdd05d3e0979317a1c9825516d1acc1b519e85a32e24f11308342f80f61cf",
             2261, 278833, 2261,
             563122, 563122,
             {"boundary-setup": 14, "capacity": 2, "concurrent-original": 556, "count-prefix": 60, "original-count-projection": 180, "original-ndu-evaluation": 557666, "over-capacity": 16, "rejection": 4628}),
            ("codex.hia.control-snapshot-digest-abi.v1",
             "40ed542f3f9757b4b6037c60d1a81673674be5dba3f66997aecea9719259fc39",
             3827, 346563, 3827,
             698604, 698604,
             {"boundary-setup": 20, "capacity": 2, "concurrent-original": 800, "count-prefix": 100, "original-count-projection": 300, "original-snapshot": 693126, "over-capacity": 14, "rejection": 4242}),
            ("codex.hia.control-plan-receipt-digest-abi.v1",
             "4b847a5c3352d31d8350afb8f2b9490f6a80e10931b4289a22f0586a90ad19db",
             2400, 83670, 2400,
             172748, 172748,
             {"boundary-setup": 8, "capacity": 4, "concurrent-original": 308, "count-prefix": 10, "original-count-projection": 30, "original-receipt": 167340, "over-capacity": 10, "rejection": 5038}),
            ("codex.hia.control-candidate-digest-abi.v1",
             "60052cc5282137468486c432df5dac8bc7d9dd55e1c1a89697becca178f2714c",
             3261, 3261, 3261,
             12634, 12634,
             {"candidate": 1068, "complete-original-candidate": 6522, "concurrent": 64, "declared-extent-rejection": 12, "exact-capacity": 6, "identifier-byte": 528, "rejection": 4434}),
        )
        for schema, digest, whole, frames, original, total, verified, counts in rows:
            value = {"schema": schema, "passed": True, "native_calls": counts,
                     "native_call_total": total, "verified_native_calls": verified,
                     "whole_object_cases": whole, "typed_cases": whole,
                     "raw_abi_passed": True, "machine_code_execution": True,
                     "original_profiles_equal": True, "original_rust_oracle_executed": True,
                     "skipped": 0, "retries": 0}
            if schema in ("codex.hia.compact-loss-accounting-abi.v1",
                          "codex.hia.control-state-apply-abi.v1"):
                value["corpus"] = {"whole_object_cases": whole}
            if frames is not None:
                value["raw_frame_cases"] = frames
            if original is not None:
                value["original_case_count"] = original
            yield digest, value

    def test_counted_original_reports_preserve_all_bytes_and_verified_total(self):
        report = self.root / "counted-native.json"
        for digest, value in self.counted_original_report_projections():
            with self.subTest(schema=value["schema"], original_report_sha256=digest):
                raw = json.dumps(value).encode()
                report.write_bytes(raw)
                self.assertEqual(validate.positive_report(report, "native_calls"),
                                 {"report": str(report), "sha256": validate.sha(report),
                                  "native_calls": value["verified_native_calls"]})
                self.assertEqual(report.read_bytes(), raw)

    def test_counted_original_reports_reject_group_and_total_mutations(self):
        report = self.root / "counted-native-invalid.json"
        for digest, value in self.counted_original_report_projections():
            counts, total = value["native_calls"], value["native_call_total"]
            mutations = []
            for key in ("native_calls", "native_call_total", "verified_native_calls"):
                mutations.append(("missing " + key, {k: v for k, v in value.items() if k != key}))
            for group in counts:
                missing = {k: v for k, v in counts.items() if k != group}
                mutations.append(("missing " + group, {**value, "native_calls": missing,
                    "native_call_total": sum(missing.values()), "verified_native_calls": sum(missing.values())}))
                for number in (None, True, False, -1, 0, 2.0, "2", [], {}):
                    changed = {**value, "native_calls": {**counts, group: number}}
                    if isinstance(number, (int, float)):
                        changed.update(native_call_total=total - counts[group] + number,
                                       verified_native_calls=total - counts[group] + number)
                    mutations.append((f"{group} {number!r}", changed))
            mutations.append(("unexpected group", {**value, "native_calls": {**counts, "unknown": 2},
                              "native_call_total": total + 2, "verified_native_calls": total + 2}))
            for key in ("native_call_total", "verified_native_calls"):
                for number in (None, True, False, -1, 0, total - 1, total + 1,
                               float(total), str(total), [], {}):
                    mutations.append((f"{key} {number!r}", {**value, key: number}))
            for shape in (None, True, False, total, [], [total], str(total), {}):
                mutations.append((f"counts {shape!r}", {**value, "native_calls": shape}))
            for label, changed in mutations:
                with self.subTest(schema=value["schema"], original_report_sha256=digest, mutation=label):
                    raw = json.dumps(changed).encode()
                    report.write_bytes(raw)
                    with self.assertRaises(ValueError):
                        validate.positive_report(report, "native_calls")
                    self.assertEqual(report.read_bytes(), raw)

    def test_counted_original_reports_require_complete_original_and_typed_populations(self):
        report = self.root / "counted-populations.json"
        for digest, value in self.counted_original_report_projections():
            mutations = []
            for key in ("whole_object_cases", "typed_cases", "raw_frame_cases", "original_case_count"):
                if key not in value:
                    continue
                mutations.append(("missing " + key, {k: v for k, v in value.items() if k != key}))
                for number in (None, True, False, -1, 0, value[key] - 1, value[key] + 1,
                               float(value[key]), str(value[key]), [], {}):
                    mutations.append((f"{key} {number!r}", {**value, key: number}))
            if "corpus" in value:
                corpus = value["corpus"]
                mutations.append(("missing corpus", {k: v for k, v in value.items() if k != "corpus"}))
                for shape in (None, True, False, 1, [], "corpus", {}):
                    mutations.append((f"corpus shape {shape!r}", {**value, "corpus": shape}))
                count = corpus["whole_object_cases"]
                for number in (None, True, False, -1, 0, count - 1, count + 1,
                               float(count), str(count), [], {}):
                    mutations.append((f"corpus whole_object_cases {number!r}",
                                      {**value, "corpus": {"whole_object_cases": number}}))
            # A positive, arithmetically consistent total cannot replace a
            # missing observation from one of the two actual native exports.
            group = next(k for k in value["native_calls"]
                         if k.startswith("original-") and k not in
                         ("original-usize-prefix", "original-count-projection")
                         or k == "complete-original-candidate")
            counts = {**value["native_calls"], group: value["native_calls"][group] // 2}
            mutations.append(("one native export", {**value, "native_calls": counts,
                "native_call_total": sum(counts.values()), "verified_native_calls": sum(counts.values())}))
            for label, changed in mutations:
                with self.subTest(schema=value["schema"], original_report_sha256=digest, mutation=label):
                    report.write_text(json.dumps(changed))
                    with self.assertRaises(ValueError):
                        validate.positive_report(report, "native_calls")

    def test_counted_original_reports_require_exact_schema_execution_and_zero_retries(self):
        report = self.root / "counted-execution.json"
        for digest, value in self.counted_original_report_projections():
            mutations = []
            for key in ("raw_abi_passed", "machine_code_execution", "original_profiles_equal",
                        "original_rust_oracle_executed"):
                mutations.append(("missing " + key, {k: v for k, v in value.items() if k != key}))
                for flag in (None, False, 0, 1, "true"):
                    mutations.append((f"{key} {flag!r}", {**value, key: flag}))
            for key in ("retries", "skipped"):
                mutations.append(("missing " + key, {k: v for k, v in value.items() if k != key}))
                for number in (None, True, False, -1, 1, 0.0, "0", [], {}):
                    mutations.append((f"{key} {number!r}", {**value, key: number}))
            for schema in (None, [], {}, "unreviewed-schema", value["schema"].replace(".v1", ".v2")):
                mutations.append(("schema " + repr(schema), {**value, "schema": schema}))
            mutations.extend((("failed report", {**value, "passed": False}),
                              ("failed status", {**value, "status": "failed"})))
            for label, changed in mutations:
                with self.subTest(schema=value["schema"], original_report_sha256=digest, mutation=label):
                    report.write_text(json.dumps(changed))
                    with self.assertRaises(ValueError):
                        validate.positive_report(report, "native_calls")

    def test_junit_rejects_zero_skip_failures_and_missing_case_records(self):
        log = self.root / "stderr"
        log.write_text("Summary: 1 test run, 1 passed, 0 skipped\n")
        report = self.root / "junit.xml"
        for xml in ('<testsuite tests="0"/>',
                    '<testsuite tests="1"><testcase><skipped/></testcase></testsuite>',
                    '<testsuite tests="1"><testcase><failure/></testcase></testsuite>',
                    '<testsuite tests="2"><testcase/></testsuite>'):
            with self.subTest(xml=xml):
                report.write_text(xml)
                with self.assertRaises(ValueError):
                    validate.junit_result(report, log)
        report.write_text('<testsuite tests="1"><testcase name="real"/></testsuite>')
        self.assertEqual(validate.junit_result(report, log)["tests"], 1)
        log.write_text("Summary: 1 test run, 1 passed, 2 skipped\n")
        with self.assertRaises(ValueError):
            validate.junit_result(report, log)
        for count in (0, 2):
            with self.subTest(colored_skip_count=count):
                log.write_text("Summary: 1 test run, 1 passed, "
                               f"\x1b[1m{count}\x1b[0m \x1b[33;1mskipped\x1b[0m\n")
                if count:
                    with self.assertRaisesRegex(ValueError, "reported skipped tests"):
                        validate.junit_result(report, log)
                else:
                    self.assertEqual(validate.junit_result(report, log)["tests"], 1)

    def make_manifest(self):
        repo = self.root / "repo"
        (repo / "hia").mkdir(parents=True)
        crate = repo / "codex-rs/example"
        crate.mkdir(parents=True)
        (crate / "Cargo.toml").write_text(
            '[package]\nname = "codex-example"\n[features]\nhia-native = []\n')
        (crate / "build.rs").write_text('fn main() { hia::link_native("alpha"); }\n')
        source = repo / "hia/alpha.hepta"
        source.write_text("test fixture for inventory binding\n")
        (repo / "hia/toolchain.json").write_text(json.dumps({
            "schema": "codex.hia.toolchain.v1", "revision": "a" * 40,
            "target": "x86_64-unknown-linux-gnu", "modules": ["alpha"]}))
        (repo / "hia/joint_module_roles.json").write_text(json.dumps({
            "schema": "codex.hia.joint-module-roles.v1", "modules": [{
                "module": "alpha", "role": "current_opt_in_production",
                "hia_source": "hia/alpha.hepta", "source_sha256": validate.sha(source),
                "entry_profile": "borrowed-buffers-u32-v1",
                "production_link_sites": ["codex-rs/example/build.rs"]}]}))
        return repo

    def test_colored_nextest_output_cannot_hide_skipped_tests(self):
        report = self.root / "junit.xml"
        report.write_text('<testsuite tests="1"><testcase name="real"/></testsuite>')
        log = self.root / "stderr"
        for color in ("", "\x1b[1m", "\x1b[33;1m", "\x1b[38:2:255:255:0m"):
            for count in (0, 1, 19):
                with self.subTest(color=color, skipped=count):
                    text = (f"Summary: 1 test run, 1 passed, {color}{count}"
                            f"\x1b[0m {color}skipped\x1b[0m\n")
                    log.write_text(text)
                    if count:
                        with self.assertRaisesRegex(ValueError, "reported skipped tests"):
                            validate.junit_result(report, log)
                    else:
                        self.assertEqual(validate.junit_result(report, log)["tests"], 1)
                    self.assertEqual(log.read_text(), text)

    def test_selection_is_derived_from_real_links_and_rejects_unlisted_consumers(self):
        repo = self.make_manifest()
        selected = validate.manifest(repo)
        self.assertEqual(selected["owners"], [{
            "package": "codex-example", "path": "codex-rs/example", "modules": ["alpha"]}])
        extra = repo / "codex-rs/unlisted"
        extra.mkdir()
        (extra / "Cargo.toml").write_text(
            '[package]\nname = "codex-unlisted"\n[features]\nhia-native = []\n')
        (extra / "build.rs").write_text('fn main() { hia::link_native("alpha"); }\n')
        with self.assertRaisesRegex(ValueError, "actual native link sites"):
            validate.manifest(repo)

    def test_bridged_domain_selects_actual_consumer_and_requires_native_forwarding(self):
        repo = self.make_manifest()
        domain = repo / "codex-rs/domain"
        domain.mkdir()
        (repo / "codex-rs/Cargo.toml").write_text(
            '[workspace.dependencies]\ncodex-example = { path = "example" }\n')
        bridge = repo / "codex-rs/example"
        (bridge / "Cargo.toml").write_text(
            '[package]\nname = "codex-example"\n[features]\n'
            'hia-native = []\nalpha = ["hia-native"]\n')
        (bridge / "build.rs").write_text(
            'fn main() { if std::env::var_os("CARGO_FEATURE_ALPHA").is_some() '
            '{ hia::link_native("alpha"); } }\n')
        declaration = ('[package]\nname = "codex-domain"\n[features]\n'
            'hia-native = ["dep:codex-example", "codex-example/alpha"]\n'
            '[dependencies]\ncodex-example = { workspace = true, optional = true }\n')
        (domain / "Cargo.toml").write_text(declaration)
        roles_path = repo / "hia/joint_module_roles.json"
        roles = json.loads(roles_path.read_text())
        roles["modules"][0]["consumer_packages"] = [
            {"package": "codex-domain", "path": "codex-rs/domain"}]
        roles_path.write_text(json.dumps(roles))
        selected = validate.manifest(repo)
        self.assertEqual(selected["owners"], [
            {"package": "codex-domain", "path": "codex-rs/domain", "modules": ["alpha"]}])
        self.assertEqual(selected["link_owners"][0]["package"], "codex-example")
        for broken in (declaration.replace(', "codex-example/alpha"', ''),
                       declaration.replace("optional = true", "optional = false")):
            with self.subTest(declaration=broken):
                (domain / "Cargo.toml").write_text(broken)
                with self.assertRaises(ValueError):
                    validate.manifest(repo)
        (domain / "Cargo.toml").write_text(declaration)
        (repo / "codex-rs/Cargo.toml").write_text(
            '[workspace.dependencies]\ncodex-example = { path = "domain" }\n')
        with self.assertRaisesRegex(ValueError, "dependency path"):
            validate.manifest(repo)

    def test_declared_production_module_cannot_omit_real_consumers(self):
        repo = self.make_manifest()
        path = repo / "hia/joint_module_roles.json"
        roles = json.loads(path.read_text())
        roles["modules"][0]["consumer_packages"] = []
        path.write_text(json.dumps(roles))
        with self.assertRaisesRegex(ValueError, "consumer packages"):
            validate.manifest(repo)

    def test_changed_source_is_not_admitted_by_an_unchanged_manifest(self):
        repo = self.make_manifest()
        (repo / "hia/alpha.hepta").write_text("changed input\n")
        with self.assertRaisesRegex(ValueError, "source hash"):
            validate.manifest(repo)

    def test_owner_invocations_select_each_mode_and_keep_the_actual_junit(self):
        repo = self.root / "repo"
        (repo / "codex-rs").mkdir(parents=True)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        executable = bin_dir / "just"
        executable.write_text("#!" + sys.executable + "\n" + r'''
import json, os, sys, tomllib
from pathlib import Path
target = Path(os.environ["CARGO_TARGET_DIR"])
config = Path(sys.argv[sys.argv.index("--config-file") + 1])
report = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text('<testsuite tests="1"><testcase name="executed"/></testsuite>')
with Path(os.environ["CAPTURE"]).open("a") as output:
    output.write(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd(),
        "target": str(target), "native": os.environ.get("CODEX_HIA_NATIVE_LIB_DIR")}) + "\n")
print("Summary: 1 test run, 1 passed, 0 skipped", file=sys.stderr)
raise SystemExit(int(os.environ.get("EXIT_CODE", "0")))
''')
        executable.chmod(0o755)
        capture = self.root / "capture"
        env = {**os.environ, "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
               "CAPTURE": str(capture), "CODEX_HIA_NATIVE_LIB_DIR": str(self.root / "native")}
        self.run.summary["cargo_targets"] = {mode: str(self.root / ("reused-" + mode))
                                             for mode in ("default", "native")}
        owners = [{"package": "codex-example", "modules": ["alpha"]}]
        prior = self.output / "nextest/local/junit.xml"
        prior.parent.mkdir(parents=True)
        prior.write_text("<previous-attempt/>")
        config = self.root / "nextest.toml"
        config.write_text("[store]\ndir = " + json.dumps(str(self.output / "nextest")) + "\n")
        for native in (False, True):
            validate.owner_tests(self.run, repo, owners, native, config, env, ())
        invocations = [json.loads(line) for line in capture.read_text().splitlines()]
        self.assertEqual(len(invocations), 2)
        self.assertEqual((self.output / "reports/default-codex-example-previous.xml").read_text(),
                         "<previous-attempt/>")
        self.assertIsNone(invocations[0]["native"])
        self.assertEqual(invocations[1]["native"], str(self.root / "native"))
        self.assertNotIn("--features", invocations[0]["args"])
        self.assertEqual(invocations[1]["args"][-2:], ["--features", "codex-example/hia-native"])
        self.assertEqual([x["target"] for x in invocations],
                         [str(self.root / "reused-default"), str(self.root / "reused-native")])
        self.assertEqual([row["result"]["tests"] for row in self.run.summary["stages"]], [1, 1])
        self.assertTrue(all(Path(row["result"]["junit"]).is_file()
                            for row in self.run.summary["stages"]))
        self.assertEqual(self.run.finish(), 0)
        validate.owner_tests(self.run, repo, [{"package": "codex-failing"}], True, config,
                             {**env, "EXIT_CODE": "1"}, ())
        self.assertEqual(self.run.finish(), 1)
        self.assertTrue((self.output / "reports/native-codex-failing.xml").is_file())


    def test_real_nextest_writes_to_configured_store_independent_of_cargo_cache(self):
        repo = self.root / "real-repo"
        crate = repo / "codex-rs"
        (crate / "src").mkdir(parents=True)
        (crate / ".config").mkdir()
        (crate / "Cargo.toml").write_text(
            '[package]\nname = "codex-report-fixture"\nversion = "0.0.0"\n'
            'edition = "2021"\n[workspace]\n')
        (crate / "src/lib.rs").write_text(
            '#[test]\nfn real_process_runs() { '
            'assert!(std::env::current_dir().unwrap().is_dir()); }\n')
        (crate / "justfile").write_text(
            'test *args:\n    cargo nextest run --no-fail-fast {{args}}\n')
        (crate / ".config/nextest.toml").write_text(
            '[profile.default.junit]\npath = "junit.xml"\n'
            '[profile.local]\ninherits = "default"\n'
            '[profile.local.junit]\npath = "junit.xml"\n')
        subprocess.run(["cargo", "generate-lockfile"], cwd=crate, check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        config = self.output / "nextest.toml"
        store = self.output / "nextest"
        record = validate.write_nextest_configuration(repo, config, store)
        self.assertEqual(tomllib.loads(config.read_text())["store"]["dir"], str(store))
        self.assertEqual(record["sha256"], validate.sha(config))
        self.run.summary["cargo_targets"]["default"] = str(self.root / "real-cargo-cache")
        validate.owner_tests(self.run, repo, [{"package": "codex-report-fixture"}],
                             False, config, dict(os.environ), ())
        self.assertEqual(self.run.summary["stages"][-1]["status"], "passed",
                         self.run.summary["stages"][-1])
        self.assertEqual(self.run.summary["stages"][-1]["result"]["tests"], 1)
        self.assertTrue((store / "local/junit.xml").is_file())
        self.assertFalse((crate / "target/nextest").exists())

    def test_oracle_uses_exact_history_and_never_falls_back_to_current_code(self):
        repo = self.root / "history"
        (repo / "codex-rs/example").mkdir(parents=True)
        (repo / "hia/tests").mkdir(parents=True)
        owner = repo / "codex-rs/example/original.rs"
        owner.write_text("original independent oracle\n")
        for args in (["init", "-q"], ["add", "codex-rs"], ["-c", "user.name=Fixture",
                     "-c", "user.email=fixture@example.invalid", "commit", "-qm", "oracle"]):
            subprocess.run(["git", *args], cwd=repo, check=True)
        revision = validate.git(repo, "rev-parse", "HEAD")
        declaration = repo / "hia/tests/test_responses_dispatch_abi.py"
        declaration.write_text(f"ORIGINAL = {revision!r}\nOWNER = 'codex-rs/example/original.rs'\n"
                               f"OWNER_SHA = {validate.sha(owner)!r}\n")
        owner.write_text("current implementation must not become its own oracle\n")
        self.assertEqual(validate.admit_git_oracles(repo)[0]["revision"], revision)
        declaration.write_text(declaration.read_text().replace(revision, "b" * 40))
        with self.assertRaisesRegex(ValueError, "missing historical oracle " + "b" * 40):
            validate.admit_git_oracles(repo)

    def test_existing_output_is_preserved(self):
        marker = self.output / "prior-evidence"
        marker.write_text("keep this attempt")
        repo = self.root / "repo"
        repo.mkdir()
        result = subprocess.run([sys.executable, str(Path(validate.__file__)),
                                 "--repo", str(repo), "--output", str(self.output)],
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already exists", result.stderr)
        self.assertEqual(marker.read_text(), "keep this attempt")

    def claim_history(self):
        repo = self.root / "claim-history"
        (repo / "codex-rs/example").mkdir(parents=True)
        (repo / "hia/tests").mkdir(parents=True)
        owner = repo / "codex-rs/example/original.rs"
        owner.write_text("the original dispatch owner\n")
        lock = repo / "codex-rs/Cargo.lock"
        lock.write_text("the original dependency graph\n")
        for arguments in (["init", "-q"], ["add", "codex-rs"],
                          ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                           "commit", "-qm", "originals"]):
            subprocess.run(["git", *arguments], cwd=repo, check=True)
        revision = validate.git(repo, "rev-parse", "HEAD")
        tree = validate.git(repo, "rev-parse", "HEAD^{tree}")
        (repo / "hia/tests/test_responses_dispatch_abi.py").write_text(
            f"ORIGINAL = {revision!r}\nOWNER = 'codex-rs/example/original.rs'\n"
            f"OWNER_SHA = {validate.sha(owner)!r}\n")
        declaration = repo / "hia/tests/operations_claim_transition_oracle.py"
        declaration.write_text(f"REVISION = {revision!r}\nTREE = {tree!r}\n"
                               f"LOCK_PATH = 'codex-rs/Cargo.lock'\nLOCK_SHA = {validate.sha(lock)!r}\n")
        expected = {"revision": revision, "tree": tree, "path": "codex-rs/Cargo.lock",
                    "sha256": validate.sha(lock), "workspace": "operations-claim"}
        lock.write_text("the current dependency graph differs\n")
        return repo, declaration, expected

    def test_claim_history_discovery_rejects_changed_tree_and_original_lock(self):
        repo, declaration, expected = self.claim_history()
        rows = validate.git_oracles(repo)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1], expected)
        self.assertEqual(validate.admit_git_oracles(repo), rows)
        original = declaration.read_text()
        for field, reason in (("tree", "workspace tree differs"), ("sha256", "oracle hash differs")):
            with self.subTest(field=field):
                declaration.write_text(original.replace(expected[field], "b" * len(expected[field])))
                with self.assertRaisesRegex(ValueError, reason):
                    validate.admit_git_oracles(repo)
        declaration.write_text(original)

    def test_claim_gate_receives_original_workspace_and_obeys_history_admission(self):
        repo, declaration, expected = self.claim_history()
        script = repo / "hia/tests/test_operations_claim_transition_abi.py"
        script.write_text("import json, sys\nfrom pathlib import Path\n"
                          "report = Path(sys.argv[sys.argv.index('--report') + 1])\n"
                          "report.with_suffix('.argv.json').write_text(json.dumps(sys.argv[1:]))\n"
                          "report.write_text(json.dumps(dict(passed=True, skipped=0, native_calls=1)))\n")
        original = self.root / "independent-original"
        subprocess.run(["git", "-C", str(repo), "worktree", "add", "--detach",
                        str(original), expected["revision"]], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        history = declaration.read_text()
        real_stage = validate.Run.stage
        data = {"lock": {"revision": "a" * 40}, "owners": [], "link_owners": [],
                "python_owners": [],
                "domain_abi_modules": ["operations_claim_transition"],
                "platform_count": 0, "platform_components": []}

        def stage(run, name, command=None, **options):
            if name in ("dispatch-original", "operations_claim_transition-abi"):
                return real_stage(run, name, command, **options)
            result = {"temporary-directory": {"path": str(self.root)}, "manifest": data,
                      "rustc": {"path": sys.executable},
                      "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
            item = {"name": name, "status": "passed", "result": result}
            run.summary["stages"].append(item)
            return item

        for admitted in (True, False):
            with self.subTest(admitted=admitted):
                output = self.root / ("claim-pass" if admitted else "claim-blocked")
                output.mkdir()
                declaration.write_text(history if admitted else history.replace(expected["sha256"], "b" * 64))
                with patch.object(validate.Run, "stage", stage), \
                     patch.object(validate, "prepare_runtime_support", return_value={}), \
                     patch.object(validate, "owner_tests"):
                    returned = validate.validate(repo, output, self.root / "compiler", None,
                                                 original_workspace=original)
                capture = output / "reports/operations_claim_transition-abi.argv.json"
                self.assertEqual(returned, 0 if admitted else 1)
                if admitted:
                    arguments = json.loads(capture.read_text())
                    self.assertEqual(arguments[arguments.index("--original-workspace") + 1], str(original))
                else:
                    self.assertFalse(capture.exists())
                    summary = json.loads((output / "summary.json").read_text())
                    claim = next(row for row in summary["stages"] if row["name"] == "operations_claim_transition-abi")
                    self.assertEqual((claim["status"], claim["dependencies"]),
                                     ("blocked", ["dispatch-original"]))


    def test_restart_gate_receives_the_selected_rust_compiler(self):
        repo = self.root / "restart-repo"
        (repo / "hia/tests").mkdir(parents=True)
        script = repo / "hia/tests/test_supervisor_restart_abi.py"
        script.write_text("import argparse, json\nfrom pathlib import Path\n"
                          "parser = argparse.ArgumentParser()\n"
                          "parser.add_argument('--library-dir', required=True)\n"
                          "parser.add_argument('--build-profile', required=True)\n"
                          "parser.add_argument('--rustc', required=True)\n"
                          "parser.add_argument('--report', type=Path, required=True)\n"
                          "args = parser.parse_args()\n"
                          "args.report.with_suffix('.compiler.json').write_text(\n"
                          "    json.dumps(dict(rustc=args.rustc, profile=args.build_profile)))\n"
                          "args.report.write_text(json.dumps(dict(passed=True, skipped=0, native_calls=1)))\n")
        compiler = self.root / "qualified-rustc"
        data = {"lock": {"revision": "a" * 40}, "owners": [], "link_owners": [],
                "python_owners": [],
                "domain_abi_modules": ["supervisor_restart"],
                "platform_count": 0, "platform_components": []}
        real_stage = validate.Run.stage

        def stage(run, name, command=None, **options):
            if name == "supervisor_restart-abi":
                return real_stage(run, name, command, **options)
            result = {"temporary-directory": {"path": str(self.root)}, "manifest": data,
                      "rustc": {"path": str(compiler)},
                      "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
            item = {"name": name, "status": "passed", "result": result}
            run.summary["stages"].append(item)
            return item

        output = self.root / "restart-validation"
        output.mkdir()
        with patch.object(validate.Run, "stage", stage), \
             patch.object(validate, "prepare_runtime_support", return_value={}), \
             patch.object(validate, "owner_tests"):
            returned = validate.validate(repo, output, self.root / "compiler", None)
        self.assertEqual(returned, 0)
        capture = output / "reports/supervisor_restart-abi.compiler.json"
        self.assertEqual(json.loads(capture.read_text()),
                         {"rustc": str(compiler), "profile": "current-locked"})


    @unittest.skipUnless(sys.platform == "linux", "native qualification targets Linux")
    def test_native_capture_children_use_the_recorded_private_temporary_directory(self):
        repo = self.root / "capture-repo"
        (repo / "hia/tests").mkdir(parents=True)
        script = repo / "hia/tests/test_supervisor_restart_abi.py"
        script.write_text("""import argparse, json, os, socket, stat, tempfile
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument('--library-dir', required=True)
parser.add_argument('--build-profile', required=True)
parser.add_argument('--rustc', required=True)
parser.add_argument('--report', type=Path, required=True)
args = parser.parse_args()
names = ('TMPDIR', 'TEMP', 'TMP', 'HEPTA_NATIVE_CAPTURE_TEST_TMPDIR')
environment = {name: os.environ[name] for name in names}
directory = Path(environment['HEPTA_NATIVE_CAPTURE_TEST_TMPDIR'])
assert set(environment.values()) == {str(directory)}
assert directory.stat().st_uid == os.geteuid()
assert stat.S_IMODE(directory.stat().st_mode) == 0o700
with tempfile.TemporaryDirectory(prefix='.tmp', dir=directory) as child:
    address = str(Path(child) / 'socket')
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(address)
        listener.listen(1)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.connect(address)
            peer, _ = listener.accept()
            with peer:
                client.sendall(b'captured')
                assert peer.recv(8) == b'captured'
args.report.with_suffix('.environment.json').write_text(json.dumps(environment))
args.report.write_text(json.dumps(dict(passed=True, skipped=0, native_calls=1)))
""")
        data = {"lock": {"revision": "a" * 40}, "owners": [], "link_owners": [],
                "python_owners": [],
                "domain_abi_modules": ["supervisor_restart"],
                "platform_count": 0, "platform_components": []}
        real_stage = validate.Run.stage

        def stage(run, name, command=None, **options):
            if name in ("temporary-directory", "supervisor_restart-abi"):
                return real_stage(run, name, command, **options)
            result = {"manifest": data, "rustc": {"path": sys.executable},
                      "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
            item = {"name": name, "status": "passed", "result": result}
            run.summary["stages"].append(item)
            return item

        output = self.root / "capture-validation"
        output.mkdir()
        parent = Path(os.environ.get(
            "HIA_VALIDATION_TMP_ROOT", Path.home() / ".cache" / "hia-tmp"))
        # The configured base already reserves space for the validator's own
        # private child. Nesting another fixture directory consumes that budget.
        with patch.dict(os.environ, {
            "HEPTA_NATIVE_CAPTURE_TEST_TMPDIR": str(self.root / "stale-capture"),
        }), patch.object(validate.Run, "stage", stage), \
             patch.object(validate, "prepare_runtime_support", return_value={}), \
             patch.object(validate, "owner_tests"):
            returned = validate.validate(repo, output, self.root / "compiler", None)
        summary = json.loads((output / "summary.json").read_text())
        self.assertEqual(returned, 0, json.dumps(summary, sort_keys=True))
        recorded = summary["temporary_directory"]["path"]
        self.addCleanup(shutil.rmtree, recorded)
        capture = output / "reports/supervisor_restart-abi.environment.json"
        self.assertEqual(set(json.loads(capture.read_text()).values()), {recorded})
        self.assertEqual(summary["environment"]["HEPTA_NATIVE_CAPTURE_TEST_TMPDIR"], recorded)
        self.assertEqual(Path(recorded).parent, parent.resolve(strict=True))
        self.assertLessEqual(len(os.fsencode(recorded)), 64)


class NduValidationTests(unittest.TestCase):
    """Routing fixtures execute only Python/Git, never a substituted Rust oracle."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="ndu-validation-routing-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "history"
        (self.repo / "codex-rs/example").mkdir(parents=True)
        (self.repo / "hia/tests").mkdir(parents=True)
        owner = self.repo / "codex-rs/example/original.rs"
        owner.write_text("historical routing fixture, not compiled Rust\n")
        lock = self.repo / "codex-rs/Cargo.lock"
        lock.write_text("historical dependency graph fixture\n")
        for arguments in (["init", "-q"], ["add", "codex-rs"],
                          ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                           "-c", "commit.gpgsign=false", "commit", "-qm", "history fixture"]):
            subprocess.run(["git", *arguments], cwd=self.repo, check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        revision = validate.git(self.repo, "rev-parse", "HEAD")
        tree = validate.git(self.repo, "rev-parse", "HEAD^{tree}")
        (self.repo / "hia/tests/test_responses_dispatch_abi.py").write_text(
            f"ORIGINAL = {revision!r}\nOWNER = 'codex-rs/example/original.rs'\n"
            f"OWNER_SHA = {validate.sha(owner)!r}\n")
        self.declaration = self.repo / "hia/tests/ndu_fixed_oracle.py"
        self.declaration.write_text(f"REVISION = {revision!r}\nTREE = {tree!r}\n"
                                    f"LOCK_PATH = 'codex-rs/Cargo.lock'\nLOCK_SHA = {validate.sha(lock)!r}\n")
        (self.repo / "hia/tests/operations_claim_transition_oracle.py").write_text(self.declaration.read_text())
        self.expected = {"revision": revision, "tree": tree, "path": "codex-rs/Cargo.lock",
                         "sha256": validate.sha(lock), "workspace": "ndu-fixed"}
        lock.write_text("current checkout deliberately has another lock\n")

    def test_ndu_discovery_preserves_dispatch_and_claim_and_is_exposed_by_cli(self):
        rows = validate.git_oracles(self.repo)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[-1], self.expected)
        self.assertEqual(rows[1]["workspace"], "operations-claim")
        self.assertEqual(validate.admit_git_oracles(self.repo), rows)
        result = subprocess.run([sys.executable, "-B", str(Path(validate.__file__)),
                                 "--repo", str(self.repo), "--list-oracles"],
                                check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(json.loads(result.stdout), rows)

    def test_ndu_history_rejects_malformed_identity_and_wrong_original_bytes(self):
        original = self.declaration.read_text()
        for old, replacement, reason in (
            (self.expected["revision"], "main", "exact commit"),
            (self.expected["tree"], "b" * 40, "workspace tree differs"),
            (self.expected["sha256"], "b" * 64, "oracle hash differs"),
            (self.expected["path"], "codex-rs/../different.lock", "historical lock"),
        ):
            with self.subTest(reason=reason):
                self.declaration.write_text(original.replace(old, replacement))
                with self.assertRaisesRegex(ValueError, reason):
                    validate.admit_git_oracles(self.repo)
        self.declaration.write_text(original)

    def test_ndu_gate_receives_exact_rustc_and_is_blocked_by_failed_history(self):
        script = self.repo / "hia/tests/test_ndu_fixed_abi.py"
        script.write_text("import argparse, json, os\nfrom pathlib import Path\n"
                          "p = argparse.ArgumentParser()\n"
                          "p.add_argument('--library-dir', required=True)\n"
                          "p.add_argument('--build-profile', required=True)\n"
                          "p.add_argument('--rustc', required=True)\n"
                          "p.add_argument('--original-workspace', required=True)\n"
                          "p.add_argument('--report', type=Path, required=True)\n"
                          "a = p.parse_args()\n"
                          "a.report.with_suffix('.argv.json').write_text(json.dumps(dict(\n"
                          "    rustc=a.rustc, profile=a.build_profile, library=a.library_dir,\n"
                          "    report=str(a.report), original=a.original_workspace, routing_fixture=True,\n"
                          "    profiles={k:v for k,v in os.environ.items() if k.startswith('CARGO_PROFILE_')})))\n"
                          "a.report.write_text(json.dumps(dict(passed=True, skipped=0, native_calls=1)))\n")
        rustc = self.root / "selected-real-compiler-path-fixture"
        original = self.root / "prepared-ndu-original"
        original.mkdir()
        data = {"lock": {"revision": "a" * 40}, "owners": [], "link_owners": [],
                "python_owners": [],
                "domain_abi_modules": ["ndu_fixed"], "platform_count": 0, "platform_components": []}
        real_stage = validate.Run.stage
        current_environments = []
        current_profiles = {"CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "0"}

        def stage(run, name, command=None, **options):
            if name == "native-build":
                current_environments.append(dict(options["env"]))
            if name in ("dispatch-original", "ndu_fixed-abi"):
                return real_stage(run, name, command, **options)
            result = {"temporary-directory": {"path": str(self.root)}, "manifest": data,
                      "rustc": {"path": str(rustc)},
                      "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
            item = {"name": name, "status": "passed", "result": result}
            run.summary["stages"].append(item)
            return item

        history = self.declaration.read_text()
        for admitted in (True, False):
            with self.subTest(admitted=admitted):
                output = self.root / ("admitted" if admitted else "blocked")
                output.mkdir()
                self.declaration.write_text(history if admitted else history.replace(self.expected["sha256"], "b" * 64))
                with patch.dict(os.environ, current_profiles), \
                     patch.object(validate.Run, "stage", stage), \
                     patch.object(validate, "prepare_runtime_support", return_value={}), \
                     patch.object(validate, "owner_tests"):
                    returned = validate.validate(self.repo, output, self.root / "compiler", None,
                                                 ndu_original_workspace=original)
                capture = output / "reports/ndu_fixed-abi.argv.json"
                self.assertEqual(returned, 0 if admitted else 1)
                if admitted:
                    self.assertEqual(json.loads(capture.read_text()), {
                        "rustc": str(rustc), "profile": "current-locked", "library": str(output / "native"),
                        "report": str(output / "reports/ndu_fixed-abi.json"),
                        "original": str(original), "routing_fixture": True, "profiles": {}})
                    summary = json.loads((output / "summary.json").read_text())
                    self.assertEqual(summary["ndu_original_profile_environment"], {
                        "removed_current_override_keys": sorted(key for key in current_environments[-1]
                                                                if key.startswith("CARGO_PROFILE_")),
                        "historical_profiles_overridden": False})
                    self.assertEqual({key: current_environments[-1][key] for key in current_profiles},
                                     current_profiles)
                else:
                    self.assertFalse(capture.exists())
                    summary = json.loads((output / "summary.json").read_text())
                    gate = next(row for row in summary["stages"] if row["name"] == "ndu_fixed-abi")
                    self.assertEqual((gate["status"], gate["dependencies"]), ("blocked", ["dispatch-original"]))


    def test_ndu_original_workspace_cli_routes_and_protects_source(self):
        original = self.root / "prepared-original"
        original.mkdir()
        output = self.root / "cli-output"
        arguments = ["validate.py", "--repo", str(self.repo), "--output", str(output),
                     "--ndu-original-workspace", str(original)]
        with patch.object(sys, "argv", arguments), patch.object(validate, "validate", return_value=0) as gate:
            self.assertEqual(validate.main(), 0)
        self.assertIsNone(gate.call_args.kwargs["original_workspace"])
        self.assertEqual(gate.call_args.kwargs["ndu_original_workspace"], original.resolve())
        self.assertIsNone(gate.call_args.kwargs["native_source_producer"])
        self.assertIsNone(gate.call_args.kwargs["native_source_preparation"])
        self.assertIsNone(gate.call_args.kwargs["native_archive"])
        self.assertIsNone(gate.call_args.kwargs["native_elf_naming"])
        self.assertIsNone(gate.call_args.kwargs["native_elf_shared"])
        self.assertEqual(gate.call_args.args[:2], (self.repo.resolve(), output.resolve()))
        producer = self.root / "native-source-selection.json"
        producer.write_text("{}\n")
        producer_arguments = arguments.copy()
        producer_arguments[producer_arguments.index("--output") + 1] = str(self.root / "producer-output")
        producer_arguments.extend(["--native-source-producer", str(producer)])
        with patch.object(sys, "argv", producer_arguments), patch.object(validate, "validate", return_value=0) as gate:
            self.assertEqual(validate.main(), 0)
        self.assertEqual(gate.call_args.kwargs["ndu_original_workspace"], original.resolve())
        self.assertEqual(gate.call_args.kwargs["native_source_producer"], producer.resolve())
        archive = self.root / "native-archive-selection.json"
        archive.write_text("{}\n")
        for selected in (arguments, producer_arguments):
            archive_arguments = selected.copy()
            archive_arguments[archive_arguments.index("--output") + 1] += "-archive"
            archive_arguments.extend(["--native-archive", str(archive)])
            with patch.object(sys, "argv", archive_arguments), patch.object(validate, "validate", return_value=0) as gate:
                self.assertEqual(validate.main(), 0)
            self.assertEqual(gate.call_args.kwargs["native_archive"], archive.resolve())
            self.assertEqual(gate.call_args.kwargs["native_source_producer"],
                             producer.resolve() if selected is producer_arguments else None)
        naming = self.root / "native-elf-naming-selection.json"
        naming.write_text("{}\n")
        for producer_selected in (False, True):
            for archive_selected in (False, True):
                naming_arguments = arguments.copy()
                naming_arguments[naming_arguments.index("--output") + 1] += f"-naming-{producer_selected}-{archive_selected}"
                naming_arguments.extend(["--native-elf-naming", str(naming)])
                if producer_selected:
                    naming_arguments.extend(["--native-source-producer", str(producer)])
                if archive_selected:
                    naming_arguments.extend(["--native-archive", str(archive)])
                with patch.object(sys, "argv", naming_arguments), patch.object(validate, "validate", return_value=0) as gate:
                    self.assertEqual(validate.main(), 0)
                self.assertEqual(gate.call_args.kwargs["native_elf_naming"], naming.resolve())
                self.assertEqual(gate.call_args.kwargs["native_source_producer"],
                                 producer.resolve() if producer_selected else None)
                self.assertEqual(gate.call_args.kwargs["native_archive"],
                                 archive.resolve() if archive_selected else None)
        shared = self.root / "native-elf-shared-selection.json"
        shared.write_text("{}\n")
        for producer_selected in (False, True):
            for archive_selected in (False, True):
                for naming_selected in (False, True):
                    selected = arguments.copy()
                    selected[selected.index("--output") + 1] += f"-shared-{producer_selected}-{archive_selected}-{naming_selected}"
                    selected.extend(["--native-elf-shared", str(shared)])
                    for enabled, option, path in ((producer_selected, "--native-source-producer", producer),
                                                  (archive_selected, "--native-archive", archive),
                                                  (naming_selected, "--native-elf-naming", naming)):
                        if enabled:
                            selected.extend([option, str(path)])
                    with patch.object(sys, "argv", selected), patch.object(validate, "validate", return_value=0) as gate:
                        self.assertEqual(validate.main(), 0)
                    self.assertEqual(gate.call_args.kwargs["native_elf_shared"], shared.resolve())
                    self.assertEqual(gate.call_args.kwargs["native_source_producer"],
                                     producer.resolve() if producer_selected else None)
                    self.assertEqual(gate.call_args.kwargs["native_archive"],
                                     archive.resolve() if archive_selected else None)
                    self.assertEqual(gate.call_args.kwargs["native_elf_naming"],
                                     naming.resolve() if naming_selected else None)
        for index, (option, value) in enumerate((
            ("--ndu-original-workspace", self.repo),
            ("--ndu-original-workspace", self.repo / "codex-rs"),
            ("--output", original / "output"),
            ("--default-target-dir", original / "default-cache"),
            ("--native-target-dir", original / "native-cache"),
        )):
            with self.subTest(option=option, value=value):
                attempt = arguments.copy()
                attempt[attempt.index("--output") + 1] = str(self.root / f"refused-{index}")
                if option in attempt:
                    attempt[attempt.index(option) + 1] = str(value)
                else:
                    attempt.extend([option, str(value)])
                with patch.object(sys, "argv", attempt), patch.object(validate, "validate") as gate:
                    with self.assertRaises(SystemExit) as raised:
                        validate.main()
                    self.assertEqual(raised.exception.code, 2)
                    gate.assert_not_called()



class ConfidenceOracleHistoryTests(unittest.TestCase):
    def setUp(self):
        import hashlib
        self.temporary = tempfile.TemporaryDirectory(prefix="hia-confidence-history-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "origin"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "uploadpack.allowFilter", "true")
        self.git("config", "uploadpack.allowAnySHA1InWant", "true")
        files = {
            "codex-rs/hepta-memory-retrieval/src/engram.rs": "original confidence function\n",
            "codex-rs/hepta-types/src/fixed.rs": "original fixed type\n",
            "codex-rs/example/original.rs": "original dispatch\n",
            "codex-rs/Cargo.lock": "original lock\n",
            "obsolete.bin": "unrequested historical blob\n" * 4096,
        }
        for name, body in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
        self.commit("original")
        self.revision = self.git("rev-parse", "HEAD")
        self.tree = self.git("rev-parse", "HEAD^{tree}")
        self.unrequested_blob = self.git("rev-parse", "HEAD:obsolete.bin")
        self.manifest = {"schema": "codex.hia.memory-engram-confidence-original-rust.v1"}
        for key, path in (
                ("source_authority", "codex-rs/hepta-memory-retrieval/src/engram.rs"),
                ("fixed_type_authority", "codex-rs/hepta-types/src/fixed.rs")):
            raw = (self.repo / path).read_bytes()
            self.manifest[key] = {
                "path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                "git_blob": self.git("rev-parse", self.revision + ":" + path)}
        self.manifest["source_authority"]["revision"] = self.revision
        tests = self.repo / "hia/tests"
        tests.mkdir(parents=True)
        (tests / "test_responses_dispatch_abi.py").write_text(
            f"ORIGINAL = {self.revision!r}\nOWNER = 'codex-rs/example/original.rs'\n"
            f"OWNER_SHA = {validate.sha(self.repo / 'codex-rs/example/original.rs')!r}\n")
        for name in ("operations_claim_transition_oracle.py", "ndu_fixed_oracle.py"):
            (tests / name).write_text(
                f"REVISION = {self.revision!r}\nTREE = {self.tree!r}\n"
                "LOCK_PATH = 'codex-rs/Cargo.lock'\n"
                f"LOCK_SHA = {validate.sha(self.repo / 'codex-rs/Cargo.lock')!r}\n")
        self.manifest_path = tests / "fixtures/memory_engram_confidence/source.json"
        self.manifest_path.parent.mkdir(parents=True)
        self.manifest_path.write_text(json.dumps(self.manifest))
        (self.repo / "codex-rs/hepta-memory-retrieval/src/engram.rs").write_text(
            "current implementation deliberately differs\n")
        (self.repo / "obsolete.bin").unlink()
        self.commit("current")

    def git(self, *arguments):
        return subprocess.check_output(
            ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
             "-C", str(self.repo), *arguments], text=True, stderr=subprocess.PIPE).strip()

    def commit(self, message):
        self.git("add", ".")
        self.git("-c", "user.name=History fixture", "-c", "user.email=history@example.invalid",
                 "commit", "-qm", message)

    def test_discovery_preserves_original_workspaces_and_declares_both_confidence_blobs(self):
        rows = validate.git_oracles(self.repo)
        self.assertEqual(len(rows), 5)
        self.assertEqual([row.get("workspace") for row in rows[:3]],
                         [None, "operations-claim", "ndu-fixed"])
        for row, key in zip(rows[3:], ("source_authority", "fixed_type_authority")):
            self.assertEqual(row, {**self.manifest[key], "revision": self.revision, "ancestor": True})
        self.assertEqual(validate.admit_git_oracles(self.repo), rows)

    def test_malformed_confidence_authorities_are_rejected(self):
        import copy
        for key, field, value in (
                ("source_authority", "revision", "HEAD"),
                ("source_authority", "path", "codex-rs/../outside.rs"),
                ("source_authority", "bytes", True),
                ("fixed_type_authority", "bytes", 0),
                ("fixed_type_authority", "sha256", "bad"),
                ("fixed_type_authority", "git_blob", "bad")):
            with self.subTest(key=key, field=field):
                changed = copy.deepcopy(self.manifest)
                changed[key][field] = value
                self.manifest_path.write_text(json.dumps(changed))
                with self.assertRaises(ValueError):
                    validate.git_oracles(self.repo)
        self.manifest_path.write_text(json.dumps(self.manifest))

    def test_complete_frozen_blob_identity_is_checked(self):
        import copy
        for field, value, reason in (
                ("bytes", self.manifest["source_authority"]["bytes"] + 1, "file identity"),
                ("git_blob", "b" * 40, "file identity"),
                ("sha256", "b" * 64, "oracle hash")):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.manifest)
                changed["source_authority"][field] = value
                self.manifest_path.write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError, reason):
                    validate.admit_git_oracles(self.repo)
        self.manifest_path.write_text(json.dumps(self.manifest))

    def test_available_blobs_without_authentic_ancestry_are_rejected(self):
        self.git("checkout", "--orphan", "unrelated")
        self.commit("unrelated")
        with self.assertRaisesRegex(ValueError, "ancestor"):
            validate.admit_git_oracles(self.repo)

    def test_ci_fetch_restores_ancestry_and_only_hydrates_declared_blobs(self):
        import ast
        import hashlib
        from unittest.mock import Mock
        source = self.root / "source"
        subprocess.run(["git", "clone", "--quiet", "--depth=1", "--no-local",
                        self.repo.as_uri(), str(source)], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        head = validate.git(source, "rev-parse", "HEAD")
        self.assertEqual(validate.git(source, "rev-parse", "--is-shallow-repository"), "true")
        with self.assertRaisesRegex(ValueError, "missing historical oracle"):
            validate.admit_git_oracles(source)
        workflow = (Path(__file__).resolve().parents[2] / ".github/workflows/hia-native.yml").read_text()
        section = workflow.split("      - name: Fetch only the declared historical oracle\n", 1)[1]
        section = section.split("      - uses: dtolnay/rust-toolchain@", 1)[0]
        body = section.split("          python3 - <<'PY'\n", 1)[1].split("          PY\n", 1)[0]
        body = "\n".join(line[10:] if line.startswith(" " * 10) else line
                         for line in body.splitlines())
        nodes = ast.parse(body).body
        ancestry = [node for node in nodes if isinstance(node, ast.If)
                    and "ancestor" in ast.dump(node.test)]
        fetches = [node for node in nodes if isinstance(node, ast.For)
                   and isinstance(node.target, ast.Name) and node.target.id in ("revision", "row")]
        self.assertEqual((len(ancestry), len(fetches)), (1, 2))
        selected = ast.Module(body=[*ancestry, *fetches], type_ignores=[])
        self.assertNotIn("--depth=1", ast.unparse(selected))
        privacy = Mock()
        environment = {**os.environ, "GIT_CONFIG_COUNT": "2",
                       "GIT_CONFIG_KEY_0": "remote.origin.promisor", "GIT_CONFIG_VALUE_0": "true",
                       "GIT_CONFIG_KEY_1": "remote.origin.partialclonefilter",
                       "GIT_CONFIG_VALUE_1": "blob:none", "GIT_ALLOW_PROTOCOL": "file"}
        # Only this file:// fixture may lazily fetch its declared historical blobs.
        environment.pop("GIT_NO_LAZY_FETCH", None)
        namespace = {"rows": validate.git_oracles(source), "env": environment,
                     "subprocess": subprocess, "hashlib": hashlib, "Path": Path, "os": os,
                     "privacy_revisions": [self.revision], "privacy": privacy,
                     "workspaces": {"operations-claim": "operations", "ndu-fixed": "ndu"}}
        previous = Path.cwd()
        try:
            os.chdir(self.root)
            with patch.dict(os.environ, {"RUNNER_TEMP": str(self.root)}, clear=False):
                exec(compile(selected, "<actual CI historical fetch blocks>", "exec"), namespace)
        finally:
            os.chdir(previous)
        self.assertEqual(validate.git(source, "rev-parse", "HEAD"), head)
        self.assertEqual(validate.git(source, "rev-parse", "--is-shallow-repository"), "false")
        self.assertEqual(validate.admit_git_oracles(source), namespace["rows"])
        self.assertEqual(privacy.prepare_projected_workspace.call_count, 2)
        # Complete parent history must not eagerly materialize unrelated old bodies.
        available = subprocess.check_output(
            ["git", "-C", str(source), "cat-file", "--batch-all-objects",
             "--batch-check=%(objectname)"], text=True)
        self.assertNotIn(self.unrequested_blob, available.splitlines())


class NduSharedOriginalEnvironmentTests(unittest.TestCase):
    def test_only_current_debug_profiles_are_separated(self):
        base = {
            "PATH": "/fixture/bin", "CARGO_HOME": "/fixture/cargo",
            "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0",
            "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "1",
            "RUST_BACKTRACE": "full",
        }
        original = base.copy()
        environment, observation = validate.ndu_shared_original_environment(base)
        self.assertEqual(environment, {
            "PATH": "/fixture/bin", "CARGO_HOME": "/fixture/cargo",
            "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0",
            "RUST_BACKTRACE": "full",
        })
        self.assertIsNot(environment, base)
        self.assertEqual(base, original)
        self.assertEqual(observation, {
            "removed_current_overrides": {
                "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "1",
            },
            "removed_current_override_keys": [
                "CARGO_PROFILE_DEV_DEBUG", "CARGO_PROFILE_TEST_DEBUG",
            ],
            "absent_current_override_keys": [],
            "remaining_profile_override_keys": [],
            "historical_profiles_overridden": False,
        })

    def test_absent_and_empty_current_profiles_are_distinct(self):
        cases = (
            ({}, {}, ["CARGO_PROFILE_DEV_DEBUG", "CARGO_PROFILE_TEST_DEBUG"]),
            ({"CARGO_PROFILE_DEV_DEBUG": ""}, {"CARGO_PROFILE_DEV_DEBUG": ""},
             ["CARGO_PROFILE_TEST_DEBUG"]),
            ({"CARGO_PROFILE_TEST_DEBUG": "0"}, {"CARGO_PROFILE_TEST_DEBUG": "0"},
             ["CARGO_PROFILE_DEV_DEBUG"]),
        )
        for overrides, removed, absent in cases:
            with self.subTest(overrides=overrides):
                base = {"PATH": "/fixture/bin", **overrides}
                original = base.copy()
                environment, observation = validate.ndu_shared_original_environment(base)
                self.assertEqual(environment, {"PATH": "/fixture/bin"})
                self.assertEqual(base, original)
                self.assertEqual(observation, {
                    "removed_current_overrides": removed,
                    "removed_current_override_keys": sorted(removed),
                    "absent_current_override_keys": absent,
                    "remaining_profile_override_keys": [],
                    "historical_profiles_overridden": False,
                })

    def test_other_overrides_still_reach_original_admission(self):
        import ndu_original_dependencies

        for key in (
            "CARGO_PROFILE_RELEASE_DEBUG", "CARGO_PROFILE_DEV_OPT_LEVEL",
            "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS",
            "CARGO_SOURCE_CRATES_IO_REPLACE_WITH", "RUSTC_WRAPPER", "RUSTFLAGS",
        ):
            with self.subTest(key=key):
                base = {
                    "PATH": "/fixture/bin", "CARGO_PROFILE_DEV_DEBUG": "0",
                    "CARGO_PROFILE_TEST_DEBUG": "0", key: "unchanged-override",
                }
                original = base.copy()
                environment, observation = validate.ndu_shared_original_environment(base)
                self.assertEqual(environment, {"PATH": "/fixture/bin", key: "unchanged-override"})
                self.assertEqual(base, original)
                self.assertEqual(observation["remaining_profile_override_keys"],
                                 [key] if key.startswith("CARGO_PROFILE_") else [])
                with self.assertRaises(ValueError) as rejected:
                    ndu_original_dependencies.admit_inherited_environment(environment)
                self.assertEqual(str(rejected.exception),
                                 "inherited compiler/configuration override requires separate admission: " + key)

    def test_both_shared_stages_receive_the_same_separated_environment(self):
        repo, output = Path("/fixture/repo"), Path("/fixture/output")
        bound = {"status": "passed", "result": {"candidate": "fixed"}}
        rust = {"status": "passed", "result": {"path": "/fixture/rustc", "sha256": "rust-sha"}}
        results = {
            "ndu-original-candidate": {"status": "passed", "result": {"sha256": "candidate-sha"}},
            "ndu-original-dependencies": {"status": "passed", "result": {"sha256": "dependency-sha"}},
            "ndu-original-reference": {"status": "passed", "result": {"sha256": "reference-sha"}},
        }

        class RecordingRun:
            def __init__(self):
                self.summary = {}
                self.calls = []

            def stage(self, name, *arguments, **options):
                # Record callbacks without invoking a writer, reader or child process.
                self.calls.append((name, arguments, options))
                return results[name]

        run = RecordingRun()
        base = {
            "PATH": "/fixture/bin", "CARGO_HOME": "/fixture/cargo",
            "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "0",
            "CARGO_PROFILE_RELEASE_DEBUG": "keep-for-original-rejection",
        }
        original = base.copy()
        with patch.object(validate.Path, "home", return_value=Path("/unused-home")):
            reference, arguments = validate.ndu_original_stages(run, repo, output, base, bound, rust)
        self.assertEqual(base, original)
        self.assertEqual([call[0] for call in run.calls], list(results))
        candidate, dependency, reference_call = run.calls
        self.assertEqual(candidate[1], ())
        self.assertEqual(candidate[2]["depends"], (bound, rust))
        self.assertEqual(set(candidate[2]), {"depends", "check"})
        self.assertTrue(callable(candidate[2]["check"]))
        selected = {
            "PATH": "/fixture/bin", "CARGO_HOME": "/fixture/cargo",
            "CARGO_PROFILE_RELEASE_DEBUG": "keep-for-original-rejection",
        }
        self.assertEqual(dependency[2]["env"], selected)
        self.assertIs(dependency[2]["env"], reference_call[2]["env"])
        self.assertIsNot(dependency[2]["env"], base)
        common = [
            "--candidate-identity", output / "reports/ndu-original-candidate.json",
            "--candidate-identity-sha256", "candidate-sha",
        ]
        self.assertEqual(dependency[1], ([
            sys.executable, "-B", repo / "hia/tests/ndu_original_dependencies.py",
            "--rustc", "/fixture/rustc", "--rustc-observation",
            '{"path": "/fixture/rustc", "sha256": "rust-sha"}',
            "--archive-cache", Path("/fixture/cargo/registry/cache/index.crates.io-1949cf8c6b5b557f"),
            *common, "--output", output / "ndu-original-dependencies",
            "--report", output / "reports/ndu-original-dependencies.json",
        ],))
        self.assertEqual(reference_call[1], ([
            sys.executable, "-B", repo / "hia/tests/ndu_original_reference.py",
            "--rustc", "/fixture/rustc",
            "--dependency-report", output / "reports/ndu-original-dependencies.json",
            "--dependency-report-sha256", "dependency-sha", *common,
            "--output", output / "ndu-original-reference",
            "--report", output / "reports/ndu-original-reference.json",
        ],))
        for call, depends, limit in (
            (dependency, (bound, rust, results["ndu-original-candidate"]), 130),
            (reference_call, (bound, rust, results["ndu-original-candidate"],
                              results["ndu-original-dependencies"]), 610),
        ):
            self.assertEqual(set(call[2]), {"cwd", "env", "depends", "wall_seconds", "check"})
            self.assertEqual(call[2]["cwd"], repo)
            self.assertEqual(call[2]["depends"], depends)
            self.assertEqual(call[2]["wall_seconds"], limit)
            self.assertTrue(callable(call[2]["check"]))
        self.assertIs(reference, results["ndu-original-reference"])
        self.assertEqual(arguments, [
            "--original-report", output / "reports/ndu-original-reference.json",
            "--original-report-sha256", "reference-sha", *common,
        ])
        self.assertEqual(run.summary, {"ndu_shared_original_profile_environment": {
            "removed_current_overrides": {
                "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "0",
            },
            "removed_current_override_keys": [
                "CARGO_PROFILE_DEV_DEBUG", "CARGO_PROFILE_TEST_DEBUG",
            ],
            "absent_current_override_keys": [],
            "remaining_profile_override_keys": ["CARGO_PROFILE_RELEASE_DEBUG"],
            "historical_profiles_overridden": False,
        }})


# These additional classes are pure data readers. They never start a compiler,
# original oracle, native library or product consumer.
from test_ndu_original_evidence import NduOriginalEvidenceTests
from test_ndu_abi_report import NduExecutionRecordTests

# Lifecycle unit controls inject fake process and signal APIs.
from test_validation_stage_ownership import StageOwnershipTests


class OriginalSha2CustodyRoutingTests(unittest.TestCase):
    """Orchestration controls; these subprocess fixtures do not execute an oracle."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hia-sha2-input-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_all_required_gates_receive_selected_input_and_obey_admission(self):
        custody = validate.original_sha2_custody
        modules = sorted(custody.REQUIRED_MODULES)
        repo = self.root / "repo"
        scripts = repo / "hia/tests"
        scripts.mkdir(parents=True)
        for module in modules + ["supervisor_restart"]:
            (scripts / f"test_{module}_abi.py").write_text(
                "import json, os, sys\nfrom pathlib import Path\n"
                "report = Path(sys.argv[sys.argv.index('--report') + 1])\n"
                f"value = os.environ.get({custody.ENVIRONMENT!r})\n"
                "report.with_suffix('.selection.json').write_text(json.dumps(value))\n"
                "report.write_text(json.dumps(dict(passed=True, skipped=0, native_calls=1)))\n"
            )
        archive = self.root / "selected-original-archive.tar.gz"
        prepared = self.root / "admitted-input-directory"
        data = {"lock": {"revision": "a" * 40}, "owners": [], "link_owners": [],
                "python_owners": [],
                "domain_abi_modules": modules + ["supervisor_restart"],
                "platform_count": 0, "platform_components": []}
        real_stage = validate.Run.stage

        def stage(run, name, command=None, **options):
            if name == "supervisor_restart-abi" or name.removesuffix("-abi") in custody.REQUIRED_MODULES:
                return real_stage(run, name, command, **options)
            result = {"temporary-directory": {"path": str(self.root)}, "manifest": data,
                      "rustc": {"path": sys.executable},
                      "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
            item = {"name": name, "status": "passed", "result": result}
            run.summary["stages"].append(item)
            return item

        for admitted in (True, False):
            with self.subTest(admitted=admitted):
                seen = []
                output = self.root / ("admitted" if admitted else "rejected")
                output.mkdir()

                def prepare(run, actual_repo, environment, actual_modules, dependencies=(), *, archive=None):
                    seen.append((actual_repo, actual_modules, archive))

                    def admission(_):
                        if not admitted:
                            raise ValueError("orchestration fixture rejected the selected input")
                        return {"input_admitted": True}

                    result = real_stage(run, "original-sha2-dependency-inputs",
                                        depends=dependencies, check=admission)
                    return result, {custody.ENVIRONMENT: str(prepared)}

                with patch.object(validate.Run, "stage", stage), \
                     patch.object(custody, "prepare", prepare), \
                     patch.object(validate, "prepare_runtime_support", return_value={}), \
                     patch.object(validate, "owner_tests"):
                    status = validate.validate(
                        repo, output, self.root / "compiler", None,
                        original_sha2_custody_archive=archive,
                    )
                self.assertEqual(seen, [(repo, modules + ["supervisor_restart"], archive)])
                self.assertEqual(status, 0 if admitted else 1)
                summary = json.loads((output / "summary.json").read_text())
                for module in modules:
                    item = next(row for row in summary["stages"] if row["name"] == module + "-abi")
                    capture = output / "reports" / (module + "-abi.selection.json")
                    if admitted:
                        self.assertEqual(item["status"], "passed")
                        self.assertEqual(json.loads(capture.read_text()), str(prepared))
                    else:
                        self.assertEqual((item["status"], item["dependencies"]),
                                         ("blocked", ["original-sha2-dependency-inputs"]))
                        self.assertFalse(capture.exists())
                independent = output / "reports/supervisor_restart-abi.selection.json"
                self.assertEqual(json.loads(independent.read_text()), os.environ.get(custody.ENVIRONMENT))

    def test_missing_or_empty_original_input_is_failed_and_recorded_without_fallback(self):
        custody = validate.original_sha2_custody
        for label, environment in (("missing", {}), ("empty", {custody.ENVIRONMENT: ""})):
            with self.subTest(label=label):
                output = self.root / label
                output.mkdir()
                run = validate.Run(output)
                with patch.object(custody, "extract") as extract:
                    stage, _ = custody.prepare(run, self.root, environment, ["control_owner_set_digest"])
                self.assertEqual(stage["status"], "failed")
                extract.assert_not_called()
                report = json.loads((output / "reports/original-sha2-custody.json").read_text())
                self.assertFalse(report["passed"])
                self.assertFalse(report["original_execution_transferred"])
                self.assertFalse((output / "original-sha2-custody").exists())

    def test_conflicting_original_directory_and_archive_are_rejected_before_reading(self):
        custody = validate.original_sha2_custody
        output = self.root / "conflict"
        output.mkdir()
        run = validate.Run(output)
        with patch.object(custody, "inventory") as inventory, patch.object(custody, "extract") as extract:
            stage, _ = custody.prepare(
                run, self.root, {custody.ENVIRONMENT: str(self.root / "explicit-directory")},
                ["control_journal_anchor"], archive=self.root / "explicit-archive.tar.gz",
            )
        self.assertEqual(stage["status"], "failed")
        inventory.assert_not_called()
        extract.assert_not_called()
        self.assertFalse((output / "original-sha2-custody").exists())



if __name__ == "__main__":
    unittest.main()
