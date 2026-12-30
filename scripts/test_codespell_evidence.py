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


class MainEvidenceAddendumTests(unittest.TestCase):
    def data(self):
        return Path(__file__).with_name(Path(gate.MAIN_ADDENDUM_PATH).name).read_bytes()

    def load(self, value):
        data = json.dumps(value).encode()
        return gate.load_main_addendum(data, hashlib.sha256(data).hexdigest())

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

        documents = {binding["path"]: {"files": []} for binding in value["bindings"]}
        for index, entry in enumerate(value["entries"]):
            data = f"ordinary main evidence fixture {index}\n".encode()
            entry.update(
                blob=write(entry["path"], data),
                bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
            )
            reference = entry["provenance"]
            rows = documents[reference["path"]]["files"]
            while len(rows) <= reference["row_index"]:
                rows.append({})
            row = {
                reference["path_key"]: reference["path_value"],
                "bytes": entry["bytes"],
                "sha256": entry["sha256"],
            }
            if reference["blob_key"]:
                row[reference["blob_key"]] = entry["blob"]
            rows[reference["row_index"]] = row

        def write_binding(binding, document):
            data = json.dumps(document).encode()
            binding.update(
                blob=write(binding["path"], data),
                bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
            )

        for binding in value["bindings"]:
            write_binding(binding, documents[binding["path"]])
        return root, value, write, write_binding

    def test_exact_review_scope_and_old_ledgers_stay_separate(self):
        value, files, expected = gate.load_main_addendum(
            self.data(), gate.MAIN_ADDENDUM_DIGEST
        )
        self.assertEqual(len(files), 29)
        self.assertEqual(len(value["entries"]), 21)
        self.assertEqual(sum(expected.values()), 139)
        previous = Path(__file__).with_name("codespell_evidence_ledger.json")
        old_files, old_expected, _ = gate.load_ledger(
            previous.read_bytes(), gate.LEDGER_DIGEST
        )
        frozen = Path(__file__).with_name(Path(gate.ADDENDUM_PATH).name)
        _, frozen_files, frozen_expected = gate.load_frozen_addendum(
            frozen.read_bytes(), gate.ADDENDUM_DIGEST
        )
        self.assertEqual(sum(old_expected.values()), 220)
        self.assertEqual(sum(frozen_expected.values()), 4)
        self.assertFalse(files.keys() & old_files.keys())
        self.assertFalse(files.keys() & frozen_files.keys())

    def test_sealed_review_rejects_source_provenance_or_diagnostic_edits(self):
        for field in ("blob", "bytes", "sha256", "provenance", "diagnostics"):
            value = json.loads(self.data())
            value["entries"][0][field] = None
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "addendum changed"),
            ):
                gate.load_main_addendum(
                    json.dumps(value).encode(), gate.MAIN_ADDENDUM_DIGEST
                )

    def test_review_scope_cannot_grow_or_lose_a_frozen_input(self):
        for change in (
            "source",
            "scanner",
            "missing entry",
            "extra entry",
            "duplicate entry",
            "missing binding",
            "missing diagnostic",
            "count",
            "category",
            "row type",
        ):
            value = json.loads(self.data())
            if change == "source":
                value["source_commit"] = "0" * 40
            elif change == "scanner":
                value["scanner_version"] = "0"
            elif change == "missing entry":
                value["entries"].pop()
            elif change == "extra entry":
                value["entries"].append(dict(value["entries"][0], path="extra.txt"))
            elif change == "duplicate entry":
                value["entries"][1] = value["entries"][0]
            elif change == "missing binding":
                value["bindings"].pop()
            elif change == "missing diagnostic":
                value["entries"][-1]["diagnostics"].pop()
            elif change == "count":
                value["entries"][0]["diagnostics"][0]["count"] += 1
            elif change == "category":
                value["entries"][0]["diagnostics"][0]["classification"] = "all text"
            else:
                value["entries"][0]["provenance"]["row_index"] = True
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load(value)

    def test_duplicate_keys_and_nonfinite_numbers_are_rejected(self):
        for data in (b'{"key": 1, "key": 2}', b'{"key": NaN}', b'{"key": Infinity}'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                gate.strict_json(data)

    def test_all_source_and_original_provenance_identities_are_required(self):
        root, value, write, _ = self.fixture()
        _, files, _ = self.load(value)
        gate.verify_files(root, files)
        gate.verify_main_bindings(root, value)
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
        gate.verify_main_bindings(root, value)

    def test_rebinding_git_objects_cannot_hide_an_inconsistent_publication_row(self):
        for field in ("path", "bytes", "sha256", "blob", "missing row"):
            root, value, _, write_binding = self.fixture()
            entry = value["entries"][0]
            reference = entry["provenance"]
            binding = next(
                row for row in value["bindings"] if row["path"] == reference["path"]
            )
            document = json.loads((root / binding["path"]).read_bytes())
            row = document["files"][reference["row_index"]]
            if field == "path":
                row[reference["path_key"]] = "different.txt"
            elif field == "bytes":
                row["bytes"] += 1
            elif field == "sha256":
                row["sha256"] = "0" * 64
            elif field == "blob":
                row[reference["blob_key"]] = "0" * 40
            else:
                document["files"] = []
            write_binding(binding, document)
            _, files, _ = self.load(value)
            gate.verify_files(root, files)
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate.verify_main_bindings(root, value)

    def test_provenance_reorder_is_not_silently_rematched_by_hash(self):
        root, value, _, write_binding = self.fixture()
        entry = value["entries"][0]
        reference = entry["provenance"]
        binding = next(
            row for row in value["bindings"] if row["path"] == reference["path"]
        )
        document = json.loads((root / binding["path"]).read_bytes())
        document["files"].reverse()
        write_binding(binding, document)
        _, files, _ = self.load(value)
        gate.verify_files(root, files)
        with self.assertRaises(ValueError):
            gate.verify_main_bindings(root, value)


if __name__ == "__main__":
    unittest.main()
