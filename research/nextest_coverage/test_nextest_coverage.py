"""Positive, in-memory nextest-format examples. These are not hosted CI output."""

import io
from types import SimpleNamespace
import unittest

if __package__:
    from . import nextest_coverage as n
else:
    import nextest_coverage as n


class MemoryFiles(dict):
    def __truediv__(self, name):
        return SimpleNamespace(
            is_file=lambda: name in self,
            read_bytes=lambda: self[name],
            stat=lambda: SimpleNamespace(st_size=len(self[name])),
            open=lambda mode: io.BytesIO(self[name]),
        )


def sample():
    """Two same-named cases across binaries, plus an ignored and a skipped suite."""
    files = MemoryFiles()
    files["unit.tar.zst"] = b"synthetic pin example, not an executable archive"
    archive = n.digest(files["unit.tar.zst"])
    flags = ["-E", "not binary(removed)"]
    identity = dict(
        archive_sha256=archive,
        archive_size=len(files["unit.tar.zst"]),
        partitions=2,
        profile="default",
        filters=flags,
        mode="synthetic-unit",
        producer=["cargo", "nextest", "archive", "--archive-file", "unit.tar.zst"],
    )
    context = n.digest(n.canonical(identity))
    events = []

    def record(name, payload, kind="list", extra=(), part=None):
        command = [
            "cargo",
            "nextest",
            kind,
            "--profile",
            "default",
            "--archive-file",
            "unit.tar.zst",
        ]
        if kind == "list":
            command += ["--message-format", "json"]
        command.extend(extra)
        if part:
            command.extend(["--partition", part])
        data = n.canonical(payload) if kind == "list" else payload.encode()
        files[name] = data
        events.append(
            dict(
                name=name,
                exit=0,
                argv=command,
                partition=part,
                archive_sha256=archive,
                context_sha256=context,
                sha256=n.digest(data),
            )
        )

    binaries = {
        k: {
            "binary-id": k,
            "binary-name": k,
            "package-id": "test#fixture",
            "kind": "test",
            "build-platform": "target",
        }
        for k in ("a", "b", "removed")
    }
    record(
        "binaries.json",
        {"rust-binaries": binaries},
        extra=["--list-type", "binaries-only"],
    )

    def listing(full=False, lane=None):
        suites = {}
        for binary, info in binaries.items():
            hidden = binary == "removed" and not full
            cases = {}
            if not hidden:
                for case in ["same", "opt"] if binary == "a" else ["same"]:
                    match = {"status": "matches"}
                    if not full and case == "opt":
                        match = {"status": "mismatch", "reason": "ignored"}
                    elif lane and lane != binary:
                        match = {"status": "mismatch", "reason": "partition"}
                    cases[case] = {"ignored": case == "opt", "filter-match": match}
            suites[binary] = dict(
                info, status="skipped" if hidden else "listed", testcases=cases
            )
        return {"rust-suites": suites, "test-count": 4 if full else 3}

    record(
        "all.json",
        listing(True),
        extra=["--ignore-default-filter", "--run-ignored", "all"],
    )
    record("selected.json", listing(), extra=flags)
    for i, binary in enumerate(("a", "b"), 1):
        bucket = f"hash:{i}/2"
        record(f"plan-{i}.json", listing(lane=binary), extra=flags, part=bucket)
        history = "<flakyFailure/>" if i == 1 else ""
        report = (
            f'<testsuites tests="1"><testsuite name="{binary}" tests="1">'
            f'<testcase name="same" classname="{binary}">{history}</testcase>'
            "</testsuite></testsuites>"
        )
        record(f"result-{i}.xml", report, "run", ["--no-fail-fast", *flags], bucket)
    files["capture.json"] = n.canonical(
        dict(schema=1, identity=identity, events=events)
    )
    return files, (archive, context, n.digest(files["capture.json"]))


class Reconciliation(unittest.TestCase):
    def test_same_name_in_two_binaries_and_recovered_retry(self):
        files, pins = sample()
        result = n.coverage(files, *pins, files / "unit.tar.zst")
        self.assertTrue(result["archive_bytes_checked"])
        self.assertEqual(result["catalog"], 4)
        self.assertEqual(result["excluded"], {"ignored": 1, "suite:skipped": 1})
        self.assertEqual(result["selected"], 2)
        self.assertEqual(result["states"], {"pass": 2})
        self.assertEqual(result["extra_attempts"], 1)
        self.assertTrue(result["partition_exact"] and result["all_selected_passed"])

    def test_receipts_without_archive_report_their_scope(self):
        files, pins = sample()
        result = n.coverage(files, *pins)
        self.assertFalse(result["archive_bytes_checked"])
        self.assertTrue(result["execution_coverage_complete"])

    def test_partial_upload_keeps_the_original_denominator(self):
        files, pins = sample()
        del files["result-2.xml"]
        result = n.coverage(files, *pins)
        self.assertEqual(result["selected"], 2)
        self.assertEqual(result["missing_reports"], ["hash:2/2"])
        self.assertEqual(result["missing_terminals"], 1)
        self.assertEqual(result["states"], {"pass": 1})
        self.assertTrue(result["partition_exact"])
        self.assertFalse(result["execution_coverage_complete"])
        self.assertFalse(result["all_selected_passed"])

    def test_explicit_skip_stays_separate(self):
        xml = (
            '<testsuites tests="1"><testsuite name="a">'
            '<testcase name="same"><skipped/></testcase></testsuite></testsuites>'
        )
        self.assertEqual(n.terminals(xml), {("a", "same"): ("skipped", 0)})

    def test_partial_summary_does_not_infer_coverage(self):
        report = n.partial_report(10, 1, 7, 1)
        self.assertEqual(report["unconfirmed_by_pass"], 3)
        self.assertIsNone(report["execution_coverage_complete"])
        self.assertIsNone(report["partition_exact"])
        self.assertIsNone(report["all_selected_passed"])


if __name__ == "__main__":
    unittest.main()
