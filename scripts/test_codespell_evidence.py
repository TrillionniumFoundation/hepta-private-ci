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
        self.assertEqual(len(files), 92)
        self.assertEqual(len(warnings), 16)
        self.assertEqual(sum(expected.values()), 220)

    def test_retired_diagnostics_do_not_authorize_live_scanner_output(self):
        data = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        ledger = json.loads(data)
        files, expected, _ = gate.load_ledger(data, gate.LEDGER_DIGEST)
        for entry in ledger["retired_entries"]:
            self.assertNotIn(entry["path"], files)
            for item in entry["diagnostics"]:
                self.assertNotIn(
                    (entry["path"], item["line"], item["diagnostic_sha256"]), expected
                )

    def test_binary_diagnostic_and_fallback_require_the_same_file_bytes(self):
        data = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        ledger = json.loads(data)
        diagnostic_paths = {entry["path"] for entry in ledger["entries"]}
        warning = next(
            entry
            for entry in ledger["existing_encoding_warnings"]
            if entry["path"] in diagnostic_paths
        )
        files, _, warnings = gate.load_ledger(data, gate.LEDGER_DIGEST)
        self.assertEqual(files[warning["path"]], warning["blob"])
        self.assertEqual(warnings[warning["path"]], 1)
        warning["blob"] = "0" * 40
        altered = json.dumps(ledger).encode()
        with self.assertRaisesRegex(ValueError, "invalid existing scanner warning"):
            gate.load_ledger(altered, hashlib.sha256(altered).hexdigest())

    def test_duplicate_encoding_warning_is_rejected_before_count_validation(self):
        data = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        ledger = json.loads(data)
        ledger["existing_encoding_warnings"][1] = dict(
            ledger["existing_encoding_warnings"][0]
        )
        altered = json.dumps(ledger).encode()
        with self.assertRaisesRegex(ValueError, "invalid existing scanner warning"):
            gate.load_ledger(altered, hashlib.sha256(altered).hexdigest())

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


class FrozenAddendumTests(unittest.TestCase):
    def data(self):
        return Path(__file__).with_name(Path(gate.ADDENDUM_PATH).name).read_bytes()

    def load(self, value):
        data = json.dumps(value).encode()
        return gate.load_frozen_addendum(data, hashlib.sha256(data).hexdigest())

    def fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        value = json.loads(self.data())

        def write(path, data):
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            return gate.actual_blob(root, path)

        for i, entry in enumerate(value["entries"]):
            data = f"ordinary fixture {i}\n".encode()
            entry.update(
                blob=write(entry["path"], data),
                bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
            )
        freeze = {
            "schema": "hepta.continuous-ndu-portfolio-reviewed-freeze.v2",
            "files": [
                {
                    "path": row["path"].removeprefix(gate.FROZEN_PREFIX + "/"),
                    "bytes": row["bytes"],
                    "sha256": row["sha256"],
                }
                for row in value["entries"]
            ],
        }
        raw = json.dumps(freeze).encode()
        binding = value["bindings"]["source_freeze"]
        binding["blob"] = write(binding["path"], raw)
        manifest = {
            "schema": "hepta.publication-manifest.v1",
            "canonical_prefix": gate.FROZEN_PREFIX,
            "frozen_source": {
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "git_blob_sha1": binding["blob"],
            },
            "files": [
                {
                    "relative_path": row["path"],
                    "bytes": row["bytes"],
                    "sha256": row["sha256"],
                    "git_blob_sha1": row["blob"],
                }
                for row in value["entries"]
            ],
        }
        binding = value["bindings"]["publication_manifest"]
        binding["blob"] = write(binding["path"], json.dumps(manifest).encode())
        return root, value, write

    def test_addendum_keeps_original_ledger_separate(self):
        value, files, expected = gate.load_frozen_addendum(
            self.data(), gate.ADDENDUM_DIGEST
        )
        self.assertEqual(len(files), 5)
        self.assertEqual(sum(expected.values()), 4)
        self.assertEqual(len(value["entries"]), 3)
        old = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        original_files, original_expected, _ = gate.load_ledger(old, gate.LEDGER_DIGEST)
        self.assertEqual(sum(original_expected.values()), 220)
        self.assertFalse(files.keys() & original_files.keys())

    def test_entry_and_binding_edits_fail_the_sealed_digest(self):
        for field in ("blob", "bytes", "sha256", "diagnostics"):
            value = json.loads(self.data())
            value["entries"][0][field] = None
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "addendum changed"),
            ):
                gate.load_frozen_addendum(
                    json.dumps(value).encode(), gate.ADDENDUM_DIGEST
                )
        value = json.loads(self.data())
        value["bindings"]["source_freeze"]["blob"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "addendum changed"):
            gate.load_frozen_addendum(json.dumps(value).encode(), gate.ADDENDUM_DIGEST)

    def test_scope_count_source_pin_and_missing_binding_are_rejected(self):
        for change in (
            "missing file",
            "additional file",
            "count",
            "missing diagnostic",
            "source",
            "binding",
        ):
            value = json.loads(self.data())
            if change == "missing file":
                value["entries"].pop()
            elif change == "additional file":
                value["entries"].append(dict(value["entries"][0], path="other.txt"))
            elif change == "count":
                value["entries"][0]["diagnostics"][0]["count"] = 2
            elif change == "missing diagnostic":
                next(row for row in value["entries"] if len(row["diagnostics"]) == 2)[
                    "diagnostics"
                ].pop()
            elif change == "source":
                value["source_commit"] = "0" * 40
            else:
                value["bindings"].pop("source_freeze")
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load(value)

    def test_all_five_real_git_files_are_bound_to_index_and_working_bytes(self):
        root, value, write = self.fixture()
        _, files, _ = self.load(value)
        gate.verify_files(root, files)
        gate.verify_frozen_bindings(root, value)
        for path in files:
            target = root / path
            original = target.read_bytes()
            target.write_bytes(original + b" ")
            with self.subTest(path=path, staged=False), self.assertRaises(ValueError):
                gate.verify_files(root, files)
            write(path, original + b" ")
            with self.subTest(path=path, staged=True), self.assertRaises(ValueError):
                gate.verify_files(root, files)
            write(path, original)
        gate.verify_files(root, files)
        gate.verify_frozen_bindings(root, value)

    def test_mismatched_provenance_is_rejected_even_with_updated_git_pins(self):
        for change in ("source row", "publication row", "freeze link"):
            root, value, write = self.fixture()
            binding = value["bindings"]["publication_manifest"]
            manifest = json.loads((root / binding["path"]).read_bytes())
            if change == "source row":
                freeze_binding = value["bindings"]["source_freeze"]
                freeze = json.loads((root / freeze_binding["path"]).read_bytes())
                freeze["files"][0]["sha256"] = "0" * 64
                raw = json.dumps(freeze).encode()
                freeze_binding["blob"] = write(freeze_binding["path"], raw)
                manifest["frozen_source"].update(
                    bytes=len(raw),
                    sha256=hashlib.sha256(raw).hexdigest(),
                    git_blob_sha1=freeze_binding["blob"],
                )
            elif change == "publication row":
                manifest["files"][0]["git_blob_sha1"] = "0" * 40
            else:
                manifest["frozen_source"]["bytes"] += 1
            binding["blob"] = write(binding["path"], json.dumps(manifest).encode())
            _, files, _ = self.load(value)
            gate.verify_files(root, files)
            with self.subTest(change=change), self.assertRaises(ValueError):
                gate.verify_frozen_bindings(root, value)

    def test_each_partition_rejects_new_missing_changed_and_duplicate_diagnostics(self):
        word, suggestion = "t" + "eh", "the"
        original = ("original.txt", 1, word, suggestion)
        findings = [original]
        value = json.loads(self.data())
        for entry in value["entries"]:
            for item in entry["diagnostics"]:
                item["diagnostic_sha256"] = gate.diagnostic_digest(word, suggestion)
                findings.append((entry["path"], item["line"], word, suggestion))
        _, _, frozen_expected = self.load(value)
        expected = Counter(
            {("original.txt", 1, gate.diagnostic_digest(word, suggestion)): 1}
        )
        gate.verify_reviewed_findings(findings, expected, frozen_expected)
        for rows in (
            findings[1:],
            findings[:-1],
            findings + [findings[0]],
            findings + [findings[-1]],
            findings + [("new.txt", 1, word, suggestion)],
            findings[:-1] + [(*findings[-1][:2], "wrong", "correct")],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                gate.verify_reviewed_findings(rows, expected, frozen_expected)


class CurrentScanReviewTests(unittest.TestCase):
    def data(self):
        return (
            Path(__file__).with_name("codespell_current_scan_review.json").read_bytes()
        )

    def load_changed(self, value):
        data = json.dumps(value).encode()
        return gate.load_current_review(data, hashlib.sha256(data).hexdigest())

    def test_current_scan_binds_every_configuration_input(self):
        files, expected, warnings = gate.load_current_review(
            self.data(), gate.CURRENT_REVIEW_DIGEST
        )
        self.assertEqual(len({path for path, _, _ in expected}), 29)
        self.assertEqual(sum(expected.values()), 130)
        self.assertEqual(sum(warnings.values()), 3)
        for path in (".codespellrc", ".codespellignore", ".codespell-exclude-lines"):
            self.assertIn(path, files)

    def test_original_scanner_inputs_retain_exact_git_blob_identities(self):
        root = Path(__file__).resolve().parents[1]
        for path, expected in (
            (gate.REVIEWED_CONFIG_PATH, gate.CONFIG_BLOB),
            (gate.REVIEWED_IGNORE_PATH, gate.IGNORE_BLOB),
        ):
            data = (root / path).read_bytes()
            blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
            with self.subTest(path=path):
                self.assertEqual(blob, expected)

    def test_changed_review_bytes_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "current scan review changed"):
            gate.load_current_review(self.data() + b" ", gate.CURRENT_REVIEW_DIGEST)

    def test_missing_configuration_and_wrong_review_identity_are_rejected(self):
        for change in ("exclusions", "state", "scanner"):
            value = json.loads(self.data())
            if change == "exclusions":
                del value["configuration"][".codespell-exclude-lines"]
            elif change == "state":
                value["review_state"] = "proposal"
            else:
                value["scanner_version"] = "0.0.0"
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_changed_diagnostic_scope_is_rejected_even_with_a_new_digest(self):
        for change in ("missing file", "missing finding", "extra finding", "duplicate"):
            value = json.loads(self.data())
            if change == "missing file":
                value["entries"].pop()
            elif change == "missing finding":
                value["entries"][0]["diagnostics"].pop()
            elif change == "extra finding":
                value["entries"][0]["diagnostics"][0]["count"] += 1
            else:
                value["entries"][1] = dict(value["entries"][0])
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_invalid_and_duplicate_diagnostic_coordinates_are_rejected(self):
        for change in ("path", "line", "count", "digest", "duplicate"):
            value = json.loads(self.data())
            entry = value["entries"][0]
            if change == "path":
                entry["path"] = "../outside.txt"
            elif change == "duplicate":
                entry["diagnostics"].append(dict(entry["diagnostics"][0]))
            else:
                key = "diagnostic_sha256" if change == "digest" else change
                entry["diagnostics"][0][key] = "invalid" if change == "digest" else True
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_binary_warnings_require_exact_matching_identity_and_count(self):
        for change in ("bytes", "count", "duplicate", "missing"):
            value = json.loads(self.data())
            warnings = value["existing_encoding_warnings"]
            if change == "missing":
                warnings.pop()
            elif change == "duplicate":
                warnings[1] = dict(warnings[0])
            elif change == "count":
                warnings[0]["count"] = 2
            else:
                paths = {entry["path"] for entry in value["entries"]}
                warning = next(entry for entry in warnings if entry["path"] in paths)
                warning["blob"] = "0" * 40
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)


class C35ScanReviewTests(unittest.TestCase):
    def data(self):
        return Path(__file__).with_name("codespell_c35_scan_review.json").read_bytes()

    def load_changed(self, value):
        data = json.dumps(value).encode()
        return gate.load_c35_review(data, hashlib.sha256(data).hexdigest())

    def test_c35_review_is_separate_from_the_unchanged_original_scope(self):
        original = gate.load_current_review(
            Path(__file__).with_name("codespell_current_scan_review.json").read_bytes(),
            gate.CURRENT_REVIEW_DIGEST,
        )
        added = gate.load_c35_review(self.data(), gate.C35_REVIEW_DIGEST)
        self.assertEqual(len({path for path, _, _ in original[1]}), 29)
        self.assertEqual(sum(original[1].values()), 130)
        self.assertEqual(sum(original[2].values()), 3)
        self.assertEqual(len({path for path, _, _ in added[1]}), 115)
        self.assertEqual(sum(added[1].values()), 428)
        self.assertEqual(sum(added[2].values()), 13)
        combined = gate.combine_current_reviews(original, added)
        self.assertEqual(sum(combined[1].values()), 558)
        self.assertEqual(sum(combined[2].values()), 16)
        self.assertEqual(sum(original[1].values()), 130)
        self.assertEqual(sum(added[1].values()), 428)

    def test_c35_digest_source_and_configuration_are_required(self):
        with self.assertRaisesRegex(ValueError, "C35 scan review changed"):
            gate.load_c35_review(self.data() + b" ", gate.C35_REVIEW_DIGEST)
        for change in ("source", "state", "scanner", "configuration"):
            value = json.loads(self.data())
            if change == "source":
                value["source_commit"] = "0" * 40
            elif change == "state":
                value["review_state"] = "proposal"
            elif change == "scanner":
                value["scanner_version"] = "0.0.0"
            else:
                del value["configuration"][".codespell-exclude-lines"]
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_c35_diagnostic_scope_rejects_missing_extra_and_duplicate_findings(self):
        for change in ("missing file", "missing finding", "extra finding", "duplicate"):
            value = json.loads(self.data())
            if change == "missing file":
                value["entries"].pop()
            elif change == "missing finding":
                value["entries"][0]["diagnostics"].pop()
            elif change == "extra finding":
                value["entries"][0]["diagnostics"][0]["count"] += 1
            else:
                value["entries"][1] = dict(value["entries"][0])
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_c35_diagnostic_coordinates_and_review_basis_are_checked(self):
        for change in ("path", "line", "count", "digest", "duplicate", "basis"):
            value = json.loads(self.data())
            entry = value["entries"][0]
            if change == "path":
                entry["path"] = "../outside.txt"
            elif change == "duplicate":
                entry["diagnostics"].append(dict(entry["diagnostics"][0]))
            elif change == "basis":
                entry["review_basis"] = "ignore all"
            else:
                key = "diagnostic_sha256" if change == "digest" else change
                entry["diagnostics"][0][key] = "invalid" if change == "digest" else True
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_c35_encoding_warnings_remain_exact_and_source_bound(self):
        for change in ("bytes", "count", "duplicate", "missing", "encoding"):
            value = json.loads(self.data())
            warnings = value["existing_encoding_warnings"]
            if change == "missing":
                warnings.pop()
            elif change == "duplicate":
                warnings[1] = dict(warnings[0])
            elif change == "count":
                warnings[0]["count"] = 2
            elif change == "encoding":
                warnings[0]["to_encoding"] = "utf-16"
            else:
                paths = {entry["path"] for entry in value["entries"]}
                warning = next(entry for entry in warnings if entry["path"] in paths)
                warning["blob"] = "0" * 40
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_reviews_cannot_overlap_or_disagree_about_configuration(self):
        for change in ("source", "configuration", "diagnostic", "warning"):
            original = gate.load_current_review(
                Path(__file__)
                .with_name("codespell_current_scan_review.json")
                .read_bytes(),
                gate.CURRENT_REVIEW_DIGEST,
            )
            files, expected, warnings = gate.load_c35_review(
                self.data(), gate.C35_REVIEW_DIGEST
            )
            if change == "source":
                path = next(p for p in original[0] if not p.startswith(".codespell"))
                files[path] = original[0][path]
            elif change == "configuration":
                files[".codespellrc"] = "0" * 40
            elif change == "diagnostic":
                key = next(iter(original[1]))
                expected[key] = 1
            else:
                path = next(iter(original[2]))
                warnings[path] = 1
            with self.subTest(change=change), self.assertRaises(ValueError):
                gate.combine_current_reviews(original, (files, expected, warnings))


if __name__ == "__main__":
    unittest.main()
