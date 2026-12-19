"""Positive controls for literal filenames in native Git changed-path evidence."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location(
    "hepta_docs_changed_paths", SCRIPTS / "hepta-docs.py"
)
DOCS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DOCS)

VENDOR = "codex-rs/third_party/syntect-5.3.0-maintained-codec/testdata/Packages/"
LITERAL_PATHS = {
    VENDOR + "Groovy/Snippets/#!-usr-local-bin-groovy-w.sublime-snippet",
    VENDOR + "Groovy/Snippets/Thread_start-{-__-}.sublime-snippet",
    VENDOR + "Java/Symbol List%3A Classes.tmPreferences",
    VENDOR + "LaTeX/Snippets/Item[description].sublime-snippet",
    VENDOR + "PHP/Snippets/$_GET[''].sublime-snippet",
}


class LiteralChangedPathTests(unittest.TestCase):
    def test_native_git_diff_preserves_literal_vendor_filenames(self):
        # The event below belongs only to this owned, local two-commit fixture.
        # Its content is plain text; none of the vendor snippets are executed.
        git_env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        git_env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.dict(os.environ, git_env, clear=True),
        ):
            root = Path(temporary)

            def git(*args):
                return subprocess.run(
                    [
                        "git",
                        "--literal-pathspecs",
                        "-C",
                        str(root),
                        "-c",
                        "user.name=Changed Path Fixture",
                        "-c",
                        "user.email=changed-path-fixture@example.invalid",
                        *args,
                    ],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=30,
                ).stdout.strip()

            git("init", "--quiet", "--object-format=sha1")
            git("read-tree", "--empty")
            base = git("commit-tree", git("write-tree"), "-m", "Empty fixture base")
            git("update-ref", "HEAD", base)
            for name in LITERAL_PATHS:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("normal literal-path fixture\n", encoding="utf-8")
            git("add", "--", *sorted(LITERAL_PATHS))
            source = git(
                "commit-tree",
                git("write-tree"),
                "-p",
                base,
                "-m",
                "Literal vendor filenames",
            )
            git("update-ref", "HEAD", source)
            context = {
                "base": base,
                "source": source,
                "number": 1,
                "event": {"repository": {"id": DOCS.REPO_ID, "full_name": DOCS.REPO}},
            }
            with (
                patch.object(DOCS, "ROOT", root),
                patch.object(DOCS, "event_context", return_value=context),
            ):
                observed = DOCS.pull_request_changed_paths()
            self.assertEqual(observed, LITERAL_PATHS)
            self.assertTrue(
                all(
                    DOCS.canonical_git_path(path, "fixture") == path
                    for path in observed
                )
            )

    def test_development_verifies_real_tree_with_literal_vendor_filenames(self):
        output = io.StringIO()
        with (
            patch.object(
                DOCS, "pull_request_changed_paths", return_value=LITERAL_PATHS
            ),
            contextlib.redirect_stdout(output),
        ):
            self.assertEqual(DOCS.verify("development"), 0)
        report = json.loads(output.getvalue().splitlines()[-1])
        self.assertEqual(report["touchedLeaseCount"], 0)
        self.assertEqual(report["externallyAttestedLeaseCount"], 0)
        self.assertFalse(report["leaseActivationEvaluated"])
        self.assertFalse(report["historicalEvidenceRevalidated"])


if __name__ == "__main__":
    unittest.main()
