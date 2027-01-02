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


class RustConsolidationReviewTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parent
        self.data = (root / Path(gate.CURRENT_CONSOLIDATION_PATH).name).read_bytes()
        self.review = gate.load_consolidation_review(
            self.data, gate.CURRENT_CONSOLIDATION_DIGEST
        )
        legacy = FixedSourceCapsuleReviewTests(
            "test_capsule_addition_preserves_every_prior_binding_and_diagnostic"
        )
        legacy.setUp()
        self.prior = gate.combine_current_reviews(legacy.prior, legacy.review)

    def load_changed(self, value):
        data = json.dumps(value).encode()
        return gate.load_consolidation_review(data, hashlib.sha256(data).hexdigest())

    def test_consolidation_keeps_all_prior_bytes_and_multisets_separate(self):
        before = tuple(dict(part) for part in self.prior)
        combined = gate.combine_current_reviews(self.prior, self.review)
        self.assertEqual(len(self.review[0]), 26)
        self.assertEqual(sum(self.review[1].values()), 76)
        self.assertFalse(self.review[2])
        self.assertEqual(sum(self.prior[1].values()), 875)
        self.assertEqual(sum(combined[1].values()), 951)
        self.assertEqual(tuple(dict(part) for part in self.prior), before)
        self.assertEqual(combined[0], {**self.prior[0], **self.review[0]})
        self.assertEqual(combined[1] - self.prior[1], self.review[1])
        self.assertFalse(self.prior[1] - combined[1])
        self.assertEqual(combined[2], self.prior[2])

    def test_consolidation_seal_source_and_prior_reviews_are_required(self):
        with self.assertRaises(ValueError):
            gate.load_consolidation_review(
                self.data + b" ", gate.CURRENT_CONSOLIDATION_DIGEST
            )
        for field in ("source_commit", "source_tree"):
            value = json.loads(self.data)
            value[field] = "0" * 40
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.load_changed(value)
        for key in json.loads(self.data)["prior_review_sha256"]:
            value = json.loads(self.data)
            value["prior_review_sha256"][key] = "0" * 64
            with self.subTest(prior=key), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_consolidation_scope_reason_origin_and_paths_cannot_expand(self):
        variants = []
        for field, replacement in (
            ("review_note", ""),
            ("review_basis", "unreviewed prose"),
            ("path", "../outside.json"),
            ("origin_commit", "0" * 40),
            ("origin_blob", "0" * 40),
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
        value["entries"].append(dict(value["entries"][0]))
        variants.append(value)
        for value in variants:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.load_changed(value)

    def test_consolidation_source_blob_or_diagnostic_mutation_fails_seal(self):
        for field, replacement in (
            ("blob", "0" * 40),
            ("path", "another-source.json"),
        ):
            value = json.loads(self.data)
            value["entries"][0][field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate.load_consolidation_review(
                    json.dumps(value).encode(), gate.CURRENT_CONSOLIDATION_DIGEST
                )
        value = json.loads(self.data)
        value["entries"][0]["diagnostics"][0]["line"] += 1
        with self.assertRaises(ValueError):
            gate.load_consolidation_review(
                json.dumps(value).encode(), gate.CURRENT_CONSOLIDATION_DIGEST
            )

    def test_consolidation_accepts_only_the_exact_coordinate_and_multiplicity(self):
        path = (
            "codex-rs/hepta-neuron/tests/fixtures/associative-memory/procedure.v6.json"
        )
        finding = (path, 1, "o" + "NS", "owns")
        expected = Counter(
            {key: count for key, count in self.review[1].items() if key[0] == path}
        )
        self.assertEqual(sum(expected.values()), 1)
        gate.verify_findings([finding], expected)
        for findings in (
            [],
            [finding, finding],
            [(path, 2, finding[2], finding[3])],
            [("another-source.json", *finding[1:])],
            [(path, 1, "another-token", finding[3])],
            [(path, 1, finding[2], "another suggestion")],
        ):
            with self.subTest(findings=findings), self.assertRaises(ValueError):
                gate.verify_findings(findings, expected)

    def test_consolidation_rejects_overlap_and_changed_configuration(self):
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


class NduSourceEvolutionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.data = (self.root / gate.CURRENT_NDU_EVOLUTION_PATH).read_bytes()
        self.review = gate.load_ndu_evolution(
            self.data, gate.CURRENT_NDU_EVOLUTION_DIGEST
        )
        data = (self.root / "scripts/codespell_evidence_ledger.json").read_bytes()
        self.files, self.expected, self.warnings = gate.load_ledger(
            data, gate.LEDGER_DIGEST
        )
        self.old_sources, self.old_bindings = gate.historical_replay_plan(self.files)
        self.sources, self.bindings = gate.apply_ndu_source_evolution(
            self.files, self.old_sources, self.old_bindings, self.review
        )
        self.path = self.review["path"]
        self.source = self.review["historical_source"]
        self.prior_source = gate.HISTORICAL_REPLAY[self.path]["source"]

    def fixture(self, root):
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(
            ["git", "config", "core.autocrlf", "false"], cwd=root, check=True
        )
        names = (self.path, self.source, self.prior_source)
        for name in names:
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((self.root / name).read_bytes())
        subprocess.run(["git", "add", "--", *names], cwd=root, check=True)
        return {name: self.bindings[name] for name in names}

    def test_prior_ledger_and_all_other_replay_bindings_are_unchanged(self):
        self.assertEqual(len(self.files), 92)
        ledger = json.loads(
            (self.root / "scripts/codespell_evidence_ledger.json").read_bytes()
        )
        self.assertEqual(len(ledger["entries"]), 77)
        self.assertEqual(sum(self.expected.values()), 220)
        self.assertEqual(sum(self.warnings.values()), 16)
        self.assertEqual(self.files[self.path], self.review["historical_blob"])
        self.assertEqual(self.old_sources[self.path], self.path)
        self.assertEqual(self.sources[self.path], self.source)
        self.assertEqual(self.bindings[self.source], self.files[self.path])
        self.assertEqual(self.bindings[self.path], self.review["current_blob"])
        self.assertEqual(set(self.bindings) - set(self.old_bindings), {self.source})
        for path, value in self.old_sources.items():
            if path != self.path:
                self.assertEqual(self.sources[path], value)
        for path, value in self.old_bindings.items():
            if path != self.path:
                self.assertEqual(self.bindings[path], value)
        self.assertEqual(
            self.bindings[self.prior_source],
            gate.REVIEWED_CURRENT_HISTORICAL_SOURCES[self.path]["prior_blob"],
        )

    def test_current_source_cannot_fall_back_to_either_historical_generation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            bindings = self.fixture(root)
            current = (root / self.path).read_bytes()
            gate.verify_files(root, bindings)
            for source in (self.source, self.prior_source):
                with self.subTest(source=source):
                    (root / self.path).write_bytes((root / source).read_bytes())
                    with self.assertRaises(ValueError):
                        gate.verify_files(root, bindings)
                    subprocess.run(
                        ["git", "add", "--", self.path], cwd=root, check=True
                    )
                    with self.assertRaises(ValueError):
                        gate.verify_files(root, bindings)
                    (root / self.path).write_bytes(current)
                    subprocess.run(
                        ["git", "add", "--", self.path], cwd=root, check=True
                    )
                    gate.verify_files(root, bindings)

    def test_all_three_source_identities_reject_staged_and_unstaged_mutation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            bindings = self.fixture(root)
            for path in bindings:
                original = (root / path).read_bytes()
                with self.subTest(path=path):
                    (root / path).write_bytes(b"X" + original[1:])
                    with self.assertRaises(ValueError):
                        gate.verify_files(root, bindings)
                    subprocess.run(["git", "add", "--", path], cwd=root, check=True)
                    with self.assertRaises(ValueError):
                        gate.verify_files(root, bindings)
                    (root / path).write_bytes(original)
                    subprocess.run(["git", "add", "--", path], cwd=root, check=True)
                    gate.verify_files(root, bindings)

    def test_extension_rejects_incomplete_changed_or_aliasing_prior_plans(self):
        variants = [
            ({}, self.old_sources, self.old_bindings),
            (
                self.files,
                {**self.old_sources, self.path: self.source},
                self.old_bindings,
            ),
            (
                self.files,
                self.old_sources,
                {**self.old_bindings, self.path: self.review["current_blob"]},
            ),
            (
                self.files,
                self.old_sources,
                {**self.old_bindings, self.prior_source: "0" * 40},
            ),
            (
                self.files,
                self.old_sources,
                {**self.old_bindings, self.source: self.files[self.path]},
            ),
        ]
        for files, sources, bindings in variants:
            before = tuple(dict(part) for part in (files, sources, bindings))
            with self.subTest(before=before), self.assertRaises(ValueError):
                gate.apply_ndu_source_evolution(files, sources, bindings, self.review)
            self.assertEqual(
                tuple(dict(part) for part in (files, sources, bindings)), before
            )

    def test_review_seal_and_exact_source_scope_cannot_expand(self):
        with self.assertRaises(ValueError):
            gate.load_ndu_evolution(self.data + b" ", gate.CURRENT_NDU_EVOLUTION_DIGEST)
        variants = []
        for field, value in (
            ("path", "../outside.md"),
            ("historical_source", self.path),
            ("historical_blob", "0" * 40),
            ("current_blob", self.review["historical_blob"]),
            ("source_commit", "0" * 40),
            ("source_tree", "0" * 40),
            ("ledger_digest", "0" * 64),
            ("current_review_digest", "0" * 64),
            ("historical_config_blob", "0" * 40),
            ("current_diagnostics", [{"line": 1, "count": 1}]),
            ("encoding_warnings", [{"count": 1}]),
        ):
            value_copy = json.loads(self.data)
            value_copy[field] = value
            variants.append(value_copy)
        value = json.loads(self.data)
        value["current_original_config_diagnostics"][0]["line"] += 1
        variants.append(value)
        value = json.loads(self.data)
        value["historical_diagnostics"][0]["count"] += 1
        variants.append(value)
        value = json.loads(self.data)
        value["also_accept"] = self.review["historical_blob"]
        variants.append(value)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_ndu_evolution(data, hashlib.sha256(data).hexdigest())

    def test_historical_materialization_keeps_old_line_and_current_file(self):
        original = (self.root / self.source).read_bytes()
        current = (self.root / self.path).read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp).resolve() / "historical"
            gate.materialize_historical_replay(
                self.root,
                destination,
                {self.path: self.files[self.path]},
                {self.path: self.sources[self.path]},
            )
            self.assertEqual((destination / self.path).read_bytes(), original)
        self.assertEqual((self.root / self.path).read_bytes(), current)
        old_line = original.splitlines(keepends=True)[471]
        self.assertEqual(old_line, current.splitlines(keepends=True)[475])
        self.assertEqual(
            hashlib.sha256(old_line).hexdigest(), self.review["citation_line_sha256"]
        )

    def test_new_archive_bytes_survive_automatic_line_ending_conversion(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(
                ["git", "config", "core.autocrlf", "true"], cwd=root, check=True
            )
            (root / ".gitattributes").write_bytes(
                (self.root / ".gitattributes").read_bytes()
            )
            target = root / self.source
            target.parent.mkdir(parents=True)
            original = (self.root / self.source).read_bytes()
            target.write_bytes(original)
            subprocess.run(["git", "add", "--", self.source], cwd=root, check=True)
            target.unlink()
            subprocess.run(
                ["git", "checkout-index", "--", self.source], cwd=root, check=True
            )
            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(
                gate.actual_blob(root, self.source), self.review["historical_blob"]
            )


class ResearchContinuationReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.data = (self.root / gate.CURRENT_RESEARCH_CONTINUATION_PATH).read_bytes()
        self.review = json.loads(self.data)
        self.extra = gate.load_research_continuation_review(
            self.data, gate.CURRENT_RESEARCH_CONTINUATION_DIGEST
        )

        def read(path):
            return (self.root / path).read_bytes()

        self.prior = gate.combine_current_reviews(
            gate.combine_current_reviews(
                gate.load_current_review(
                    read(gate.CURRENT_REVIEW_PATH), gate.CURRENT_REVIEW_DIGEST
                ),
                gate.load_current_supplement(
                    read(gate.CURRENT_SUPPLEMENT_PATH), gate.CURRENT_SUPPLEMENT_DIGEST
                ),
            ),
            gate.load_integration_review(
                read(gate.CURRENT_INTEGRATION_PATH), gate.CURRENT_INTEGRATION_DIGEST
            ),
        )
        self.prior = gate.combine_main_sync_review(
            self.prior,
            gate.load_main_sync_review(
                read(gate.CURRENT_MAIN_SYNC_PATH), gate.CURRENT_MAIN_SYNC_DIGEST
            ),
        )
        for loader, path, digest in (
            (
                gate.load_main_continuation_review,
                gate.CURRENT_MAIN_CONTINUATION_PATH,
                gate.CURRENT_MAIN_CONTINUATION_DIGEST,
            ),
            (
                gate.load_source_capsule_review,
                gate.CURRENT_SOURCE_CAPSULE_PATH,
                gate.CURRENT_SOURCE_CAPSULE_DIGEST,
            ),
            (
                gate.load_consolidation_review,
                gate.CURRENT_CONSOLIDATION_PATH,
                gate.CURRENT_CONSOLIDATION_DIGEST,
            ),
        ):
            self.prior = gate.combine_current_reviews(
                self.prior, loader(read(path), digest)
            )

    def test_preserves_all_prior_bindings_counts_and_warning_scope(self):
        before = tuple(part.copy() for part in self.prior)
        combined = gate.combine_current_reviews(self.prior, self.extra)
        self.assertEqual(self.prior, before)
        self.assertEqual(sum(self.prior[1].values()), 951)
        self.assertEqual(sum(self.extra[1].values()), 6)
        self.assertEqual(sum(combined[1].values()), 957)
        self.assertEqual(combined[2], self.prior[2])
        self.assertEqual(self.extra[2], Counter())
        for path, blob in self.prior[0].items():
            self.assertEqual(combined[0][path], blob)
        self.assertEqual(
            set(self.extra[0]) - gate.CURRENT_CONFIG_PATHS,
            set(gate.RESEARCH_CONTINUATION_SOURCES)
            | set(gate.RESEARCH_CONTINUATION_FROZEN_SOURCES),
        )

    def test_review_seal_source_provenance_and_coordinates_cannot_expand(self):
        with self.assertRaises(ValueError):
            gate.load_research_continuation_review(
                self.data + b" ", gate.CURRENT_RESEARCH_CONTINUATION_DIGEST
            )
        variants = []
        for key, value in (
            ("source_commit", "0" * 40),
            ("source_tree", "0" * 40),
            ("prior_review_sha256", {}),
            ("frozen_source_bindings", {}),
            (
                "existing_encoding_warnings",
                [
                    {
                        "path": self.review["entries"][0]["path"],
                        "blob": self.review["entries"][0]["blob"],
                        "from_encoding": "utf-8",
                        "to_encoding": "iso-8859-1",
                        "count": 1,
                    }
                ],
            ),
            ("also_accept", "another source"),
        ):
            value_copy = json.loads(self.data)
            value_copy[key] = value
            variants.append(value_copy)
        for key, value in (
            ("path", "research/other/source.json"),
            ("blob", "0" * 40),
            ("origin_blob", "0" * 40),
            ("origin_commit", "0" * 40),
            ("review_basis", "other evidence"),
            ("review_note", ""),
        ):
            value_copy = json.loads(self.data)
            value_copy["entries"][0][key] = value
            variants.append(value_copy)
        for key, value in (("line", 1), ("count", 2), ("diagnostic_sha256", "0" * 64)):
            value_copy = json.loads(self.data)
            value_copy["entries"][0]["diagnostics"][0][key] = value
            variants.append(value_copy)
        value_copy = json.loads(self.data)
        value_copy["entries"][0] = value_copy["entries"][1]
        variants.append(value_copy)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_research_continuation_review(
                    data, hashlib.sha256(data).hexdigest()
                )

    def test_every_new_finding_remains_exact_and_rejects_omission_or_extra_copy(self):
        rows = []
        for entry in self.review["entries"]:
            if entry["review_basis"] == "citation URL hostname":
                word, suggestion = "b" + "u", "by, be, but, bug, bun, bud, buy, bum"
            else:
                word, suggestion = "n" + "d", "and, 2nd"
            for item in entry["diagnostics"]:
                self.assertEqual(
                    gate.diagnostic_digest(word, suggestion), item["diagnostic_sha256"]
                )
                rows.extend(
                    [(entry["path"], item["line"], word, suggestion)] * item["count"]
                )
        gate.verify_findings(rows, self.extra[1])
        for i, finding in enumerate(rows):
            path, line, word, suggestion = finding
            for replacement in (
                None,
                (path, line + 1, word, suggestion),
                (path, line, word + "x", suggestion),
                (path, line, word, suggestion + "x"),
            ):
                candidate = rows[:i] + rows[i + 1 :]
                if replacement is not None:
                    candidate.insert(i, replacement)
                with (
                    self.subTest(i=i, replacement=replacement),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_findings(candidate, self.extra[1])
            with self.subTest(extra=i), self.assertRaises(ValueError):
                gate.verify_findings(rows + [finding], self.extra[1])

    def test_source_and_both_frozen_proofs_reject_index_and_working_byte_changes(self):
        paths = sorted(
            set(gate.RESEARCH_CONTINUATION_SOURCES)
            | set(gate.RESEARCH_CONTINUATION_FROZEN_SOURCES)
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(
                ["git", "config", "core.autocrlf", "false"], cwd=root, check=True
            )
            bindings = {path: self.extra[0][path] for path in paths}
            for path in paths:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((self.root / path).read_bytes())
            subprocess.run(["git", "add", "--", *paths], cwd=root, check=True)
            gate.verify_files(root, bindings)
            for path in paths:
                target = root / path
                original = target.read_bytes()
                target.write_bytes(original + b" ")
                with (
                    self.subTest(path=path, staged=False),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_files(root, bindings)
                subprocess.run(["git", "add", "--", path], cwd=root, check=True)
                with (
                    self.subTest(path=path, staged=True),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_files(root, bindings)
                target.write_bytes(original)
                subprocess.run(["git", "add", "--", path], cwd=root, check=True)
                gate.verify_files(root, bindings)

    def test_combination_rejects_overlap_or_changed_scanner_configuration(self):
        extra_files, extra_expected, extra_warnings = self.extra
        overlap = next(
            path for path in self.prior[0] if path not in gate.CURRENT_CONFIG_PATHS
        )
        for altered in (
            ({**extra_files, ".codespellrc": "0" * 40}, extra_expected, extra_warnings),
            (
                {**extra_files, overlap: self.prior[0][overlap]},
                extra_expected,
                extra_warnings,
            ),
            (extra_files, extra_expected + self.prior[1], extra_warnings),
        ):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                gate.combine_current_reviews(self.prior, altered)

    def test_superseded_readme_binding_and_coordinate_cannot_be_reaccepted(self):
        path = (
            "research/ndu_portfolio_continuation_20261229/"
            "marked_event_cost_closure_20270101/README_ZH.md"
        )
        current = next(
            entry for entry in self.review["entries"] if entry["path"] == path
        )
        self.assertEqual(current["blob"], "b5ce3a8126f51c172459f61c6e5e1992e7f15d1a")
        self.assertEqual(current["diagnostics"][0]["line"], 144)
        variants = []
        for old_source, old_coordinate in ((True, True), (False, True)):
            changed = json.loads(self.data)
            entry = next(item for item in changed["entries"] if item["path"] == path)
            if old_source:
                entry["blob"] = entry["origin_blob"] = (
                    "3538b098d0c751b1e008b22457564c1d0172d4cb"
                )
            if old_coordinate:
                entry["diagnostics"][0]["line"] = 121
            variants.append(changed)
        changed = json.loads(self.data)
        changed["source_commit"] = "565e0daa7b861b4f1d2f731a4bc57c58f8fe5570"
        variants.append(changed)
        changed = json.loads(self.data)
        old_entry = json.loads(json.dumps(current))
        old_entry["blob"] = old_entry["origin_blob"] = (
            "3538b098d0c751b1e008b22457564c1d0172d4cb"
        )
        old_entry["diagnostics"][0]["line"] = 121
        changed["entries"].append(old_entry)
        variants.append(changed)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_research_continuation_review(
                    data, hashlib.sha256(data).hexdigest()
                )


class MainTransportReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.data = (self.root / gate.CURRENT_MAIN_TRANSPORT_PATH).read_bytes()
        self.review = json.loads(self.data)
        self.extra = gate.load_main_transport_review(
            self.data, gate.CURRENT_MAIN_TRANSPORT_DIGEST
        )
        original = ResearchContinuationReviewTests(
            "test_preserves_all_prior_bindings_counts_and_warning_scope"
        )
        original.setUp()
        self.prior = gate.combine_current_reviews(original.prior, original.extra)

    def test_preserves_every_prior_source_finding_and_warning_binding(self):
        before = tuple(part.copy() for part in self.prior)
        combined = gate.combine_current_reviews(self.prior, self.extra)
        self.assertEqual(self.prior, before)
        self.assertEqual(sum(self.prior[1].values()), 957)
        self.assertEqual(sum(self.extra[1].values()), 26)
        self.assertEqual(sum(combined[1].values()), 983)
        self.assertEqual(self.extra[2], Counter())
        self.assertEqual(combined[2], self.prior[2])
        for path, identity in self.prior[0].items():
            self.assertEqual(combined[0][path], identity)
        self.assertEqual(
            set(self.extra[0]) - gate.CURRENT_CONFIG_PATHS,
            set(gate.MAIN_TRANSPORT_SOURCES),
        )
        self.assertEqual(
            self.review["integrity_review_sha256"],
            gate.MAIN_TRANSPORT_INTEGRITY_REVIEW,
        )

    def test_review_rejects_resealed_sources_coordinates_and_review_scope(self):
        with self.assertRaises(ValueError):
            gate.load_main_transport_review(
                self.data + b" ", gate.CURRENT_MAIN_TRANSPORT_DIGEST
            )
        variants = []
        for key, value in (
            ("source_commit", "0" * 40),
            ("source_tree", "0" * 40),
            ("integrity_review_sha256", "0" * 64),
            ("prior_review_sha256", {}),
            ("also_accept", "unreviewed source"),
            (
                "existing_encoding_warnings",
                [
                    {
                        "path": self.review["entries"][0]["path"],
                        "blob": self.review["entries"][0]["blob"],
                        "from_encoding": "utf-8",
                        "to_encoding": "iso-8859-1",
                        "count": 1,
                    }
                ],
            ),
        ):
            value_copy = json.loads(self.data)
            value_copy[key] = value
            variants.append(value_copy)
        for key, value in (
            ("path", "research/other/source.json"),
            ("blob", "0" * 40),
            ("origin_blob", "0" * 40),
            ("origin_commit", "0" * 40),
            ("review_basis", "other evidence"),
            ("review_note", ""),
        ):
            value_copy = json.loads(self.data)
            value_copy["entries"][0][key] = value
            variants.append(value_copy)
        for key, value in (
            ("line", 1),
            ("count", 2),
            ("diagnostic_sha256", "0" * 64),
        ):
            value_copy = json.loads(self.data)
            value_copy["entries"][0]["diagnostics"][0][key] = value
            variants.append(value_copy)
        value_copy = json.loads(self.data)
        value_copy["entries"][0] = value_copy["entries"][1]
        variants.append(value_copy)
        value_copy = json.loads(self.data)
        value_copy["entries"].append(value_copy["entries"][0])
        variants.append(value_copy)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_main_transport_review(data, hashlib.sha256(data).hexdigest())

    def test_each_finding_rejects_missing_extra_or_moved_diagnostic(self):
        reviewed = [
            (
                "research/cell_system_review_20261231/gaussian_causal_forecast_r2/SOURCE_PACKET_R1.original.json",
                270,
                "U" + "e",
                "Use, Due",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                9,
                "n" + "d",
                "and, 2nd",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                9,
                "h" + "s" + "A",
                "has",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                21,
                "C" + "O" + "O",
                "COUP",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                21,
                "o" + "t",
                "to, of, or, not, it",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                21,
                "t" + "H" + "q",
                "the",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                21,
                "N" + "d",
                "And, 2nd",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                33,
                "c" + "o" + "O",
                "coup",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                33,
                "M" + "e" + "U",
                "menu",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                33,
                "w" + "H" + "L" + "E",
                "while",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                33,
                "N" + "d",
                "And, 2nd",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                33,
                "b" + "u",
                "by, be, but, bug, bun, bud, buy, bum",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                33,
                "3" + "N" + "d",
                "3rd",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                45,
                "P" + "T" + "D",
                "PDF",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                45,
                "d" + "E" + "D",
                "dead",
                2,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                45,
                "M" + "I" + "S",
                "MISS, MIST",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                45,
                "n" + "D",
                "and, 2nd",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                45,
                "l" + "K" + "E",
                "like",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json",
                45,
                "T" + "r" + "E",
                "tree, the",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/SOURCE_PACKET_R0.json",
                17,
                "o" + "t",
                "to, of, or, not, it",
                3,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/source/review_saved.py",
                206,
                "o" + "t",
                "to, of, or, not, it",
                1,
            ),
            (
                "research/cell_system_review_20261231/fee_risk_saved_independent_r0/source/review_saved.py",
                208,
                "o" + "t",
                "to, of, or, not, it",
                2,
            ),
        ]
        rows = []
        for path, line, word, suggestion, count in reviewed:
            key = (path, line, gate.diagnostic_digest(word, suggestion))
            self.assertEqual(self.extra[1][key], count)
            rows.extend([(path, line, word, suggestion)] * count)
        self.assertEqual(len(rows), 26)
        gate.verify_findings(rows, self.extra[1])
        for i, (path, line, word, suggestion) in enumerate(rows):
            for replacement in (
                None,
                (path, line + 1, word, suggestion),
                (path, line, word + "x", suggestion),
                (path, line, word, suggestion + "x"),
            ):
                changed = rows[:i] + rows[i + 1 :]
                if replacement is not None:
                    changed.insert(i, replacement)
                with (
                    self.subTest(i=i, replacement=replacement),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_findings(changed, self.extra[1])
            with self.subTest(extra=i), self.assertRaises(ValueError):
                gate.verify_findings(rows + [rows[i]], self.extra[1])

    def test_all_source_files_reject_worktree_and_index_changes(self):
        paths = sorted(gate.MAIN_TRANSPORT_SOURCES)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(
                ["git", "config", "core.autocrlf", "false"], cwd=root, check=True
            )
            bindings = {path: self.extra[0][path] for path in paths}
            for path in paths:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((self.root / path).read_bytes())
            subprocess.run(["git", "add", "--", *paths], cwd=root, check=True)
            gate.verify_files(root, bindings)
            for path in paths:
                target = root / path
                original = target.read_bytes()
                target.write_bytes(original + b" ")
                with (
                    self.subTest(path=path, staged=False),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_files(root, bindings)
                subprocess.run(["git", "add", "--", path], cwd=root, check=True)
                with (
                    self.subTest(path=path, staged=True),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_files(root, bindings)
                target.write_bytes(original)
                subprocess.run(["git", "add", "--", path], cwd=root, check=True)
                gate.verify_files(root, bindings)

    def test_combination_rejects_overlap_and_different_scanner_configuration(self):
        files, expected, warnings = self.extra
        overlap = next(
            path for path in self.prior[0] if path not in gate.CURRENT_CONFIG_PATHS
        )
        for altered in (
            ({**files, ".codespellrc": "0" * 40}, expected, warnings),
            ({**files, overlap: self.prior[0][overlap]}, expected, warnings),
            (files, expected + self.prior[1], warnings),
        ):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                gate.combine_current_reviews(self.prior, altered)


class HistoricalSourceEvolutionTests(unittest.TestCase):
    def setUp(self):
        self.repository = Path(__file__).resolve().parents[1]
        self.data = (self.repository / gate.HISTORICAL_EVOLUTION_PATH).read_bytes()
        self.entry = gate.load_historical_source_evolution(
            self.data, gate.HISTORICAL_EVOLUTION_DIGEST
        )

    def fixture(self, root):
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        for name in (self.entry["path"], self.entry["retained_path"]):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((self.repository / name).read_bytes())
        subprocess.run(["git", "add", "--", "."], cwd=root, check=True)

    def test_evolution_replays_the_complete_sealed_document_without_changing_ledger(
        self,
    ):
        ledger = self.repository / "scripts/codespell_evidence_ledger.json"
        original = ledger.read_bytes()
        files, expected, warnings = gate.load_ledger(original, gate.LEDGER_DIGEST)
        sources, bindings = gate.historical_replay_plan(files)
        before = (
            dict(files),
            dict(sources),
            dict(bindings),
            expected.copy(),
            dict(warnings),
        )
        evolved_sources, evolved_bindings = gate.apply_historical_source_evolution(
            files, sources, bindings, self.entry
        )
        path = self.entry["path"]
        retained = self.entry["retained_path"]
        self.assertEqual((files, sources, bindings, expected, warnings), before)
        self.assertEqual(evolved_sources, {**sources, path: retained})
        self.assertEqual(
            evolved_bindings,
            {**bindings, path: self.entry["current_blob"], retained: files[path]},
        )
        selected = Counter(
            {key: count for key, count in expected.items() if key[0] == path}
        )
        ledger_entry = next(
            row for row in json.loads(original)["entries"] if row["path"] == path
        )
        self.assertEqual(
            selected,
            Counter(
                {
                    (path, row["line"], row["diagnostic_sha256"]): row["count"]
                    for row in ledger_entry["diagnostics"]
                }
            ),
        )
        self.assertEqual(ledger.read_bytes(), original)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.fixture(root)
            gate.verify_historical_source_evolution(root, self.entry)
            gate.materialize_historical_replay(
                root, root / "replay", {path: files[path]}, {path: retained}
            )
            self.assertEqual(
                (root / "replay" / path).read_bytes(), (root / retained).read_bytes()
            )
            self.assertEqual(
                (root / path).read_bytes(), (self.repository / path).read_bytes()
            )

    def test_evolution_rejects_review_changes_and_unsealed_paths(self):
        with self.assertRaises(ValueError):
            gate.load_historical_source_evolution(
                self.data + b" ", gate.HISTORICAL_EVOLUTION_DIGEST
            )
        for change in (
            {"path": "unreviewed/document.md"},
            {"reviewed_blob": "0" * 40},
            {"current_blob": self.entry["reviewed_blob"]},
            {"retained_path": "../outside.bin"},
            {"retained_path": self.entry["path"]},
            {"insert_after_line": True},
            {"inserted_lines": 5},
            {"inserted_bytes": 0},
            {"skip": True},
        ):
            review = json.loads(self.data)
            review["entry"].update(change)
            data = json.dumps(review).encode()
            with self.subTest(change=change), self.assertRaises(ValueError):
                gate.load_historical_source_evolution(
                    data, hashlib.sha256(data).hexdigest()
                )
        for field in ("source_commit", "ledger_sha256"):
            review = json.loads(self.data)
            review[field] = "0" * len(review[field])
            data = json.dumps(review).encode()
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate.load_historical_source_evolution(
                    data, hashlib.sha256(data).hexdigest()
                )

    def test_evolution_cannot_alias_sources_or_replace_an_unsealed_replay(self):
        ledger = (
            self.repository / "scripts/codespell_evidence_ledger.json"
        ).read_bytes()
        files, _, _ = gate.load_ledger(ledger, gate.LEDGER_DIGEST)
        sources, bindings = gate.historical_replay_plan(files)
        path = self.entry["path"]
        retained = self.entry["retained_path"]
        original = gate.HISTORICAL_REPLAY[path]["source"]
        cases = (
            ({**files, path: "0" * 40}, sources, bindings),
            (files, {**sources, path: original}, bindings),
            (files, sources, {**bindings, original: "0" * 40}),
            ({**files, retained: files[path]}, sources, bindings),
            (files, sources, {**bindings, retained: files[path]}),
            (files, {**sources, "another.md": retained}, bindings),
        )
        for inputs in cases:
            with self.subTest(inputs=inputs), self.assertRaises(ValueError):
                gate.apply_historical_source_evolution(*inputs, self.entry)

    def test_evolution_rejects_staged_and_unstaged_changes_to_either_generation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.fixture(root)
            for name in (self.entry["path"], self.entry["retained_path"]):
                original = (root / name).read_bytes()
                for staged in (False, True):
                    (root / name).write_bytes(original + b"Changed source.\n")
                    if staged:
                        subprocess.run(["git", "add", "--", name], cwd=root, check=True)
                    with (
                        self.subTest(name=name, staged=staged),
                        self.assertRaises(ValueError),
                    ):
                        gate.verify_historical_source_evolution(root, self.entry)
                    (root / name).write_bytes(original)
                    subprocess.run(["git", "add", "--", name], cwd=root, check=True)
                    gate.verify_historical_source_evolution(root, self.entry)

    def test_evolution_never_accepts_the_old_live_document_as_a_second_version(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.fixture(root)
            (root / self.entry["path"]).write_bytes(
                (root / self.entry["retained_path"]).read_bytes()
            )
            subprocess.run(
                ["git", "add", "--", self.entry["path"]], cwd=root, check=True
            )
            with self.assertRaises(ValueError):
                gate.verify_historical_source_evolution(root, self.entry)

    def test_evolution_requires_real_files_and_the_exact_inserted_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.fixture(root)
            retained = root / self.entry["retained_path"]
            original = retained.read_bytes()
            retained.unlink()
            with self.assertRaises((OSError, ValueError)):
                gate.verify_historical_source_evolution(root, self.entry)
            substitute = root / "same-bytes.bin"
            substitute.write_bytes(original)
            retained.symlink_to(substitute)
            with self.assertRaises(ValueError):
                gate.verify_historical_source_evolution(root, self.entry)
            retained.unlink()
            retained.write_bytes(original)
            for change in ({"inserted_sha256": "0" * 64}, {"insert_after_line": 2}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    gate.verify_historical_source_evolution(
                        root, {**self.entry, **change}
                    )

    def test_evolution_proof_rejects_replacing_any_part_of_the_original_document(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.fixture(root)
            path = root / self.entry["path"]
            current = path.read_bytes()
            changed = current[:-1] + b"!"
            path.write_bytes(changed)
            subprocess.run(
                ["git", "add", "--", self.entry["path"]], cwd=root, check=True
            )
            forged = {
                **self.entry,
                "current_blob": HistoricalReplayTests.blob(changed),
                "current_sha256": hashlib.sha256(changed).hexdigest(),
            }
            with self.assertRaisesRegex(ValueError, "changes the reviewed document"):
                gate.verify_historical_source_evolution(root, forged)

    def test_new_retained_source_survives_line_ending_conversion(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.fixture(root)
            subprocess.run(
                ["git", "config", "core.autocrlf", "true"], cwd=root, check=True
            )
            (root / ".gitattributes").write_bytes(
                (self.repository / ".gitattributes").read_bytes()
            )
            source = self.entry["retained_path"]
            original = (root / source).read_bytes()
            subprocess.run(
                ["git", "add", "--", ".gitattributes", source], cwd=root, check=True
            )
            (root / source).unlink()
            subprocess.run(
                ["git", "checkout-index", "--", source], cwd=root, check=True
            )
            self.assertEqual((root / source).read_bytes(), original)
            self.assertEqual(
                gate.actual_blob(root, source), self.entry["reviewed_blob"]
            )


class MainResearchScanReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.data = (self.root / gate.CURRENT_MAIN_RESEARCH_PATH).read_bytes()
        self.review = gate.load_main_research_review(
            self.data, gate.CURRENT_MAIN_RESEARCH_DIGEST
        )
        self.prior = gate.load_current_review(
            (self.root / gate.CURRENT_REVIEW_PATH).read_bytes(),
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
            (
                gate.load_source_capsule_review,
                gate.CURRENT_SOURCE_CAPSULE_PATH,
                gate.CURRENT_SOURCE_CAPSULE_DIGEST,
                gate.combine_current_reviews,
            ),
        ):
            self.prior = combine(
                self.prior, loader((self.root / path).read_bytes(), digest)
            )

    def test_research_addition_preserves_all_prior_sources_findings_and_warnings(self):
        before = tuple(dict(part) for part in self.prior)
        combined = gate.combine_current_reviews(self.prior, self.review)
        self.assertEqual(sum(self.prior[1].values()), 875)
        self.assertEqual(len(self.prior[2]), 16)
        self.assertEqual(len(self.review[0]) - len(gate.CURRENT_CONFIG_PATHS), 14)
        self.assertEqual(sum(self.review[1].values()), 108)
        self.assertFalse(self.review[2])
        self.assertEqual(sum(combined[1].values()), 983)
        self.assertEqual(tuple(dict(part) for part in self.prior), before)
        self.assertEqual(combined[0], {**self.prior[0], **self.review[0]})
        self.assertEqual(combined[1] - self.prior[1], self.review[1])
        self.assertFalse(self.prior[1] - combined[1])
        self.assertEqual(combined[2], self.prior[2])

    def test_research_review_seal_rejects_modified_source_and_diagnostic_identity(self):
        with self.assertRaises(ValueError):
            gate.load_main_research_review(
                self.data + b" ", gate.CURRENT_MAIN_RESEARCH_DIGEST
            )
        for field, replacement in (
            ("blob", "0" * 40),
            ("path", "another/source.json"),
            ("review_note", "another review"),
        ):
            value = json.loads(self.data)
            value["entries"][0][field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate.load_main_research_review(
                    json.dumps(value).encode(), gate.CURRENT_MAIN_RESEARCH_DIGEST
                )
        value = json.loads(self.data)
        value["entries"][0]["diagnostics"][0]["diagnostic_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            gate.load_main_research_review(
                json.dumps(value).encode(), gate.CURRENT_MAIN_RESEARCH_DIGEST
            )

    def test_research_review_requires_exact_source_and_every_prior_partition(self):
        variants = []
        value = json.loads(self.data)
        value["source_commit"] = "0" * 40
        variants.append(value)
        for path in json.loads(self.data)["prior_review_sha256"]:
            value = json.loads(self.data)
            value["prior_review_sha256"][path] = "0" * 64
            variants.append(value)
        value = json.loads(self.data)
        del value["prior_review_sha256"][gate.CURRENT_SOURCE_CAPSULE_PATH]
        variants.append(value)
        value = json.loads(self.data)
        value["prior_review_sha256"]["unreviewed.json"] = "0" * 64
        variants.append(value)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_main_research_review(data, hashlib.sha256(data).hexdigest())

    def test_research_review_scope_and_lexical_basis_cannot_expand(self):
        variants = []
        for field, replacement in (
            ("review_note", ""),
            ("review_basis", "unreviewed prose"),
            ("path", "../outside.json"),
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
        value["entries"].append(dict(value["entries"][0]))
        variants.append(value)
        value = json.loads(self.data)
        value["entries"][0]["diagnostics"].append(
            dict(value["entries"][0]["diagnostics"][0])
        )
        variants.append(value)
        value = json.loads(self.data)
        value["existing_encoding_warnings"] = [
            {
                "path": "unexpected.bin",
                "blob": "0" * 40,
                "from_encoding": "utf-8",
                "to_encoding": "iso-8859-1",
                "count": 1,
            }
        ]
        variants.append(value)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_main_research_review(data, hashlib.sha256(data).hexdigest())

    def test_research_review_rejects_unknown_missing_excess_or_changed_coordinates(
        self,
    ):
        path = "tools/hcsn/retention_projection_r0/PROOF_ZH.md"
        finding = (path, 46, "b" + "U", "by, be, but, bug, bun, bud, buy, bum")
        selected = Counter(
            {key: count for key, count in self.review[1].items() if key[0] == path}
        )
        gate.verify_findings([finding, finding], selected)
        for findings in (
            [],
            [finding],
            [finding, finding, finding],
            [(path, 47, *finding[2:]), finding],
            [("another/source.md", *finding[1:]), finding],
            [(path, finding[1], "another-token", finding[3]), finding],
            [(path, finding[1], finding[2], "another suggestion"), finding],
            [finding, finding, ("unknown.md", 1, "new-token", "new suggestion")],
        ):
            with self.subTest(findings=findings), self.assertRaises(ValueError):
                gate.verify_findings(findings, selected)

    def test_research_review_cannot_overlap_prior_sources_or_change_configuration(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            gate.combine_current_reviews(self.review, self.review)
        for path in gate.CURRENT_CONFIG_PATHS:
            files = dict(self.review[0])
            files[path] = "0" * 40
            with self.subTest(path=path), self.assertRaises(ValueError):
                gate.combine_current_reviews(self.prior, (files, *self.review[1:]))
        files = dict(self.review[0])
        path = next(
            path for path in self.prior[0] if path not in gate.CURRENT_CONFIG_PATHS
        )
        files[path] = self.prior[0][path]
        with self.assertRaisesRegex(ValueError, "overlap"):
            gate.combine_current_reviews(self.prior, (files, *self.review[1:]))

    def test_research_source_binding_rejects_worktree_and_index_changes(self):
        path = "tools/hcsn/retention_projection_r0/PROOF_ZH.md"
        original = (self.root / path).read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            target = root / path
            target.parent.mkdir(parents=True)
            target.write_bytes(original)
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            bindings = {path: self.review[0][path]}
            gate.verify_files(root, bindings)
            target.write_bytes(original + b"\nChanged source.\n")
            with self.assertRaises(ValueError):
                gate.verify_files(root, bindings)
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            with self.assertRaises(ValueError):
                gate.verify_files(root, bindings)


class MainResearchFollowupReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.data = (self.root / gate.CURRENT_MAIN_RESEARCH_FOLLOWUP_PATH).read_bytes()
        self.review = gate.load_main_research_followup_review(
            self.data, gate.CURRENT_MAIN_RESEARCH_FOLLOWUP_DIGEST
        )
        earlier = MainResearchScanReviewTests()
        earlier.setUp()
        self.prior = gate.combine_current_reviews(earlier.prior, earlier.review)

    def test_followup_addition_preserves_all_prior_sources_findings_and_warnings(self):
        before = tuple(dict(part) for part in self.prior)
        combined = gate.combine_current_reviews(self.prior, self.review)
        self.assertEqual(sum(self.prior[1].values()), 983)
        self.assertEqual(len(self.prior[2]), 16)
        self.assertEqual(len(self.review[0]) - len(gate.CURRENT_CONFIG_PATHS), 3)
        self.assertEqual(sum(self.review[1].values()), 29)
        self.assertFalse(self.review[2])
        self.assertEqual(sum(combined[1].values()), 1012)
        self.assertEqual(tuple(dict(part) for part in self.prior), before)
        self.assertEqual(combined[0], {**self.prior[0], **self.review[0]})
        self.assertEqual(combined[1] - self.prior[1], self.review[1])
        self.assertFalse(self.prior[1] - combined[1])
        self.assertEqual(combined[2], self.prior[2])

    def test_followup_review_seal_rejects_modified_source_and_diagnostic_identity(self):
        with self.assertRaises(ValueError):
            gate.load_main_research_followup_review(
                self.data + b" ", gate.CURRENT_MAIN_RESEARCH_FOLLOWUP_DIGEST
            )
        for field, replacement in (
            ("blob", "0" * 40),
            ("path", "another/source.json"),
            ("review_note", "another review"),
        ):
            value = json.loads(self.data)
            value["entries"][0][field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate.load_main_research_followup_review(
                    json.dumps(value).encode(),
                    gate.CURRENT_MAIN_RESEARCH_FOLLOWUP_DIGEST,
                )
        value = json.loads(self.data)
        value["entries"][0]["diagnostics"][0]["diagnostic_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            gate.load_main_research_followup_review(
                json.dumps(value).encode(), gate.CURRENT_MAIN_RESEARCH_FOLLOWUP_DIGEST
            )

    def test_followup_review_requires_exact_source_and_every_prior_partition(self):
        variants = []
        value = json.loads(self.data)
        value["source_commit"] = "0" * 40
        variants.append(value)
        for path in json.loads(self.data)["prior_review_sha256"]:
            value = json.loads(self.data)
            value["prior_review_sha256"][path] = "0" * 64
            variants.append(value)
        value = json.loads(self.data)
        del value["prior_review_sha256"][gate.CURRENT_SOURCE_CAPSULE_PATH]
        variants.append(value)
        value = json.loads(self.data)
        value["prior_review_sha256"]["unreviewed.json"] = "0" * 64
        variants.append(value)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_main_research_followup_review(
                    data, hashlib.sha256(data).hexdigest()
                )

    def test_followup_review_scope_and_lexical_basis_cannot_expand(self):
        variants = []
        for field, replacement in (
            ("review_note", ""),
            ("review_basis", "unreviewed prose"),
            ("path", "../outside.json"),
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
        value["entries"].append(dict(value["entries"][0]))
        variants.append(value)
        value = json.loads(self.data)
        value["entries"][0]["diagnostics"].append(
            dict(value["entries"][0]["diagnostics"][0])
        )
        variants.append(value)
        value = json.loads(self.data)
        value["existing_encoding_warnings"] = [
            {
                "path": "unexpected.bin",
                "blob": "0" * 40,
                "from_encoding": "utf-8",
                "to_encoding": "iso-8859-1",
                "count": 1,
            }
        ]
        variants.append(value)
        for value in variants:
            data = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_main_research_followup_review(
                    data, hashlib.sha256(data).hexdigest()
                )

    def test_followup_review_rejects_unknown_missing_excess_or_changed_coordinates(
        self,
    ):
        path = "research/cell_system_review_20261231/temporal_secant_hia_q61_r1/proof/check_finite_edit.py"
        finding = (path, 58, "b" + "u", "by, be, but, bug, bun, bud, buy, bum")
        selected = Counter(
            {
                key: count
                for key, count in self.review[1].items()
                if key[0] == path and key[1] == 58
            }
        )
        gate.verify_findings([finding, finding], selected)
        for findings in (
            [],
            [finding],
            [finding, finding, finding],
            [(path, 59, *finding[2:]), finding],
            [("another/source.md", *finding[1:]), finding],
            [(path, finding[1], "another-token", finding[3]), finding],
            [(path, finding[1], finding[2], "another suggestion"), finding],
            [finding, finding, ("unknown.md", 1, "new-token", "new suggestion")],
        ):
            with self.subTest(findings=findings), self.assertRaises(ValueError):
                gate.verify_findings(findings, selected)

    def test_followup_review_cannot_overlap_prior_sources_or_change_configuration(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            gate.combine_current_reviews(self.review, self.review)
        for path in gate.CURRENT_CONFIG_PATHS:
            files = dict(self.review[0])
            files[path] = "0" * 40
            with self.subTest(path=path), self.assertRaises(ValueError):
                gate.combine_current_reviews(self.prior, (files, *self.review[1:]))
        files = dict(self.review[0])
        path = next(
            path for path in self.prior[0] if path not in gate.CURRENT_CONFIG_PATHS
        )
        files[path] = self.prior[0][path]
        with self.assertRaisesRegex(ValueError, "overlap"):
            gate.combine_current_reviews(self.prior, (files, *self.review[1:]))

    def test_followup_source_binding_rejects_worktree_and_index_changes(self):
        path = "research/cell_system_review_20261231/temporal_secant_hia_q61_r1/proof/check_finite_edit.py"
        original = (self.root / path).read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            target = root / path
            target.parent.mkdir(parents=True)
            target.write_bytes(original)
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            bindings = {path: self.review[0][path]}
            gate.verify_files(root, bindings)
            target.write_bytes(original + b"\nChanged source.\n")
            with self.assertRaises(ValueError):
                gate.verify_files(root, bindings)
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            with self.assertRaises(ValueError):
                gate.verify_files(root, bindings)


class MainResearchSharedSourceCombinationTests(unittest.TestCase):
    def setUp(self):
        earlier = MainTransportReviewTests()
        earlier.setUp()
        self.current = gate.combine_current_reviews(earlier.prior, earlier.extra)
        root = Path(__file__).resolve().parents[1]
        self.research = gate.load_main_research_review(
            (root / gate.CURRENT_MAIN_RESEARCH_PATH).read_bytes(),
            gate.CURRENT_MAIN_RESEARCH_DIGEST,
        )
        self.followup = gate.load_main_research_followup_review(
            (root / gate.CURRENT_MAIN_RESEARCH_FOLLOWUP_PATH).read_bytes(),
            gate.CURRENT_MAIN_RESEARCH_FOLLOWUP_DIGEST,
        )

    @staticmethod
    def copy_review(review):
        return dict(review[0]), Counter(review[1]), Counter(review[2])

    def test_exact_shared_sources_are_counted_once_without_mutating_inputs(self):
        before = self.copy_review(self.current), self.copy_review(self.research)
        shared = (
            self.current[0].keys() & self.research[0].keys()
        ) - gate.CURRENT_CONFIG_PATHS
        self.assertEqual(len(shared), 9)
        self.assertEqual(
            {path: self.current[0][path] for path in shared},
            gate.MAIN_RESEARCH_SHARED_SOURCES,
        )
        repeated = Counter(
            {key: count for key, count in self.research[1].items() if key[0] in shared}
        )
        self.assertEqual(sum(repeated.values()), 75)
        self.assertEqual(sum(self.current[1].values()), 983)
        self.assertEqual(sum(self.research[1].values()), 108)
        combined = gate.combine_main_research_review(self.current, self.research)
        remaining = Counter(
            {
                key: count
                for key, count in self.research[1].items()
                if key[0] not in shared
            }
        )
        self.assertEqual(combined[0], {**self.current[0], **self.research[0]})
        self.assertEqual(combined[1], self.current[1] + remaining)
        self.assertEqual(combined[2], self.current[2])
        self.assertEqual(sum(combined[1].values()), 1016)
        self.assertEqual(sum(combined[2].values()), 16)
        for key, count in repeated.items():
            with self.subTest(key=key):
                self.assertEqual(combined[1][key], count)
        final = gate.combine_current_reviews(combined, self.followup)
        self.assertEqual(sum(self.followup[1].values()), 29)
        self.assertEqual(sum(final[1].values()), 1045)
        self.assertEqual(final[1] - combined[1], self.followup[1])
        self.assertEqual(final[2], combined[2])
        self.assertEqual((self.current, self.research), before)

    def test_missing_shared_source_is_rejected_from_either_or_both_reviews(self):
        for path in gate.MAIN_RESEARCH_SHARED_SOURCES:
            for sides in ((0,), (1,), (0, 1)):
                reviews = [
                    self.copy_review(self.current),
                    self.copy_review(self.research),
                ]
                for side in sides:
                    del reviews[side][0][path]
                with (
                    self.subTest(path=path, sides=sides),
                    self.assertRaisesRegex(ValueError, "shared source scope changed"),
                ):
                    gate.combine_main_research_review(*reviews)

    def test_extra_matching_source_overlap_is_rejected(self):
        path = next(path for path in self.research[0] if path not in self.current[0])
        current = self.copy_review(self.current)
        current[0][path] = self.research[0][path]
        current[1].update(
            {key: count for key, count in self.research[1].items() if key[0] == path}
        )
        with self.assertRaisesRegex(ValueError, "shared source scope changed"):
            gate.combine_main_research_review(current, self.research)
        current = self.copy_review(self.current)
        research = self.copy_review(self.research)
        unknown = "unreviewed/shared-source.json"
        for review in (current, research):
            review[0][unknown] = "1" * 40
        with self.assertRaisesRegex(ValueError, "shared source scope changed"):
            gate.combine_main_research_review(current, research)

    def test_shared_object_identity_is_fixed_on_either_or_both_sides(self):
        for path in gate.MAIN_RESEARCH_SHARED_SOURCES:
            for sides in ((0,), (1,), (0, 1)):
                reviews = [
                    self.copy_review(self.current),
                    self.copy_review(self.research),
                ]
                for side in sides:
                    reviews[side][0][path] = "0" * 40
                with (
                    self.subTest(path=path, sides=sides),
                    self.assertRaisesRegex(
                        ValueError, "shared main research source bytes"
                    ),
                ):
                    gate.combine_main_research_review(*reviews)

    def test_every_shared_diagnostic_count_digest_line_and_entry_is_required(self):
        for path in gate.MAIN_RESEARCH_SHARED_SOURCES:
            for side in (0, 1):
                for change in ("count", "digest", "line", "missing", "extra"):
                    reviews = [
                        self.copy_review(self.current),
                        self.copy_review(self.research),
                    ]
                    expected = reviews[side][1]
                    key = next(key for key in expected if key[0] == path)
                    if change == "count":
                        expected[key] += 1
                    elif change == "missing":
                        del expected[key]
                    else:
                        replacement = (
                            key[0],
                            key[1] + 1 if change in ("line", "extra") else key[1],
                            "0" * 64 if change in ("digest", "extra") else key[2],
                        )
                        if change == "extra":
                            expected[replacement] += 1
                        else:
                            expected[replacement] += expected.pop(key)
                    with (
                        self.subTest(path=path, side=side, change=change),
                        self.assertRaisesRegex(ValueError, "complete diagnostics"),
                    ):
                        gate.combine_main_research_review(*reviews)

    def test_shared_source_cannot_lose_all_diagnostics_on_both_sides(self):
        for path in gate.MAIN_RESEARCH_SHARED_SOURCES:
            reviews = [
                self.copy_review(self.current),
                self.copy_review(self.research),
            ]
            for review in reviews:
                for key in list(review[1]):
                    if key[0] == path:
                        del review[1][key]
            with (
                self.subTest(path=path),
                self.assertRaisesRegex(ValueError, "complete diagnostics"),
            ):
                gate.combine_main_research_review(*reviews)

    def test_shared_warning_change_is_rejected_on_either_or_both_sides(self):
        for path in gate.MAIN_RESEARCH_SHARED_SOURCES:
            for sides in ((0,), (1,), (0, 1)):
                reviews = [
                    self.copy_review(self.current),
                    self.copy_review(self.research),
                ]
                for side in sides:
                    reviews[side][2][path] = 1
                with (
                    self.subTest(path=path, sides=sides),
                    self.assertRaisesRegex(ValueError, "warnings differ"),
                ):
                    gate.combine_main_research_review(*reviews)

    def test_changed_or_missing_configuration_is_rejected(self):
        for path in gate.CURRENT_CONFIG_PATHS:
            for side in (0, 1):
                for change in ("identity", "missing"):
                    reviews = [
                        self.copy_review(self.current),
                        self.copy_review(self.research),
                    ]
                    if change == "identity":
                        reviews[side][0][path] = "0" * 40
                    else:
                        del reviews[side][0][path]
                    with (
                        self.subTest(path=path, side=side, change=change),
                        self.assertRaisesRegex(ValueError, "configuration"),
                    ):
                        gate.combine_main_research_review(*reviews)

    def test_unrelated_diagnostic_and_warning_overlap_remain_rejected(self):
        shared = gate.MAIN_RESEARCH_SHARED_SOURCES
        research = self.copy_review(self.research)
        key = next(
            key
            for key in self.current[1]
            if key[0] not in shared and key[0] not in self.research[0]
        )
        research[1][key] = self.current[1][key]
        with self.assertRaisesRegex(ValueError, "overlap"):
            gate.combine_main_research_review(self.current, research)
        research = self.copy_review(self.research)
        path = next(iter(self.current[2]))
        research[2][path] = self.current[2][path]
        with self.assertRaisesRegex(ValueError, "overlap"):
            gate.combine_main_research_review(self.current, research)

    def test_general_and_existing_main_sync_combiners_still_reject_this_overlap(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            gate.combine_current_reviews(self.current, self.research)
        with self.assertRaisesRegex(ValueError, "unreviewed shared source"):
            gate.combine_main_sync_review(self.current, self.research)


class MainSourceCustodyReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.data = (self.root / gate.CURRENT_MAIN_CUSTODY_PATH).read_bytes()
        self.document = json.loads(self.data)
        self.review = gate.load_main_custody_review(
            self.data, gate.CURRENT_MAIN_CUSTODY_DIGEST
        )

    def changed(self, document):
        data = json.dumps(document).encode()
        return gate.load_main_custody_review(data, hashlib.sha256(data).hexdigest())

    def earlier(self):
        def read(path):
            return (self.root / path).read_bytes()

        result = gate.load_current_review(
            read(gate.CURRENT_REVIEW_PATH), gate.CURRENT_REVIEW_DIGEST
        )
        for prefix, loader, combine in (
            (
                "CURRENT_SUPPLEMENT",
                gate.load_current_supplement,
                gate.combine_current_reviews,
            ),
            (
                "CURRENT_INTEGRATION",
                gate.load_integration_review,
                gate.combine_current_reviews,
            ),
            (
                "CURRENT_MAIN_SYNC",
                gate.load_main_sync_review,
                gate.combine_main_sync_review,
            ),
            (
                "CURRENT_MAIN_CONTINUATION",
                gate.load_main_continuation_review,
                gate.combine_current_reviews,
            ),
            (
                "CURRENT_SOURCE_CAPSULE",
                gate.load_source_capsule_review,
                gate.combine_current_reviews,
            ),
            (
                "CURRENT_CONSOLIDATION",
                gate.load_consolidation_review,
                gate.combine_current_reviews,
            ),
            (
                "CURRENT_RESEARCH_CONTINUATION",
                gate.load_research_continuation_review,
                gate.combine_current_reviews,
            ),
            (
                "CURRENT_MAIN_TRANSPORT",
                gate.load_main_transport_review,
                gate.combine_current_reviews,
            ),
            (
                "CURRENT_MAIN_RESEARCH",
                gate.load_main_research_review,
                gate.combine_main_research_review,
            ),
            (
                "CURRENT_MAIN_RESEARCH_FOLLOWUP",
                gate.load_main_research_followup_review,
                gate.combine_current_reviews,
            ),
        ):
            result = combine(
                result,
                loader(
                    read(getattr(gate, prefix + "_PATH")),
                    getattr(gate, prefix + "_DIGEST"),
                ),
            )
        return result

    def test_exact_partition_preserves_all_earlier_sources_and_counts(self):
        prior = self.earlier()
        before = (dict(prior[0]), Counter(prior[1]), Counter(prior[2]))
        combined = gate.combine_current_reviews(prior, self.review)
        self.assertEqual(prior, before)
        self.assertEqual(sum(prior[1].values()), 1045)
        self.assertEqual(sum(prior[2].values()), 16)
        self.assertEqual(sum(self.review[1].values()), 272)
        self.assertEqual(sum(self.review[2].values()), 1)
        self.assertEqual(sum(combined[1].values()), 1317)
        self.assertEqual(sum(combined[2].values()), 17)
        self.assertEqual(
            set(self.review[0]) - gate.CURRENT_CONFIG_PATHS,
            set(gate.CURRENT_MAIN_CUSTODY_SOURCES),
        )
        self.assertFalse(prior[1].keys() & self.review[1].keys())
        self.assertFalse(prior[2].keys() & self.review[2].keys())
        for path, blob in prior[0].items():
            self.assertEqual(combined[0][path], blob)

    def test_changed_bytes_and_finding_coordinates_reject_original_seal(self):
        for change in ("whitespace", "line", "digest", "count"):
            document = json.loads(self.data)
            finding = document["entries"][0]["diagnostics"][0]
            if change == "line":
                finding["line"] += 1
            elif change == "digest":
                finding["diagnostic_sha256"] = "0" * 64
            elif change == "count":
                finding["count"] += 1
            data = (
                self.data + b" "
                if change == "whitespace"
                else json.dumps(document).encode()
            )
            with self.subTest(change=change), self.assertRaises(ValueError):
                gate.load_main_custody_review(data, gate.CURRENT_MAIN_CUSTODY_DIGEST)

    def test_source_scope_and_blob_cannot_be_replaced(self):
        for change in ("missing", "extra", "path", "blob", "duplicate"):
            document = json.loads(self.data)
            if change == "missing":
                document["entries"].pop()
            elif change == "extra":
                document["entries"].append(dict(document["entries"][0]))
            elif change == "path":
                document["entries"][0]["path"] = "scripts/.venv/unreviewed.json"
            elif change == "blob":
                document["entries"][0]["blob"] = "0" * 40
            else:
                document["entries"][1] = dict(document["entries"][0])
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.changed(document)

    def test_source_and_prior_review_identities_are_exact(self):
        for field in ("source_commit", "source_tree", "prior_review_sha256"):
            document = json.loads(self.data)
            document[field] = {} if field == "prior_review_sha256" else "0" * 40
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.changed(document)
        document = json.loads(self.data)
        document["unexpected_field"] = True
        with self.assertRaises(ValueError):
            self.changed(document)

    def test_carrier_and_lexical_proof_bindings_cannot_drift(self):
        for field in ("source_bindings", "review_evidence"):
            document = json.loads(self.data)
            document[field] = {}
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.changed(document)
        document = json.loads(self.data)
        path = next(iter(document["source_bindings"]))
        document["source_bindings"][path] = "0" * 40
        with self.assertRaises(ValueError):
            self.changed(document)

    def test_warning_is_only_the_fixed_binary_fallback(self):
        for change in ("missing", "duplicate", "path", "blob", "count", "encoding"):
            document = json.loads(self.data)
            warnings = document["existing_encoding_warnings"]
            if change == "missing":
                warnings.clear()
            elif change == "duplicate":
                warnings.append(dict(warnings[0]))
            elif change == "path":
                warnings[0]["path"] = (
                    "hia/tests/fixtures/intuition_distribution/original_inputs.bin.zlib"
                )
            elif change == "blob":
                warnings[0]["blob"] = "0" * 40
            elif change == "count":
                warnings[0]["count"] = 2
            else:
                warnings[0]["to_encoding"] = "utf-8"
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.changed(document)

    def test_diagnostic_shape_count_and_review_basis_remain_exact(self):
        for change in ("line", "digest", "count", "extra", "missing", "basis", "note"):
            document = json.loads(self.data)
            entry = document["entries"][0]
            finding = entry["diagnostics"][0]
            if change == "line":
                finding["line"] = 0
            elif change == "digest":
                finding["diagnostic_sha256"] = "invalid"
            elif change == "count":
                finding["count"] += 1
            elif change == "extra":
                entry["diagnostics"].append(dict(finding))
            elif change == "missing":
                entry["diagnostics"].pop()
            elif change == "basis":
                entry["review_basis"] = "unreviewed"
            else:
                entry["review_note"] = ""
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.changed(document)

    def test_configuration_and_generic_disjointness_remain_strict(self):
        document = json.loads(self.data)
        document["configuration"][".codespellrc"] = "0" * 40
        changed = self.changed(document)
        with self.assertRaises(ValueError):
            gate.combine_current_reviews(self.earlier(), changed)
        with self.assertRaises(ValueError):
            gate.combine_current_reviews(self.review, self.review)

    def test_carrier_source_rejects_staged_and_unstaged_changes(self):
        path = (
            "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/INDEX.json"
        )
        original = (self.root / path).read_bytes()
        expected = gate.CURRENT_MAIN_CUSTODY_BINDINGS[path]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            target = root / path
            target.parent.mkdir(parents=True)
            target.write_bytes(original)
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            gate.verify_files(root, {path: expected})
            target.write_bytes(original + b" ")
            with self.assertRaises(ValueError):
                gate.verify_files(root, {path: expected})
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            with self.assertRaises(ValueError):
                gate.verify_files(root, {path: expected})
            target.unlink()
            with self.assertRaises((OSError, ValueError)):
                gate.verify_files(root, {path: expected})
            target.symlink_to(root / "missing")
            with self.assertRaises((OSError, ValueError)):
                gate.verify_files(root, {path: expected})


class MainFixtureCopyReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.data = (self.root / gate.MAIN_FIXTURE_COPY_REVIEW_PATH).read_bytes()
        self.review = gate.load_main_fixture_copy_review(
            self.data, gate.MAIN_FIXTURE_COPY_REVIEW_DIGEST
        )

    def changed(self, value):
        data = json.dumps(value).encode()
        return gate.load_main_fixture_copy_review(
            data, hashlib.sha256(data).hexdigest()
        )

    def test_exact_copy_adds_one_finding_without_expanding_the_prior_partition(self):
        prior = gate.combine_current_reviews(
            MainSourceCustodyReviewTests.earlier(self),
            gate.load_main_custody_review(
                (self.root / gate.CURRENT_MAIN_CUSTODY_PATH).read_bytes(),
                gate.CURRENT_MAIN_CUSTODY_DIGEST,
            ),
        )
        combined = gate.combine_current_reviews(prior, self.review)
        self.assertEqual(sum(prior[1].values()), 1317)
        self.assertEqual(sum(prior[2].values()), 17)
        self.assertEqual(sum(combined[1].values()), 1318)
        self.assertEqual(sum(combined[2].values()), 17)
        self.assertEqual(sum(self.review[1].values()), 1)
        self.assertEqual(self.review[2], Counter())
        self.assertEqual(
            set(self.review[0]) - gate.CURRENT_CONFIG_PATHS,
            {gate.MAIN_FIXTURE_COPY_SOURCE_PATH},
        )
        self.assertEqual(
            (self.root / gate.MAIN_FIXTURE_COPY_SOURCE_PATH).read_bytes(),
            (self.root / gate.MAIN_FIXTURE_COPY_ORIGINAL_PATH).read_bytes(),
        )
        for path, blob in prior[0].items():
            self.assertEqual(combined[0][path], blob)

    def test_source_path_object_and_original_alias_remain_fixed(self):
        for change in ("path", "blob", "alias", "source", "base", "prior", "proof"):
            value = json.loads(self.data)
            if change == "path":
                value["entries"][0]["path"] = "unreviewed.json"
            elif change == "blob":
                value["entries"][0]["blob"] = "0" * 40
            elif change == "alias":
                value["source_bindings"][gate.MAIN_FIXTURE_COPY_ORIGINAL_PATH] = (
                    "0" * 40
                )
            elif change == "source":
                value["source_commit"] = "0" * 40
            elif change == "base":
                value["base_commit"] = "0" * 40
            elif change == "prior":
                value["prior_review_sha256"] = {}
            else:
                value["review_evidence"] = {}
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.changed(value)

    def test_only_the_exact_diagnostic_and_no_encoding_warning_are_admitted(self):
        for change in ("line", "digest", "count", "missing", "duplicate", "warning"):
            value = json.loads(self.data)
            finding = value["entries"][0]["diagnostics"][0]
            if change == "line":
                finding["line"] += 1
            elif change == "digest":
                finding["diagnostic_sha256"] = "0" * 64
            elif change == "count":
                finding["count"] += 1
            elif change == "missing":
                value["entries"].clear()
            elif change == "duplicate":
                value["entries"].append(dict(value["entries"][0]))
            else:
                value["existing_encoding_warnings"] = [
                    {
                        "path": gate.MAIN_FIXTURE_COPY_SOURCE_PATH,
                        "blob": gate.MAIN_FIXTURE_COPY_BLOB,
                        "from_encoding": "utf-8",
                        "to_encoding": "iso-8859-1",
                        "count": 1,
                    }
                ]
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.changed(value)

    def test_configuration_and_disjoint_combination_are_not_relaxed(self):
        with self.assertRaises(ValueError):
            gate.combine_current_reviews(self.review, self.review)
        value = json.loads(self.data)
        value["configuration"][".codespellrc"] = "0" * 40
        changed = self.changed(value)
        custody = gate.load_main_custody_review(
            (self.root / gate.CURRENT_MAIN_CUSTODY_PATH).read_bytes(),
            gate.CURRENT_MAIN_CUSTODY_DIGEST,
        )
        with self.assertRaises(ValueError):
            gate.combine_current_reviews(custody, changed)
        with self.assertRaises(ValueError):
            gate.load_main_fixture_copy_review(
                self.data + b" ", gate.MAIN_FIXTURE_COPY_REVIEW_DIGEST
            )

    def test_finding_matching_rejects_a_different_path_line_or_multiplicity(self):
        finding = (gate.MAIN_FIXTURE_COPY_SOURCE_PATH, 25, "U" + "e", "Use, Due")
        gate.verify_findings([finding], self.review[1])
        for values in (
            [],
            [finding, finding],
            [(gate.MAIN_FIXTURE_COPY_SOURCE_PATH, 26, "U" + "e", "Use, Due")],
            [(gate.MAIN_FIXTURE_COPY_ORIGINAL_PATH, 25, "U" + "e", "Use, Due")],
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                gate.verify_findings(values, self.review[1])

    def test_preserved_fixture_bytes_cannot_be_replaced_even_if_staged(self):
        path = gate.MAIN_FIXTURE_COPY_SOURCE_PATH
        original = (self.root / path).read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            target = root / path
            target.parent.mkdir(parents=True)
            target.write_bytes(original)
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            gate.verify_files(root, {path: gate.MAIN_FIXTURE_COPY_BLOB})
            target.write_bytes(original + b" ")
            with self.assertRaises(ValueError):
                gate.verify_files(root, {path: gate.MAIN_FIXTURE_COPY_BLOB})
            subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            with self.assertRaises(ValueError):
                gate.verify_files(root, {path: gate.MAIN_FIXTURE_COPY_BLOB})


class CountPosteriorCapsuleReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.data = (self.root / gate.COUNT_POSTERIOR_CAPSULE_REVIEW_PATH).read_bytes()
        self.review = gate.load_count_posterior_capsule_review(
            self.data, gate.COUNT_POSTERIOR_CAPSULE_REVIEW_DIGEST
        )

    def changed(self, value):
        data = json.dumps(value).encode()
        return gate.load_count_posterior_capsule_review(
            data, hashlib.sha256(data).hexdigest()
        )

    def earlier(self):
        review = gate.combine_current_reviews(
            MainSourceCustodyReviewTests.earlier(self),
            gate.load_main_custody_review(
                (self.root / gate.CURRENT_MAIN_CUSTODY_PATH).read_bytes(),
                gate.CURRENT_MAIN_CUSTODY_DIGEST,
            ),
        )
        return gate.combine_current_reviews(
            review,
            gate.load_main_fixture_copy_review(
                (self.root / gate.MAIN_FIXTURE_COPY_REVIEW_PATH).read_bytes(),
                gate.MAIN_FIXTURE_COPY_REVIEW_DIGEST,
            ),
        )

    def test_capsule_addition_preserves_all_1318_prior_findings_and_17_warnings(self):
        prior = self.earlier()
        before = tuple(dict(part) for part in prior)
        combined = gate.combine_current_reviews(prior, self.review)
        self.assertEqual(sum(prior[1].values()), 1318)
        self.assertEqual(sum(prior[2].values()), 17)
        self.assertEqual(sum(combined[1].values()), 1381)
        self.assertEqual(sum(combined[2].values()), 17)
        self.assertEqual(combined[1] - prior[1], self.review[1])
        self.assertFalse(prior[1] - combined[1])
        self.assertEqual(tuple(dict(part) for part in prior), before)
        self.assertEqual(
            set(self.review[0]) - gate.CURRENT_CONFIG_PATHS,
            {gate.COUNT_POSTERIOR_CAPSULE_SOURCE_PATH},
        )

    def test_capsule_source_namespace_and_protocol_proof_are_fixed(self):
        variants = []
        for field in ("source_commit", "source_tree"):
            value = json.loads(self.data)
            value[field] = "0" * 40
            variants.append(value)
        for field in ("prior_review_sha256", "source_bindings", "review_evidence"):
            value = json.loads(self.data)
            value[field] = {}
            variants.append(value)
        for field, replacement in (
            ("path", "unreviewed.py"),
            ("blob", "0" * 40),
            ("review_basis", "ordinary prose"),
            ("review_note", ""),
        ):
            value = json.loads(self.data)
            value["entries"][0][field] = replacement
            variants.append(value)
        value = json.loads(self.data)
        value["extra"] = True
        variants.append(value)
        for value in variants:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.changed(value)

    def test_capsule_diagnostic_positions_digests_counts_and_warnings_are_exact(self):
        for change in (
            "line",
            "boolean_line",
            "digest",
            "count",
            "duplicate",
            "missing",
            "warning",
        ):
            value = json.loads(self.data)
            finding = value["entries"][0]["diagnostics"][0]
            if change == "line":
                finding["line"] = 2
            elif change == "boolean_line":
                finding["line"] = True
            elif change == "digest":
                finding["diagnostic_sha256"] = "0" * 64
            elif change == "count":
                finding["count"] += 1
            elif change == "duplicate":
                value["entries"].append(dict(value["entries"][0]))
            elif change == "missing":
                value["entries"][0]["diagnostics"].pop()
            else:
                value["existing_encoding_warnings"] = [
                    {
                        "path": gate.COUNT_POSTERIOR_CAPSULE_SOURCE_PATH,
                        "blob": gate.COUNT_POSTERIOR_CAPSULE_BLOB,
                        "from_encoding": "utf-8",
                        "to_encoding": "iso-8859-1",
                        "count": 1,
                    }
                ]
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.changed(value)

    def test_capsule_configuration_overlap_and_seal_remain_strict(self):
        with self.assertRaises(ValueError):
            gate.combine_current_reviews(self.review, self.review)
        value = json.loads(self.data)
        value["configuration"][".codespellrc"] = "0" * 40
        changed = self.changed(value)
        with self.assertRaises(ValueError):
            gate.combine_current_reviews(self.earlier(), changed)
        with self.assertRaises(ValueError):
            gate.load_count_posterior_capsule_review(
                self.data + b" ", gate.COUNT_POSTERIOR_CAPSULE_REVIEW_DIGEST
            )

    def test_capsule_and_all_six_decoded_inputs_reject_source_drift(self):
        bindings = gate.COUNT_POSTERIOR_CAPSULE_BINDINGS
        self.assertEqual(len(bindings), 7)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            for path in bindings:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((self.root / path).read_bytes())
            subprocess.run(["git", "add", "--all"], cwd=root, check=True)
            gate.verify_files(root, bindings)
            for path in bindings:
                target = root / path
                original = target.read_bytes()
                target.write_bytes(original + b" ")
                with (
                    self.subTest(path=path, staged=False),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_files(root, bindings)
                subprocess.run(["git", "add", "--", path], cwd=root, check=True)
                with (
                    self.subTest(path=path, staged=True),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_files(root, bindings)
                target.write_bytes(original)
                subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            gate.verify_files(root, bindings)

    def test_capsule_decoded_evidence_cannot_be_relabelled_as_execution(self):
        for field in (
            "science_executed",
            "native_qualification_executed",
            "source_bytes_changed",
        ):
            value = json.loads(self.data)
            value["review_evidence"][field] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.changed(value)
        value = json.loads(self.data)
        value["review_evidence"]["members"][0]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            self.changed(value)


class FrozenJanuaryCapsuleReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.data = (self.root / gate.FROZEN_JANUARY_CAPSULE_REVIEW_PATH).read_bytes()
        self.review = gate.load_frozen_january_capsule_review(
            self.data, gate.FROZEN_JANUARY_CAPSULE_REVIEW_DIGEST
        )

    def test_all_prior_findings_and_warnings_remain_exact(self):
        prior = gate.combine_current_reviews(
            CountPosteriorCapsuleReviewTests.earlier(self),
            gate.load_count_posterior_capsule_review(
                (self.root / gate.COUNT_POSTERIOR_CAPSULE_REVIEW_PATH).read_bytes(),
                gate.COUNT_POSTERIOR_CAPSULE_REVIEW_DIGEST,
            ),
        )
        before = tuple(dict(part) for part in prior)
        combined = gate.combine_current_reviews(prior, self.review)
        self.assertEqual(sum(prior[1].values()), 1381)
        self.assertEqual(sum(combined[1].values()), 1384)
        self.assertEqual(sum(combined[2].values()), 17)
        self.assertEqual(combined[1] - prior[1], self.review[1])
        self.assertFalse(prior[1] - combined[1])
        self.assertEqual(tuple(dict(part) for part in prior), before)

    def test_changed_proof_or_diagnostic_is_rejected_even_with_a_new_digest(self):
        variants = []
        for field in (
            "source_commit",
            "source_tree",
            "prior_review_sha256",
            "source_bindings",
            "review_evidence",
            "configuration",
        ):
            changed = json.loads(self.data)
            changed[field] = {}
            variants.append(changed)
        for field, value in (
            ("line", 999),
            ("count", 2),
            ("diagnostic_sha256", "0" * 64),
        ):
            changed = json.loads(self.data)
            changed["entries"][0]["diagnostics"][0][field] = value
            variants.append(changed)
        changed = json.loads(self.data)
        changed["review_evidence"]["science_executed"] = True
        variants.append(changed)
        for value in variants:
            raw = json.dumps(value).encode()
            with self.subTest(value=value), self.assertRaises(ValueError):
                gate.load_frozen_january_capsule_review(
                    raw, hashlib.sha256(raw).hexdigest()
                )
        with self.assertRaises(ValueError):
            gate.load_frozen_january_capsule_review(
                self.data + b" ", gate.FROZEN_JANUARY_CAPSULE_REVIEW_DIGEST
            )

    def test_only_the_three_exact_reports_are_admitted(self):
        entries = json.loads(self.data)["entries"]
        findings = [
            (entries[0]["path"], 21, "tn" + "E", "the"),
            (entries[1]["path"], 190, "U" + "e", "Use, Due"),
            (entries[2]["path"], 25, "U" + "e", "Use, Due"),
        ]
        gate.verify_findings(findings, self.review[1])
        for changed in (
            findings[:-1],
            findings + findings[:1],
            [("unknown.py", *findings[0][1:]), *findings[1:]],
            [(findings[0][0], 22, *findings[0][2:]), *findings[1:]],
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                gate.verify_findings(changed, self.review[1])
        with self.assertRaises(ValueError):
            gate.combine_current_reviews(self.review, self.review)

    def test_all_seven_actual_source_bindings_reject_staged_and_unstaged_drift(self):
        bindings = gate.FROZEN_JANUARY_CAPSULE_BINDINGS
        self.assertEqual(len(bindings), 7)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            for path in bindings:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((self.root / path).read_bytes())
            subprocess.run(["git", "add", "--all"], cwd=root, check=True)
            gate.verify_files(root, bindings)
            for path in bindings:
                target = root / path
                original = target.read_bytes()
                target.write_bytes(original + b" ")
                with (
                    self.subTest(path=path, staged=False),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_files(root, bindings)
                subprocess.run(["git", "add", "--", path], cwd=root, check=True)
                with (
                    self.subTest(path=path, staged=True),
                    self.assertRaises(ValueError),
                ):
                    gate.verify_files(root, bindings)
                target.write_bytes(original)
                subprocess.run(["git", "add", "--", path], cwd=root, check=True)
            gate.verify_files(root, bindings)


if __name__ == "__main__":
    unittest.main()
