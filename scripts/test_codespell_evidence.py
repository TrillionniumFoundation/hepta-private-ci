"""Exercise exact evidence matching without using any repository evidence bytes."""

import hashlib
import json
from collections import Counter
from pathlib import Path
import subprocess
import tempfile
import unittest

import check_codespell_evidence as gate


class EvidenceCheckTests(unittest.TestCase):
    def setUp(self):
        self.word = "t" + "eh"
        self.suggestion = "the"
        self.finding = ("sample.txt", 1, self.word, self.suggestion)
        self.expected = Counter(
            {
                (
                    "sample.txt",
                    1,
                    gate.diagnostic_digest(self.word, self.suggestion),
                ): 1
            }
        )
        self.output = f"./sample.txt:1: {self.word} ==> {self.suggestion}\n"

    def test_reviewed_ledger_exact_digest_and_size(self):
        data = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        files, expected, warnings = gate.load_ledger(data, gate.LEDGER_DIGEST)
        self.assertEqual(len(files), 63)
        self.assertEqual(len(warnings), 15)
        self.assertEqual(sum(expected.values()), 174)

    def test_publisher_readme_exception_has_exact_single_scope(self):
        data = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        files, expected, _ = gate.load_ledger(data, gate.LEDGER_DIGEST)
        path = (
            "research/ndu_portfolio_continuation_20261229/natural_inputs/"
            "speech_reconstruction/UPSTREAM_README.md"
        )
        self.assertEqual(files[path], "789c61b8f0a142c6522d0e791a9fd11e906856c4")
        finding = (path, 85, "with" + "ing", "within")
        single = Counter({key: count for key, count in expected.items() if key[0] == path})
        self.assertEqual(sum(single.values()), 1)
        gate.verify_findings([finding], single)
        for altered in ([], [finding, finding], [(path, 86, finding[2], finding[3])]):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                gate.verify_findings(altered, single)

    def test_modified_ledger_fails(self):
        data = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        with self.assertRaises(ValueError):
            gate.load_ledger(data + b" ", gate.LEDGER_DIGEST)

    def test_wrong_review_state_fails_even_with_matching_digest(self):
        data = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        for state in (None, "proposal", "owner-approved"):
            value = json.loads(data)
            value["review_state"] = state
            altered = json.dumps(value).encode()
            with self.subTest(state=state), self.assertRaises(ValueError):
                gate.load_ledger(altered, hashlib.sha256(altered).hexdigest())

    def test_changed_scope_fails_even_with_matching_digest(self):
        data = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        for field in ("entries", "existing_encoding_warnings"):
            for change in ("additional", "missing"):
                value = json.loads(data)
                if change == "missing":
                    value[field].pop()
                else:
                    extra = dict(value[field][-1])
                    extra["path"] = "additional.txt"
                    value[field].append(extra)
                altered = json.dumps(value).encode()
                with (
                    self.subTest(field=field, change=change),
                    self.assertRaises(ValueError),
                ):
                    gate.load_ledger(altered, hashlib.sha256(altered).hexdigest())
        for change in ("additional", "missing"):
            value = json.loads(data)
            entry = next(row for row in value["entries"] if len(row["diagnostics"]) > 1)
            if change == "missing":
                entry["diagnostics"].pop()
            else:
                entry["diagnostics"][0]["count"] += 1
            altered = json.dumps(value).encode()
            with self.subTest(diagnostics=change), self.assertRaises(ValueError):
                gate.load_ledger(altered, hashlib.sha256(altered).hexdigest())

    def test_exact_scanner_diagnostic(self):
        findings = gate.parse_output(self.output, "1\n", 65)
        self.assertEqual(findings, [self.finding])
        gate.verify_findings(findings, self.expected)

    def test_exact_existing_encoding_fallback_and_count(self):
        warning = (
            'WARNING: Cannot decode file using encoding "utf-8": ./sample.bin\n'
            'WARNING: Trying next encoding "iso-8859-1"\n'
        )
        expected_warnings = Counter({"sample.bin": 1})
        findings = gate.parse_output(
            self.output, warning + "1\n", 65, expected_warnings
        )
        gate.verify_findings(findings, self.expected)
        for altered in (
            "1\n",
            warning.replace("sample.bin", "other.bin") + "1\n",
            warning + warning + "1\n",
            warning.replace("iso-8859-1", "utf-16") + "1\n",
            "WARNING: Binary file: ./sample.bin\n1\n",
        ):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                gate.parse_output(self.output, altered, 65, expected_warnings)

    def test_extra_same_diagnostic_fails(self):
        with self.assertRaises(ValueError):
            gate.verify_findings([self.finding, self.finding], self.expected)

    def test_other_path_line_word_or_suggestion_fails(self):
        for index, value in enumerate(("other.txt", 2, "wrong", "correct")):
            changed = list(self.finding)
            changed[index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                gate.verify_findings([tuple(changed)], self.expected)

    def test_scanner_suggestion_with_apostrophe_is_not_truncated(self):
        token = "i" + "st"
        suggestion = "is, it, " + "i" + "ts, it" + "'s, sit, list"
        truncated = suggestion.split("'")[0]
        output = f"./sample.txt:1: {token} ==> {suggestion}\n"
        finding = ("sample.txt", 1, token, suggestion)
        expected = Counter(
            {("sample.txt", 1, gate.diagnostic_digest(token, suggestion)): 1}
        )
        findings = gate.parse_output(output, "1\n", 65)
        self.assertEqual(findings, [finding])
        gate.verify_findings(findings, expected)
        with self.assertRaises(ValueError):
            gate.verify_findings([("sample.txt", 1, token, truncated)], expected)

    def test_missing_reviewed_diagnostic_fails(self):
        with self.assertRaises(ValueError):
            gate.verify_findings([], self.expected)

    def test_malformed_incomplete_or_abnormal_scanner_fails(self):
        cases = [
            ("unexpected output\n", "1\n", 65),
            (self.output, "2\n", 65),
            (self.output, "", 65),
            (self.output, "1\n", 1),
            (self.output, "ERROR: unreadable file\n1\n", 65),
            (self.output, "1\n", 0),
        ]
        for output, error, code in cases:
            with self.subTest(code=code, error=error), self.assertRaises(ValueError):
                gate.parse_output(output, error, code)

    def test_invalid_paths_fail(self):
        for path in ("/outside", "../outside", "a/../b", "a\\b", "./a"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                gate.canonical_path(path)

    def test_file_identity_is_bound_to_index_and_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            source = root / "sample.txt"
            source.write_text("ordinary fixture\n")
            subprocess.run(["git", "add", "--", "sample.txt"], cwd=root, check=True)
            expected = gate.actual_blob(root, "sample.txt")
            gate.verify_files(root, {"sample.txt": expected})
            source.write_text("changed fixture\n")
            with self.assertRaises(ValueError):
                gate.verify_files(root, {"sample.txt": expected})
            subprocess.run(["git", "add", "--", "sample.txt"], cwd=root, check=True)
            with self.assertRaises(ValueError):
                gate.verify_files(root, {"sample.txt": expected})
            source.unlink()
            with self.assertRaises((OSError, ValueError)):
                gate.verify_files(root, {"sample.txt": expected})
            source.symlink_to(root / "target.txt")
            with self.assertRaises((OSError, ValueError)):
                gate.verify_files(root, {"sample.txt": expected})


if __name__ == "__main__":
    unittest.main()
