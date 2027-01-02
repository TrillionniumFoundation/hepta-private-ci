"""Exercise scoped formatting with the host's real rustfmt and Cargo tools."""

import importlib.util
import hashlib
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "repo_format_rustfmt_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)


class RealRustfmtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for tool in ("rustfmt", "cargo"):
            subprocess.run([tool, "--version"], check=True, capture_output=True)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="formatter space' ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        patcher = patch.object(FMT, "REPO_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.directory = self.root / "codex-rs" / "owner space'"
        self.directory.mkdir(parents=True)

    def write(self, name, content):
        path = self.directory / name
        path.write_bytes(content.encode("utf-8"))
        return path

    def sources(self):
        return {path.name: path.read_bytes() for path in self.directory.glob("*.rs")}

    def group(self, paths, *, check):
        (group,) = FMT.scoped_formatter_groups(
            [path.relative_to(self.root).as_posix() for path in paths], check=check
        )
        return group

    def run_group(self, group):
        original_run = subprocess.run
        with patch.object(FMT.subprocess, "run", wraps=original_run) as runner:
            result = FMT.run_formatter_group(group)
        return result, [
            (call.args[0], call.kwargs["cwd"]) for call in runner.call_args_list
        ]

    def test_check_batches_quoted_paths_and_leaves_unselected_module_untouched(self):
        first = self.write("lib.rs", "mod unselected;\n\npub fn first() {}\n")
        second = self.write("选中 space'.rs", "pub fn second() {}\n")
        self.write("unselected.rs", "pub fn broken(\n")
        before = self.sources()
        group = self.group([first, second], check=True)

        result, calls = self.run_group(group)

        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(
            calls, [((*group.commands[0].args, str(second)), self.directory)]
        )
        self.assertEqual(self.sources(), before)

    def test_check_preserves_real_format_and_parse_failures_without_writing(self):
        second = self.write("second.rs", "pub fn second() {}\n")
        self.write("unselected.rs", "pub fn unselected(\n")
        for source in ("pub fn first( ) {}\n", "pub fn first(\n"):
            with self.subTest(source=source):
                first = self.write("first.rs", source)
                before = self.sources()
                group = self.group([first, second], check=True)
                command = group.commands[0]
                baseline = subprocess.run(
                    command.args, cwd=command.cwd, capture_output=True
                )

                result, calls = self.run_group(group)

                self.assertNotEqual(baseline.returncode, 0)
                self.assertEqual(result.returncode, baseline.returncode)
                self.assertEqual(len(calls), 1)
                self.assertEqual(self.sources(), before)

    def test_fix_stops_at_parse_failure_before_modifying_later_files(self):
        first = self.write("a.rs", "mod unselected;\n\npub fn first( ) {}\n")
        broken = self.write("b.rs", "pub fn broken(\n")
        later = self.write("c.rs", "pub fn later( ) {}\n")
        self.write("unselected.rs", "pub fn unselected(\n")
        expected = self.sources()
        expected["a.rs"] = b"mod unselected;\n\npub fn first() {}\n"
        group = self.group([first, broken, later], check=False)

        result, calls = self.run_group(group)

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(
            calls, [(command.args, command.cwd) for command in group.commands[:2]]
        )
        self.assertEqual(self.sources(), expected)

    def test_real_check_splits_long_unicode_arguments_without_losing_sources(self):
        paths = [
            self.write(f"{'界' * 40}{i:03}.rs", "pub fn entry() {}\n")
            for i in range(60)
        ]
        before = self.sources()
        group = self.group(paths, check=True)

        result, calls = self.run_group(group)

        self.assertEqual(result.returncode, 0, result.output)
        self.assertGreater(len(calls), 1)
        self.assertLess(len(calls), len(paths))
        self.assertEqual(
            [source for args, _ in calls for source in args[args.index("--") + 1 :]],
            [command.args[-1] for command in group.commands],
        )
        for args, cwd in calls:
            self.assertEqual(cwd, self.directory)
            self.assertLessEqual(
                sum(2 * len(os.fsencode(arg)) + 3 for arg in args), 16000
            )
        self.assertEqual(self.sources(), before)

    def retained_lookup_references(self):
        relative = Path("hia/tests/fixtures/tabular_grid_lookup")
        destination = self.root / relative
        destination.mkdir(parents=True)
        manifest = destination / "original-reference.json"
        document = {
            "schema": "codex.hia.tabular-grid.original-rust-reference.v1",
            "files": [],
        }
        paths = []
        for index, name in enumerate(
            (
                "fixture.rs",
                "lookup_common.rs",
                "original_lookup.rs",
                "original_types.rs",
            )
        ):
            # Legacy-v1 policy is still covered independently of the repository's
            # current v3 authored-driver and frozen-data layout.
            raw = f"pub fn original_{index}( ) {{}}\n".encode()
            target = destination / name
            target.write_bytes(raw)
            document["files"].append(
                {
                    "path": name,
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            )
            paths.append(target)
        manifest.write_text(json.dumps(document))
        self.assertEqual(len(paths), 4)
        return manifest, paths

    def current_lookup_references(self):
        relative = Path("hia/tests/fixtures/tabular_grid_lookup")
        repository = Path(__file__).resolve().parents[1]
        original = repository / relative / "original-reference.json"
        manifest = self.root / relative / original.name
        manifest.parent.mkdir(parents=True)
        manifest.write_bytes(original.read_bytes())
        document = json.loads(original.read_bytes())
        drivers, frozen = [], []
        for row in [*document["driver_sources"], *document["files"]]:
            target = self.root / relative / row["path"]
            target.write_bytes((repository / relative / row["path"]).read_bytes())
            if row in document["driver_sources"]:
                drivers.append(target)
        for row in document["retained_original_source_files"]:
            target = self.root / row["fixture"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((repository / row["fixture"]).read_bytes())
            frozen.append(target)
        return manifest, drivers, frozen

    def test_v3_authored_drivers_and_neighbor_stay_in_normal_format_scope(self):
        _, drivers, frozen = self.current_lookup_references()
        immutable = {path: path.read_bytes() for path in frozen}
        fixture = next(path for path in drivers if path.name == "fixture.rs")
        fixture.write_bytes(
            fixture.read_bytes().replace(b"fn key_name(", b"fn key_name (", 1)
        )
        product = self.write("current.rs", "pub fn product( ) {}\n")
        neighbor = drivers[0].with_name("current_product.rs")
        neighbor.write_bytes(b"pub fn neighbor( ) {}\n")
        paths = [*drivers, product, neighbor]
        group = self.group(paths, check=False)
        self.assertEqual(
            [command.args[-1] for command in group.commands], sorted(map(str, paths))
        )
        result, _ = self.run_group(group)
        self.assertEqual(result.returncode, 0, result.output)
        self.assertIn(b"fn key_name(", fixture.read_bytes())
        self.assertEqual(neighbor.read_bytes(), b"pub fn neighbor() {}\n")
        self.assertEqual({path: path.read_bytes() for path in frozen}, immutable)
        checked, _ = self.run_group(self.group(paths, check=True))
        self.assertEqual(checked.returncode, 0, checked.output)

    def test_v3_checks_every_frozen_original_before_formatting_any_driver(self):
        _, drivers, frozen = self.current_lookup_references()
        product = self.write("current.rs", "pub fn product( ) {}\n")
        for source in frozen:
            before = source.read_bytes()
            source.write_bytes(before + b"\n")
            for check in (False, True):
                with self.subTest(source=source.name, check=check):
                    with self.assertRaisesRegex(
                        ValueError, "retained Rust reference drift"
                    ):
                        self.group([product, drivers[0]], check=check)
                    self.assertEqual(product.read_bytes(), b"pub fn product( ) {}\n")
            source.write_bytes(before)

    def test_v3_cannot_rebind_original_authority_or_expand_driver_exemptions(self):
        manifest, drivers, frozen = self.current_lookup_references()
        before = manifest.read_bytes()
        for kind in (
            "rehash-original",
            "original-revision",
            "missing-driver",
            "extra-driver",
            "driver-fields",
            "policy",
        ):
            with self.subTest(kind=kind):
                changed = json.loads(before)
                if kind == "rehash-original":
                    changed["retained_original_source_files"][0]["sha256"] = "0" * 64
                elif kind == "original-revision":
                    changed["receiving_original_base"]["head"] = "a" * 40
                elif kind == "missing-driver":
                    changed["driver_sources"].pop()
                elif kind == "extra-driver":
                    changed["driver_sources"].append(
                        {
                            "path": "extra.rs",
                            "bytes": 1,
                            "sha256": "0" * 64,
                        }
                    )
                elif kind == "driver-fields":
                    changed["driver_sources"][0]["bytes"] = True
                else:
                    changed["driver_source_policy"][
                        "frozen_original_source_rows_mutable"
                    ] = True
                manifest.write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError, "retained Rust reference"):
                    self.group(drivers, check=False)
                manifest.write_bytes(before)
        frozen[-1].unlink()
        with self.assertRaisesRegex(ValueError, "retained Rust reference source path"):
            self.group(drivers[:1], check=True)

    def test_v3_allows_only_declared_driver_hash_rebinding_after_formatting(self):
        manifest, drivers, frozen = self.current_lookup_references()
        before = {path: path.read_bytes() for path in frozen}
        document = json.loads(manifest.read_bytes())
        for row in document["driver_sources"]:
            source = manifest.parent / row["path"]
            source.write_bytes(source.read_bytes() + b"\n")
            row["bytes"] = source.stat().st_size
            row["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(document))
        group = self.group(drivers, check=False)
        self.assertEqual(len(group.commands), 4)
        self.assertEqual({path: path.read_bytes() for path in frozen}, before)

    def test_retained_oracles_stay_exact_while_product_and_neighbor_are_formatted(self):
        _, references = self.retained_lookup_references()
        before = {path: path.read_bytes() for path in references}
        product = self.write("current.rs", "pub fn product( ) {}\n")
        neighbor = references[0].with_name("current_product.rs")
        neighbor.write_bytes(b"pub fn neighbor( ) {}\n")
        paths = [*references, product, neighbor]

        group = self.group(paths, check=False)
        self.assertEqual(
            [command.args[-1] for command in group.commands],
            sorted([str(product), str(neighbor)]),
        )
        result, _ = self.run_group(group)

        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual({path: path.read_bytes() for path in references}, before)
        self.assertEqual(product.read_bytes(), b"pub fn product() {}\n")
        self.assertEqual(neighbor.read_bytes(), b"pub fn neighbor() {}\n")
        checked, _ = self.run_group(self.group(paths, check=True))
        self.assertEqual(checked.returncode, 0, checked.output)
        self.assertEqual({path: path.read_bytes() for path in references}, before)

    def test_retained_oracle_drift_is_rejected_before_product_formatting(self):
        _, references = self.retained_lookup_references()
        product = self.write("current.rs", "pub fn product( ) {}\n")
        product_before = product.read_bytes()
        for reference in references:
            original = reference.read_bytes()
            changed = bytes([original[0] ^ 1]) + original[1:]
            for data in (changed, original + b"\n"):
                reference.write_bytes(data)
                for check in (False, True):
                    with self.subTest(
                        reference=reference.name, check=check, size=len(data)
                    ):
                        with self.assertRaisesRegex(
                            ValueError, "retained Rust reference drift"
                        ):
                            self.group([product, reference], check=check)
                        self.assertEqual(product.read_bytes(), product_before)
                        self.assertEqual(reference.read_bytes(), data)
            reference.write_bytes(original)

    def test_retained_manifest_does_not_allow_new_rust_exemptions_or_missing_pins(self):
        manifest, references = self.retained_lookup_references()
        original = manifest.read_bytes()
        product = self.write("current.rs", "pub fn product( ) {}\n")
        document = json.loads(original)
        rust_row = next(row for row in document["files"] if row["path"].endswith(".rs"))
        for kind in ("missing", "duplicate", "extra", "schema", "missing_manifest"):
            with self.subTest(kind=kind):
                changed = json.loads(original)
                if kind == "missing":
                    changed["files"].remove(rust_row)
                elif kind == "duplicate":
                    changed["files"].append(rust_row)
                elif kind == "extra":
                    changed["files"].append(
                        {"path": "current_product.rs", "bytes": 0, "sha256": ""}
                    )
                elif kind == "schema":
                    changed["schema"] = "unrecognized"
                if kind == "missing_manifest":
                    manifest.unlink()
                else:
                    manifest.write_text(json.dumps(changed), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "retained Rust reference"):
                    self.group([product, *references], check=False)
                self.assertEqual(product.read_bytes(), b"pub fn product( ) {}\n")
                manifest.write_bytes(original)

    def test_configuration_expansion_preserves_only_manifest_pinned_oracles(self):
        _, references = self.retained_lookup_references()
        before = {path: path.read_bytes() for path in references}
        product = self.write("current.rs", "pub fn product( ) {}\n")
        (self.root / "rustfmt.toml").write_text("max_width=100\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)

        (group,) = FMT.scoped_formatter_groups(["rustfmt.toml"], check=False)
        self.assertEqual(
            [command.args[-1] for command in group.commands], [str(product)]
        )
        result, _ = self.run_group(group)

        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(product.read_bytes(), b"pub fn product() {}\n")
        self.assertEqual({path: path.read_bytes() for path in references}, before)

    def retained_intuition_references(self):
        relative = Path("hia/tests/fixtures/intuition_calibrated")
        repository = Path(__file__).resolve().parents[1]
        destination = self.root / relative
        destination.mkdir(parents=True)
        original = repository / relative / "manifest.json"
        manifest = destination / original.name
        manifest.write_bytes(original.read_bytes())
        document = json.loads(original.read_bytes())
        paths = []
        for row in document["files"].values():
            source = repository / row["path"]
            target = self.root / row["path"]
            target.write_bytes(source.read_bytes())
            paths.append(target)
        self.assertEqual(len(paths), 6)
        framing = destination / "framing.rs"
        framing.write_bytes((repository / relative / framing.name).read_bytes())
        return manifest, paths, framing

    def test_retained_intuition_oracles_leave_framing_and_neighbor_in_scope(self):
        _, references, framing = self.retained_intuition_references()
        before = {path: path.read_bytes() for path in references}
        framing.write_bytes(framing.read_bytes() + b"\npub fn format_boundary( ) {}\n")
        framing_before = framing.read_bytes()
        product = self.write("current.rs", "pub fn product( ) {}\n")
        neighbor = framing.with_name("current_product.rs")
        neighbor.write_bytes(b"pub fn neighbor( ) {}\n")
        paths = [*references, framing, product, neighbor]

        group = self.group(paths, check=False)
        self.assertEqual(
            [command.args[-1] for command in group.commands],
            sorted([str(framing), str(product), str(neighbor)]),
        )
        result, _ = self.run_group(group)

        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual({path: path.read_bytes() for path in references}, before)
        self.assertNotEqual(framing.read_bytes(), framing_before)
        self.assertIn(b"pub fn format_boundary() {}", framing.read_bytes())
        self.assertEqual(product.read_bytes(), b"pub fn product() {}\n")
        self.assertEqual(neighbor.read_bytes(), b"pub fn neighbor() {}\n")
        checked, _ = self.run_group(self.group(paths, check=True))
        self.assertEqual(checked.returncode, 0, checked.output)
        self.assertEqual({path: path.read_bytes() for path in references}, before)

    def test_retained_intuition_source_drift_is_rejected_before_formatting(self):
        _, references, _ = self.retained_intuition_references()
        product = self.write("current.rs", "pub fn product( ) {}\n")
        product_before = product.read_bytes()
        for reference in references:
            original = reference.read_bytes()
            changed = bytes([original[0] ^ 1]) + original[1:]
            for data in (changed, original + b"\n"):
                reference.write_bytes(data)
                for check in (False, True):
                    with self.subTest(
                        reference=reference.name, check=check, size=len(data)
                    ):
                        with self.assertRaisesRegex(
                            ValueError, "retained Intuition Rust reference drift"
                        ):
                            self.group([product, reference], check=check)
                        self.assertEqual(product.read_bytes(), product_before)
                        self.assertEqual(reference.read_bytes(), data)
            reference.write_bytes(original)

    def test_retained_intuition_manifest_requires_exact_original_pins(self):
        manifest, references, framing = self.retained_intuition_references()
        original = manifest.read_bytes()
        product = self.write("current.rs", "pub fn product( ) {}\n")
        before = {path: path.read_bytes() for path in [*references, framing, product]}
        kinds = (
            "missing",
            "unknown",
            "schema",
            "revision",
            "files_type",
            "row_type",
            "path",
            "original_path",
            "bytes",
            "bytes_bool",
            "sha256",
            "git_blob",
            "missing_sha256",
            "missing_git_blob",
            "missing_manifest",
        )
        for kind in kinds:
            with self.subTest(kind=kind):
                changed = json.loads(original)
                row = changed["files"]["calibrated"]
                if kind == "missing":
                    del changed["files"]["calibrated"]
                elif kind == "unknown":
                    changed["files"]["framing"] = changed["framing"]
                elif kind in ("schema", "revision"):
                    changed[kind] = "unrecognized"
                elif kind == "files_type":
                    changed["files"] = list(changed["files"].values())
                elif kind == "row_type":
                    changed["files"]["calibrated"] = None
                elif kind == "path":
                    row["path"] = framing.relative_to(self.root).as_posix()
                elif kind == "original_path":
                    row["original_path"] = "codex-rs/current_product.rs"
                elif kind == "bytes":
                    row["bytes"] += 1
                elif kind == "bytes_bool":
                    row["bytes"] = True
                elif kind in ("sha256", "git_blob"):
                    row[kind] = "0" * len(row[kind])
                elif kind.startswith("missing_") and kind != "missing_manifest":
                    del row[kind.removeprefix("missing_")]
                if kind == "missing_manifest":
                    manifest.unlink()
                else:
                    manifest.write_text(json.dumps(changed), encoding="utf-8")
                for check in (False, True):
                    with self.assertRaisesRegex(
                        ValueError, "retained Intuition Rust reference"
                    ):
                        self.group([product, *references, framing], check=check)
                    self.assertEqual(
                        {path: path.read_bytes() for path in before}, before
                    )
                manifest.write_bytes(original)

    def test_retained_intuition_missing_unselected_original_is_rejected(self):
        _, references, _ = self.retained_intuition_references()
        product = self.write("current.rs", "pub fn product( ) {}\n")
        missing = references[-1]
        missing.unlink()
        for check in (False, True):
            with self.assertRaisesRegex(
                ValueError, "cannot read retained Intuition Rust reference"
            ):
                self.group([product, references[0]], check=check)
            self.assertEqual(product.read_bytes(), b"pub fn product( ) {}\n")
            self.assertFalse(missing.exists())

    def test_configuration_expansion_keeps_intuition_authored_rust_selected(self):
        _, references, framing = self.retained_intuition_references()
        before = {path: path.read_bytes() for path in references}
        product = self.write("current.rs", "pub fn product( ) {}\n")
        (self.root / "rustfmt.toml").write_text("max_width=100\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)

        (group,) = FMT.scoped_formatter_groups(["rustfmt.toml"], check=False)
        self.assertEqual(
            [command.args[-1] for command in group.commands],
            sorted([str(product), str(framing)]),
        )
        result, _ = self.run_group(group)

        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(product.read_bytes(), b"pub fn product() {}\n")
        self.assertEqual({path: path.read_bytes() for path in references}, before)

    def test_shared_hia_module_keeps_owning_cargo_format_context(self):
        repository = Path(__file__).resolve().parents[1]
        workspace = self.root / "codex-rs"
        package = workspace / "utils" / "hia-native"
        (package / "src").mkdir(parents=True)
        (workspace / "Cargo.toml").write_text(
            '[workspace]\nmembers = ["utils/hia-native"]\nresolver = "3"\n'
            '[workspace.package]\nedition = "2024"\n'
        )
        (workspace / "rust-toolchain.toml").write_bytes(
            (repository / "codex-rs" / "rust-toolchain.toml").read_bytes()
        )
        manifest = package / "Cargo.toml"
        manifest.write_text(
            '[package]\nname = "format-shared-hia"\nversion = "0.0.0"\n'
            "edition.workspace = true\n"
        )
        (package / "src" / "lib.rs").write_text(
            '#[path = "../../../../hia/cargo_owned_object.rs"]\nmod admission;\n'
        )
        source = self.root / "hia" / "cargo_owned_object.rs"
        source.parent.mkdir()
        original = (repository / "hia" / source.name).read_bytes()
        neighbor = source.with_name("unselected.rs")
        neighbor.write_bytes(b"pub fn broken(\n")
        cargo = ["cargo", "fmt", "--", "--config", "imports_granularity=Item"]

        for directory, configuration in (
            (workspace, 'edition = "2024"\n'),
            (workspace, 'edition = "2024"\nmax_width = 72\n'),
            (package, 'edition = "2024"\nmax_width = 88\n'),
        ):
            with self.subTest(directory=directory, configuration=configuration):
                (directory / "rustfmt.toml").write_text(configuration)
                source.write_bytes(original)
                formatted = subprocess.run(cargo, cwd=workspace, capture_output=True)
                self.assertEqual(formatted.returncode, 0, formatted.stderr)
                expected = source.read_bytes()

                checked, _ = self.run_group(self.group([source], check=True))
                self.assertEqual(checked.returncode, 0, checked.output)
                self.assertEqual(source.read_bytes(), expected)

                source.write_bytes(b"\n" + expected)
                fixed, _ = self.run_group(self.group([source], check=False))
                self.assertEqual(fixed.returncode, 0, fixed.output)
                self.assertEqual(source.read_bytes(), expected)
                cargo_checked = subprocess.run(
                    [*cargo, "--check"], cwd=workspace, capture_output=True
                )
                self.assertEqual(cargo_checked.returncode, 0, cargo_checked.stdout)
                self.assertEqual(neighbor.read_bytes(), b"pub fn broken(\n")

        manifest.unlink()
        with self.assertRaisesRegex(ValueError, "owning Rust crate missing"):
            self.group([source], check=False)
        self.assertEqual(source.read_bytes(), expected)

    def test_full_rust_group_keeps_one_real_cargo_fmt_invocation(self):
        workspace = self.root / "codex-rs"
        (workspace / "Cargo.toml").write_bytes(
            b'[workspace]\nmembers = ["example"]\nresolver = "2"\n'
        )
        package = workspace / "example"
        (package / "src").mkdir(parents=True)
        (package / "Cargo.toml").write_bytes(
            b'[package]\nname = "format-fixture"\nversion = "0.0.0"\nedition = "2021"\n'
        )
        source = package / "src" / "lib.rs"
        source.write_bytes(b"pub fn entry() {}\n")
        group = FMT.rust_formatter_group(check=True)

        result, calls = self.run_group(group)

        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(calls, [(group.commands[0].args, workspace)])
        self.assertEqual(source.read_bytes(), b"pub fn entry() {}\n")


if __name__ == "__main__":
    unittest.main()
