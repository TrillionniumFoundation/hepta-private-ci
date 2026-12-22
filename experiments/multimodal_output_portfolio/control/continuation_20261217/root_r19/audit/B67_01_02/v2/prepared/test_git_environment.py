"""Real Git regressions for explicit-root engineering source reads."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PROBE = r"""
import json
import os
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from control_engineering_v2 import EngineeringError, EngineeringStore, WorkEnvelope
from control_engineering_v2.control_plane import DENIED_AUTHORITIES
from control_engineering_v2.git_security import git_environment, run_git
from control_engineering_v2.candidate import _git, _materialize_exact_tree
from control_engineering_v2.orchestration import issue_repository_work_envelope
from deployment_inventory import git
from w0_snapshot import git_read
action, root = sys.argv[2], Path(sys.argv[3])
try:
    if action == "admit":
        envelope = WorkEnvelope(
            "env", sys.argv[4], sys.argv[5], "a" * 64, "b" * 64, "owner",
            ("payload.txt",), tuple(sorted(DENIED_AUTHORITIES)), 1, 1000000,
        )
        with EngineeringStore(sys.argv[6]) as store:
            observed = issue_repository_work_envelope(
                root, store, envelope, expected_repository="fixture/intended", now_ns=1
            )
        value = {"commit": observed.source_commit, "tree": observed.source_tree}
    elif action == "materialize":
        destination = Path(sys.argv[5])
        _materialize_exact_tree(root, sys.argv[4], destination)
        value = (destination / "payload.txt").read_text(encoding="utf-8")
    elif action == "environment":
        environment = git_environment()
        value = {key: environment.get(key) for key in
                 ("HEPTA_GIT_FIXTURE_MARKER", "TMPDIR", "PATH")}
    else:
        readers = {"security": run_git, "candidate": _git,
                   "inventory": git, "w0": git_read}
        value = readers[action](root, *sys.argv[4:])
        if isinstance(value, bytes):
            value = value.decode("utf-8").strip()
    print(json.dumps({"value": value}))
except EngineeringError as error:
    print(json.dumps({"error": error.code}))
"""


class GitEnvironmentTests(unittest.TestCase):
    READERS = ("security", "candidate", "inventory", "w0")

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hepta-git-environment-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.environment = {
            key: value for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        self.environment.update({
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "LC_ALL": "C",
        })
        self.intended = self.directory / "intended"
        self.foreign = self.directory / "foreign"
        hooks = self.directory / "empty-hooks"
        hooks.mkdir()
        for root, label in ((self.intended, "intended"), (self.foreign, "foreign")):
            root.mkdir()
            self.git(root, "-c", "init.defaultBranch=main", "init")
            self.git(root, "config", "user.name", "environment fixture")
            self.git(root, "config", "user.email", "environment@example.invalid")
            self.git(root, "config", "core.hooksPath", str(hooks))
            self.git(root, "config", "commit.gpgsign", "false")
            self.git(root, "config", "remote.origin.url",
                     f"https://github.com/fixture/{label}.git")
            (root / "payload.txt").write_text(label + "\n", encoding="utf-8")
            self.git(root, "add", "payload.txt")
            self.git(root, "commit", "-m", "fixture")
        self.head = self.git(self.intended, "rev-parse", "HEAD")
        self.tree = self.git(self.intended, "rev-parse", "HEAD^{tree}")
        self.foreign_head = self.git(self.foreign, "rev-parse", "HEAD")
        self.assertNotEqual(self.head, self.foreign_head)

    def raw_git(self, root, *args, extra=None):
        environment = dict(self.environment)
        environment.update(extra or {})
        return subprocess.run(
            ["git", "-C", str(root), *args], env=environment,
            capture_output=True, text=True, timeout=15, check=False,
        )

    def git(self, root, *args, extra=None):
        result = self.raw_git(root, *args, extra=extra)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def probe(self, action, *args, extra=None):
        environment = dict(self.environment)
        environment.update(extra or {})
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c", PROBE,
             str(Path(__file__).resolve().parent), action, str(self.intended), *args],
            env=environment, capture_output=True, text=True, timeout=20, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def assert_readers(self, expected, *args, extra=None):
        for reader in self.READERS:
            self.assertEqual(self.probe(reader, *args, extra=extra),
                             {"value": expected}, reader)

    def test_clean_source_reads_remain_exact(self):
        self.assert_readers(self.head, "rev-parse", "HEAD")
        self.assert_readers("", "status", "--porcelain=v2", "--untracked-files=all")

    def test_repository_selectors_do_not_redirect_readers(self):
        for key, locator in (("GIT_DIR", "--git-dir"),
                             ("GIT_COMMON_DIR", "--git-common-dir")):
            extra = {key: str(self.foreign / ".git")}
            # COMMON_DIR selects shared storage; worktree-specific HEAD stays in
            # GIT_DIR. Observe each selector directly instead of equating them.
            args = ("rev-parse", "--path-format=absolute", locator)
            self.assertEqual(
                self.git(self.intended, *args, extra=extra),
                str(self.foreign / ".git"),
            )
            self.assert_readers(str(self.intended / ".git"), *args, extra=extra)
            self.assert_readers(self.head, "rev-parse", "HEAD", extra=extra)

    def test_work_tree_selector_does_not_replace_explicit_root(self):
        extra = {"GIT_WORK_TREE": str(self.foreign)}
        self.assertEqual(
            Path(self.git(self.intended, "rev-parse", "--show-toplevel", extra=extra)),
            self.foreign,
        )
        for reader in self.READERS:
            observed = self.probe(reader, "rev-parse", "--show-toplevel", extra=extra)
            self.assertEqual(Path(observed["value"]), self.intended)

    def test_alternate_index_does_not_change_source_status(self):
        extra = {"GIT_INDEX_FILE": str(self.foreign / ".git" / "index")}
        self.assertNotEqual(self.git(self.intended, "status", "--porcelain=v2",
                                     extra=extra), "")
        self.assert_readers("", "status", "--porcelain=v2", extra=extra)

    def test_environment_config_cannot_replace_repository_config(self):
        expected = "https://github.com/fixture/intended.git"
        foreign = "https://github.com/fixture/foreign.git"
        config = self.directory / "foreign.config"
        config.write_text(f'[remote "origin"]\n    url = {foreign}\n', encoding="utf-8")
        cases = (
            {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "remote.origin.url",
             "GIT_CONFIG_VALUE_0": foreign},
            {"GIT_CONFIG_PARAMETERS": f"'remote.origin.url={foreign}'"},
            {"GIT_CONFIG": str(config)},
        )
        for extra in cases:
            self.assertEqual(
                self.git(self.intended, "config", "--get", "remote.origin.url",
                         extra=extra),
                foreign,
            )
            self.assert_readers(expected, "config", "--get", "remote.origin.url",
                                extra=extra)

    def test_object_storage_selector_does_not_hide_selected_commit(self):
        empty = self.directory / "empty-objects"
        empty.mkdir()
        extra = {"GIT_OBJECT_DIRECTORY": str(empty)}
        self.assertNotEqual(
            self.raw_git(self.intended, "rev-parse", "HEAD^{tree}",
                         extra=extra).returncode, 0,
        )
        self.assert_readers(self.tree, "rev-parse", "HEAD^{tree}", extra=extra)

    def test_candidate_stream_reads_the_selected_repository(self):
        extra = {"GIT_DIR": str(self.foreign / ".git"),
                 "GIT_WORK_TREE": str(self.foreign)}
        self.assertEqual(
            self.probe("materialize", self.head, str(self.directory / "materialized"),
                       extra=extra),
            {"value": "intended\n"},
        )

    def test_repository_selectors_cannot_redirect_source_admission(self):
        extra = {"GIT_DIR": str(self.foreign / ".git"),
                 "GIT_WORK_TREE": str(self.foreign)}
        expected = {"value": {"commit": self.head, "tree": self.tree}}
        self.assertEqual(
            self.probe("admit", self.head, self.tree,
                       str(self.directory / "clean.sqlite3")), expected,
        )
        self.assertEqual(
            self.probe("admit", self.head, self.tree,
                       str(self.directory / "isolated.sqlite3"), extra=extra), expected,
        )

    def test_unrelated_process_environment_is_preserved(self):
        extra = {"HEPTA_GIT_FIXTURE_MARKER": "preserve-me",
                 "TMPDIR": str(self.directory)}
        self.assertEqual(self.probe("environment", extra=extra), {"value": {
            "HEPTA_GIT_FIXTURE_MARKER": "preserve-me",
            "TMPDIR": str(self.directory),
            "PATH": self.environment.get("PATH"),
        }})


if __name__ == "__main__":
    unittest.main()
