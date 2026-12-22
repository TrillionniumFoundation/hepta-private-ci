"""Validate route metadata without compiling or executing fixture build scripts."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
from consumer_manifest import select_consumers


class ConsumerManifestRoutes(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name).resolve()
        self.owner = {"package": "codex-utils-string", "path": "codex-rs/utils/string"}
        self.consumer = {
            "package": "codex-skills-extension", "path": "codex-rs/ext/skills",
            "route_kind": "direct-utility-owner-v1",
        }
        self.row = {
            "module": "token_budget",
            "production_link_sites": ["codex-rs/utils/string/build.rs"],
            "consumer_packages": [self.owner, self.consumer],
        }
        self.owners = {"string": self.owner}
        self.put("codex-rs/Cargo.toml", '[workspace.dependencies]\n'
                 'codex-utils-string = { path = "utils/string" }\n')
        self.put("codex-rs/utils/string/Cargo.toml", '[package]\nname = "codex-utils-string"\n'
                 '[features]\nhia-native = []\n')
        self.put("codex-rs/ext/skills/Cargo.toml", '[package]\nname = "codex-skills-extension"\n'
                 '[features]\nhia-native = ["codex-utils-string/hia-native"]\n'
                 '[dependencies]\ncodex-utils-string = { workspace = true }\n')
        self.put("codex-rs/utils/string/build.rs", 'include!("../../../hia/cargo_build.rs");\n'
                 'fn main() {\n    link_native("token_budget");\n}\n')
        self.put("hia/cargo_build.rs", (ROOT / "hia/cargo_build.rs").read_text())

    def put(self, relative, text):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def replace(self, relative, before, after):
        path = self.repo / relative
        text = path.read_text()
        self.assertEqual(text.count(before), 1)
        path.write_text(text.replace(before, after))

    def select(self):
        return select_consumers(self.repo, [self.row], self.owners)

    def test_direct_utility_selects_owner_and_real_consumer(self):
        self.assertEqual(self.select(), [
            {"package": "codex-skills-extension", "path": "codex-rs/ext/skills",
             "modules": ["token_budget"]},
            {"package": "codex-utils-string", "path": "codex-rs/utils/string",
             "modules": ["token_budget"]},
        ])

    def test_direct_utility_requires_forwarding(self):
        self.replace("codex-rs/ext/skills/Cargo.toml", '["codex-utils-string/hia-native"]', '[]')
        with self.assertRaisesRegex(ValueError, "does not enable"):
            self.select()

    def test_direct_utility_requires_exact_dependency_path(self):
        (self.repo / "codex-rs/other").mkdir()
        self.replace("codex-rs/Cargo.toml", '"utils/string"', '"other"')
        with self.assertRaisesRegex(ValueError, "path differs"):
            self.select()

    def test_direct_utility_rejects_optional_dependency(self):
        for relative, before, after in [
            ("codex-rs/ext/skills/Cargo.toml", "workspace = true", "workspace = true, optional = true"),
            ("codex-rs/Cargo.toml", 'path = "utils/string"', 'path = "utils/string", optional = true'),
        ]:
            with self.subTest(relative=relative):
                path = self.repo / relative
                original = path.read_text()
                self.replace(relative, before, after)
                with self.assertRaisesRegex(ValueError, "non-optional"):
                    self.select()
                path.write_text(original)

    def test_direct_utility_requires_owner_feature(self):
        self.replace("codex-rs/utils/string/Cargo.toml", "hia-native = []", "other = []")
        with self.assertRaisesRegex(ValueError, "missing consumer feature"):
            self.select()

    def test_direct_utility_requires_declared_module_once(self):
        path = self.repo / "codex-rs/utils/string/build.rs"
        original = path.read_text()
        for replacement in ['link_native("other");', 'link_native("token_budget"); link_native("token_budget");']:
            with self.subTest(replacement=replacement):
                path.write_text(original.replace('link_native("token_budget");', replacement))
                with self.assertRaisesRegex(ValueError, "exactly once"):
                    self.select()

    def test_direct_utility_requires_canonical_include(self):
        path = self.repo / "codex-rs/utils/string/build.rs"
        original = path.read_text()
        for include in ["../../../hia/../hia/cargo_build.rs", "../../hia/cargo_build.rs", "../../../hia/other.rs"]:
            with self.subTest(include=include):
                path.write_text(original.replace("../../../hia/cargo_build.rs", include))
                with self.assertRaisesRegex(ValueError, "canonical include"):
                    self.select()

    def test_direct_utility_requires_exact_shared_builder(self):
        path = self.repo / "hia/cargo_build.rs"
        path.write_text(path.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "builder identity"):
            self.select()

    def test_direct_utility_rejects_extra_build_statements(self):
        self.replace("codex-rs/utils/string/build.rs", 'link_native("token_budget");',
                     'link_native("token_budget");\n    println!("extra");')
        with self.assertRaisesRegex(ValueError, "only its canonical include"):
            self.select()

    def test_direct_utility_rejects_route_overrides(self):
        for key, value in [("via", []), ("via", None), ("link_feature", "token-budget")]:
            with self.subTest(key=key, value=value):
                self.consumer[key] = value
                with self.assertRaisesRegex(ValueError, "cannot declare"):
                    self.select()
                del self.consumer[key]

    def test_unknown_route_kind_is_rejected_for_consumer_or_owner(self):
        for declaration in [self.consumer, self.owner]:
            with self.subTest(package=declaration["package"]):
                original = deepcopy(declaration)
                declaration["route_kind"] = "unknown-route-v1"
                with self.assertRaisesRegex(ValueError, "unknown native consumer route kind"):
                    self.select()
                declaration.clear()
                declaration.update(original)

    def test_direct_route_cannot_be_attached_to_link_owner(self):
        self.owner["route_kind"] = "direct-utility-owner-v1"
        with self.assertRaisesRegex(ValueError, "link owner cannot declare"):
            self.select()

    def test_direct_utility_requires_exact_link_site(self):
        self.row["production_link_sites"].append("codex-rs/other/build.rs")
        with self.assertRaisesRegex(ValueError, "one native link owner"):
            self.select()

    def test_existing_optional_bridge_keeps_its_checks(self):
        bridge = {"package": "codex-hia-bridge", "path": "codex-rs/bridge"}
        self.put("codex-rs/bridge/Cargo.toml", '[package]\nname = "codex-hia-bridge"\n'
                 '[features]\nhia-native = []\ntoken-budget = ["hia-native"]\n')
        # These are route-validation text fixtures. No fixture build script is executed.
        self.put("codex-rs/bridge/build.rs", 'fn main() {\n'
                 '    if std::env::var_os("CARGO_FEATURE_TOKEN_BUDGET").is_none() { return; }\n'
                 '}\n')
        self.put("codex-rs/ext/skills/Cargo.toml", '[package]\nname = "codex-skills-extension"\n'
                 '[features]\nhia-native = ["dep:codex-hia-bridge", "codex-hia-bridge/token-budget"]\n'
                 '[dependencies]\ncodex-hia-bridge = { path = "../../bridge", optional = true }\n')
        self.consumer.pop("route_kind")
        self.row["production_link_sites"] = ["codex-rs/bridge/build.rs"]
        self.row["consumer_packages"] = [self.consumer]
        self.owners = {"bridge": bridge}
        self.assertEqual(self.select(), [{"package": "codex-skills-extension",
                                        "path": "codex-rs/ext/skills", "modules": ["token_budget"]}])
        self.replace("codex-rs/ext/skills/Cargo.toml", ", optional = true", "")
        with self.assertRaisesRegex(ValueError, "optional domain dependency"):
            self.select()


class CurrentBufferContractInputs(unittest.TestCase):
    def test_current_qualification_inputs_match_repository_sources(self):
        contracts = sorted((ROOT / "hia").rglob("*buffer_contract.json"))
        self.assertTrue(contracts, "no buffer contracts were discovered")
        checked = 0
        for contract_path in contracts:
            contract = json.loads(contract_path.read_bytes())
            for field in ("qualification_inputs", "qualification_sources"):
                if field not in contract:
                    continue
                declared = contract[field]
                # Operations has an existing path -> SHA256 map. Other
                # contracts declare full current-input identity records.
                if isinstance(declared, dict):
                    rows = [{"path": path, "sha256": sha256}
                            for path, sha256 in declared.items()]
                else:
                    self.assertIsInstance(declared, list, str(contract_path))
                    rows = declared
                self.assertTrue(rows, f"empty {field}: {contract_path}")
                seen = set()
                for row in rows:
                    with self.subTest(contract=contract_path.relative_to(ROOT).as_posix(),
                                      field=field, path=row["path"]):
                        relative = Path(row["path"])
                        self.assertTrue(relative.parts and not relative.is_absolute()
                                        and ".." not in relative.parts
                                        and relative.as_posix() == row["path"],
                                        "qualification path must be canonical and relative")
                        self.assertNotIn(row["path"], seen, "duplicate qualification input")
                        seen.add(row["path"])
                        path = (ROOT / relative).resolve(strict=True)
                        self.assertTrue(path.is_relative_to(ROOT.resolve()) and path.is_file(),
                                        "qualification input must be a repository file")
                        raw = path.read_bytes()
                        if not isinstance(declared, dict):
                            self.assertEqual(len(raw), row["bytes"], row["path"])
                        self.assertEqual(hashlib.sha256(raw).hexdigest(), row["sha256"],
                                         row["path"])
                        if "git_blob" in row:
                            framed = b"blob " + str(len(raw)).encode() + b"\0" + raw
                            self.assertEqual(hashlib.sha1(framed).hexdigest(), row["git_blob"],
                                             row["path"])
                        checked += 1
        self.assertGreater(checked, 0, "no current qualification inputs were checked")


if __name__ == "__main__":
    unittest.main()
