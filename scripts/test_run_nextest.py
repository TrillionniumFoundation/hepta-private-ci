"""Exercise scoped test execution against a real, dependency-free workspace."""

import contextlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

CONTROLLED_ENVIRONMENT_KEYS = frozenset(
    {
        "CARGO_TARGET_DIR",
        "NEXTEST_PROFILE",
        "HEPTA_NEXTTEST_FULL_METADATA",
        "XDG_CONFIG_HOME",
        "APPDATA",
        "NEXTEST_USER_CONFIG_FILE",
    }
)


@contextlib.contextmanager
def controlled_environment(values):
    """Save and restore declared fixture keys; leave other environment opaque."""
    if not values.keys() <= CONTROLLED_ENVIRONMENT_KEYS:
        raise ValueError("fixture environment contains an undeclared key")
    missing = object()
    previous = {}
    try:
        for key, value in values.items():
            previous[key] = os.environ.get(key, missing)
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        yield
    finally:
        for key, value in previous.items():
            if value is missing:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


SPEC = importlib.util.spec_from_file_location(
    "run_nextest", Path(__file__).with_name("run-nextest.py")
)
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


class FilterMetadataStrategyTests(unittest.TestCase):
    def test_graph_words_inside_matchers_do_not_become_dependencies(self):
        for expression in (
            "test(deps) | test(rdeps)",
            r"test(/deps\(opaque\)|rdeps\(opaque\)/) & !test(/never/)",
            r"test(~left\)right) | test(#a\,b*)",
            r"test(=unicode\u{4e00})",
            "not (package(hepta-nextest-fixture) - test(absent)) + none()",
        ):
            with self.subTest(expression=expression):
                self.assertTrue(RUNNER.graph_free_filter(expression))

    def test_graph_expansion_unknown_and_opaque_syntax_keep_full_metadata(self):
        for expression in (
            "deps(hepta-nextest-fixture)",
            "test(actual_test) | rdeps(hepta-nextest-fixture)",
            "default()",
            "future_predicate(actual_test)",
            "test(actual_test))",
            "test(actual_test) &",
            "test(/unterminated)",
            r"test(invalid\q)",
            r"test(invalid\u{110000})",
            "test(a,b)",
            "!" * 1000 + "all()",
            "(" * 1000 + "all()" + ")" * 1000,
            "test(" + "a" * 16385 + ")",
        ):
            with self.subTest(expression=expression):
                self.assertFalse(RUNNER.graph_free_filter(expression))

    def test_filter_flag_forms_multiple_filters_and_test_arguments(self):
        for args in (
            ["-E", "test(actual_test)"],
            ["-Etest(actual_test)"],
            ["-E=test(actual_test)"],
            ["--filterset", "test(actual_test)"],
            ["--filterset=test(actual_test)"],
        ):
            with self.subTest(args=args):
                self.assertEqual(RUNNER.filtersets(args), ["test(actual_test)"])
        self.assertEqual(RUNNER.filtersets(["--", "-E", "deps(opaque)"]), [])
        self.assertIsNone(RUNNER.filtersets(["-E"]))
        self.assertIsNone(RUNNER.filtersets(["--filterset", "--"]))
        self.assertEqual(
            RUNNER.filtersets(["-Etest(actual_test)", "--filterset=deps(opaque)"]),
            ["test(actual_test)", "deps(opaque)"],
        )


@unittest.skipUnless(
    shutil.which("cargo") and shutil.which("cargo-nextest"),
    "requires Cargo and nextest",
)
class ScopedNextestTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="hepta-nextest-test-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "src").mkdir()
        (self.root / "Cargo.toml").write_text(
            '[package]\nname="hepta-nextest-fixture"\nversion="0.1.0"\nedition="2024"\n[features]\nnegative=[]\n[workspace]\n'
        )
        (self.root / "src/lib.rs").write_text(
            '#[test]\nfn actual_test() { assert!(!cfg!(feature = "negative")); }\n'
        )
        self.commands = []
        actual_call = subprocess.call

        def observe(command, **kwargs):
            self.commands.append(command[:])
            with (self.root / "output.log").open("ab") as output:
                kwargs.setdefault("stdout", output)
                kwargs.setdefault("stderr", output)
                return actual_call(command, **kwargs)

        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(contextlib.chdir(self.root))
        self.stack.enter_context(
            controlled_environment(
                {
                    "CARGO_TARGET_DIR": str(self.root / "target"),
                    "NEXTEST_PROFILE": "default",
                    "HEPTA_NEXTTEST_FULL_METADATA": "0",
                }
            )
        )
        self.stack.enter_context(
            patch.object(RUNNER.subprocess, "call", side_effect=observe)
        )

    def test_scoped_test_reaches_real_nextest_and_propagates_feature_failure(self):
        self.assertEqual(
            RUNNER.run(["-p", "hepta-nextest-fixture", "--offline", "--lib"]), 0
        )
        self.assertIn("--cargo-metadata", self.commands[-1])
        self.assertIn("1 test run: 1 passed", (self.root / "output.log").read_text())
        self.assertNotEqual(
            RUNNER.run(
                [
                    "-p",
                    "hepta-nextest-fixture",
                    "--offline",
                    "--lib",
                    "--features",
                    "negative",
                ]
            ),
            0,
        )
        self.assertIn("1 failed", (self.root / "output.log").read_text())

    def test_pure_test_filter_uses_scoped_metadata_and_no_tests_is_an_error(self):
        self.assertNotEqual(
            RUNNER.run(
                [
                    "-p",
                    "hepta-nextest-fixture",
                    "--offline",
                    "--lib",
                    "-E",
                    "test(absent)",
                ]
            ),
            0,
        )
        self.assertIn("--cargo-metadata", self.commands[-1])
        self.assertIn("no tests to run", (self.root / "output.log").read_text())

    def test_explicit_manifest_runs_the_selected_workspace_and_preserves_failures(self):
        alternate = self.root / "alternate"
        (alternate / "src").mkdir(parents=True)
        manifest = alternate / "Cargo.toml"
        manifest.write_text(
            '[package]\nname="hepta-nextest-alternate-fixture"\nversion="0.1.0"\nedition="2024"\n[features]\nnegative=[]\n[workspace]\n'
        )
        (alternate / "src/lib.rs").write_text(
            '#[test]\nfn alternate_test() { assert!(!cfg!(feature = "negative")); }\n'
        )
        for manifest_args in (
            ["--manifest-path", str(manifest)],
            [f"--manifest-path={manifest}"],
        ):
            with self.subTest(manifest_args=manifest_args):
                args = [
                    "-p",
                    "hepta-nextest-alternate-fixture",
                    *manifest_args,
                    "--offline",
                    "--lib",
                    "--retries",
                    "0",
                ]
                self.assertEqual(RUNNER.run(args), 0)
                self.assertIn("--cargo-metadata", self.commands[-1])
                self.assertNotEqual(RUNNER.run([*args, "--features", "negative"]), 0)
                self.assertIn("--cargo-metadata", self.commands[-1])
        output = (self.root / "output.log").read_text()
        self.assertIn("hepta-nextest-alternate-fixture", output)
        self.assertIn("1 failed", output)

    def test_pure_filters_preserve_real_selection_and_feature_failure(self):
        for option in (
            ["-E", "package(hepta-nextest-fixture) & test(actual_test)"],
            ["-Etest(/actual_test|deps\\(opaque\\)/)"],
            ["-E=test(actual_test)"],
            ["--filterset=test(actual_test) & !test(absent)"],
        ):
            with self.subTest(option=option):
                args = ["-p", "hepta-nextest-fixture", "--offline", "--lib", *option]
                self.assertEqual(RUNNER.run(args), 0)
                self.assertIn("--cargo-metadata", self.commands[-1])
                with controlled_environment({"HEPTA_NEXTTEST_FULL_METADATA": "1"}):
                    self.assertEqual(RUNNER.run(args), 0)
                self.assertNotIn("--cargo-metadata", self.commands[-1])
        self.assertEqual(
            (self.root / "output.log").read_text().count("1 test run: 1 passed"), 8
        )
        self.assertNotEqual(
            RUNNER.run(
                [
                    "-p",
                    "hepta-nextest-fixture",
                    "--offline",
                    "--features",
                    "negative",
                    "-Etest(actual_test)",
                ]
            ),
            0,
        )
        self.assertIn("--cargo-metadata", self.commands[-1])
        self.assertIn("1 failed", (self.root / "output.log").read_text())

    def test_dependency_opaque_and_config_filters_keep_normal_metadata(self):
        for expression, expected_success in (
            ("deps(hepta-nextest-fixture)", True),
            ("rdeps(hepta-nextest-fixture) & test(actual_test)", True),
            ("default()", True),
            ("future_predicate(actual_test)", False),
            ("test(actual_test))", False),
        ):
            with self.subTest(expression=expression):
                status = RUNNER.run(
                    [
                        "-p",
                        "hepta-nextest-fixture",
                        "--offline",
                        "--lib",
                        "-E",
                        expression,
                    ]
                )
                self.assertEqual(status == 0, expected_success)
                self.assertNotIn("--cargo-metadata", self.commands[-1])
        config = self.root / ".config/nextest.toml"
        config.parent.mkdir()
        config.write_text(
            '[profile.default]\ndefault-filter = "deps(hepta-nextest-fixture)"\n'
        )
        self.assertEqual(
            RUNNER.run(
                [
                    "-p",
                    "hepta-nextest-fixture",
                    "--offline",
                    "-Etest(actual_test)",
                ]
            ),
            0,
        )
        self.assertNotIn("--cargo-metadata", self.commands[-1])

    def test_explicit_manifest_preserves_nextest_workspace_selection(self):
        for manifest_option in (
            ["--manifest-path", str(self.root / "Cargo.toml")],
            [f"--manifest-path={self.root / 'Cargo.toml'}"],
        ):
            self.assertEqual(
                RUNNER.run(
                    ["-p", "hepta-nextest-fixture", "--offline", *manifest_option]
                ),
                0,
            )
            self.assertIn("--cargo-metadata", self.commands[-1])
        for args in (
            ["--manifest-path"],
            ["--manifest-path", "--", "actual_test"],
            ["--manifest-path", "--offline"],
        ):
            with self.subTest(args=args):
                self.assertNotEqual(
                    RUNNER.run(["-p", "hepta-nextest-fixture", *args]), 0
                )
                self.assertNotIn("--cargo-metadata", self.commands[-1])

    def test_reused_metadata_is_forwarded_and_full_path_can_be_forced(self):
        metadata = self.root / "provided.json"
        with metadata.open("wb") as output:
            self.assertEqual(
                subprocess.call(
                    [
                        "cargo",
                        "metadata",
                        "--no-deps",
                        "--offline",
                        "--format-version=1",
                    ],
                    stdout=output,
                ),
                0,
            )
        self.assertEqual(
            RUNNER.run(
                [
                    "-p",
                    "hepta-nextest-fixture",
                    "--offline",
                    "--cargo-metadata",
                    str(metadata),
                    "--",
                    "actual_test",
                    "--exact",
                ]
            ),
            0,
        )
        self.assertEqual(self.commands[-1].count("--cargo-metadata"), 1)
        with controlled_environment({"HEPTA_NEXTTEST_FULL_METADATA": "1"}):
            self.assertEqual(
                RUNNER.run(["-p", "hepta-nextest-fixture", "--offline"]), 0
            )
        self.assertNotIn("--cargo-metadata", self.commands[-1])


class ConfigMetadataStrategyTests(unittest.TestCase):
    """Config classification only; real subprocess behavior is covered below."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="hepta-nextest-config-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.config = self.root / "explicit.toml"
        self.config.write_text("", encoding="utf-8")
        self.environment = contextlib.ExitStack()
        self.addCleanup(self.environment.close)
        self.environment.enter_context(
            controlled_environment(
                {
                    "HEPTA_NEXTTEST_FULL_METADATA": "0",
                    "XDG_CONFIG_HOME": str(self.root / "xdg"),
                    "APPDATA": str(self.root / "appdata"),
                    "NEXTEST_USER_CONFIG_FILE": None,
                }
            )
        )

    def require_parser(self):
        if RUNNER.tomllib is None:
            self.skipTest("configuration optimization requires optional tomllib")

    def selected(self, *extra):
        args = ["-p", "fixture", "--config-file", str(self.config), *extra]
        original = args[:]
        result = RUNNER.use_scoped_metadata(args, self.root)
        self.assertEqual(args, original)
        return result

    def test_current_repository_profiles_overrides_and_explicit_path_forms(self):
        self.require_parser()
        repository = Path(RUNNER.__file__).resolve().parents[1]
        original = (repository / "codex-rs/.config/nextest.toml").read_bytes()
        prefix = (
            "[store]\ndir = "
            + json.dumps(str(self.root / "reports"), ensure_ascii=False)
            + "\n\n"
        )
        self.config.write_bytes(prefix.encode() + original)
        for option in (
            ["--config-file", str(self.config)],
            [f"--config-file={self.config}"],
            ["--config-file", self.config.name],
        ):
            with self.subTest(option=option):
                args = ["-p", "fixture", *option, "--profile", "local"]
                self.assertTrue(RUNNER.use_scoped_metadata(args, self.root))
        shadowed = self.root / ".config/nextest.toml"
        shadowed.parent.mkdir()
        shadowed.write_text(
            '[profile.default]\ndefault-filter = "deps(fixture)"\n',
            encoding="utf-8",
        )
        self.assertTrue(self.selected("--ignore-default-filter"))
        self.assertEqual(self.config.read_bytes(), prefix.encode() + original)

    def test_decoded_filters_in_every_profile_and_override_remain_graph_checked(self):
        self.require_parser()
        filters = (
            r'"\u0064eps(fixture)"',
            r'"\u0072deps(fixture)"',
            r'"""\u0064eps(fixture)"""',
            '"default()"',
            '"group(serial)"',
            '"future_predicate(fixture)"',
        )
        for literal in filters:
            for template in (
                '["profile"."unused"]\n"default-filter" = VALUE\n',
                "[[profile.unused.overrides]]\nfilter = VALUE\nretries = 0\n",
            ):
                with self.subTest(literal=literal, template=template):
                    self.config.write_text(
                        template.replace("VALUE", literal), encoding="utf-8"
                    )
                    self.assertFalse(self.selected("--ignore-default-filter"))
        self.config.write_text(
            "[profile.default]\n"
            r"default-filter = 'test(/deps\(opaque\)|rdeps\(opaque\)/)'"
            "\n",
            encoding="utf-8",
        )
        self.assertTrue(self.selected())

    def test_unknown_nested_schema_scripts_and_wrong_types_keep_full_metadata(self):
        self.require_parser()
        documents = (
            "[future]\nenabled = true\n",
            "[profile.local]\nfuture-filter = 'all()'\n",
            "[profile.local]\nscripts = []\n",
            "[scripts.setup.prepare]\ncommand = 'echo'\n",
            "[profile.default]\nretries = true\n",
            "[profile.default]\nretries = { count = 1 }\n",
            "[profile.default]\nslow-timeout = { period = '1s', unknown = 2 }\n",
            "[profile.default.junit]\npath = ['report.xml']\n",
            "[test-groups.serial]\nmax-threads = true\n",
            "[profile.default]\noverrides = { filter = 'all()' }\n",
            "[[profile.default.overrides]]\nfilter = 1\n",
            "[[profile.default.overrides]]\ndefault-filter = 'all()'\n",
        )
        for document in documents:
            with self.subTest(document=document):
                self.config.write_text(document, encoding="utf-8")
                self.assertFalse(self.selected())

    def test_missing_ambiguous_invalid_and_oversized_configs_keep_full_metadata(self):
        self.require_parser()
        for option in (
            ["--config-file"],
            ["--config-file", "--"],
            ["--config-file", "--offline"],
            ["--config-file="],
            ["--config-file", str(self.config), "--config-file", str(self.config)],
            ["--config-file", str(self.root / "missing.toml")],
            ["--config-file", str(self.root)],
        ):
            with self.subTest(option=option):
                self.assertFalse(
                    RUNNER.use_scoped_metadata(["-p", "fixture", *option], self.root)
                )
        for invalid in (b"[profile", b"\xff", b"#" * (RUNNER.MAX_CONFIG_BYTES + 1)):
            self.config.write_bytes(invalid)
            self.assertFalse(self.selected())
        self.assertEqual(
            RUNNER.explicit_config_file(["--", "--config-file", "opaque"]),
            (True, None),
        )

    def test_full_options_and_known_user_config_locations_are_not_bypassed(self):
        self.require_parser()
        self.assertTrue(self.selected())
        for option in (
            ["--workspace"],
            ["--all-features"],
            ["--cargo-metadata", "existing.json"],
            ["--tool-config-file", "tool:existing.toml"],
            ["--user-config-file", "existing.toml"],
            ["--config", "build.target='other'"],
        ):
            with self.subTest(option=option):
                self.assertFalse(self.selected(*option))
        with controlled_environment({"HEPTA_NEXTTEST_FULL_METADATA": "1"}):
            self.assertFalse(self.selected())
        with controlled_environment({"NEXTEST_USER_CONFIG_FILE": str(self.config)}):
            self.assertFalse(self.selected())
        user = self.root / "xdg/nextest/config.toml"
        user.parent.mkdir(parents=True)
        user.write_text("[ui]\nprogress-bar = 'none'\n", encoding="utf-8")
        self.assertFalse(self.selected())
        user.write_text("", encoding="utf-8")
        self.assertTrue(self.selected())
        native = self.root / "appdata/nextest/config.toml"
        native.parent.mkdir(parents=True)
        native.write_text("[future]\nvalue = 1\n", encoding="utf-8")
        with patch.object(RUNNER.sys, "platform", "win32"):
            self.assertFalse(self.selected())
        with controlled_environment({"XDG_CONFIG_HOME": "relative"}):
            self.assertFalse(self.selected())

    def test_actual_workspace_configuration_is_checked_after_metadata(self):
        self.require_parser()
        workspace = self.root / "workspace"
        config = workspace / ".config/nextest.toml"
        config.parent.mkdir(parents=True)
        config.write_text(
            "[profile.unused]\n"
            r'default-filter = "\u0064eps(fixture)"'
            "\n",
            encoding="utf-8",
        )
        args = ["-p", "fixture", "--ignore-default-filter"]
        self.assertTrue(RUNNER.graph_free_configuration(args, self.root))
        self.assertFalse(RUNNER.graph_free_configuration(args, self.root, workspace))

    def test_missing_optional_parser_keeps_the_original_full_strategy(self):
        with patch.object(RUNNER, "tomllib", None):
            self.assertFalse(self.selected())
            self.assertFalse(RUNNER.use_scoped_metadata(["-p", "fixture"], self.root))


@unittest.skipUnless(
    shutil.which("cargo") and shutil.which("cargo-nextest"),
    "requires Cargo and nextest",
)
class ExplicitConfigNextestTests(unittest.TestCase):
    """Compare actual nextest outcomes; no build or test result is mocked."""

    def setUp(self):
        if RUNNER.tomllib is None:
            self.skipTest("configuration optimization requires optional tomllib")
        ScopedNextestTests.setUp(self)
        (self.root / "Cargo.toml").write_text(
            '[workspace]\nmembers=["a","b"]\nexclude=["external"]\nresolver="2"\n',
            encoding="utf-8",
        )
        sources = {
            "a": (
                '[package]\nname="nextest-config-a"\nversion="0.1.0"\nedition="2021"\n'
                "[features]\nnegative=[]\n[dependencies]\n"
                'external_fixture={package="nextest-external",path="../external"}\n',
                "#[test]\nfn selected_pass() { assert_eq!(external_fixture::value(), 7); }\n"
                "#[test]\n#[ignore]\nfn selected_ignored() { assert_eq!(external_fixture::value(), 7); }\n"
                "#[test]\nfn other_pass() {}\n"
                '#[test]\nfn feature_failure() { assert!(!cfg!(feature="negative")); }\n',
            ),
            "b": (
                '[package]\nname="nextest-config-b"\nversion="0.1.0"\nedition="2021"\n',
                "#[test]\nfn selected_b() {}\n",
            ),
            "external": (
                '[package]\nname="nextest-external"\nversion="0.1.0"\nedition="2021"\n',
                "pub fn value() -> u32 { 7 }\n",
            ),
        }
        for directory, (manifest, source) in sources.items():
            package = self.root / directory
            (package / "src").mkdir(parents=True)
            (package / "Cargo.toml").write_text(manifest, encoding="utf-8")
            (package / "src/lib.rs").write_text(source, encoding="utf-8")
        self.config = self.root / "external-nextest.toml"
        self.store = self.root / "reports"
        self.report = self.store / "local/junit.xml"
        self.config_text = (
            "[store]\ndir = " + json.dumps(str(self.store), ensure_ascii=False) + "\n"
            "[profile.default]\n"
            'default-filter = "test(selected_) | test(feature_failure)"\n'
            'slow-timeout = { period = "30s", terminate-after = 2 }\n'
            "retries = 1\n"
            "[profile.default.junit]\npath = 'junit.xml'\n"
            "[[profile.default.overrides]]\n"
            "filter = 'package(nextest-config-a) & kind(lib)'\n"
            "test-group = 'serial'\n"
            "[profile.local]\ninherits = 'default'\n"
            "[profile.local.junit]\npath = 'junit.xml'\n"
            "[[profile.local.overrides]]\n"
            "filter = 'package(nextest-config-a) & test(selected_pass)'\n"
            "test-group = 'local_serial'\nretries = 0\n"
            "[test-groups.serial]\nmax-threads = 1\n"
            "[test-groups.local_serial]\nmax-threads = 1\n"
        )
        self.config.write_text(self.config_text, encoding="utf-8")

    def arguments(self, *extra, equal_form=False):
        config = (
            [f"--config-file={self.config}"]
            if equal_form
            else ["--config-file", str(self.config)]
        )
        return [
            "-p",
            "nextest-config-a",
            "--offline",
            "--lib",
            *config,
            "--profile",
            "local",
            "--no-tests",
            "fail",
            "--retries",
            "0",
            "--run-ignored",
            "all",
            *extra,
        ]

    def invoke(self, args, *, full=False, scoped=None):
        before = self.config.read_bytes()
        original_args = args[:]
        with controlled_environment(
            {"HEPTA_NEXTTEST_FULL_METADATA": "1" if full else "0"}
        ):
            status = RUNNER.run(args)
        self.assertEqual(args, original_args)
        self.assertEqual(self.config.read_bytes(), before)
        command = self.commands[-1][:]
        expected_scoped = not full if scoped is None else scoped
        self.assertEqual("--cargo-metadata" in command, expected_scoped)
        if expected_scoped:
            self.assertEqual(command.count("--cargo-metadata"), 1)
            index = command.index("--cargo-metadata")
            del command[index : index + 2]
        self.assertEqual(command, ["cargo", "nextest", "run", "--no-fail-fast", *args])
        return status

    def run_report(self, args, *, full=False, scoped=None):
        self.report.unlink(missing_ok=True)
        status = self.invoke(args, full=full, scoped=scoped)
        self.assertTrue(self.report.is_file(), (self.root / "output.log").read_text())
        cases = list(ET.parse(self.report).getroot().iter("testcase"))
        rows = []
        for case in cases:
            self.assertFalse(
                any(
                    child.tag
                    in {"flakyFailure", "flakyError", "rerunFailure", "rerunError"}
                    for child in case
                )
            )
            rows.append(
                (
                    case.get("classname", ""),
                    case.attrib["name"],
                    case.find("failure") is not None,
                    case.find("error") is not None,
                    case.find("skipped") is not None,
                )
            )
        self.assertEqual(len(rows), len(set(rows)))
        return status, sorted(rows)

    def test_explicit_config_matches_full_selection_profiles_and_ignored_tests(self):
        for equal_form in (False, True):
            with self.subTest(equal_form=equal_form):
                args = self.arguments(equal_form=equal_form)
                scoped = self.run_report(args)
                full = self.run_report(args, full=True)
                self.assertEqual(scoped, full)
                self.assertEqual(scoped[0], 0)
                self.assertEqual(
                    {row[1] for row in scoped[1]},
                    {"selected_pass", "selected_ignored", "feature_failure"},
                )
                self.assertTrue(all(not any(row[2:]) for row in scoped[1]))
        args = self.arguments("--ignore-default-filter")
        scoped = self.run_report(args)
        self.assertEqual(scoped, self.run_report(args, full=True))
        self.assertEqual(scoped[0], 0)
        self.assertEqual(
            {row[1] for row in scoped[1]},
            {"selected_pass", "selected_ignored", "feature_failure", "other_pass"},
        )

    def test_explicit_config_preserves_real_feature_failure_and_no_tests_failure(self):
        args = self.arguments("--features", "negative")
        scoped = self.run_report(args)
        full = self.run_report(args, full=True)
        self.assertEqual(scoped, full)
        self.assertNotEqual(scoped[0], 0)
        self.assertEqual(
            {row[1] for row in scoped[1] if row[2] or row[3]},
            {"feature_failure"},
        )
        for full in (False, True):
            with self.subTest(full=full):
                self.assertNotEqual(
                    self.invoke(self.arguments("-Etest(absent)"), full=full), 0
                )
        self.assertIn("no tests to run", (self.root / "output.log").read_text())

    def test_unselected_graph_config_and_invalid_config_keep_real_full_execution(self):
        self.config.write_text(
            self.config_text
            + "[profile.unused]\n"
            + r'default-filter = "\u0064eps(nextest-config-a)"'
            + "\n",
            encoding="utf-8",
        )
        args = self.arguments("--ignore-default-filter")
        automatic = self.run_report(args, scoped=False)
        self.assertEqual(automatic, self.run_report(args, full=True))
        self.assertEqual(automatic[0], 0)
        self.assertEqual(
            {row[1] for row in automatic[1]},
            {"selected_pass", "selected_ignored", "feature_failure", "other_pass"},
        )
        self.config.write_text("[profile", encoding="utf-8")
        self.assertNotEqual(self.invoke(args, scoped=False), 0)


if __name__ == "__main__":
    unittest.main()
