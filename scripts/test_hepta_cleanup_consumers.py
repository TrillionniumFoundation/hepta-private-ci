"""Exercise the production cleanup verifier with real, disposable Git histories."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


SOURCE = Path(__file__).with_name("hepta-docs.py")
SPEC = importlib.util.spec_from_file_location("hepta_cleanup_verifier", SOURCE)
assert SPEC is not None and SPEC.loader is not None
VERIFIER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFIER)
FIXTURE_NAME = "hepta-cleanup-fixture-7c3d.json"


class CleanupConsumerTests(unittest.TestCase):

    def test_foreign_repository_workflow_path_is_not_a_local_reference(self):
        with tempfile.TemporaryDirectory(
            prefix="hepta-foreign-workflow-reference-"
        ) as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            (root / "scripts").mkdir()
            (root / "docs/reference.json").write_text(
                '{"signer_workflow":"openai/fence/.github/workflows/release.yml"}\n',
                encoding="utf-8",
            )
            for relative in VERIFIER.WORKFLOW_REFERENCE_SCRIPTS:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("", encoding="utf-8")
            with patch.object(VERIFIER, "ROOT", root):
                VERIFIER.verify_exact_workflow_references()

    def test_dot_relative_local_workflow_path_is_still_checked(self):
        with tempfile.TemporaryDirectory(
            prefix="hepta-relative-workflow-reference-"
        ) as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            (root / "scripts").mkdir()
            (root / "docs/reference.md").write_text(
                '"./.github/workflows/missing.yml"\n', encoding="utf-8"
            )
            for relative in VERIFIER.WORKFLOW_REFERENCE_SCRIPTS:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("", encoding="utf-8")
            with patch.object(VERIFIER, "ROOT", root):
                with self.assertRaisesRegex(
                    SystemExit, "stale exact workflow references"
                ):
                    VERIFIER.verify_exact_workflow_references()
    def test_exact_workflow_reference_must_exist(self):
        with tempfile.TemporaryDirectory(
            prefix="hepta-workflow-reference-"
        ) as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            (root / "scripts").mkdir()
            (root / "docs/reference.md").write_text(
                "`.github/workflows/missing.yml`\n", encoding="utf-8"
            )
            for relative in VERIFIER.WORKFLOW_REFERENCE_SCRIPTS:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("", encoding="utf-8")
            with patch.object(VERIFIER, "ROOT", root):
                with self.assertRaisesRegex(
                    SystemExit, "stale exact workflow references"
                ):
                    VERIFIER.verify_exact_workflow_references()

    def test_exact_workflow_reference_accepts_existing_file(self):
        with tempfile.TemporaryDirectory(
            prefix="hepta-workflow-reference-"
        ) as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            (root / "scripts").mkdir()
            workflow = root / ".github/workflows/current.yml"
            workflow.parent.mkdir(parents=True)
            workflow.write_text("name: current\n", encoding="utf-8")
            (root / "docs/reference.md").write_text(
                "`.github/workflows/current.yml`\n", encoding="utf-8"
            )
            for relative in VERIFIER.WORKFLOW_REFERENCE_SCRIPTS:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("", encoding="utf-8")
            with patch.object(VERIFIER, "ROOT", root):
                VERIFIER.verify_exact_workflow_references()

    def verify_reference_text(self, text, *, existing=False):
        with tempfile.TemporaryDirectory(
            prefix="hepta-qualified-workflow-"
        ) as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            (root / "docs/reference.md").write_text(text, encoding="utf-8")
            for relative in VERIFIER.WORKFLOW_REFERENCE_SCRIPTS:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("", encoding="utf-8")
            if existing:
                workflow = root / ".github/workflows/current.yml"
                workflow.parent.mkdir(parents=True)
                workflow.write_text("name: current\n", encoding="utf-8")
            with patch.object(VERIFIER, "ROOT", root):
                VERIFIER.verify_exact_workflow_references()

    def test_explicit_foreign_workflow_identity_keeps_its_repository(self):
        identity = "openai/fence/.github/workflows/missing.yml"
        for text in (
            identity,
            f"`{identity}`",
            f'"{identity}"',
            f"'{identity}'",
            f"({identity})",
            f"[{identity}]",
            f"<{identity}>",
            json.dumps({"manifest": json.dumps({"signer_workflow": identity})}),
            "o/repo_name.ext/.github/workflows/missing.yml",
            "o" * 39 + "/" + "r" * 100 + "/.github/workflows/missing.yml",
        ):
            with self.subTest(text=text):
                self.verify_reference_text(text)

    def test_local_and_unrecognized_workflow_prefixes_still_require_a_file(self):
        for prefix in (
            "",
            "./",
            "../",
            "/",
            VERIFIER.REPO + "/",
            VERIFIER.REPO.swapcase() + "/",
            "base/openai/fence/",
            "./openai/fence/",
            "openai/fence/extra/",
            "openai/",
            "openai//",
            "openai/fence//",
            "bad_owner/fence/",
            "-owner/fence/",
            "owner-/fence/",
            "openai/./",
            "openai/../",
            "o" * 40 + "/fence/",
            "openai/" + "r" * 101 + "/",
            "prefix+openai/fence/",
            "prefix:openai/fence/",
            "workflow=openai/fence/",
            "prefix(openai/fence/",
            "base/[openai/fence/",
            "https://example.invalid/?signer=openai/fence/",
            "https://example.invalid/(openai/fence/",
            "https://example.invalid/#(openai/fence/",
            "git@github.com:openai/fence/",
        ):
            with self.subTest(prefix=prefix):
                with self.assertRaisesRegex(
                    SystemExit, "stale exact workflow references"
                ):
                    self.verify_reference_text(prefix + ".github/workflows/missing.yml")

    def test_qualified_identity_does_not_hide_adjacent_local_references(self):
        foreign = "openai/fence/.github/workflows/missing.yml"
        for local in (
            ".github/workflows/missing.yml",
            "./.github/workflows/missing.yml",
            VERIFIER.REPO + "/.github/workflows/missing.yml",
        ):
            with self.subTest(local=local):
                with self.assertRaisesRegex(
                    SystemExit, "stale exact workflow references"
                ):
                    self.verify_reference_text(f'"{foreign}", "{local}"')
        for local in (
            ".github/workflows/current.yml",
            "./.github/workflows/current.yml",
            VERIFIER.REPO + "/.github/workflows/current.yml",
            VERIFIER.REPO.swapcase() + "/.github/workflows/current.yml",
        ):
            with self.subTest(existing=local):
                self.verify_reference_text(f'"{foreign}", "{local}"', existing=True)

    def test_explicit_foreign_github_urls_keep_their_repository(self):
        # Source URL recognition intentionally supersedes these two old
        # unrecognized-prefix cases; an adjacent local reference still fails.
        for prefix in (
            "https://github.com/openai/fence/",
            "https://github.com/openai/fence/blob/main/",
        ):
            with self.subTest(prefix=prefix):
                foreign = prefix + ".github/workflows/missing.yml"
                self.verify_reference_text(foreign)
                with self.assertRaisesRegex(
                    SystemExit, "stale exact workflow references"
                ):
                    self.verify_reference_text(
                        foreign + ' ".github/workflows/missing.yml"'
                    )

    def check_history(
        self, text, name=FIXTURE_NAME, wrong_count=False, copied_name="copied.txt"
    ):
        with tempfile.TemporaryDirectory(prefix="hepta-cleanup-test-") as directory:
            root = Path(directory)

            def git(*args):
                return subprocess.check_output(
                    ["git", "-C", str(root), *args],
                    text=True,
                    stderr=subprocess.PIPE,
                ).strip()

            git("init", "-q", "-b", "main")
            git("config", "user.name", "Hepta test fixture")
            git("config", "user.email", "fixture@example.invalid")
            old = "legacy/" + name
            snapshot_path = "legacy/snapshot"
            (root / "legacy").mkdir()
            (root / old).write_text("{}\n", encoding="utf-8")
            (root / snapshot_path).mkdir()
            copied = root / snapshot_path / copied_name
            copied.write_text("historical fixture\n", encoding="utf-8")
            git("add", "--all")
            git("commit", "-q", "-m", "fixture baseline")
            base = git("rev-parse", "HEAD")
            policy = {
                "exactBaseHead": base,
                "exactBaseTree": git("rev-parse", "HEAD^{tree}"),
                "exactGitObjects": {old: git("rev-parse", "HEAD:" + old)},
                "copiedSnapshotPath": snapshot_path,
                "copiedSnapshotDescendantCount": 1,
                "directPaths": [old],
                "exactPathCount": 3 if wrong_count else 2,
            }
            (root / old).unlink()
            copied.unlink()
            (root / "consumer.py").write_text(text + "\n", encoding="utf-8")
            git("add", "--all")
            git("commit", "-q", "-m", "fixture cleanup")
            with patch.object(VERIFIER, "ROOT", root):
                receipt = VERIFIER.verify_cleanup_base({"knownLegacyDeletion": policy})
            self.assertEqual(receipt["head"], git("rev-parse", "HEAD"))
            self.assertEqual(receipt["tree"], git("rev-parse", "HEAD^{tree}"))
            self.assertEqual(receipt["observedDeletionCount"], 2)
            self.assertEqual(receipt["retainedDeletedJsonConsumerHits"], 0)
            return receipt

    def test_copied_snapshot_does_not_reserve_runtime_storage_basenames(self):
        self.check_history('open("registry.json")', copied_name="registry.json")

    def test_exact_copied_snapshot_consumer_is_rejected(self):
        with self.assertRaisesRegex(SystemExit, "deleted JSON consumer"):
            self.check_history(
                'open("legacy/snapshot/registry.json")', copied_name="registry.json"
            )

    def test_longer_filename_prefix_is_not_a_consumer(self):
        self.check_history('url = "https://example.invalid/bazel_' + FIXTURE_NAME + '"')

    def test_longer_filename_suffix_is_not_a_consumer(self):
        self.check_history('backup = "' + FIXTURE_NAME + '.backup"')

    def test_other_filename_characters_are_not_boundaries(self):
        for character in ["a", "0", "_", "-", "."]:
            with self.subTest(character=character):
                self.check_history('value = "' + character + FIXTURE_NAME + '"')

    def test_standalone_filename_is_still_rejected(self):
        with self.assertRaisesRegex(SystemExit, "deleted JSON consumer"):
            self.check_history('value = "' + FIXTURE_NAME + '"')

    def test_path_separators_are_still_rejected(self):
        for separator in ["/", "\\"]:
            with self.subTest(separator=separator):
                with self.assertRaisesRegex(SystemExit, "deleted JSON consumer"):
                    self.check_history(
                        'value = "other' + separator + FIXTURE_NAME + '"'
                    )

    def test_explicit_old_path_is_still_rejected(self):
        with self.assertRaisesRegex(SystemExit, "deleted JSON consumer"):
            self.check_history('value = "legacy/' + FIXTURE_NAME + '"')

    def test_regex_metacharacters_in_filename_are_literal(self):
        name = "hepta-cleanup-fixture-[7c3d].json"
        self.check_history('value = "hepta-cleanup-fixture-c.json"', name=name)
        with self.assertRaisesRegex(SystemExit, "deleted JSON consumer"):
            self.check_history('value = "' + name + '"', name=name)

    def test_full_path_detection_remains_conservative(self):
        with self.assertRaisesRegex(SystemExit, "deleted JSON consumer"):
            self.check_history('value = "legacy/' + FIXTURE_NAME + '.backup"')

    def test_exact_deletion_inventory_is_not_relaxed(self):
        with self.assertRaisesRegex(SystemExit, "cleanup exact inventory count"):
            self.check_history("no_consumer = True", wrong_count=True)


class HistoricalWorkflowReferenceTests(unittest.TestCase):
    def add_group(self, fixture, source, workflow):
        root = fixture["root"]
        archive_root = fixture["archive_base"]
        if fixture["kind"] in {"diagnostics", "phase2"}:
            archive_root /= source
        entries = []
        for original, raw in [
            (workflow, b"name: retained historical workflow\n"),
            ("docs/source.json", (json.dumps({"workflow": workflow}) + "\n").encode()),
        ]:
            retained = archive_root / original
            target = root / retained
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            entries.append(
                {
                    "source_path": original,
                    "archive_path": retained.as_posix(),
                    "mode": "100644",
                    "type": "blob",
                    "oid": hashlib.sha1(
                        b"blob " + str(len(raw)).encode() + b"\0" + raw
                    ).hexdigest(),
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            )
        group = {"source": source, "entries": entries, "workflow": workflow}
        fixture["groups"].append(group)
        return group

    def write_manifest(self, fixture):
        groups = fixture["groups"]
        kind = fixture["kind"]
        if kind == "diagnostics":
            data = {
                "schema": 1,
                "sources": [
                    {
                        "source_commit": group["source"],
                        "current_reference_documents": group.get(
                            "current_reference_documents", []
                        ),
                        "files": [
                            {
                                "source_path": entry["source_path"],
                                "archive_path": entry["archive_path"],
                                "source_state": {
                                    key: entry[key] for key in ("mode", "type", "oid")
                                },
                                "archive_state": {
                                    key: entry[key]
                                    for key in (
                                        "mode",
                                        "type",
                                        "oid",
                                        "bytes",
                                        "sha256",
                                    )
                                },
                            }
                            for entry in group["entries"]
                        ],
                    }
                    for group in groups
                ],
            }
        elif kind == "eval":
            data = {
                "schema": "rust-consolidation.eval-lock-source-retention.v1",
                "active_workflows_added": False,
                "source_commit": groups[0]["source"],
                "files": [
                    {
                        "path": entry["source_path"],
                        "archive_path": entry["archive_path"],
                        "state": [entry[key] for key in ("mode", "type", "oid")],
                        "bytes": entry["bytes"],
                        "sha256": entry["sha256"],
                    }
                    for entry in groups[0]["entries"]
                ],
            }
        elif kind == "authorized-read":
            data = {
                "source": groups[0]["source"],
                "active_workflow_changes": [],
                "archived": [
                    {
                        "source_path": entry["source_path"],
                        "destination": entry["archive_path"],
                        "mode": entry["mode"],
                        "blob": entry["oid"],
                        "bytes": entry["bytes"],
                        "sha256": entry["sha256"],
                    }
                    for entry in groups[0]["entries"]
                ],
            }
        else:
            data = {
                "authorized_source_heads_only": [group["source"] for group in groups],
                "source_materialization": {
                    "original_generator_executed": False,
                    "sources": [
                        {
                            "source": group["source"],
                            "archive_entries": [
                                {
                                    "source_path": entry["source_path"],
                                    "path": entry["archive_path"],
                                    "mode": entry["mode"],
                                    "type": entry["type"],
                                    "sha": entry["oid"],
                                    "bytes": entry["bytes"],
                                    "sha256": entry["sha256"],
                                }
                                for entry in group["entries"]
                            ],
                        }
                        for group in groups
                    ],
                },
            }
        target = fixture["root"] / fixture["manifest"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def make_archive(self, kind="diagnostics"):
        temporary = tempfile.TemporaryDirectory(prefix="hepta-historical-workflow-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        source = "1" * 40
        base = Path("qualification/retained-fixture")
        if kind in {"eval", "authorized-read"}:
            base /= source
        fixture = {
            "root": root,
            "manifest": (base / "manifest.json").as_posix(),
            "archive_base": base,
            "kind": kind,
            "groups": [],
        }
        self.add_group(fixture, source, ".github/workflows/historical.yml")
        self.write_manifest(fixture)
        return fixture

    def verify_archive(self, fixture):
        with (
            patch.object(VERIFIER, "ROOT", fixture["root"]),
            patch.object(
                VERIFIER,
                "WORKFLOW_ARCHIVES",
                ((fixture["manifest"], fixture["kind"]),),
                create=True,
            ),
        ):
            VERIFIER.verify_exact_workflow_references()

    def replace_document_reference(self, fixture, group, workflow):
        entry = group["entries"][1]
        raw = (json.dumps({"workflow": workflow}) + "\n").encode()
        (fixture["root"] / entry["archive_path"]).write_bytes(raw)
        entry["bytes"] = len(raw)
        entry["sha256"] = hashlib.sha256(raw).hexdigest()
        entry["oid"] = hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest()
        self.write_manifest(fixture)

    def add_reference_document(self, fixture, group, name="README.md", workflow=None):
        relative = fixture["archive_base"] / group["source"] / name
        path = fixture["root"] / relative
        workflow = workflow or group["workflow"]
        if path.suffix == ".json":
            raw = (json.dumps({"workflow": workflow}) + "\n").encode()
        else:
            raw = (
                "Retained original workflow: " + chr(96) + workflow + chr(96) + "\n"
            ).encode()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        group.setdefault("current_reference_documents", []).append(
            {
                "path": relative.as_posix(),
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )
        self.write_manifest(fixture)
        return path

    def test_current_descriptive_documents_bind_only_retained_workflows(self):
        for name in ("README.md", "MANIFEST.json", "manifest.json"):
            with self.subTest(name=name):
                fixture = self.make_archive()
                group = fixture["groups"][0]
                self.add_reference_document(fixture, group, name=name)
                self.verify_archive(fixture)

    def test_changed_current_descriptive_document_is_rejected(self):
        fixture = self.make_archive()
        path = self.add_reference_document(fixture, fixture["groups"][0])
        path.write_bytes(path.read_bytes() + b"changed\n")
        with self.assertRaisesRegex(SystemExit, "archive reference document content"):
            self.verify_archive(fixture)

    def test_current_descriptive_document_cannot_use_other_source_workflow(self):
        fixture = self.make_archive()
        other = self.add_group(fixture, "2" * 40, ".github/workflows/other-source.yml")
        self.add_reference_document(
            fixture, fixture["groups"][0], workflow=other["workflow"]
        )
        with self.assertRaisesRegex(SystemExit, "stale exact workflow references"):
            self.verify_archive(fixture)

    def test_current_descriptive_document_cannot_rebind_source_or_live_docs(self):
        for relative in (
            "docs/README.md",
            "qualification/retained-fixture/" + "2" * 40 + "/README.md",
        ):
            with self.subTest(relative=relative):
                fixture = self.make_archive()
                group = fixture["groups"][0]
                path = self.add_reference_document(fixture, group)
                target = fixture["root"] / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(path.read_bytes())
                group["current_reference_documents"][0]["path"] = relative
                self.write_manifest(fixture)
                with self.assertRaisesRegex(
                    SystemExit, "archive reference document source"
                ):
                    self.verify_archive(fixture)

    def test_missing_current_descriptive_document_is_rejected(self):
        fixture = self.make_archive()
        path = self.add_reference_document(fixture, fixture["groups"][0])
        path.unlink()
        with self.assertRaisesRegex(SystemExit, "archive reference document file"):
            self.verify_archive(fixture)

    def test_duplicate_current_descriptive_document_is_rejected(self):
        fixture = self.make_archive()
        group = fixture["groups"][0]
        self.add_reference_document(fixture, group)
        group["current_reference_documents"].append(
            dict(group["current_reference_documents"][0])
        )
        self.write_manifest(fixture)
        with self.assertRaisesRegex(
            SystemExit, "duplicate archived reference document"
        ):
            self.verify_archive(fixture)

    def test_retained_workflow_resolves_in_each_archive_format(self):
        for kind in ("diagnostics", "eval", "authorized-read", "phase2"):
            with self.subTest(kind=kind):
                self.verify_archive(self.make_archive(kind))

    def test_live_document_cannot_use_historical_resolution(self):
        fixture = self.make_archive()
        path = fixture["root"] / "docs/current.md"
        path.parent.mkdir()
        path.write_text(".github/workflows/historical.yml\n", encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "stale exact workflow references"):
            self.verify_archive(fixture)

    def test_unlisted_file_inside_archive_is_still_checked(self):
        fixture = self.make_archive()
        target = fixture["root"] / fixture["archive_base"] / "unlisted.json"
        target.write_text(
            '{"workflow": ".github/workflows/historical.yml"}\n', encoding="utf-8"
        )
        with self.assertRaisesRegex(SystemExit, "stale exact workflow references"):
            self.verify_archive(fixture)

    def test_bound_document_cannot_reference_unretained_workflow(self):
        fixture = self.make_archive()
        self.replace_document_reference(
            fixture, fixture["groups"][0], ".github/workflows/not-retained.yml"
        )
        with self.assertRaisesRegex(SystemExit, "stale exact workflow references"):
            self.verify_archive(fixture)

    def test_workflow_from_different_source_does_not_resolve(self):
        fixture = self.make_archive()
        second = self.add_group(
            fixture, "2" * 40, ".github/workflows/second-source.yml"
        )
        self.replace_document_reference(
            fixture, fixture["groups"][0], second["workflow"]
        )
        with self.assertRaisesRegex(SystemExit, "stale exact workflow references"):
            self.verify_archive(fixture)

    def test_changed_archived_bytes_are_rejected(self):
        for index in (0, 1):
            with self.subTest(index=index):
                fixture = self.make_archive()
                entry = fixture["groups"][0]["entries"][index]
                target = fixture["root"] / entry["archive_path"]
                target.write_bytes(target.read_bytes() + b"changed\n")
                with self.assertRaisesRegex(SystemExit, "archive content identity"):
                    self.verify_archive(fixture)

    def test_archived_path_cannot_escape_or_rebind_source(self):
        for path in ("../escape.json", "qualification/unrelated.json"):
            with self.subTest(path=path):
                fixture = self.make_archive()
                fixture["groups"][0]["entries"][1]["archive_path"] = path
                self.write_manifest(fixture)
                with self.assertRaisesRegex(
                    SystemExit, "path alias or escape|does not match source"
                ):
                    self.verify_archive(fixture)

    def test_duplicate_source_paths_are_rejected(self):
        fixture = self.make_archive()
        entries = fixture["groups"][0]["entries"]
        entries.append(dict(entries[0]))
        self.write_manifest(fixture)
        with self.assertRaisesRegex(SystemExit, "duplicate archived source path"):
            self.verify_archive(fixture)

    def test_source_and_archive_git_objects_must_match(self):
        fixture = self.make_archive()
        path = fixture["root"] / fixture["manifest"]
        data = json.loads(path.read_text(encoding="utf-8"))
        data["sources"][0]["files"][0]["archive_state"]["oid"] = "0" * 40
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "archive source state mismatch"):
            self.verify_archive(fixture)

    def test_eval_parser_report_requires_exact_source_controls(self):
        for mutation in ("valid", "source", "digest", "unlisted"):
            with self.subTest(mutation=mutation):
                fixture = self.make_archive("eval")
                group = fixture["groups"][0]
                workflow = group["entries"][0]
                report = {
                    "schema": "a32-eval-lock.retained-parser-contract.v1",
                    "source": group["source"],
                    "historical_21_runs_claimed": False,
                    "archive_product_rust_activated": False,
                    "exact_source_controls_sha256": {
                        workflow["source_path"]: workflow["sha256"]
                    },
                }
                if mutation == "source":
                    report["source"] = "2" * 40
                elif mutation == "digest":
                    report["exact_source_controls_sha256"][workflow["source_path"]] = (
                        "0" * 64
                    )
                elif mutation == "unlisted":
                    report["exact_source_controls_sha256"]["unknown.py"] = None
                target = (
                    fixture["root"]
                    / fixture["archive_base"]
                    / "parser-contract-validation.json"
                )
                target.write_text(json.dumps(report), encoding="utf-8")
                if mutation == "valid":
                    self.verify_archive(fixture)
                else:
                    with self.assertRaisesRegex(
                        SystemExit, "archive parser source binding"
                    ):
                        self.verify_archive(fixture)


class SourceWorkflowReferenceTests(unittest.TestCase):
    def test_exact_workflow_reference_must_exist(self):
        with tempfile.TemporaryDirectory(
            prefix="hepta-workflow-reference-"
        ) as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            (root / "scripts").mkdir()
            for relative in VERIFIER.WORKFLOW_REFERENCE_SCRIPTS:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("", encoding="utf-8")
            for reference in (
                ".github/workflows/missing.yml",
                "./.github/workflows/missing.yml",
                "../.github/workflows/missing.yml",
                f"{VERIFIER.REPO}/.github/workflows/missing.yml",
                f"{VERIFIER.REPO.lower()}/.github/workflows/missing.yml",
                f"https://github.com/{VERIFIER.REPO}/blob/main/.github/workflows/missing.yml",
                "prefix/openai/fence/.github/workflows/missing.yml",
                "unknown:openai/fence/.github/workflows/missing.yml",
                "https://unknown.invalid/openai/fence/.github/workflows/missing.yml",
                "https://github.com/openai/fence/blob/../.github/workflows/missing.yml",
                f"{VERIFIER.REPO.lower()}.git/.github/workflows/missing.yml",
            ):
                with self.subTest(reference=reference):
                    (root / "docs/reference.md").write_text(
                        f"`{reference}`\n", encoding="utf-8"
                    )
                    with patch.object(VERIFIER, "ROOT", root):
                        with self.assertRaisesRegex(
                            SystemExit, "stale exact workflow references"
                        ):
                            VERIFIER.verify_exact_workflow_references()

    def test_foreign_signer_workflow_is_not_a_local_path(self):
        with tempfile.TemporaryDirectory(
            prefix="hepta-workflow-reference-"
        ) as directory:
            root = Path(directory)
            target = root / "qualification/report.json"
            target.parent.mkdir()
            for relative in VERIFIER.WORKFLOW_REFERENCE_SCRIPTS:
                source = root / relative
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_text("", encoding="utf-8")
            for reference in (
                "openai/fence/.github/workflows/release.yml",
                "https://github.com/openai/fence/.github/workflows/release.yml",
                "https://github.com/openai/fence/blob/64acdc94f531728494efbdf2d8f05faa26e90f7a/.github/workflows/release.yml",
            ):
                with self.subTest(reference=reference):
                    target.write_text(
                        '{"signer_workflow":"' + reference + '"}\n',
                        encoding="utf-8",
                    )
                    with patch.object(VERIFIER, "ROOT", root):
                        VERIFIER.verify_exact_workflow_references()
            (root / "docs").mkdir()
            (root / "docs/reference.md").write_text(
                "`.github/workflows/release.yml`\n", encoding="utf-8"
            )
            with patch.object(VERIFIER, "ROOT", root):
                with self.assertRaisesRegex(
                    SystemExit, "stale exact workflow references"
                ):
                    VERIFIER.verify_exact_workflow_references()


if __name__ == "__main__":
    unittest.main()
