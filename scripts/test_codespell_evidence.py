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

    def test_publisher_readme_exception_has_exact_single_scope(self):
        data = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        files, expected, _ = gate.load_ledger(data, gate.LEDGER_DIGEST)
        path = (
            "research/ndu_portfolio_continuation_20261229/natural_inputs/"
            "speech_reconstruction/UPSTREAM_README.md"
        )
        self.assertEqual(files[path], "789c61b8f0a142c6522d0e791a9fd11e906856c4")
        finding = (path, 85, "with" + "ing", "within")
        single = Counter(
            {key: count for key, count in expected.items() if key[0] == path}
        )
        self.assertEqual(sum(single.values()), 1)
        gate.verify_findings([finding], single)
        for altered in ([], [finding, finding], [(path, 86, finding[2], finding[3])]):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                gate.verify_findings(altered, single)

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
        self.assertEqual(len({path for path, _, _ in expected}), 31)
        self.assertEqual(sum(expected.values()), 132)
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


class CurrentScanSupplementTests(unittest.TestCase):
    def data(self):
        return (
            Path(__file__)
            .with_name(Path(gate.CURRENT_SUPPLEMENT_PATH).name)
            .read_bytes()
        )

    def base(self):
        data = (
            Path(__file__).with_name(Path(gate.CURRENT_REVIEW_PATH).name).read_bytes()
        )
        return gate.load_current_review(data, gate.CURRENT_REVIEW_DIGEST)

    def load_changed(self, value):
        data = json.dumps(value).encode()
        return gate.load_current_supplement(data, hashlib.sha256(data).hexdigest())

    def test_separate_scopes_and_shared_configuration_remain_exact(self):
        base = self.base()
        supplement = gate.load_current_supplement(
            self.data(), gate.CURRENT_SUPPLEMENT_DIGEST
        )
        self.assertEqual(sum(base[1].values()), 132)
        self.assertEqual(sum(base[2].values()), 3)
        self.assertEqual(len({path for path, _, _ in supplement[1]}), 126)
        self.assertEqual(sum(supplement[1].values()), 538)
        self.assertEqual(sum(supplement[2].values()), 13)
        files, expected, warnings = gate.combine_current_reviews(base, supplement)
        self.assertEqual(len({path for path, _, _ in expected}), 157)
        self.assertEqual(sum(expected.values()), 670)
        self.assertEqual(sum(warnings.values()), 16)
        self.assertEqual(len(files), 173)
        for path in gate.CURRENT_CONFIG_PATHS:
            self.assertEqual(files[path], base[0][path])
            self.assertEqual(files[path], supplement[0][path])

    def test_changed_supplement_bytes_fail_the_sealed_digest(self):
        with self.assertRaisesRegex(ValueError, "current scan supplement changed"):
            gate.load_current_supplement(
                self.data() + b" ", gate.CURRENT_SUPPLEMENT_DIGEST
            )

    def test_source_base_review_scanner_and_review_reasons_are_required(self):
        for change in ("source", "base", "state", "scanner", "note", "basis", "config"):
            value = json.loads(self.data())
            if change == "source":
                value["source_commit"] = "0" * 40
            elif change == "base":
                value["base_review_sha256"] = "0" * 64
            elif change == "state":
                value["review_state"] = "proposal"
            elif change == "scanner":
                value["scanner_version"] = "0.0.0"
            elif change == "note":
                value["entries"][0]["review_note"] = " "
            elif change == "basis":
                value["entries"][0]["review_basis"] = "ignore all future findings"
            else:
                del value["configuration"][".codespell-exclude-lines"]
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_new_file_diagnostic_and_warning_scopes_are_not_extensible(self):
        for change in (
            "missing file",
            "extra file",
            "missing finding",
            "extra finding",
            "duplicate finding",
            "missing warning",
            "extra warning",
        ):
            value = json.loads(self.data())
            if change == "missing file":
                value["entries"].pop()
            elif change == "extra file":
                value["entries"].append(
                    dict(value["entries"][0], path="additional.txt")
                )
            elif change == "missing finding":
                next(row for row in value["entries"] if len(row["diagnostics"]) > 1)[
                    "diagnostics"
                ].pop()
            elif change == "extra finding":
                value["entries"][0]["diagnostics"][0]["count"] += 1
            elif change == "duplicate finding":
                value["entries"][0]["diagnostics"].append(
                    dict(value["entries"][0]["diagnostics"][0])
                )
            elif change == "missing warning":
                value["existing_encoding_warnings"].pop()
            else:
                value["existing_encoding_warnings"].append(
                    dict(value["existing_encoding_warnings"][0], path="additional.bin")
                )
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_overlap_and_different_configuration_cannot_widen_the_base_review(self):
        base = self.base()
        for change in ("file", "warning", "config"):
            value = json.loads(self.data())
            if change == "file":
                value["entries"][0]["path"] = next(iter(base[1]))[0]
            elif change == "warning":
                value["existing_encoding_warnings"][-1]["path"] = next(iter(base[2]))
            else:
                value["configuration"][".codespellignore"] = "0" * 40
            supplement = self.load_changed(value)
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(ValueError, "overlap or use different"),
            ):
                gate.combine_current_reviews(base, supplement)

    def test_binary_diagnostics_and_warning_only_files_require_exact_identity(self):
        for change in (
            "binary identity",
            "warning count",
            "duplicate warning",
            "line",
            "count",
            "digest",
        ):
            value = json.loads(self.data())
            warnings = value["existing_encoding_warnings"]
            if change == "binary identity":
                diagnostic_paths = {row["path"] for row in value["entries"]}
                next(row for row in warnings if row["path"] in diagnostic_paths)[
                    "blob"
                ] = "0" * 40
            elif change == "warning count":
                warnings[-1]["count"] = 2
            elif change == "duplicate warning":
                warnings[-1] = dict(warnings[-2])
            else:
                key = "diagnostic_sha256" if change == "digest" else change
                value["entries"][0]["diagnostics"][0][key] = (
                    "invalid" if change == "digest" else True
                )
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_reviewed_context_does_not_authorize_other_coordinates_or_extra_copies(
        self,
    ):
        _, expected, _ = gate.load_current_supplement(
            self.data(), gate.CURRENT_SUPPLEMENT_DIGEST
        )
        findings = [
            (
                "research/cell_system_review_20261231/pred_continuous_prior/gaussian_node_r0/F64_ROUNDOFF_THEORY_R1_ZH.md",
                171,
                "B" + "U",
                "BY, BE, BUT, BUG, BUN, BUD, BUY, BUM",
            ),
            (
                "tools/hcsn/phase_type_stem_20270101/BENCHMARK_PROTOCOL.md",
                56,
                "re" + "tuned",
                "returned",
            ),
            *[
                (
                    "tools/hcsn/exact_integer_projection_20261231/qualify.py",
                    line,
                    "o" + "t",
                    "to, of, or, not, it",
                )
                for line in (74, 75)
            ],
        ]
        paths = {row[0] for row in findings}
        selected = Counter(
            {key: count for key, count in expected.items() if key[0] in paths}
        )
        gate.verify_findings(findings, selected)
        for changed in (
            findings[:-1],
            findings + [findings[0]],
            findings[:-1] + [(findings[-1][0], 76, *findings[-1][2:])],
            findings[:-1] + [("other.py", *findings[-1][1:])],
            findings[:-1] + [(*findings[-1][:2], "wrong", "correct")],
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                gate.verify_findings(changed, selected)


class CurrentIntegrationReviewTests(unittest.TestCase):
    def data(self):
        return (
            Path(__file__)
            .with_name("codespell_integration_scan_review.json")
            .read_bytes()
        )

    def load_changed(self, value):
        raw = json.dumps(value).encode()
        return gate.load_integration_review(raw, hashlib.sha256(raw).hexdigest())

    def earlier(self):
        root = Path(__file__).parent
        base = gate.load_current_review(
            (root / "codespell_current_scan_review.json").read_bytes(),
            gate.CURRENT_REVIEW_DIGEST,
        )
        supplement = gate.load_current_supplement(
            (root / "codespell_current_scan_supplement.json").read_bytes(),
            gate.CURRENT_SUPPLEMENT_DIGEST,
        )
        return base, supplement

    def test_integration_scope_preserves_both_prior_partitions(self):
        base, supplement = self.earlier()
        integration = gate.load_integration_review(
            self.data(), gate.CURRENT_INTEGRATION_DIGEST
        )
        self.assertEqual(sum(base[1].values()), 132)
        self.assertEqual(sum(supplement[1].values()), 538)
        self.assertEqual(len({path for path, _, _ in integration[1]}), 18)
        self.assertEqual(sum(integration[1].values()), 65)
        self.assertFalse(integration[2])
        combined = gate.combine_current_reviews(
            gate.combine_current_reviews(base, supplement), integration
        )
        self.assertEqual(sum(combined[1].values()), 735)
        self.assertEqual(sum(combined[2].values()), 16)
        for changed in ("missing file", "extra finding", "warning"):
            value = json.loads(self.data())
            if changed == "missing file":
                value["entries"].pop()
            elif changed == "extra finding":
                value["entries"][0]["diagnostics"][0]["count"] += 1
            else:
                value["existing_encoding_warnings"].append(
                    {
                        "path": "extra.bin",
                        "blob": "1" * 40,
                        "count": 1,
                        "from_encoding": "utf-8",
                        "to_encoding": "iso-8859-1",
                    }
                )
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_integration_requires_exact_source_and_both_prior_review_digests(self):
        with self.assertRaisesRegex(ValueError, "integration scan review changed"):
            gate.load_integration_review(
                self.data() + b" ", gate.CURRENT_INTEGRATION_DIGEST
            )
        for key in ("source_commit", "base_review_sha256", "base_supplement_sha256"):
            value = json.loads(self.data())
            value[key] = "0" * len(value[key])
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.load_changed(value)
        value = json.loads(self.data())
        value["entries"][0]["review_note"] = " "
        with self.assertRaises(ValueError):
            self.load_changed(value)

    def test_integration_cannot_overlap_either_prior_partition_or_change_config(self):
        base, supplement = self.earlier()
        earlier = gate.combine_current_reviews(base, supplement)
        for changed in ("base", "supplement", "config"):
            value = json.loads(self.data())
            if changed == "config":
                value["configuration"][".codespellignore"] = "0" * 40
            else:
                prior = base if changed == "base" else supplement
                value["entries"][0]["path"] = next(iter(prior[1]))[0]
            integration = self.load_changed(value)
            with (
                self.subTest(changed=changed),
                self.assertRaisesRegex(ValueError, "overlap or use different"),
            ):
                gate.combine_current_reviews(earlier, integration)

    def test_integration_finding_does_not_authorize_other_coordinates_or_copies(self):
        _, expected, _ = gate.load_integration_review(
            self.data(), gate.CURRENT_INTEGRATION_DIGEST
        )
        path = (
            "research/chain_hepta_adoption_20261228/signal_baseline/"
            "held_harth/CROSSED.md"
        )
        token = bytes((72, 65, 82, 84, 72)).decode("ascii")
        finding = (path, 1, token, "HEARTH")
        selected = Counter(
            {
                key: count
                for key, count in expected.items()
                if key[0] == path and key[1] == 1
            }
        )
        self.assertEqual(sum(selected.values()), 1)
        gate.verify_findings([finding], selected)
        for altered in (
            [],
            [finding, finding],
            [(path, 2, *finding[2:])],
            [("another.md", *finding[1:])],
            [(*finding[:2], "wrong", "correct")],
        ):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                gate.verify_findings(altered, selected)


class CurrentMainSyncReviewTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parent
        self.data = (root / Path(gate.CURRENT_MAIN_SYNC_PATH).name).read_bytes()
        self.document = json.loads(self.data)
        self.main = gate.load_main_sync_review(self.data, gate.CURRENT_MAIN_SYNC_DIGEST)
        self.base = gate.combine_current_reviews(
            gate.load_current_review(
                (root / Path(gate.CURRENT_REVIEW_PATH).name).read_bytes(),
                gate.CURRENT_REVIEW_DIGEST,
            ),
            gate.load_current_supplement(
                (root / Path(gate.CURRENT_SUPPLEMENT_PATH).name).read_bytes(),
                gate.CURRENT_SUPPLEMENT_DIGEST,
            ),
        )

    def test_main_scan_preserves_prior_scopes_and_exact_shared_findings(self):
        self.assertEqual(len(self.main[0]), 11)
        self.assertEqual(sum(self.main[1].values()), 22)
        self.assertFalse(self.main[2])
        before = tuple(dict(part) for part in self.base)
        combined = gate.combine_main_sync_review(self.base, self.main)
        self.assertEqual(sum(combined[1].values()), 692)
        self.assertEqual(tuple(dict(part) for part in self.base), before)
        if hasattr(gate, "load_integration_review"):
            data = (
                Path(__file__).parent / Path(gate.CURRENT_INTEGRATION_PATH).name
            ).read_bytes()
            integration = gate.load_integration_review(
                data, gate.CURRENT_INTEGRATION_DIGEST
            )
            current = gate.combine_current_reviews(self.base, integration)
            complete = gate.combine_main_sync_review(current, self.main)
            self.assertEqual(sum(current[1].values()), 735)
            self.assertEqual(sum(complete[1].values()), 754)

    def test_main_review_seal_source_and_scope_cannot_be_extended(self):
        with self.assertRaises(ValueError):
            gate.load_main_sync_review(self.data + b" ", gate.CURRENT_MAIN_SYNC_DIGEST)
        variants = []
        for field in (
            "source_commit",
            "base_review_sha256",
            "base_supplement_sha256",
            "shared_integration_review_sha256",
        ):
            value = json.loads(self.data)
            value[field] = "0" * len(value[field])
            variants.append(value)
        value = json.loads(self.data)
        value["entries"][0]["diagnostics"][0]["count"] += 1
        variants.append(value)
        value = json.loads(self.data)
        value["entries"].pop()
        variants.append(value)
        value = json.loads(self.data)
        value["entries"][0]["review_note"] = ""
        variants.append(value)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_main_sync_review(data, hashlib.sha256(data).hexdigest())

    def test_main_review_does_not_accept_other_coordinates_or_extra_copies(self):
        path = self.document["entries"][0]["path"]
        expected = Counter(
            {
                key: count
                for key, count in self.main[1].items()
                if key[:2] == (path, 148)
            }
        )
        finding = (path, 148, "u" + "e", "use, due")
        gate.verify_findings([finding], expected)
        for findings in (
            [finding, finding],
            [(path, 150, finding[2], finding[3])],
            [("other.py", *finding[1:])],
        ):
            with self.subTest(findings=findings), self.assertRaises(ValueError):
                gate.verify_findings(findings, expected)

    def test_shared_source_requires_identical_bytes_coordinates_and_multiplicity(self):
        path = next(iter(gate.MAIN_SYNC_SHARED_SOURCES))
        selected = (
            {
                name: blob
                for name, blob in self.main[0].items()
                if name in gate.CURRENT_CONFIG_PATHS or name == path
            },
            Counter(
                {key: count for key, count in self.main[1].items() if key[0] == path}
            ),
            Counter(),
        )
        current = gate.combine_current_reviews(self.base, selected)
        combined = gate.combine_main_sync_review(current, self.main)
        self.assertEqual(sum(combined[1].values()), 692)
        self.assertEqual(sum(current[1].values()), 673)
        changed = []
        files, expected, warnings = dict(selected[0]), selected[1].copy(), Counter()
        files[path] = "0" * 40
        changed.append((files, expected, warnings))
        files, expected, warnings = dict(selected[0]), selected[1].copy(), Counter()
        key = next(iter(expected))
        expected[(key[0], key[1] + 1, key[2])] = expected.pop(key)
        changed.append((files, expected, warnings))
        files, expected, warnings = dict(selected[0]), selected[1].copy(), Counter()
        expected[next(iter(expected))] += 1
        changed.append((files, expected, warnings))
        changed.append((dict(selected[0]), selected[1].copy(), Counter({path: 1})))
        for review in changed:
            current = gate.combine_current_reviews(self.base, review)
            with self.subTest(review=review), self.assertRaises(ValueError):
                gate.combine_main_sync_review(current, self.main)
        other = self.document["entries"][0]["path"]
        unapproved = (
            {
                name: blob
                for name, blob in self.main[0].items()
                if name in gate.CURRENT_CONFIG_PATHS or name == other
            },
            Counter(
                {key: count for key, count in self.main[1].items() if key[0] == other}
            ),
            Counter(),
        )
        with self.assertRaisesRegex(ValueError, "unreviewed shared source"):
            gate.combine_main_sync_review(
                gate.combine_current_reviews(self.base, unapproved), self.main
            )
        config = dict(self.main[0])
        config[".codespellrc"] = "0" * 40
        with self.assertRaises(ValueError):
            gate.combine_main_sync_review(self.base, (config, *self.main[1:]))


class CurrentMainContinuationReviewTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parent
        self.data = (root / Path(gate.CURRENT_MAIN_CONTINUATION_PATH).name).read_bytes()
        self.review = gate.load_main_continuation_review(
            self.data, gate.CURRENT_MAIN_CONTINUATION_DIGEST
        )
        self.prior = gate.combine_current_reviews(
            gate.load_current_review(
                (root / Path(gate.CURRENT_REVIEW_PATH).name).read_bytes(),
                gate.CURRENT_REVIEW_DIGEST,
            ),
            gate.load_current_supplement(
                (root / Path(gate.CURRENT_SUPPLEMENT_PATH).name).read_bytes(),
                gate.CURRENT_SUPPLEMENT_DIGEST,
            ),
        )
        if hasattr(gate, "load_integration_review"):
            self.prior = gate.combine_current_reviews(
                self.prior,
                gate.load_integration_review(
                    (root / Path(gate.CURRENT_INTEGRATION_PATH).name).read_bytes(),
                    gate.CURRENT_INTEGRATION_DIGEST,
                ),
            )
        self.prior = gate.combine_main_sync_review(
            self.prior,
            gate.load_main_sync_review(
                (root / Path(gate.CURRENT_MAIN_SYNC_PATH).name).read_bytes(),
                gate.CURRENT_MAIN_SYNC_DIGEST,
            ),
        )

    def test_continuation_preserves_all_prior_multisets_and_source_bindings(self):
        self.assertEqual(len(self.review[0]), 39)
        self.assertEqual(len(self.review[1]), 109)
        self.assertEqual(sum(self.review[1].values()), 120)
        self.assertFalse(self.review[2])
        before = tuple(dict(part) for part in self.prior)
        combined = gate.combine_current_reviews(self.prior, self.review)
        previous_count = 754 if hasattr(gate, "load_integration_review") else 692
        self.assertEqual(sum(self.prior[1].values()), previous_count)
        self.assertEqual(sum(combined[1].values()), previous_count + 120)
        self.assertEqual(tuple(dict(part) for part in self.prior), before)
        for path, blob in self.prior[0].items():
            self.assertEqual(combined[0][path], blob)
        self.assertEqual(combined[2], self.prior[2])

    def test_continuation_seal_identity_review_and_scope_cannot_expand(self):
        with self.assertRaises(ValueError):
            gate.load_main_continuation_review(
                self.data + b" ", gate.CURRENT_MAIN_CONTINUATION_DIGEST
            )
        variants = []
        for field in (
            "source_commit",
            "source_tree",
            "base_review_sha256",
            "base_supplement_sha256",
            "prior_main_review_sha256",
            "integration_review_sha256",
        ):
            value = json.loads(self.data)
            value[field] = "0" * len(value[field])
            variants.append(value)
        for field, replacement in (
            ("review_note", ""),
            ("review_basis", "unreviewed prose"),
            ("path", "../outside.md"),
        ):
            value = json.loads(self.data)
            value["entries"][0][field] = replacement
            variants.append(value)
        value = json.loads(self.data)
        value["entries"][0]["diagnostics"][0]["count"] += 1
        variants.append(value)
        value = json.loads(self.data)
        value["entries"].pop()
        variants.append(value)
        value = json.loads(self.data)
        value["entries"][1] = dict(value["entries"][0])
        variants.append(value)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_main_continuation_review(
                    data, hashlib.sha256(data).hexdigest()
                )

    def test_continuation_accepts_only_the_exact_reviewed_coordinate(self):
        first = json.loads(self.data)["entries"][0]
        expected = Counter(
            {
                key: count
                for key, count in self.review[1].items()
                if key[0] == first["path"]
            }
        )
        finding = (first["path"], 15, "TR" + "u", "through, true")
        gate.verify_findings([finding], expected)
        for findings in (
            [],
            [finding, finding],
            [(finding[0], 16, *finding[2:])],
            [("unreviewed.md", *finding[1:])],
            [(finding[0], finding[1], finding[2], "another suggestion")],
        ):
            with self.subTest(findings=findings), self.assertRaises(ValueError):
                gate.verify_findings(findings, expected)

    def test_continuation_rejects_overlap_and_different_scanner_configuration(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            gate.combine_current_reviews(self.review, self.review)
        files = dict(self.review[0])
        files[".codespellignore"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "different configuration"):
            gate.combine_current_reviews(self.prior, (files, *self.review[1:]))
        files = dict(self.review[0])
        prior_path = next(
            path for path in self.prior[0] if path not in gate.CURRENT_CONFIG_PATHS
        )
        files[prior_path] = self.prior[0][prior_path]
        with self.assertRaisesRegex(ValueError, "overlap"):
            gate.combine_current_reviews(self.prior, (files, *self.review[1:]))


class FixedSourceCapsuleReviewTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parent
        self.data = (root / Path(gate.CURRENT_SOURCE_CAPSULE_PATH).name).read_bytes()
        self.review = gate.load_source_capsule_review(
            self.data, gate.CURRENT_SOURCE_CAPSULE_DIGEST
        )
        self.prior = gate.load_current_review(
            (root / Path(gate.CURRENT_REVIEW_PATH).name).read_bytes(),
            gate.CURRENT_REVIEW_DIGEST,
        )
        for loader, path, digest, combine in (
            (
                gate.load_current_supplement,
                gate.CURRENT_SUPPLEMENT_PATH,
                gate.CURRENT_SUPPLEMENT_DIGEST,
                gate.combine_current_reviews,
            ),
            (
                gate.load_integration_review,
                gate.CURRENT_INTEGRATION_PATH,
                gate.CURRENT_INTEGRATION_DIGEST,
                gate.combine_current_reviews,
            ),
            (
                gate.load_main_sync_review,
                gate.CURRENT_MAIN_SYNC_PATH,
                gate.CURRENT_MAIN_SYNC_DIGEST,
                gate.combine_main_sync_review,
            ),
            (
                gate.load_main_continuation_review,
                gate.CURRENT_MAIN_CONTINUATION_PATH,
                gate.CURRENT_MAIN_CONTINUATION_DIGEST,
                gate.combine_current_reviews,
            ),
        ):
            self.prior = combine(
                self.prior, loader((root / Path(path).name).read_bytes(), digest)
            )

    def test_capsule_addition_preserves_every_prior_binding_and_diagnostic(self):
        before = tuple(dict(part) for part in self.prior)
        combined = gate.combine_current_reviews(self.prior, self.review)
        self.assertEqual(sum(self.prior[1].values()), 874)
        self.assertEqual(sum(combined[1].values()), 875)
        self.assertEqual(tuple(dict(part) for part in self.prior), before)
        self.assertEqual(combined[0], {**self.prior[0], **self.review[0]})
        self.assertEqual(combined[1] - self.prior[1], self.review[1])
        self.assertFalse(self.prior[1] - combined[1])
        self.assertEqual(combined[2], self.prior[2])

    def test_capsule_seal_source_scope_and_review_basis_cannot_expand(self):
        with self.assertRaises(ValueError):
            gate.load_source_capsule_review(
                self.data + b" ", gate.CURRENT_SOURCE_CAPSULE_DIGEST
            )
        variants = []
        for field in ("source_commit", "prior_main_continuation_sha256"):
            value = json.loads(self.data)
            value[field] = "0" * len(value[field])
            variants.append(value)
        for field, replacement in (
            ("review_note", ""),
            ("review_basis", "unreviewed prose"),
            ("path", "../outside.json"),
        ):
            value = json.loads(self.data)
            value["entries"][0][field] = replacement
            variants.append(value)
        value = json.loads(self.data)
        value["entries"][0]["diagnostics"][0]["count"] = 2
        variants.append(value)
        value = json.loads(self.data)
        value["entries"] = []
        variants.append(value)
        value = json.loads(self.data)
        value["entries"].append(dict(value["entries"][0]))
        variants.append(value)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_source_capsule_review(data, hashlib.sha256(data).hexdigest())
        for field, replacement in (
            ("blob", "0" * 40),
            ("path", "another-capsule.json"),
        ):
            value = json.loads(self.data)
            value["entries"][0][field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate.load_source_capsule_review(
                    json.dumps(value).encode(), gate.CURRENT_SOURCE_CAPSULE_DIGEST
                )

    def test_capsule_review_accepts_only_one_exact_scanner_finding(self):
        entry = json.loads(self.data)["entries"][0]
        finding = (entry["path"], 29, "U" + "e", "Use, Due")
        gate.verify_findings([finding], self.review[1])
        for findings in (
            [],
            [finding, finding],
            [(finding[0], 30, *finding[2:])],
            [("another-capsule.json", *finding[1:])],
            [(finding[0], finding[1], "another-token", finding[3])],
            [(finding[0], finding[1], finding[2], "another suggestion")],
        ):
            with self.subTest(findings=findings), self.assertRaises(ValueError):
                gate.verify_findings(findings, self.review[1])

    def test_capsule_review_rejects_overlap_and_configuration_drift(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            gate.combine_current_reviews(self.review, self.review)
        for path in gate.CURRENT_CONFIG_PATHS:
            files = dict(self.review[0])
            files[path] = "0" * 40
            with self.subTest(path=path), self.assertRaises(ValueError):
                gate.combine_current_reviews(self.prior, (files, *self.review[1:]))


class HistoricalReplayTests(unittest.TestCase):
    @staticmethod
    def blob(data):
        return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

    def fixture(self, root):
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        path = "notes/live.md"
        old = b"Original reviewed text.\n"
        current = b"Current reviewed text.\n"
        old_blob = self.blob(old)
        source = f"{gate.HISTORICAL_REPLAY_PREFIX}/{old_blob}/live.md.bin"
        for name, data in ((path, current), (source, old)):
            file = root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        subprocess.run(["git", "add", "--", path, source], cwd=root, check=True)
        files = {path: old_blob}
        overrides = {path: {"source": source, "current_blob": self.blob(current)}}
        return path, source, old, current, files, overrides

    def test_original_ledger_and_both_source_generations_remain_bound(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            path, source, old, current, files, overrides = self.fixture(root)
            sources, bindings = gate.historical_replay_plan(files, overrides)
            self.assertEqual(sources, {path: source})
            self.assertEqual(files, {path: self.blob(old)})
            self.assertEqual(
                bindings, {path: self.blob(current), source: self.blob(old)}
            )
            gate.verify_files(root, bindings)

    def test_main_source_review_moves_only_the_sealed_diagnostic(self):
        data = Path(__file__).with_name("codespell_evidence_ledger.json").read_bytes()
        ledger = json.loads(data)
        files, expected, _ = gate.load_ledger(data, gate.LEDGER_DIGEST)
        binding = ledger["current_main_changed_source_review"]["source_binding"]
        path = binding["path"]
        old_blob = binding["prior_entry"]["blob"]
        current_blob = binding["new_source_blob"]
        entry = gate.HISTORICAL_REPLAY[path]
        self.assertEqual(files[path], current_blob)
        sources, bindings = gate.historical_replay_plan(files)
        self.assertEqual(sources[path], path)
        self.assertEqual(bindings[path], current_blob)
        self.assertEqual(bindings[entry["source"]], old_blob)
        digest = binding["diagnostic_sha256"]
        selected = Counter(
            {key: count for key, count in expected.items() if key[0] == path}
        )
        self.assertEqual(selected, Counter({(path, binding["new_line"], digest): 1}))
        self.assertNotIn((path, binding["old_line"], digest), expected)
        for other, override in gate.HISTORICAL_REPLAY.items():
            if other != path:
                self.assertEqual(sources[other], override["source"])
                with self.subTest(path=other), self.assertRaises(ValueError):
                    gate.historical_replay_plan(
                        {other: override["current_blob"]}, {other: override}
                    )
        old_sources, old_bindings = gate.historical_replay_plan(
            {path: old_blob}, {path: entry}
        )
        self.assertEqual(old_sources, {path: entry["source"]})
        self.assertEqual(old_bindings, {path: current_blob, entry["source"]: old_blob})
        original_digest = gate.LEDGER_DIGEST
        try:
            gate.LEDGER_DIGEST = ledger["current_main_changed_source_review"][
                "previous_ledger_sha256"
            ]
            with self.assertRaisesRegex(ValueError, "lacks its sealed review"):
                gate.historical_replay_plan({path: current_blob}, {path: entry})
        finally:
            gate.LEDGER_DIGEST = original_digest
        for changed in (
            {**entry, "current_blob": old_blob},
            {**entry, "current_blob": "0" * 40},
            {**entry, "source": entry["source"].replace(old_blob, current_blob)},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                gate.historical_replay_plan({path: current_blob}, {path: changed})
        other = "unreviewed/" + Path(path).name
        with self.assertRaisesRegex(ValueError, "must not alias"):
            gate.historical_replay_plan(
                {path: current_blob, other: old_blob},
                {path: entry, other: dict(entry)},
            )

    def test_staged_and_unstaged_changes_to_either_generation_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            path, source, old, current, files, overrides = self.fixture(root)
            _, bindings = gate.historical_replay_plan(files, overrides)
            for name, original in ((path, current), (source, old)):
                with self.subTest(path=name):
                    (root / name).write_bytes(original + b"changed\n")
                    with self.assertRaises(ValueError):
                        gate.verify_files(root, bindings)
                    subprocess.run(["git", "add", "--", name], cwd=root, check=True)
                    with self.assertRaises(ValueError):
                        gate.verify_files(root, bindings)
                    (root / name).write_bytes(original)
                    subprocess.run(["git", "add", "--", name], cwd=root, check=True)
                    gate.verify_files(root, bindings)

    def test_missing_or_symbolic_sources_do_not_replace_preserved_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            path, source, old, current, files, overrides = self.fixture(root)
            _, bindings = gate.historical_replay_plan(files, overrides)
            for name, original in ((path, current), (source, old)):
                with self.subTest(path=name):
                    file = root / name
                    file.unlink()
                    with self.assertRaises((OSError, ValueError)):
                        gate.verify_files(root, bindings)
                    target = root / "substitute.txt"
                    target.write_bytes(original)
                    file.symlink_to(target)
                    with self.assertRaises(ValueError):
                        gate.verify_files(root, bindings)
                    file.unlink()
                    file.write_bytes(original)
                    gate.verify_files(root, bindings)

    def test_replay_uses_original_paths_and_binary_bytes_without_editing_live_files(
        self,
    ):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            path, source, old, current, files, overrides = self.fixture(root)
            binary = b"\xff\x00\x81\n"
            (root / "binary.dat").write_bytes(binary)
            files["binary.dat"] = self.blob(binary)
            sources, _ = gate.historical_replay_plan(files, overrides)
            destination = root / "isolated"
            gate.materialize_historical_replay(root, destination, files, sources)
            self.assertEqual((destination / path).read_bytes(), old)
            self.assertEqual((destination / "binary.dat").read_bytes(), binary)
            self.assertEqual((root / path).read_bytes(), current)
            self.assertEqual((root / source).read_bytes(), old)
            self.assertFalse((destination / source).exists())

    def test_source_mutation_after_identity_check_is_rejected_during_copy(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            path, source, old, current, files, overrides = self.fixture(root)
            sources, bindings = gate.historical_replay_plan(files, overrides)
            gate.verify_files(root, bindings)
            (root / source).write_bytes(old + b"changed\n")
            with self.assertRaisesRegex(ValueError, "source bytes changed"):
                gate.materialize_historical_replay(
                    root, root / "isolated", files, sources
                )

    def test_mapping_rejects_escapes_unknown_fields_and_unreviewed_identities(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            path, source, old, current, files, overrides = self.fixture(root)
            bad_entries = [
                {"source": "../outside", "current_blob": self.blob(current)},
                {"source": path, "current_blob": self.blob(current)},
                {"source": source + ".other", "current_blob": self.blob(current)},
                {"source": source, "current_blob": self.blob(old)},
                {"source": source, "current_blob": "not-an-object"},
                {"source": source, "current_blob": self.blob(current), "skip": True},
            ]
            for entry in bad_entries:
                with self.subTest(entry=entry), self.assertRaises(ValueError):
                    gate.historical_replay_plan(files, {path: entry})
            with self.assertRaisesRegex(ValueError, "outside the reviewed ledger"):
                gate.historical_replay_plan(files, {"unreviewed.md": overrides[path]})
            other = "another/live.md"
            with self.assertRaisesRegex(ValueError, "must not alias"):
                gate.historical_replay_plan(
                    {**files, other: self.blob(old)},
                    {**overrides, other: dict(overrides[path])},
                )

    def test_materialization_requires_complete_mapping_and_new_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            path, source, old, current, files, overrides = self.fixture(root)
            sources, _ = gate.historical_replay_plan(files, overrides)
            with self.assertRaisesRegex(ValueError, "cover every reviewed input once"):
                gate.materialize_historical_replay(root, root / "missing", files, {})
            destination = root / "existing"
            destination.mkdir()
            marker = destination / "preserved.txt"
            marker.write_text("preserved\n")
            with self.assertRaisesRegex(ValueError, "new and independent"):
                gate.materialize_historical_replay(root, destination, files, sources)
            self.assertEqual(marker.read_text(), "preserved\n")

    def test_archive_bytes_survive_automatic_line_ending_conversion(self):
        attributes = Path(__file__).resolve().parents[1] / ".gitattributes"
        sources = [entry["source"] for entry in gate.HISTORICAL_REPLAY.values()]
        self.assertEqual(len(sources), len(set(sources)))
        for source in sources:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                subprocess.run(["git", "init", "-q"], cwd=root, check=True)
                subprocess.run(
                    ["git", "config", "core.autocrlf", "true"], cwd=root, check=True
                )
                (root / ".gitattributes").write_bytes(attributes.read_bytes())
                target = root / source
                target.parent.mkdir(parents=True)
                original = b"Preserved fixture\nSecond line\n"
                target.write_bytes(original)
                subprocess.run(["git", "add", "--", source], cwd=root, check=True)
                target.unlink()
                subprocess.run(
                    ["git", "checkout-index", "--", source], cwd=root, check=True
                )
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(gate.actual_blob(root, source), self.blob(original))

    def test_current_review_accepts_retained_paths_and_rejects_old_coordinates(self):
        data = (
            Path(__file__).with_name("codespell_current_scan_review.json").read_bytes()
        )
        _, expected, _ = gate.load_current_review(data, gate.CURRENT_REVIEW_DIGEST)
        prefix = (
            "research/ndu_portfolio_continuation_20261229/"
            "uniformization41_actual_v3/originals/science_source/"
        )
        selected = Counter(
            {key: count for key, count in expected.items() if key[0].startswith(prefix)}
        )
        # These are the actual 2.4.3 diagnostics from the retained source bytes.
        findings = [
            (prefix + suffix, 72, "n" + "D", "and, 2nd")
            for suffix in (
                "candidate/METHOD_AND_BOUNDS_V1_ZH.md",
                "reference/basis/CANDIDATE_METHOD_AND_BOUNDS_V1_ZH.md",
            )
        ]
        gate.verify_findings(findings, selected)
        old_coordinates = [
            (path.replace("/originals/", "/"), line, token, suggestion)
            for path, line, token, suggestion in findings
        ]
        with self.assertRaises(ValueError):
            gate.verify_findings(old_coordinates, selected)


class RetainedEvidenceReviewTests(unittest.TestCase):
    def data(self):
        return (
            Path(__file__)
            .with_name(Path(gate.CURRENT_RETAINED_EVIDENCE_PATH).name)
            .read_bytes()
        )

    def load(self, value):
        raw = json.dumps(value).encode()
        return gate.load_retained_evidence_review(raw, hashlib.sha256(raw).hexdigest())

    def prior(self):
        root = Path(__file__).parent
        rows = [
            (
                gate.CURRENT_REVIEW_PATH,
                gate.CURRENT_REVIEW_DIGEST,
                gate.load_current_review,
            ),
            (
                gate.CURRENT_SUPPLEMENT_PATH,
                gate.CURRENT_SUPPLEMENT_DIGEST,
                gate.load_current_supplement,
            ),
            (
                gate.CURRENT_INTEGRATION_PATH,
                gate.CURRENT_INTEGRATION_DIGEST,
                gate.load_integration_review,
            ),
            (
                gate.CURRENT_MAIN_SYNC_PATH,
                gate.CURRENT_MAIN_SYNC_DIGEST,
                gate.load_main_sync_review,
            ),
            (
                gate.CURRENT_MAIN_CONTINUATION_PATH,
                gate.CURRENT_MAIN_CONTINUATION_DIGEST,
                gate.load_main_continuation_review,
            ),
            (
                gate.CURRENT_SOURCE_CAPSULE_PATH,
                gate.CURRENT_SOURCE_CAPSULE_DIGEST,
                gate.load_source_capsule_review,
            ),
        ]
        current = None
        for path, digest, loader in rows:
            value = loader((root / Path(path).name).read_bytes(), digest)
            if current is None:
                current = value
            elif path == gate.CURRENT_MAIN_SYNC_PATH:
                current = gate.combine_main_sync_review(current, value)
            else:
                current = gate.combine_current_reviews(current, value)
        return current

    def test_complete_separate_scopes_preserve_all_previous_findings(self):
        prior = self.prior()
        retained = gate.load_retained_evidence_review(
            self.data(), gate.CURRENT_RETAINED_EVIDENCE_DIGEST
        )
        self.assertEqual((sum(prior[1].values()), sum(prior[2].values())), (875, 16))
        self.assertEqual(
            (
                len({x[0] for x in retained[1]}),
                sum(retained[1].values()),
                sum(retained[2].values()),
            ),
            (27, 472, 1),
        )
        current = gate.combine_current_reviews(prior, retained)
        raw = (
            Path(__file__)
            .with_name(Path(gate.CURRENT_FROZEN_WRAPPER_PATH).name)
            .read_bytes()
        )
        _, wrapper = gate.load_frozen_wrapper_review(
            raw, gate.CURRENT_FROZEN_WRAPPER_DIGEST
        )
        current = gate.combine_current_reviews(current, wrapper)
        self.assertEqual(
            (sum(current[1].values()), sum(current[2].values())), (1348, 17)
        )
        self.assertEqual(current[1] - retained[1] - wrapper[1], prior[1])

    def test_sealed_record_source_prior_identity_and_review_basis_are_required(self):
        with self.assertRaises(ValueError):
            gate.load_retained_evidence_review(
                self.data() + b" ", gate.CURRENT_RETAINED_EVIDENCE_DIGEST
            )
        for change in ("source", "prior", "state", "scanner", "note", "basis"):
            value = json.loads(self.data())
            if change == "source":
                value["source_commit"] = "0" * 40
            elif change == "prior":
                value["prior_reviews"][gate.CURRENT_SOURCE_CAPSULE_PATH] = "0" * 64
            elif change == "state":
                value["review_state"] = "proposal"
            elif change == "scanner":
                value["scanner_version"] = "0.0.0"
            elif change == "note":
                value["entries"][0]["review_note"] = " "
            else:
                value["entries"][0]["review_basis"] = "general prose"
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load(value)

    def test_source_scope_and_configuration_cannot_expand(self):
        prior = self.prior()
        for path in gate.CURRENT_CONFIG_PATHS:
            value = json.loads(self.data())
            value["configuration"][path] = "0" * 40
            changed = self.load(value)
            with self.subTest(path=path), self.assertRaises(ValueError):
                gate.combine_current_reviews(prior, changed)
        for change in (
            "missing file",
            "extra file",
            "missing diagnostic",
            "extra count",
        ):
            value = json.loads(self.data())
            if change == "missing file":
                value["entries"].pop()
            elif change == "extra file":
                value["entries"].append(dict(value["entries"][0], path="other.txt"))
            elif change == "missing diagnostic":
                next(row for row in value["entries"] if len(row["diagnostics"]) > 1)[
                    "diagnostics"
                ].pop()
            else:
                value["entries"][0]["diagnostics"][0]["count"] += 1
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load(value)

    def test_retained_program_coordinates_and_multiplicities_are_exact(self):
        _, expected, _ = gate.load_retained_evidence_review(
            self.data(), gate.CURRENT_RETAINED_EVIDENCE_DIGEST
        )
        path = "research/cell_system_review_20261231/risk_boundary_r0/source/generate_hia.py"
        findings = [
            (path, line, "n" + "d", "and, 2nd") for line in (137, 139, 139, 140)
        ]
        selected = Counter(
            {key: value for key, value in expected.items() if key[0] == path}
        )
        gate.verify_findings(findings, selected)
        for changed in (
            findings[:-1],
            findings + [findings[0]],
            [(path, 138, "n" + "d", "and, 2nd"), *findings[1:]],
            [("other.py", *findings[0][1:]), *findings[1:]],
            [(*findings[0][:2], "wrong", "correct"), *findings[1:]],
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                gate.verify_findings(changed, selected)

    def test_one_binary_warning_does_not_authorize_new_missing_or_repeated_warnings(
        self,
    ):
        value = json.loads(self.data())
        _, _, warnings = self.load(value)
        path = next(iter(warnings))
        warning = (
            f'WARNING: Cannot decode file using encoding "utf-8": ./{path}\n'
            'WARNING: Trying next encoding "iso-8859-1"\n'
        )
        self.assertEqual(gate.parse_output("", warning + "0\n", 0, warnings), [])
        for text in (
            "0\n",
            warning * 2 + "0\n",
            warning.replace(path, "other.bin") + "0\n",
            warning.replace("iso-8859-1", "utf-16") + "0\n",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                gate.parse_output("", text, 0, warnings)
        for change in ("blob", "count", "duplicate", "missing"):
            altered = json.loads(self.data())
            rows = altered["existing_encoding_warnings"]
            if change == "blob":
                rows[0]["blob"] = "0" * 40
            elif change == "count":
                rows[0]["count"] = 2
            elif change == "duplicate":
                rows.append(dict(rows[0]))
            else:
                rows.clear()
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load(altered)

    def test_retained_source_is_bound_to_actual_index_and_working_bytes(self):
        value = json.loads(self.data())
        path = value["entries"][0]["path"]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            source = root / path
            source.parent.mkdir(parents=True)
            source.write_bytes(b"retained fixture\n")
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            value["entries"][0]["blob"] = gate.actual_blob(root, path)
            files, _, _ = self.load(value)
            binding = {path: files[path]}
            gate.verify_files(root, binding)
            source.write_bytes(b"changed fixture\n")
            with self.assertRaises(ValueError):
                gate.verify_files(root, binding)
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            with self.assertRaises(ValueError):
                gate.verify_files(root, binding)


class FrozenWrapperReviewTests(unittest.TestCase):
    def data(self):
        return (
            Path(__file__)
            .with_name(Path(gate.CURRENT_FROZEN_WRAPPER_PATH).name)
            .read_bytes()
        )

    def load(self, value):
        raw = json.dumps(value).encode()
        return gate.load_frozen_wrapper_review(raw, hashlib.sha256(raw).hexdigest())

    def fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        review = json.loads(self.data())

        def write(path, raw):
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            return {
                "blob": gate.actual_blob(root, path),
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }

        entry = review["entries"][0]
        entry.update(write(entry["path"], b"original source fixture\n"))
        identity = {key: entry[key] for key in ("bytes", "sha256")}
        records = {
            "source_freeze": {
                "schema": "hepta.content-dominance-wrapper-source.v1",
                "files": {"collect_evidence.py": identity},
            },
            "projection_qualification": {
                "schema": "hepta.r5.wrapper-projection-qualification.v1",
                "source_prepost_equal": True,
                "sources": {"collect_evidence.py": identity},
            },
        }
        for key, record in records.items():
            row = review["bindings"][key]
            row.update(write(row["path"], json.dumps(record).encode()))
        for path in gate.CURRENT_CONFIG_PATHS:
            review["configuration"][path] = write(path, b"fixture configuration\n")[
                "blob"
            ]
        return root, review, write

    def test_single_comment_is_separate_and_rejects_other_diagnostic_coordinates(self):
        _, (_, expected, warnings) = gate.load_frozen_wrapper_review(
            self.data(), gate.CURRENT_FROZEN_WRAPPER_DIGEST
        )
        path = gate.FROZEN_WRAPPER_PREFIX + "/collect_evidence.py"
        finding = (path, 111, "un" + "parseable", "unparsable")
        gate.verify_findings([finding], expected)
        self.assertFalse(warnings)
        for changed in (
            [],
            [finding, finding],
            [(path, 112, *finding[2:])],
            [("other.py", *finding[1:])],
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                gate.verify_findings(changed, expected)

    def test_frozen_source_provenance_and_configuration_changes_are_rejected(self):
        root, review, write = self.fixture()
        loaded, (files, _, _) = self.load(review)
        gate.verify_files(root, files)
        gate.verify_frozen_wrapper_bindings(root, loaded)
        for path in files:
            original = (root / path).read_bytes()
            (root / path).write_bytes(original + b" ")
            with self.subTest(path=path, staged=False), self.assertRaises(ValueError):
                gate.verify_files(root, files)
            write(path, original + b" ")
            with self.subTest(path=path, staged=True), self.assertRaises(ValueError):
                gate.verify_files(root, files)
            write(path, original)
        gate.verify_frozen_wrapper_bindings(root, loaded)

    def test_each_provenance_record_must_bind_the_same_source_even_after_repinning(
        self,
    ):
        for key, field in (
            ("source_freeze", "files"),
            ("projection_qualification", "sources"),
        ):
            root, review, write = self.fixture()
            row = review["bindings"][key]
            record = json.loads((root / row["path"]).read_bytes())
            record[field]["collect_evidence.py"]["sha256"] = "0" * 64
            row.update(write(row["path"], json.dumps(record).encode()))
            loaded, (files, _, _) = self.load(review)
            gate.verify_files(root, files)
            with self.subTest(key=key), self.assertRaises(ValueError):
                gate.verify_frozen_wrapper_bindings(root, loaded)

    def test_comment_scope_and_both_provenance_bindings_are_mandatory(self):
        with self.assertRaises(ValueError):
            gate.load_frozen_wrapper_review(
                self.data() + b" ", gate.CURRENT_FROZEN_WRAPPER_DIGEST
            )
        for change in (
            "source",
            "prior",
            "retained",
            "line",
            "count",
            "digest",
            "basis",
            "path",
            "missing binding",
            "wrong binding",
            "new warning",
        ):
            value = json.loads(self.data())
            entry = value["entries"][0]
            if change == "source":
                value["source_commit"] = "0" * 40
            elif change == "prior":
                value["prior_reviews"] = {}
            elif change == "retained":
                value["retained_evidence_review_sha256"] = "0" * 64
            elif change == "line":
                entry["diagnostics"][0]["line"] += 1
            elif change == "count":
                entry["diagnostics"][0]["count"] += 1
            elif change == "digest":
                entry["diagnostics"][0]["diagnostic_sha256"] = "0" * 64
            elif change == "basis":
                entry["review_basis"] = "program identifier"
            elif change == "path":
                entry["path"] = "other.py"
            elif change == "missing binding":
                value["bindings"].pop("source_freeze")
            elif change == "wrong binding":
                value["bindings"]["projection_qualification"]["path"] = "other.json"
            else:
                value["existing_encoding_warnings"] = [
                    {
                        "path": entry["path"],
                        "blob": entry["blob"],
                        "from_encoding": "utf-8",
                        "to_encoding": "iso-8859-1",
                        "count": 1,
                    }
                ]
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load(value)


class MergePayloadReviewTests(unittest.TestCase):
    def data(self):
        return (
            Path(__file__)
            .with_name(Path(gate.CURRENT_MERGE_PAYLOAD_PATH).name)
            .read_bytes()
        )

    def load(self, value):
        raw = json.dumps(value).encode()
        return gate.load_merge_payload_review(raw, hashlib.sha256(raw).hexdigest())

    def prior(self):
        current = RetainedEvidenceReviewTests.prior(self)
        root = Path(__file__).parent
        retained = gate.load_retained_evidence_review(
            (root / Path(gate.CURRENT_RETAINED_EVIDENCE_PATH).name).read_bytes(),
            gate.CURRENT_RETAINED_EVIDENCE_DIGEST,
        )
        current = gate.combine_current_reviews(current, retained)
        _, wrapper = gate.load_frozen_wrapper_review(
            (root / Path(gate.CURRENT_FROZEN_WRAPPER_PATH).name).read_bytes(),
            gate.CURRENT_FROZEN_WRAPPER_DIGEST,
        )
        return gate.combine_current_reviews(current, wrapper)

    def findings(self):
        result = []
        for row in json.loads(self.data())["entries"]:
            token, suggestion = (
                ("tn" + "E", "the")
                if row["path"].endswith(".py")
                else ("U" + "e", "Use, Due")
            )
            result.append(
                (row["path"], row["diagnostics"][0]["line"], token, suggestion)
            )
        return result

    def test_exact_extension_preserves_all_previous_diagnostics_and_warnings(self):
        prior = self.prior()
        extra = gate.load_merge_payload_review(
            self.data(), gate.CURRENT_MERGE_PAYLOAD_DIGEST
        )
        current = gate.combine_current_reviews(prior, extra)
        self.assertEqual((sum(prior[1].values()), sum(prior[2].values())), (1348, 17))
        self.assertEqual(
            (sum(current[1].values()), sum(current[2].values())), (1353, 17)
        )
        self.assertEqual(current[1] - extra[1], prior[1])
        self.assertEqual(current[2], prior[2])
        gate.verify_findings(self.findings(), extra[1])
        with self.assertRaises(ValueError):
            gate.verify_findings(self.findings(), prior[1])

    def test_seal_source_prior_reviews_and_encoded_basis_are_required(self):
        with self.assertRaises(ValueError):
            gate.load_merge_payload_review(
                self.data() + b" ", gate.CURRENT_MERGE_PAYLOAD_DIGEST
            )
        for change in (
            "source",
            "prior",
            "missing prior",
            "extra prior",
            "state",
            "scanner",
            "note",
            "basis",
        ):
            value = json.loads(self.data())
            if change == "source":
                value["source_commit"] = "0" * 40
            elif change == "prior":
                value["prior_reviews"][gate.CURRENT_FROZEN_WRAPPER_PATH] = "0" * 64
            elif change == "missing prior":
                value["prior_reviews"].pop(gate.CURRENT_RETAINED_EVIDENCE_PATH)
            elif change == "extra prior":
                value["prior_reviews"]["unreviewed.json"] = "0" * 64
            elif change == "state":
                value["review_state"] = "proposal"
            elif change == "scanner":
                value["scanner_version"] = "0.0.0"
            elif change == "note":
                value["entries"][0]["review_note"] = " "
            else:
                value["entries"][0]["review_basis"] = "program identifier"
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load(value)

    def test_missing_extra_or_duplicate_files_and_findings_are_rejected(self):
        for change in (
            "missing file",
            "extra file",
            "duplicate file",
            "missing diagnostic",
            "extra count",
        ):
            value = json.loads(self.data())
            if change == "missing file":
                value["entries"].pop()
            elif change == "extra file":
                value["entries"].append(dict(value["entries"][0], path="other.json"))
            elif change == "duplicate file":
                value["entries"][1] = value["entries"][0]
            elif change == "missing diagnostic":
                value["entries"][0]["diagnostics"].clear()
            else:
                value["entries"][0]["diagnostics"][0]["count"] += 1
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load(value)

    def test_observed_diagnostic_coordinates_text_and_multiplicity_are_exact(self):
        _, expected, _ = gate.load_merge_payload_review(
            self.data(), gate.CURRENT_MERGE_PAYLOAD_DIGEST
        )
        findings = self.findings()
        for index, (path, line, token, suggestion) in enumerate(findings):
            rest = findings[:index] + findings[index + 1 :]
            for changed in (
                rest,
                findings + [findings[index]],
                [(path, line + 1, token, suggestion), *rest],
                [("other.json", line, token, suggestion), *rest],
                [(path, line, token.lower(), suggestion), *rest],
                [(path, line, token, "different suggestion"), *rest],
            ):
                with (
                    self.subTest(path=path, changed=changed),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_findings(changed, expected)

    def test_each_carrier_requires_its_exact_source_commit_and_path(self):
        for path in gate.MERGE_PAYLOAD_ENTRY_SOURCES:
            for change in ("source", "missing origin", "renamed path"):
                value = json.loads(self.data())
                if change == "source":
                    value["entry_source_commits"][path] = "0" * 40
                elif change == "missing origin":
                    del value["entry_source_commits"][path]
                else:
                    row = next(row for row in value["entries"] if row["path"] == path)
                    row["path"] = "other.json"
                    value["entry_source_commits"]["other.json"] = value[
                        "entry_source_commits"
                    ].pop(path)
                with (
                    self.subTest(path=path, change=change),
                    self.assertRaises(ValueError),
                ):
                    self.load(value)
        value = json.loads(self.data())
        value["entry_source_commits"]["other.json"] = gate.CURRENT_MERGE_PAYLOAD_COMMIT
        with self.assertRaises(ValueError):
            self.load(value)

    def test_identical_fixture_bytes_at_two_paths_need_two_observations(self):
        value = json.loads(self.data())
        old, new = value["entries"][0], value["entries"][3]
        self.assertEqual(old["blob"], new["blob"])
        self.assertNotEqual(old["path"], new["path"])
        _, expected, _ = self.load(value)
        findings = self.findings()
        self.assertEqual(len(expected), 5)
        for path in (old["path"], new["path"]):
            missing = [row for row in findings if row[0] != path]
            with self.subTest(path=path), self.assertRaises(ValueError):
                gate.verify_findings(missing, expected)
        duplicated_old = [
            (old["path"] if path == new["path"] else path, line, token, suggestion)
            for path, line, token, suggestion in findings
        ]
        with self.assertRaises(ValueError):
            gate.verify_findings(duplicated_old, expected)

    def test_all_source_and_configuration_bytes_require_the_exact_index(self):
        value = json.loads(self.data())
        paths = [row["path"] for row in value["entries"]] + sorted(
            gate.CURRENT_CONFIG_PATHS
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(
                ["git", "config", "core.autocrlf", "false"], cwd=root, check=True
            )
            for path in paths:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"Synthetic retained source.\n")
            subprocess.run(["git", "add", "--", *paths], cwd=root, check=True)
            for row in value["entries"]:
                row["blob"] = gate.actual_blob(root, row["path"])
            value["configuration"] = {
                path: gate.actual_blob(root, path) for path in gate.CURRENT_CONFIG_PATHS
            }
            files, _, _ = self.load(value)
            gate.verify_files(root, files)
            for path in paths:
                target = root / path
                original = target.read_bytes()
                target.write_bytes(original + b"Changed.\n")
                with (
                    self.subTest(path=path, kind="worktree"),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_files(root, files)
                subprocess.run(["git", "add", "--", path], cwd=root, check=True)
                with (
                    self.subTest(path=path, kind="tracked change"),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_files(root, files)
                target.write_bytes(original)
                subprocess.run(["git", "add", "--", path], cwd=root, check=True)
                gate.verify_files(root, files)
            subprocess.run(
                ["git", "rm", "--cached", "-q", "--", paths[0]], cwd=root, check=True
            )
            with self.assertRaises(ValueError):
                gate.verify_files(root, files)

    def test_config_changes_and_overlap_with_prior_sources_are_rejected(self):
        prior = self.prior()
        for path in gate.CURRENT_CONFIG_PATHS:
            value = json.loads(self.data())
            value["configuration"][path] = "0" * 40
            extra = self.load(value)
            with self.subTest(path=path), self.assertRaises(ValueError):
                gate.combine_current_reviews(prior, extra)
        value = json.loads(self.data())
        path = next(path for path in prior[0] if path not in gate.CURRENT_CONFIG_PATHS)
        value["entries"][0]["path"] = path
        value["entries"][0]["blob"] = prior[0][path]
        with self.assertRaises(ValueError):
            gate.combine_current_reviews(prior, self.load(value))

    def test_no_new_encoding_warning_or_scanner_error_is_accepted(self):
        value = json.loads(self.data())
        row = value["entries"][0]
        value["existing_encoding_warnings"] = [
            {
                "path": row["path"],
                "blob": row["blob"],
                "from_encoding": "utf-8",
                "to_encoding": "iso-8859-1",
                "count": 1,
            }
        ]
        with self.assertRaises(ValueError):
            self.load(value)
        _, expected, warnings = gate.load_merge_payload_review(
            self.data(), gate.CURRENT_MERGE_PAYLOAD_DIGEST
        )
        output = "".join(
            f"./{path}:{line}: {token} ==> {suggestion}\n"
            for path, line, token, suggestion in self.findings()
        )
        gate.verify_findings(gate.parse_output(output, "5\n", 65, warnings), expected)
        warning = (
            f'WARNING: Cannot decode file using encoding "utf-8": ./{row["path"]}\n'
            'WARNING: Trying next encoding "iso-8859-1"\n'
        )
        for stderr, status in (
            (warning + "5\n", 65),
            (warning * 2 + "5\n", 65),
            ("scanner error\n5\n", 65),
            ("6\n", 65),
            ("5\n", 0),
        ):
            with (
                self.subTest(stderr=stderr, status=status),
                self.assertRaises(ValueError),
            ):
                gate.parse_output(output, stderr, status, warnings)


class ContinuitySourceReviewTests(unittest.TestCase):
    def data(self):
        return (
            Path(__file__)
            .with_name(Path(gate.CURRENT_CONTINUITY_REVIEW_PATH).name)
            .read_bytes()
        )

    def prior(self):
        prior = MergePayloadReviewTests.prior(self)
        raw = (
            Path(__file__)
            .with_name(Path(gate.CURRENT_MERGE_PAYLOAD_PATH).name)
            .read_bytes()
        )
        return gate.combine_current_reviews(
            prior,
            gate.load_merge_payload_review(raw, gate.CURRENT_MERGE_PAYLOAD_DIGEST),
        )

    def apply(self, value, current=None):
        raw = json.dumps(value).encode()
        return gate.apply_continuity_source_review(
            raw,
            hashlib.sha256(raw).hexdigest(),
            self.prior() if current is None else current,
        )

    def test_exact_source_change_moves_only_its_one_citation(self):
        prior = self.prior()
        saved = tuple(value.copy() for value in prior)
        current = gate.apply_continuity_source_review(
            self.data(), gate.CURRENT_CONTINUITY_REVIEW_DIGEST, prior
        )
        path = gate.CONTINUITY_SOURCE_PATH
        old = Counter({key: value for key, value in prior[1].items() if key[0] == path})
        new = Counter(
            {key: value for key, value in current[1].items() if key[0] == path}
        )
        self.assertEqual(current[1] - new, prior[1] - old)
        self.assertEqual(current[2], prior[2])
        self.assertEqual(prior, saved)
        self.assertEqual(
            (sum(current[1].values()), sum(current[2].values())), (1353, 17)
        )
        self.assertEqual(
            {k: v for k, v in current[0].items() if k != path},
            {k: v for k, v in prior[0].items() if k != path},
        )
        suggestion = "by, be, but, bug, bun, bud, buy, bum"
        gate.verify_findings([(path, 46, "b" + "u", suggestion)], new)
        with self.assertRaises(ValueError):
            gate.verify_findings([(path, 41, "b" + "u", suggestion)], new)

    def test_seal_source_and_all_prior_review_identities_are_required(self):
        with self.assertRaises(ValueError):
            gate.apply_continuity_source_review(
                self.data() + b" ", gate.CURRENT_CONTINUITY_REVIEW_DIGEST, self.prior()
            )
        for change in (
            "source",
            "prior",
            "state",
            "scanner",
            "missing binding",
            "prior source",
            "prior record",
            "new source",
            "new blob",
            "old entry blob",
            "old entry line",
            "old entry count",
            "old entry boolean",
        ):
            value = json.loads(self.data())
            binding = value["current_main_changed_source_review"]
            if change == "source":
                value["source_commit"] = "0" * 40
            elif change == "prior":
                value["prior_reviews"].pop(gate.CURRENT_MERGE_PAYLOAD_PATH)
            elif change == "state":
                value["review_state"] = "proposal"
            elif change == "scanner":
                value["scanner_version"] = "0.0.0"
            elif change == "missing binding":
                value.pop("current_main_changed_source_review")
            elif change == "prior source":
                binding["previous_source_commit"] = "0" * 40
            elif change == "prior record":
                binding["previous_review_sha256"] = "0" * 64
            elif change == "new source":
                binding["new_source_commit"] = "0" * 40
            elif change == "new blob":
                binding["new_source_blob"] = "0" * 40
            elif change == "old entry blob":
                binding["previous_reviewed_entry"]["blob"] = "0" * 40
            elif change == "old entry line":
                binding["previous_reviewed_entry"]["diagnostics"][0]["line"] += 1
            elif change == "old entry count":
                binding["previous_reviewed_entry"]["diagnostics"][0]["count"] += 1
            else:
                binding["previous_reviewed_entry"]["diagnostics"][0]["count"] = True
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.apply(value)

    def test_replacement_source_and_diagnostic_scope_cannot_expand(self):
        for change in (
            "old source",
            "other path",
            "extra source",
            "missing source",
            "line",
            "count",
            "token",
            "basis",
            "note",
        ):
            value = json.loads(self.data())
            row = value["entries"][0]
            if change == "old source":
                row["blob"] = value["current_main_changed_source_review"][
                    "previous_reviewed_entry"
                ]["blob"]
            elif change == "other path":
                row["path"] = "other.md"
            elif change == "extra source":
                value["entries"].append(dict(row, path="other.md"))
            elif change == "missing source":
                value["entries"].clear()
            elif change == "line":
                row["diagnostics"][0]["line"] += 1
            elif change == "count":
                row["diagnostics"][0]["count"] += 1
            elif change == "token":
                row["diagnostics"][0]["diagnostic_sha256"] = "0" * 64
            elif change == "basis":
                row["review_basis"] = "encoded source payload"
            else:
                row["review_note"] = " "
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.apply(value)

    def test_wrong_prior_source_or_counter_cannot_be_rebound(self):
        original = self.prior()
        path = gate.CONTINUITY_SOURCE_PATH
        selected = next(key for key in original[1] if key[0] == path)
        for change in (
            "blob",
            "missing diagnostic",
            "extra count",
            "extra coordinate",
            "warning",
            "already revised",
        ):
            current = tuple(value.copy() for value in original)
            if change == "blob":
                current[0][path] = "0" * 40
            elif change == "missing diagnostic":
                del current[1][selected]
            elif change == "extra count":
                current[1][selected] += 1
            elif change == "extra coordinate":
                current[1][(path, 42, selected[2])] = 1
            elif change == "warning":
                current[2][path] = 1
            else:
                current = self.apply(json.loads(self.data()), current)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.apply(json.loads(self.data()), current)

    def test_dictionary_changes_and_new_encoding_warning_are_rejected(self):
        for path in gate.CURRENT_CONFIG_PATHS:
            value = json.loads(self.data())
            value["configuration"][path] = "0" * 40
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.apply(value)
        value = json.loads(self.data())
        row = value["entries"][0]
        value["existing_encoding_warnings"] = [
            {
                "path": row["path"],
                "blob": row["blob"],
                "from_encoding": "utf-8",
                "to_encoding": "iso-8859-1",
                "count": 1,
            }
        ]
        with self.assertRaises(ValueError):
            self.apply(value)

    def test_only_the_reviewed_current_blob_can_satisfy_the_binding(self):
        from unittest import mock

        current = self.apply(json.loads(self.data()))
        path = gate.CONTINUITY_SOURCE_PATH
        selected = {path: current[0][path]}
        new = "8254b1a47cec3af0ea7ab1f33a7ea9588ca18eca"
        with mock.patch.object(gate, "actual_blob", return_value=new):
            gate.verify_files(Path("."), selected)
        for value in (
            "155ab3cefab3106cb9c53409e729bbb65d4144f6",
            "3b3a9daf5657ac6feec13655e239fcb7c28bd8e6",
            "0" * 40,
        ):
            with (
                self.subTest(blob=value),
                mock.patch.object(gate, "actual_blob", return_value=value),
                self.assertRaises(ValueError),
            ):
                gate.verify_files(Path("."), selected)

    def test_intermediate_unpublished_source_cannot_be_another_target(self):
        intermediate = "3b3a9daf5657ac6feec13655e239fcb7c28bd8e6"
        value = json.loads(self.data())
        value["entries"][0]["blob"] = intermediate
        value["current_main_changed_source_review"]["new_source_blob"] = intermediate
        with self.assertRaises(ValueError):
            self.apply(value)
        value["source_commit"] = "5a7c2c67425dd30b5f916b57b8cec56b7e1325c8"
        value["current_main_changed_source_review"]["new_source_commit"] = value[
            "source_commit"
        ]
        with self.assertRaises(ValueError):
            self.apply(value)


if __name__ == "__main__":
    unittest.main()
