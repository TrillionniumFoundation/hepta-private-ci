"""Mechanical PATH handoff regression; no real Cargo/Rust/systemd execution."""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import source_guard as guard

source = (Path(__file__).parent / 'launch_ci.py').read_text()
tree = ast.parse(source)
nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef)
         and node.name == 'bind_command_path']
if len(nodes) != 1:
    raise RuntimeError('one reviewed environment helper')
namespace = {'os': os, 'Path': Path, 'shutil': shutil, 'guard': guard}
exec(compile(ast.Module(body=nodes, type_ignores=[]), 'launch_ci.py:helper-only', 'exec'), namespace)
bind_command_path = namespace['bind_command_path']


class PathHandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='current120-path-fixture-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.installed = self.root / 'cargo-home' / 'bin'
        self.original = self.root / 'original-bin'
        self.installed.mkdir(parents=True)
        self.original.mkdir()
        self.environment = {'CARGO_HOME': str(self.installed.parent),
                            'PATH': str(self.original)}
        for name in ('just', 'cargo-nextest'):
            self.executable(self.installed / name, 'printf "%s\\n" "fixture-' + name + '"')
        self.executable(self.original / 'cargo',
                        'if [ "$1" = nextest ]; then shift; exec cargo-nextest "$@"; fi; exit 9')
        self.executable(self.original / 'rustc', 'exit 0')

    def executable(self, path, body):
        path.write_text('#!/bin/sh\n' + body + '\n')
        path.chmod(0o700)

    def invoke(self, environment, *args):
        return subprocess.run(['/usr/bin/env', '-i',
            *[key + '=' + value for key, value in sorted(environment.items())], *args],
            check=False, capture_output=True, timeout=2)

    def test_01_original_path_misses_both_installed_tools(self):
        for name in ('just', 'cargo-nextest'):
            self.assertIsNone(shutil.which(name, path=self.environment['PATH']))

    def test_02_complete_path_and_full_byte_bindings(self):
        before = dict(self.environment)
        bound, report = bind_command_path(self.environment)
        self.assertEqual(self.environment, before)
        self.assertEqual(bound['PATH'], str(self.installed) + os.pathsep + before['PATH'])
        self.assertEqual([row['name'] for row in report['tools']],
                         ['just', 'cargo-nextest', 'cargo', 'rustc'])
        for row in report['tools']:
            raw = Path(row['resolved_path']).read_bytes()
            self.assertEqual(row['bytes'], len(raw))
            self.assertEqual(row['sha256'], hashlib.sha256(raw).hexdigest())

    def test_03_actual_env_i_resolves_fixture_just(self):
        bound, _ = bind_command_path(self.environment)
        result = self.invoke(bound, 'just')
        self.assertEqual((result.returncode, result.stdout), (0, b'fixture-just\n'))

    def test_04_fixture_cargo_child_finds_same_nextest(self):
        bound, _ = bind_command_path(self.environment)
        result = self.invoke(bound, 'cargo', 'nextest', '--version')
        self.assertEqual((result.returncode, result.stdout), (0, b'fixture-cargo-nextest\n'))

    def test_05_isolated_install_precedes_old_path(self):
        self.executable(self.original / 'just', 'exit 71')
        bound, report = bind_command_path(self.environment)
        self.assertEqual(report['tools'][0]['resolved_path'], str(self.installed / 'just'))
        self.assertEqual(self.invoke(bound, 'just').returncode, 0)

    def test_06_missing_installed_just_rejected(self):
        (self.installed / 'just').unlink()
        with self.assertRaisesRegex(ValueError, 'installed executable missing'):
            bind_command_path(self.environment)

    def test_07_nonexecutable_nextest_rejected(self):
        (self.installed / 'cargo-nextest').chmod(0o600)
        with self.assertRaisesRegex(ValueError, 'installed executable missing'):
            bind_command_path(self.environment)

    def test_08_missing_cargo_rejected(self):
        (self.original / 'cargo').unlink()
        with self.assertRaisesRegex(ValueError, 'installed executable missing'):
            bind_command_path(self.environment)


if __name__ == '__main__':
    unittest.main(verbosity=2)
