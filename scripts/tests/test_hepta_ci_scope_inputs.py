"""Real partial-clone regressions for exact CI scope input preparation."""

import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import hepta_ci_scope_inputs as inputs

ci = inputs.dependencies
SCRIPT = Path(inputs.__file__).resolve()
SCOPE = SCRIPT.with_name("hepta_ci_scope.py")


class ScopeInputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.origin = self.root / "origin"
        self.partial = self.root / "partial"
        self.origin.mkdir()
        # Local file-transport fixtures must not borrow an operator's CI token.
        environment = patch.dict(os.environ, {"GH_TOKEN": ""})
        environment.start()
        self.addCleanup(environment.stop)
        self.git(self.origin, "init", "-q", "-b", "main")
        for name, value in (
            ("user.name", "Scope input regression"),
            ("user.email", "scope-inputs@example.invalid"),
            ("maintenance.auto", "false"),
            ("gc.auto", "0"),
            ("uploadpack.allowFilter", "true"),
            ("uploadpack.allowAnySHA1InWant", "true"),
        ):
            self.git(self.origin, "config", name, value)
        self.write(
            "codex-rs/Cargo.toml",
            '[workspace]\nmembers=["hepta-infer-core","hepta-supervisor",'
            '"hepta-learning-ledger"]\n',
        )
        for folder in (
            "hepta-infer-core",
            "hepta-supervisor",
            "hepta-learning-ledger",
        ):
            self.write(
                f"codex-rs/{folder}/Cargo.toml",
                f'[package]\nname="codex-{folder}"\nversion="0.1.0"\n',
            )
            self.write(f"codex-rs/{folder}/src/lib.rs", "pub fn value() {}\n")
        self.infer_manifest = (
            '[package]\nname="codex-hepta-infer-core"\nversion="0.1.0"\n'
            '[lib]\npath="../../fragments/entry.part"\n'
            '[[test]]\nname="external"\npath="../../fragments/test.body"\n'
        )
        self.write("codex-rs/hepta-infer-core/Cargo.toml", self.infer_manifest)
        self.supervisor_manifest = (
            '[package]\nname="codex-hepta-supervisor"\nversion="0.1.0"\n'
        )
        self.write(
            "codex-rs/hepta-supervisor/Cargo.toml",
            self.supervisor_manifest
            + '[dependencies]\ncodex-hepta-infer-core={path="../hepta-infer-core"}\n',
        )
        self.write(
            "codex-rs/hepta-infer-core/src/lib.rs",
            'const OLD: &str = include_str!("../../../docs/removed.md");\n',
        )
        self.write("fragments/entry.part", 'include!("nested.fragment");\n')
        self.write(
            "fragments/nested.fragment",
            'const DOC: &str = include_str!("../docs/embedded.md");\n',
        )
        self.write("fragments/test.body", 'include!("test.detail");\n')
        self.write(
            "fragments/test.detail",
            'const TEST: &str = include_str!("../docs/test-data.md");\n',
        )
        self.write("tools/unowned.rs", 'include_str!("../docs/unowned.md");\n')
        self.write("codex-rs/hepta-infer-core/src/odd\nname.rs", "const X: u8 = 1;\n")
        self.write(".gitattributes", "*.rs text\n")
        self.write("codex-rs/.gitattributes", "*.part text\n")
        for name in ("removed", "embedded", "test-data", "unowned"):
            self.write(f"docs/{name}.md", f"# {name}\n")
        payload = self.origin / "assets/unused.bin"
        payload.parent.mkdir()
        payload.write_bytes(random.Random(914).randbytes(2 * 1024 * 1024))
        self.base = self.commit()
        self.write("codex-rs/hepta-infer-core/src/lib.rs", "pub fn value() {}\n")
        self.write("codex-rs/hepta-supervisor/Cargo.toml", self.supervisor_manifest)
        self.write("docs/removed.md", "# Removed from the new graph\n")
        self.write("docs/embedded.md", "# Current embedded input changed\n")
        self.head = self.commit()
        self.clone_partial()

    def git(self, root, *arguments):
        return (
            subprocess.check_output(
                ["git", "--no-replace-objects", "-C", str(root), *arguments],
                stderr=subprocess.PIPE,
            )
            .decode("utf-8")
            .strip()
        )

    def write(self, path, text):
        target = self.origin / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self):
        self.git(self.origin, "add", ".")
        self.git(self.origin, "commit", "-qm", "exact scope fixture")
        return self.git(self.origin, "rev-parse", "HEAD")

    def clone_partial(self):
        subprocess.run(
            [
                "git",
                "clone",
                "--quiet",
                "--no-local",
                "--no-checkout",
                "--filter=blob:none",
                self.origin.as_uri(),
                str(self.partial),
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.git(self.partial, "config", "maintenance.auto", "false")
        self.git(self.partial, "config", "gc.auto", "0")
        self.assertEqual(
            self.git(self.partial, "config", "--get", "remote.origin.promisor"),
            "true",
        )
        self.assertNotIn(self.oid("assets/unused.bin"), self.available())
        self.assertNotIn(self.oid("codex-rs/Cargo.toml"), self.available())

    def oid(self, path, revision=None):
        return self.git(self.origin, "rev-parse", f"{revision or self.head}:{path}")

    def available(self):
        # Enumerate physical objects, independently of the preparer's missing
        # snapshot traversal. This command does not request promised objects.
        return set(
            self.git(
                self.partial,
                "cat-file",
                "--batch-all-objects",
                "--batch-check=%(objectname)",
            ).splitlines()
        )

    def scope(self, root):
        result = subprocess.run(
            [
                sys.executable,
                str(SCOPE),
                "--base",
                self.base,
                "--head",
                self.head,
            ],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
        return json.loads(result.stdout)

    def unavailable_origin(self):
        self.git(
            self.partial,
            "remote",
            "set-url",
            "origin",
            (self.root / "missing-origin").as_uri(),
        )

    def test_full_and_partial_graphs_scope_and_removed_edges_are_equal(self):
        expected = {
            revision: ci.graph(self.origin, revision)
            for revision in (self.head, self.base)
        }
        expected_scope = self.scope(self.origin)
        edge = ("codex-hepta-infer-core", "codex-hepta-supervisor", False)
        self.assertIn(edge, expected[self.base].edges)
        self.assertNotIn(edge, expected[self.head].edges)
        report = inputs.prepare(self.partial, [self.head, self.base])
        self.assertEqual(report["bulk_fetches"], 1)
        self.assertEqual(len(report["graphs"]), 2)
        physical = self.available()
        for path in (
            "fragments/entry.part",
            "fragments/nested.fragment",
            "fragments/test.body",
            "fragments/test.detail",
            "tools/unowned.rs",
            "codex-rs/hepta-infer-core/src/odd\nname.rs",
            ".gitattributes",
            "codex-rs/.gitattributes",
        ):
            self.assertIn(self.oid(path), physical, path)
        self.assertNotIn(self.oid("assets/unused.bin"), physical)
        # include_str! payloads are edges, not recursively parsed Rust sources.
        self.assertNotIn(self.oid("docs/embedded.md"), physical)
        self.unavailable_origin()
        for revision, graph in expected.items():
            self.assertEqual(ci.graph(self.partial, revision), graph)
        self.assertEqual(self.scope(self.partial), expected_scope)
        self.assertTrue(expected_scope["scope"]["inference"])
        self.assertTrue(expected_scope["scope"]["lifecycle"])
        self.assertTrue(expected_scope["scope"]["effects"])
        self.assertFalse(expected_scope["scope"]["learning"])
        self.assertFalse(expected_scope["scope"]["full_repo"])

    def test_recursive_source_frontiers_batch_breadth_and_preserve_cycles(self):
        declarations = []
        source_paths = set()
        for number in range(64):
            include_path = f"fragments/siblings/include-{number}.inc"
            module_path = f"fragments/siblings/module-{number}.part"
            leaf_path = f"fragments/leaf-{number}.fragment"
            declarations.extend(
                (
                    f'include!("siblings/include-{number}.inc");',
                    f'#[path = "siblings/module-{number}.part"] mod leaf_{number};',
                )
            )
            self.write(
                include_path,
                f'include!("../leaf-{number}.fragment");\n'
                'const DATA: &str = include_str!("../../assets/text-payload.txt");\n',
            )
            self.write(module_path, f'include!("../leaf-{number}.fragment");\n')
            self.write(
                leaf_path,
                f'const LEAF_ID: usize = {number};\ninclude!("entry.part");\n',
            )
            source_paths.update((include_path, module_path, leaf_path))
        self.write("fragments/entry.part", "\n".join(declarations) + "\n")
        self.write("assets/text-payload.txt", "An embedded payload, not Rust source.\n")
        self.head = self.commit()
        inputs.history.prepare(self.partial, [self.head, self.base])
        expected = {
            revision: ci.graph(self.origin, revision)
            for revision in (self.head, self.base)
        }
        expected_scope = self.scope(self.origin)
        original_fetch = inputs._fetch_blobs
        batches = []

        def fetch(root, object_ids):
            batches.append(set(object_ids))
            return original_fetch(root, object_ids)

        with patch.object(inputs, "_fetch_blobs", side_effect=fetch):
            report = inputs.prepare(self.partial, [self.head, self.base])
        self.assertEqual(report["total_fetches"], len(batches))
        self.assertLess(len(batches), 10)
        self.assertGreaterEqual(max(map(len, batches)), 128)
        requested = set().union(*batches)
        self.assertTrue({self.oid(path) for path in source_paths} <= requested)
        self.assertNotIn(self.oid("assets/text-payload.txt"), self.available())
        self.assertNotIn(self.oid("assets/unused.bin"), self.available())
        self.unavailable_origin()
        for revision, graph in expected.items():
            self.assertEqual(ci.graph(self.partial, revision), graph)
        self.assertEqual(self.scope(self.partial), expected_scope)

    def test_blob_requests_are_batched_and_credentials_are_not_persisted(self):
        before_config = self.git(self.partial, "config", "--local", "--list")
        before_refs = self.git(self.partial, "show-ref")
        fetch_head = self.partial / ".git/FETCH_HEAD"
        before_fetch_head = fetch_head.read_bytes() if fetch_head.exists() else None
        original = subprocess.run
        calls = []

        def execute(command, *args, **kwargs):
            if command[0] == "git" and "fetch" in command:
                calls.append((command, kwargs["input"], kwargs["env"]))
            return original(command, *args, **kwargs)

        with (
            patch.object(subprocess, "run", side_effect=execute),
            patch.object(
                inputs.history,
                "fetch_environment",
                wraps=inputs.history.fetch_environment,
            ) as authentication,
        ):
            report = inputs.prepare(self.partial, [self.head, self.base])
        self.assertEqual(report["total_fetches"], len(calls))
        self.assertEqual(authentication.call_count, len(calls))
        first = set(calls[0][1].decode("ascii").splitlines())
        self.assertGreater(len(first), 6)
        for revision in (self.head, self.base):
            self.assertIn(
                self.oid("codex-rs/hepta-infer-core/src/lib.rs", revision), first
            )
            self.assertIn(
                self.oid("codex-rs/hepta-supervisor/Cargo.toml", revision), first
            )
        for command, payload, environment in calls:
            self.assertEqual(command[-1], "origin")
            for option in (
                "--stdin",
                "--filter=blob:none",
                "--no-tags",
                "--no-write-fetch-head",
                "--no-recurse-submodules",
            ):
                self.assertIn(option, command)
            identities = payload.decode("ascii").splitlines()
            self.assertEqual(len(identities), len(set(identities)))
            self.assertTrue(
                all(
                    len(value) == 40 and set(value) <= set("0123456789abcdef")
                    for value in identities
                )
            )
            self.assertFalse(any(key.startswith("GIT_TRACE") for key in environment))
        self.assertEqual(
            self.git(self.partial, "config", "--local", "--list"), before_config
        )
        self.assertEqual(self.git(self.partial, "show-ref"), before_refs)
        self.assertEqual(
            fetch_head.read_bytes() if fetch_head.exists() else None, before_fetch_head
        )

    def test_recursive_fetch_failure_cannot_become_an_opaque_consumer(self):
        original = subprocess.run
        fetches = 0
        secret = b"AUTHORIZATION: fixture-transport-secret"

        def execute(command, *args, **kwargs):
            nonlocal fetches
            if command[0] == "git" and "fetch" in command:
                fetches += 1
                if fetches > 1:
                    return subprocess.CompletedProcess(command, 73, b"", secret)
            return original(command, *args, **kwargs)

        with patch.object(subprocess, "run", side_effect=execute):
            with self.assertRaises(inputs.ScopeInputError) as caught:
                inputs.prepare(self.partial, [self.head, self.base])
        self.assertEqual(fetches, 2)
        self.assertIn("exit 73", str(caught.exception))
        self.assertNotIn(secret.decode(), str(caught.exception))

    def test_successful_transport_without_the_requested_blobs_stops(self):
        original = subprocess.run

        def execute(command, *args, **kwargs):
            if command[0] == "git" and "fetch" in command:
                return subprocess.CompletedProcess(command, 0, b"", b"")
            return original(command, *args, **kwargs)

        with (
            patch.object(subprocess, "run", side_effect=execute),
            patch.object(ci, "_graph", wraps=ci._graph) as graph,
            self.assertRaisesRegex(inputs.ScopeInputError, "requested blobs"),
        ):
            inputs.prepare(self.partial, [self.head, self.base])
        graph.assert_not_called()

    def test_wrong_type_with_an_exact_object_identity_stops(self):
        original = subprocess.run

        def execute(command, *args, **kwargs):
            result = original(command, *args, **kwargs)
            if "--batch-check=%(objectname) %(objecttype)" in command:
                return subprocess.CompletedProcess(
                    command, 0, result.stdout.replace(b" blob\n", b" tree\n", 1), b""
                )
            return result

        with (
            patch.object(subprocess, "run", side_effect=execute),
            self.assertRaisesRegex(inputs.ScopeInputError, "blob type"),
        ):
            inputs.prepare(self.partial, [self.head, self.base])

    def test_cli_failure_does_not_relay_git_transport_stderr(self):
        secret = "fixture-transport-secret"
        self.git(
            self.partial,
            "remote",
            "set-url",
            "origin",
            (self.root / secret / "missing").as_uri(),
        )
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--base",
                self.base,
                "--head",
                self.head,
            ],
            cwd=self.partial,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("exact scope blob fetch failed", result.stderr)
        self.assertNotIn(secret, result.stderr)

    def test_invalid_blob_identities_fail_before_fetch_environment_or_git(self):
        for identities in (set(), {"HEAD"}, {"0" * 40 + "\nHEAD"}, {"g" * 40}):
            with (
                self.subTest(identities=identities),
                patch.object(subprocess, "run") as run,
                patch.object(inputs.history, "fetch_environment") as authentication,
                self.assertRaises(ValueError),
            ):
                inputs._fetch_blobs(self.partial, identities)
            run.assert_not_called()
            authentication.assert_not_called()

    def test_logically_absent_include_keeps_the_original_conservative_graph(self):
        self.write("fragments/nested.fragment", 'include!("absent.fragment");\n')
        revision = self.commit()
        # Fetch the new commit/tree through the real history helper.
        expected = ci.graph(self.origin, revision)
        report = inputs.prepare(self.partial, [revision, self.base])
        self.assertEqual(report["revisions"], [revision, self.base])
        self.assertIn("codex-hepta-infer-core", expected.opaque_input_consumers)
        self.unavailable_origin()
        self.assertEqual(ci.graph(self.partial, revision), expected)


if __name__ == "__main__":
    unittest.main()
