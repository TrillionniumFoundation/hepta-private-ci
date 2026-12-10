#!/usr/bin/env python3

import importlib.util
from pathlib import Path
from pathlib import PurePath
from pathlib import PurePosixPath
from pathlib import PureWindowsPath
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY))
SPEC = importlib.util.spec_from_file_location("prebuilt_wrapper", DIRECTORY / "run-prebuilt-linter.py")
assert SPEC is not None and SPEC.loader is not None
wrapper = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(wrapper)


class PrebuiltWrapperTest(unittest.TestCase):
    def invoke(self, channel: str, root: PurePath):
        entrypoint = root / "package" / "bin" / "argument-comment-lint"
        library = root / "package" / "lib" / f"libargument_comment_lint@{channel}.so"
        with (
            patch.object(sys, "argv", [
                "run-prebuilt-linter.py", "--fix", "--workspace", "--",
                "--all-targets", "--allow-dirty",
            ]),
            patch.object(wrapper, "os", SimpleNamespace(environ={})),
            patch.object(wrapper, "repo_root", return_value=root),
            patch.object(wrapper, "prefer_rustup_shims"),
            patch.object(wrapper, "fetch_packaged_entrypoint", return_value=entrypoint),
            patch.object(wrapper, "find_packaged_cargo_dylint", return_value=entrypoint.parent / "cargo-dylint"),
            patch.object(wrapper, "normalize_packaged_library", return_value=library),
            patch.object(wrapper, "ensure_source_prerequisites", create=True) as prerequisites,
            patch.object(wrapper, "exec_command", side_effect=SystemExit(37)) as execute,
        ):
            with self.assertRaises(SystemExit) as raised:
                wrapper.main()
        self.assertEqual(raised.exception.code, 37)
        command, environment = execute.call_args.args
        self.assertEqual(
            command[5:],
            [
                "--manifest-path", str(root / "codex-rs" / "Cargo.toml"), "--no-deps",
                "--fix", "--workspace", "--", "--all-targets", "--allow-dirty",
            ],
        )
        self.assertEqual(
            environment["DYLINT_RUSTFLAGS"],
            "-D argument-comment-mismatch -D uncommented-anonymous-literal-argument -A unknown_lints",
        )
        self.assertEqual(environment["CARGO_INCREMENTAL"], "0")
        return command, prerequisites

    def test_stale_prebuilt_builds_checked_in_source(self) -> None:
        for root in (PurePosixPath("/repo with spaces"), PureWindowsPath("C:/repo with spaces")):
            with self.subTest(root=root):
                command, prerequisites = self.invoke("nightly-2025-09-18", root)
                self.assertEqual(
                    command[:5],
                    ["cargo", "dylint", "--path", str(root / "tools" / "argument-comment-lint"), "--all"],
                )
                prerequisites.assert_called_once()

    def test_matching_prebuilt_keeps_packaged_command(self) -> None:
        for root in (PurePosixPath("/repo with spaces"), PureWindowsPath("C:/repo with spaces")):
            with self.subTest(root=root):
                command, prerequisites = self.invoke("nightly-2026-04-16", root)
                self.assertEqual(
                    command[:5],
                    [
                        str(root / "package" / "bin" / "cargo-dylint"), "dylint", "--lib-path",
                        str(root / "package" / "lib" / "libargument_comment_lint@nightly-2026-04-16.so"), "--all",
                    ],
                )
                prerequisites.assert_not_called()


if __name__ == "__main__":
    unittest.main()
