"""Exercise the workflow against a real clone that lacks a newly pushed main."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


class CurrentMainTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="matrix-current-main-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.env = {
            **os.environ,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "Fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        }
        self.git(self.source, "init", "--initial-branch=main")
        self.initial = self.commit("base.txt", "base\n")
        self.git(self.source, "checkout", "-b", "feature")
        self.head = self.commit("feature.txt", "feature\n")
        self.origin = self.root / "origin.git"
        self.git(self.root, "clone", "--bare", str(self.source), str(self.origin))
        self.client = self.root / "client"
        self.git(
            self.root,
            "clone",
            "--no-local",
            "--single-branch",
            "--branch",
            "feature",
            str(self.origin),
            str(self.client),
        )
        self.git(self.source, "checkout", "main")
        self.main = self.commit("current-main.txt", "main advanced after checkout\n")
        self.git(self.source, "push", str(self.origin), "main")
        self.tree = self.git(
            self.source, "merge-tree", "--write-tree", self.main, self.head
        )
        self.merge = self.git(
            self.source,
            "commit-tree",
            self.tree,
            "-p",
            self.main,
            "-p",
            self.head,
            data="Prospective merge\n",
        )
        missing = subprocess.run(
            ["git", "cat-file", "-e", self.main + "^{commit}"],
            cwd=self.client,
            env=self.env,
            capture_output=True,
        )
        self.assertNotEqual(missing.returncode, 0)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        shim = self.bin / "gh"
        shim.write_text(
            textwrap.dedent("""\
            #!/usr/bin/env python3
            import json, os, sys
            values = json.loads(os.environ['FIXTURE_API'])
            assert sys.argv[1] == 'api'
            path = sys.argv[2]
            if path.endswith('/branches/main'):
                print(values['main'])
            elif '/git/ref/pull/' in path:
                print(json.dumps({'object': {'sha': values['merge']}}))
            elif path.endswith('/git/commits/' + values['merge']):
                print(json.dumps({'parents': [{'sha': p} for p in values['parents']],
                                  'tree': {'sha': values['tree']}}))
            else:
                raise SystemExit('unexpected API request')
            """)
        )
        shim.chmod(0o700)
        self.output = self.root / "github.env"

    def git(self, cwd, *args, data=None):
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            env=self.env,
            input=data,
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()

    def commit(self, name, content):
        (self.source / name).write_text(content)
        self.git(self.source, "add", name)
        self.git(self.source, "commit", "-m", name)
        return self.git(self.source, "rev-parse", "HEAD")

    def run_gate(self, *, parents=None, tree=None, main=None):
        workflow = (
            Path(__file__).resolve().parents[1]
            / "workflows/matrix-integration-parity.yml"
        )
        contents = workflow.read_text()
        marker = "      - name: Authenticate GitHub prospective merge tree and current main\n"
        self.assertEqual(contents.count(marker), 1)
        block = contents.split(marker, 1)[1].split("        run: |\n", 1)[1]
        lines = []
        for line in block.splitlines():
            if line and not line.startswith("          "):
                break
            lines.append(line[10:])
        env = {
            **self.env,
            "PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
            "GH_TOKEN": "fixture-token-with-no-authority",
            "REPO": "fixture/repository",
            "PR_NUMBER": "8",
            "SOURCE_SHA": self.head,
            "BASE_SHA": self.initial,
            "GITHUB_ENV": str(self.output),
            "FIXTURE_API": json.dumps(
                {
                    "main": main or self.main,
                    "merge": self.merge,
                    "parents": parents or [self.main, self.head],
                    "tree": tree or self.tree,
                }
            ),
        }
        result = subprocess.run(
            ["bash", "-c", "\n".join(lines)],
            cwd=self.client,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(self.git(self.client, "rev-parse", "HEAD"), self.head)
        headers = subprocess.run(
            ["git", "config", "--local", "--get-regexp", "http.*extraheader"],
            cwd=self.client,
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(headers.stdout, "")
        return result

    def test_fetches_observed_main_missing_from_complete_checkout(self):
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.output.read_text(),
            f"BASE_SHA={self.main}\nEXPECTED_MERGE_TREE={self.tree}\n",
        )
        self.assertEqual(
            self.git(self.client, "rev-parse", self.main + "^{commit}"), self.main
        )

    def test_rejects_stale_merge_base(self):
        result = self.run_gate(parents=[self.initial, self.head])
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())

    def test_rejects_different_source_parent(self):
        result = self.run_gate(parents=[self.main, self.initial])
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())

    def test_rejects_different_prospective_tree(self):
        result = self.run_gate(
            tree=self.git(self.source, "rev-parse", self.main + "^{tree}")
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())

    def test_does_not_fall_back_when_pinned_main_cannot_be_fetched(self):
        result = self.run_gate(main="1" * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())

    def test_rejects_invalid_main_identity(self):
        result = self.run_gate(main="main")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
