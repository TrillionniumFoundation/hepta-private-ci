"""Real Cargo regression for equal-profile host and application artifacts."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

BUILDER = Path(__file__).with_name("build_native.py")


@unittest.skipUnless(shutil.which("cargo") and shutil.which("rustc"), "Rust tools required")
class NativeBuildUnitTests(unittest.TestCase):
    def exercise(self, extra_application_version=False, proc_macro=False):
        with tempfile.TemporaryDirectory(prefix="hepta-native-unit-") as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            crates = workspace / "codex-rs"
            crates.mkdir(parents=True)
            names = ["codex-hepta-automation", "codex-hepta-intelligence",
                     "codex-hepta-fleet", "codex-hepta-neuron",
                     "codex-hepta-contracts", "codex-hepta-types",
                     "codex-hepta-paths", "tokio", "serde_json"]
            if proc_macro:
                names.append("fixture-derive")
            (crates / "Cargo.toml").write_text(
                "[workspace]\nresolver = \"2\"\nmembers = " + json.dumps(names) +
                "\n[profile.dev]\ndebug = 0\n"
                "[profile.dev.build-override]\ndebug = 0\ndebug-assertions = true\n"
                "overflow-checks = true\n")
            marker = ('pub struct Marker;\npub fn flavor() -> &\'static str {'
                      'if cfg!(feature = "app") {"application"} else {"host"}}\n')
            for name in names:
                crate = crates / name
                (crate / "src").mkdir(parents=True)
                manifest = (f'[package]\nname = "{name}"\nversion = "0.1.0"\n'
                            'edition = "2024"\n')
                body = "pub fn fixture() {}\n"
                if name == "fixture-derive":
                    manifest += "[lib]\nproc-macro = true\n"
                    body = ("extern crate proc_macro;\n"
                            "#[proc_macro_attribute]\n"
                            "pub fn qualify(_: proc_macro::TokenStream, item: "
                            "proc_macro::TokenStream) -> proc_macro::TokenStream { item }\n")
                if name == "codex-hepta-contracts" and proc_macro:
                    manifest += '[dependencies]\nfixture-derive = { path = "../fixture-derive" }\n'
                    body = "pub use fixture_derive::qualify;\n#[qualify]\npub fn fixture() {}\n"
                if name in ("tokio", "serde_json"):
                    manifest += "[features]\napp = []\nhost = []\n"
                    body = marker
                if name == "codex-hepta-automation":
                    manifest += "[dependencies]\n"
                    for dependency in names[3:7]:
                        manifest += f'{dependency} = {{ path = "../{dependency}" }}\n'
                    for dependency in ("tokio", "serde_json"):
                        manifest += (f'{dependency} = {{ path = "../{dependency}", '
                                     'features = ["app"] }\n')
                    manifest += "[build-dependencies]\n"
                    for dependency in ("tokio", "serde_json"):
                        manifest += (f'{dependency} = {{ path = "../{dependency}", '
                                     'features = ["host"] }\n')
                    body = ("pub fn accept_tokio(_: tokio::Marker) {}\n"
                            "pub fn accept_json(_: serde_json::Marker) {}\n")
                    (crate / "build.rs").write_text(
                        'fn main() { assert_eq!(tokio::flavor(), "host"); '
                        'assert_eq!(serde_json::flavor(), "host"); }\n')
                if name == "codex-hepta-fleet" and extra_application_version:
                    extra = workspace / "extra-serde-json"
                    (extra / "src").mkdir(parents=True)
                    (extra / "Cargo.toml").write_text(
                        '[package]\nname = "serde_json"\nversion = "0.2.0"\n'
                        'edition = "2024"\n[features]\napp = []\nhost = []\n')
                    (extra / "src/lib.rs").write_text(marker)
                    manifest += ("[dependencies]\nserde_json_other = { package = "
                                 '"serde_json", path = "../../extra-serde-json", '
                                 'features = ["app"] }\n')
                    body = "pub fn fixture() -> serde_json_other::Marker { serde_json_other::Marker }\n"
                (crate / "Cargo.toml").write_text(manifest)
                (crate / "src/lib.rs").write_text(body)
            sources = workspace / "qualification/cell_circuit_route_20261208"
            sources.mkdir(parents=True)
            macro_source = ("#[codex_hepta_contracts::qualify]\n"
                            "fn macro_value() -> u32 { 42 }\n") if proc_macro else ""
            macro_check = "assert_eq!(macro_value(), 42);\n" if proc_macro else ""
            (sources / "native_driver.rs").write_text(
                macro_source + "fn main() {\n" + macro_check +
                "codex_hepta_automation::accept_tokio(tokio::Marker);\n"
                "codex_hepta_automation::accept_json(serde_json::Marker);\n"
                'assert_eq!(tokio::flavor(), "application");\n'
                'assert_eq!(serde_json::flavor(), "application");\n'
                'println!("application-universe-ok");\n}\n')
            env = dict(os.environ, CARGO_BUILD_JOBS="1", CARGO_PROFILE_DEV_DEBUG="0",
                       CARGO_PROFILE_TEST_DEBUG="0", CARGO_INCREMENTAL="0")
            subprocess.run(["cargo", "generate-lockfile", "--offline"], cwd=crates,
                           env=env, capture_output=True, text=True, check=True)
            output, target = root / "output", root / "target"
            built = subprocess.run([sys.executable, str(BUILDER), str(workspace),
                                    str(target), str(output)], env=env,
                                   capture_output=True, text=True, timeout=120)
            if extra_application_version:
                self.assertNotEqual(built.returncode, 0)
                self.assertIn("Missing or ambiguous native libraries", built.stderr)
                self.assertFalse((output / "native_driver").exists())
                return
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            records = [json.loads(line) for line in (output / "cargo.jsonl").read_text().splitlines()]
            for name in ("tokio", "serde_json"):
                units = [r for r in records if r.get("reason") == "compiler-artifact"
                         and r["target"]["name"] == name]
                self.assertEqual(len(units), 2)
                self.assertEqual(units[0]["profile"], units[1]["profile"])
            actual = subprocess.check_output([str(output / "native_driver")], text=True)
            self.assertEqual(actual, "application-universe-ok\n")

    def test_equal_profiles_use_the_application_type_universe(self):
        self.exercise()

    def test_host_proc_macros_remain_available_to_application_metadata(self):
        self.exercise(proc_macro=True)

    def test_multiple_application_versions_remain_ambiguous(self):
        self.exercise(extra_application_version=True)


if __name__ == "__main__":
    unittest.main()
