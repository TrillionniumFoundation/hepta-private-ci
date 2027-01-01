"""Check external Cargo module formatting against the installed native tools."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import shlex
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "external_rustfmt_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)


class ExternalRustfmtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for name in ("cargo", "rustfmt", "rustup"):
            if shutil.which(name) is None:
                raise unittest.SkipTest(
                    f"{name} is required for native formatter tests"
                )
        cls.toolchain = subprocess.check_output(
            ["rustup", "show", "active-toolchain"],
            cwd=FMT.REPO_ROOT / "codex-rs",
            text=True,
        ).split()[0]

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        patched = patch.object(FMT, "REPO_ROOT", self.root)
        patched.start()
        self.addCleanup(patched.stop)
        self.write(
            "rust-toolchain.toml",
            f"[toolchain]\nchannel={json.dumps(self.toolchain)}\n",
        )

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def workspace(self, owners=(("owner", "2024"),), *, explicit=False):
        members = ",".join(json.dumps(name) for name, _ in owners)
        self.write(
            "codex-rs/Cargo.toml", f"[workspace]\nmembers=[{members}]\nresolver='2'\n"
        )
        for name, edition in owners:
            declaration = "[lib]\npath='../../shared/root.rs'\n" if explicit else ""
            self.write(
                f"codex-rs/{name}/Cargo.toml",
                f"[package]\nname='{name}'\nversion='0.0.0'\nedition='{edition}'\n{declaration}",
            )
            self.write(
                "shared/root.rs" if explicit else f"codex-rs/{name}/src/lib.rs",
                "mod helper;\n"
                if explicit
                else '#[path="../../../shared/helper.rs"]\nmod helper;\n',
            )
        self.write("shared/helper.rs", "pub fn entry() {}\n")
        subprocess.run(
            ["cargo", "generate-lockfile", "--offline"],
            cwd=self.root / "codex-rs",
            check=True,
            capture_output=True,
        )

    def contexts(self, *paths):
        with contextlib.redirect_stderr(io.StringIO()):
            return FMT.external_rust_contexts(list(paths or ("shared/helper.rs",)))

    def test_scoped_fix_matches_cargo_and_leaves_unselected_neighbor_unchanged(self):
        self.workspace()
        self.write(
            "codex-rs/rustfmt.toml", 'edition="2024"\nimports_granularity="Item"\n'
        )
        source = self.write(
            "shared/helper.rs",
            "pub fn value(text: &[u8]) {\n"
            "    assert_eq!(\n"
            "        [text[1], text[2], text[4], text[6], text[7], text[8], text[9]],\n"
            "        [1, 6, 64, 0, 0, 16, 0]\n"
            "    );\n"
            "}\n",
        )
        raw = source.read_bytes()
        root = self.root / "codex-rs/owner/src/lib.rs"
        root.write_text(
            root.read_text(encoding="utf-8") + "mod neighbor;\n", encoding="utf-8"
        )
        neighbor = self.write(
            "codex-rs/owner/src/neighbor.rs", "pub fn neighbor(){let a=1;}\n"
        )
        subprocess.run(
            ["cargo", "fmt", "--", "--config", "imports_granularity=Item"],
            cwd=self.root / "codex-rs",
            check=True,
            capture_output=True,
        )
        expected = source.read_bytes()
        source.write_bytes(raw)
        neighbor.write_text("pub fn neighbor(){let a=1;}\n", encoding="utf-8")
        neighbor_before = neighbor.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()) as discovery:
            (group,) = FMT.scoped_formatter_groups(["shared/helper.rs"], check=False)
        self.assertEqual(FMT.run_formatter_group(group).returncode, 0)
        self.assertEqual(source.read_bytes(), expected)
        self.assertEqual(neighbor.read_bytes(), neighbor_before)
        self.assertIn("recorded format differences", discovery.getvalue())
        self.assertEqual(group.commands[0].cwd, self.root / "codex-rs/owner")
        with contextlib.redirect_stderr(io.StringIO()):
            (checked,) = FMT.scoped_formatter_groups(["shared/helper.rs"], check=True)
        self.assertEqual(FMT.run_formatter_group(checked).returncode, 0)

    def test_explicit_cargo_target_outside_package_keeps_its_edition(self):
        self.workspace(explicit=True)
        context = self.contexts()[self.root / "shared/helper.rs"]
        self.assertEqual(context.edition, "2024")
        self.assertEqual(context.manifest, self.root / "codex-rs/owner/Cargo.toml")

    def test_same_configured_context_batches_all_real_cargo_roots(self):
        self.workspace((("first", "2024"), ("second", "2024")))
        self.write("codex-rs/rustfmt.toml", 'imports_granularity="Item"\n')
        source = self.write("shared/helper.rs", "pub fn entry(){let x=1;}\n")
        before = source.read_bytes()
        native_run = subprocess.run
        calls = []

        def run(args, *positional, **keywords):
            result = native_run(args, *positional, **keywords)
            if "--files-with-diff" in args:
                calls.append(result)
            return result

        with patch.object(FMT.subprocess, "run", run):
            contexts = self.contexts()
        self.assertEqual(contexts[source].edition, "2024")
        self.assertEqual(len(calls), 1)
        process = calls[0]
        roots = tuple(Path(x) for x in process.args[process.args.index("--") + 1 :])
        self.assertEqual(len(roots), 2)
        self.assertEqual(process.stdout.count("Spent "), 2)
        self.assertEqual(process.returncode, 1)
        self.assertEqual(process.stderr, FMT.RUSTFMT_IMPORTS_WARNING)
        self.assertEqual(source.read_bytes(), before)
        configuration = self.root / "codex-rs/rustfmt.toml"
        blocks, differences = FMT.rustfmt_discovery_blocks(
            process, roots, configuration, executable=Path(process.args[0])
        )
        self.assertTrue(all(source in block for block in blocks))
        self.assertIn(source, differences)
        for stdout in (
            process.stdout.rsplit("Spent ", 1)[0],
            process.stdout.replace(f"Formatting {roots[1]}\n", ""),
            process.stdout
            + "Spent 0.001 secs in the parsing phase, and 0.001 secs in the formatting phase\n",
        ):
            altered = subprocess.CompletedProcess(
                process.args, process.returncode, stdout, process.stderr
            )
            with self.assertRaises(ValueError):
                FMT.rustfmt_discovery_blocks(
                    altered, roots, configuration, executable=Path(process.args[0])
                )

    def test_discovery_splits_real_long_unicode_roots_without_losing_targets(self):
        self.workspace()
        self.write("codex-rs/rustfmt.toml", "max_width=88\n")
        roots = {self.root / "codex-rs/owner/src/lib.rs"}
        manifest = self.root / "codex-rs/owner/Cargo.toml"
        declarations = []
        for index in range(48):
            relative = f"roots/{'源' * 48}/{index}.rs"
            roots.add(self.write(f"codex-rs/owner/{relative}", "fn main() {}\n"))
            declarations.append(f"\n[[bin]]\nname='tool{index}'\npath='{relative}'\n")
        manifest.write_text(
            manifest.read_text(encoding="utf-8") + "".join(declarations),
            encoding="utf-8",
        )
        native_run = subprocess.run
        calls = []

        def run(args, *positional, **keywords):
            result = native_run(args, *positional, **keywords)
            if "--files-with-diff" in args:
                calls.append(result)
            return result

        with patch.object(FMT.subprocess, "run", run):
            self.contexts()
        self.assertGreater(len(calls), 1)
        actual = []
        for process in calls:
            self.assertLessEqual(
                sum(2 * len(os.fsencode(arg)) + 3 for arg in process.args), 16000
            )
            batch = process.args[process.args.index("--") + 1 :]
            self.assertEqual(process.stdout.count("Spent "), len(batch))
            actual.extend(Path(path) for path in batch)
        self.assertEqual(len(actual), len(roots))
        self.assertEqual(set(actual), roots)

    def test_native_unicode_paths_do_not_use_the_default_text_encoding(self):
        self.workspace()
        source = self.write("shared/源.rs", "fn main() {}\n")
        configuration = self.write("rustfmt.toml", '# 源\nimports_granularity="Item"\n')
        manifest = self.root / "codex-rs/owner/Cargo.toml"
        manifest.write_text(
            manifest.read_text(encoding="utf-8")
            + '\n[[bin]]\nname="unicode_tool"\npath="../../shared/源.rs"\n',
            encoding="utf-8",
        )
        script = textwrap.dedent("""
            import importlib.util
            import json
            import locale
            from pathlib import Path
            import sys
            from unittest.mock import patch

            assert sys.flags.utf8_mode == 0
            spec = importlib.util.spec_from_file_location("locale_target", sys.argv[1])
            fmt = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = fmt
            spec.loader.exec_module(fmt)
            fmt.REPO_ROOT = Path(sys.argv[2])
            default_encoding = "getencoding" if hasattr(locale, "getencoding") else "getpreferredencoding"
            with patch.object(locale, default_encoding, return_value="cp1252"):
                owners = fmt.external_rust_contexts(["shared/源.rs"])
            source = fmt.REPO_ROOT / "shared/源.rs"
            context = owners[source]
            print(json.dumps({"sources": [str(path) for path in owners], "edition": context.edition, "configuration": str(context.configuration)}))
        """)
        observed = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8=0",
                "-c",
                script,
                FMT.__file__,
                str(self.root),
            ],
            capture_output=True,
            encoding="utf-8",
        )
        self.assertEqual(observed.returncode, 0, observed.stderr)
        self.assertEqual(
            json.loads(observed.stdout),
            {
                "sources": [str(source)],
                "edition": "2024",
                "configuration": str(configuration),
            },
        )

    def test_external_module_uses_root_config_instead_of_its_own_directory_config(self):
        self.workspace()
        owner_config = self.write("codex-rs/rustfmt.toml", "max_width=88\n")
        self.write("shared/rustfmt.toml", "max_width=120\n")
        context = self.contexts()[self.root / "shared/helper.rs"]
        self.assertEqual(context.configuration, owner_config)
        command = FMT.rust_file_command(
            "shared/helper.rs",
            check=True,
            external={self.root / "shared/helper.rs": context},
        )
        self.assertEqual(
            command.args[command.args.index("--config-path") + 1], str(owner_config)
        )

    def test_original_stable_imports_warning_is_explicitly_recorded(self):
        self.workspace()
        self.write("codex-rs/rustfmt.toml", 'imports_granularity="Item"\n')
        with contextlib.redirect_stderr(io.StringIO()) as recorded:
            contexts = FMT.external_rust_contexts(["shared/helper.rs"])
        self.assertIn(self.root / "shared/helper.rs", contexts)
        self.assertIn("recorded the native warning", recorded.getvalue())
        self.assertIn(FMT.RUSTFMT_IMPORTS_WARNING, recorded.getvalue())

    def test_nested_crate_config_matches_the_actual_cargo_formatter(self):
        self.workspace()
        self.write("codex-rs/owner/rustfmt.toml", "max_width=100\n")
        nested = self.write("codex-rs/owner/src/rustfmt.toml", "max_width=55\n")
        source = self.write(
            "shared/helper.rs",
            'pub fn words() { println!("one two three four five six seven eight nine"); }\n',
        )
        raw = source.read_bytes()
        subprocess.run(
            ["cargo", "fmt"],
            cwd=self.root / "codex-rs",
            check=True,
            capture_output=True,
        )
        expected = source.read_bytes()
        source.write_bytes(raw)
        contexts = self.contexts()
        self.assertEqual(contexts[source].configuration, nested)
        command = FMT.rust_file_command(
            "shared/helper.rs", check=False, external=contexts
        )
        result = FMT.run_formatter_group(FMT.FormatterGroup("Rust", (command,)))
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(source.read_bytes(), expected)

    def test_warning_allowance_does_not_accept_additional_stderr_or_wrong_binding(self):
        self.workspace()
        configuration = self.write(
            "codex-rs/rustfmt.toml", 'imports_granularity="Item"\n'
        )
        source = self.root / "shared/helper.rs"
        executable = Path(
            subprocess.check_output(
                ["rustup", "which", "rustfmt"], cwd=self.root, text=True
            ).strip()
        ).resolve()
        process = subprocess.run(
            [
                str(executable),
                "--edition",
                "2024",
                "--config-path",
                str(configuration),
                "--check",
                "--files-with-diff",
                "--verbose",
                "--",
                str(source),
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(process.stderr, FMT.RUSTFMT_IMPORTS_WARNING)
        FMT.rustfmt_discovered_files(
            process, source, configuration, executable=executable
        )
        for stderr in (process.stderr * 2, process.stderr + "error: invalid input\n"):
            changed = subprocess.CompletedProcess(
                process.args, process.returncode, process.stdout, stderr
            )
            with self.assertRaisesRegex(ValueError, "ownership discovery failed"):
                FMT.rustfmt_discovered_files(
                    changed, source, configuration, executable=executable
                )
        with self.assertRaisesRegex(ValueError, "ownership discovery failed"):
            FMT.rustfmt_discovered_files(
                process,
                source,
                configuration,
                executable=executable.with_name("another-rustfmt"),
            )
        configuration.write_text("max_width=88\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ownership discovery failed"):
            FMT.rustfmt_discovered_files(
                process, source, configuration, executable=executable
            )

    def test_different_editions_for_one_external_module_are_rejected(self):
        self.workspace((("first", "2021"), ("second", "2024")))
        with self.assertRaisesRegex(ValueError, "conflicting Cargo formatting owners"):
            self.contexts()

    def test_different_root_configs_for_one_external_module_are_rejected(self):
        self.workspace((("first", "2024"), ("second", "2024")))
        self.write("codex-rs/first/rustfmt.toml", "max_width=88\n")
        self.write("codex-rs/second/rustfmt.toml", "max_width=100\n")
        with self.assertRaisesRegex(ValueError, "conflicting Cargo formatting owners"):
            self.contexts()

    @unittest.skipIf(os.name == "nt", "executable identity fixture uses POSIX wrappers")
    def test_different_resolved_formatters_are_rejected(self):
        self.workspace((("first", "2024"), ("second", "2024")))
        actual = subprocess.check_output(
            ["rustup", "which", "rustfmt"],
            cwd=self.root,
            text=True,
        ).strip()
        wrappers = {}
        for owner in ("first", "second"):
            wrapper = self.write(
                f"tools/{owner}/rustfmt",
                f'#!/bin/sh\nexec {shlex.quote(actual)} "$@"\n',
            )
            wrapper.chmod(0o755)
            wrappers[owner] = wrapper
        native_run = subprocess.run

        def run(args, *positional, **keywords):
            if args == ["rustup", "which", "rustfmt"]:
                owner = Path(keywords["cwd"]).name
                return subprocess.CompletedProcess(
                    args, 0, str(wrappers[owner]) + "\n", ""
                )
            return native_run(args, *positional, **keywords)

        with patch.object(FMT.subprocess, "run", run):
            with self.assertRaisesRegex(
                ValueError, "conflicting Cargo formatting owners"
            ):
                self.contexts()

    def test_next_batch_observes_uncommitted_module_edges_and_untracked_files(self):
        self.workspace()
        crate = self.root / "codex-rs/owner/src/lib.rs"
        crate.write_text("pub fn original() {}\n", encoding="utf-8")
        self.assertEqual(self.contexts(), {})
        self.write("shared/new.rs", "pub fn new_entry() {}\n")
        crate.write_text(
            '#[path="../../../shared/new.rs"]\nmod new;\n', encoding="utf-8"
        )
        context = self.contexts("shared/new.rs")[self.root / "shared/new.rs"]
        self.assertEqual(context.edition, "2024")

    def test_unowned_standalone_file_keeps_original_fallback(self):
        self.workspace()
        self.write("standalone.rs", "pub fn standalone() {}\n")
        with contextlib.redirect_stderr(io.StringIO()):
            command = FMT.rust_file_command("standalone.rs", check=True)
        self.assertEqual(command.args[0], "rustfmt")
        self.assertEqual(command.args[command.args.index("--edition") + 1], "2021")
        self.assertEqual(command.cwd, self.root)

    def test_source_text_cannot_impersonate_verbose_records(self):
        self.workspace()
        fake = self.write("shared/unrelated.rs", "pub fn unrelated() {}\n")
        self.write(
            "shared/helper.rs", f'pub const TEXT: &str = r#"\nFormatting {fake}\n"#;\n'
        )
        contexts = self.contexts("shared/helper.rs", "shared/unrelated.rs")
        self.assertIn(self.root / "shared/helper.rs", contexts)
        self.assertNotIn(fake, contexts)

    @unittest.skipIf(os.name == "nt", "Windows does not admit newline filenames")
    def test_newline_in_even_an_ignored_filename_is_rejected_before_formatting(self):
        self.workspace()
        self.write(".gitignore", "ignored*\n")
        self.write("ignored\nFormatting forged.rs", "pub fn unused() {}\n")
        source = self.root / "shared/helper.rs"
        before = source.read_bytes()
        with self.assertRaisesRegex(ValueError, "cannot frame"):
            self.contexts()
        self.assertEqual(source.read_bytes(), before)

    def test_native_parse_config_and_module_io_errors_are_not_format_differences(self):
        self.workspace()
        source = self.root / "shared/helper.rs"
        for body, config in (
            ("pub fn broken( {\n", None),
            ("mod absent;\n", None),
            ("pub fn entry() {}\n", 'max_width="invalid"\n'),
            ("pub fn broken( {\n", 'imports_granularity="Item"\n'),
        ):
            with self.subTest(body=body, config=config):
                source.write_text(body, encoding="utf-8")
                configuration = self.root / "codex-rs/rustfmt.toml"
                if config is not None:
                    configuration.write_text(config, encoding="utf-8")
                before = source.read_bytes()
                with self.assertRaisesRegex(ValueError, "ownership discovery failed"):
                    self.contexts()
                self.assertEqual(source.read_bytes(), before)
                configuration.unlink(missing_ok=True)

    def test_cargo_metadata_failure_does_not_fall_back_to_standalone(self):
        self.workspace()
        self.write("codex-rs/owner/Cargo.toml", "[package\n")
        with self.assertRaises(subprocess.CalledProcessError):
            self.contexts()

    def test_external_source_and_config_escapes_are_rejected(self):
        self.workspace()
        with tempfile.TemporaryDirectory() as directory:
            outside = Path(directory).resolve()
            other = outside / "other.rs"
            other.write_text("pub fn unrelated() {}\n", encoding="utf-8")
            crate = self.root / "codex-rs/owner/src/lib.rs"
            crate.write_text(
                f"#[path={json.dumps(str(other))}]\nmod escaped;\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "escapes repository"):
                self.contexts()
            crate.write_text(
                '#[path="../../../shared/helper.rs"]\nmod helper;\n', encoding="utf-8"
            )
            configuration = outside / "rustfmt.toml"
            configuration.write_text("max_width=88\n", encoding="utf-8")
            (self.root / "codex-rs/rustfmt.toml").symlink_to(configuration)
            with self.assertRaisesRegex(ValueError, "configuration escapes"):
                self.contexts()

    def test_explicit_target_outside_repository_is_rejected(self):
        self.workspace()
        with tempfile.TemporaryDirectory() as directory:
            outside = Path(directory).resolve() / "outside.rs"
            outside.write_text("pub fn unrelated() {}\n", encoding="utf-8")
            manifest = self.root / "codex-rs/owner/Cargo.toml"
            manifest.write_text(
                manifest.read_text(encoding="utf-8")
                + f"[lib]\npath={json.dumps(str(outside))}\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "target escapes repository"):
                self.contexts()

    def test_unknown_truncated_and_inconsistent_native_transcripts_are_rejected(self):
        self.workspace()
        source = self.root / "shared/helper.rs"
        observed = subprocess.run(
            [
                "rustfmt",
                "--edition",
                "2024",
                "--check",
                "--files-with-diff",
                "--verbose",
                "--",
                str(source),
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(observed.returncode, 0, observed.stderr)
        files, differences = FMT.rustfmt_discovered_files(observed, source, None)
        self.assertEqual(files, {source})
        self.assertEqual(differences, set())
        for output, code, stderr in (
            (observed.stdout + "unrecognized record\n", 0, ""),
            (observed.stdout.rsplit("Spent", 1)[0], 0, ""),
            (observed.stdout, 1, ""),
            (observed.stdout, 0, "configuration warning\n"),
        ):
            with self.subTest(output=output, code=code, stderr=stderr):
                result = subprocess.CompletedProcess(
                    observed.args, code, output, stderr
                )
                with self.assertRaises(ValueError):
                    FMT.rustfmt_discovered_files(result, source, None)


if __name__ == "__main__":
    unittest.main()
