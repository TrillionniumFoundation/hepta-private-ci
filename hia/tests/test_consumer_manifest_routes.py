"""Validate shared native and direct utility consumer routes from Cargo declarations."""
import copy
import hashlib
import json
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
from consumer_manifest import select_consumers
import validate


class ConsumerRouteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='hia-consumer-routes-')
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.stream = {'package': 'codex-stream', 'path': 'codex-rs/stream'}
        self.bridge = {'package': 'codex-bridge', 'path': 'codex-rs/bridge'}
        self.context = {'package': 'codex-context', 'path': 'codex-rs/context',
                        'link_site': 'codex-rs/bridge/build.rs', 'link_feature': 'alpha'}
        declarations = {
            'stream': '[package]\nname = "codex-stream"\n[features]\nhia-native = []\n',
            'bridge': '[package]\nname = "codex-bridge"\n[features]\n'
                      'hia-native = []\nalpha = ["hia-native"]\n',
            'context': '[package]\nname = "codex-context"\n[features]\n'
                       'hia-native = ["dep:codex-bridge", "codex-bridge/alpha"]\n'
                       '[dependencies]\ncodex-bridge = { workspace = true, optional = true }\n',
        }
        for name, text in declarations.items():
            root = self.repo / 'codex-rs' / name
            root.mkdir(parents=True)
            (root / 'Cargo.toml').write_text(text)
        (self.repo / 'codex-rs/Cargo.toml').write_text(
            '[workspace.dependencies]\ncodex-bridge = { path = "bridge" }\n')
        (self.repo / 'codex-rs/bridge/build.rs').write_text(
            'fn main() { if std::env::var_os("CARGO_FEATURE_ALPHA").is_some() '
            '{ hia::link_native("alpha"); } }\n')
        self.owners = {row['package']: {**row, 'modules': ['alpha']}
                       for row in (self.stream, self.bridge)}
        self.row = {'module': 'alpha',
                    'production_link_sites': ['codex-rs/stream/build.rs', 'codex-rs/bridge/build.rs'],
                    'consumer_packages': [self.stream, self.context]}

    def select(self, row=None):
        return select_consumers(self.repo, [self.row if row is None else row], self.owners)

    def test_shared_module_retains_direct_and_exact_bridged_consumers(self):
        self.assertEqual(self.select(), [
            {'package': 'codex-context', 'path': 'codex-rs/context', 'modules': ['alpha']},
            {'package': 'codex-stream', 'path': 'codex-rs/stream', 'modules': ['alpha']},
        ])

    def test_ambiguous_absent_or_undeclared_link_sites_are_refused(self):
        for site in (None, '', 'codex-rs/unknown/build.rs', '../bridge/build.rs', False, []):
            with self.subTest(site=site):
                row = copy.deepcopy(self.row)
                if site is None:
                    del row['consumer_packages'][1]['link_site']
                else:
                    row['consumer_packages'][1]['link_site'] = site
                with self.assertRaises(ValueError):
                    self.select(row)

    def test_explicit_route_preserves_feature_dependency_and_optional_checks(self):
        path = self.repo / 'codex-rs/context/Cargo.toml'
        original = path.read_text()
        for broken in (original.replace(', "codex-bridge/alpha"', ''),
                       original.replace('optional = true', 'optional = false')):
            with self.subTest(declaration=broken):
                path.write_text(broken)
                with self.assertRaises(ValueError):
                    self.select()
        path.write_text(original)
        (self.repo / 'codex-rs/Cargo.toml').write_text(
            '[workspace.dependencies]\ncodex-bridge = { path = "stream" }\n')
        with self.assertRaisesRegex(ValueError, 'dependency path'):
            self.select()

    def test_direct_consumers_cannot_select_another_owners_link_site(self):
        row = copy.deepcopy(self.row)
        row['consumer_packages'][0]['link_site'] = 'codex-rs/bridge/build.rs'
        with self.assertRaisesRegex(ValueError, 'own native link site'):
            self.select(row)

    def test_original_single_site_route_keeps_implicit_owner_selection(self):
        row = copy.deepcopy(self.row)
        row['production_link_sites'] = ['codex-rs/bridge/build.rs']
        row['consumer_packages'] = [row['consumer_packages'][1]]
        del row['consumer_packages'][0]['link_site']
        self.assertEqual(self.select(row), [
            {'package': 'codex-context', 'path': 'codex-rs/context', 'modules': ['alpha']},
        ])
        row = {'module': 'alpha', 'production_link_sites': ['codex-rs/stream/build.rs']}
        self.assertEqual(self.select(row), [
            {'package': 'codex-stream', 'path': 'codex-rs/stream', 'modules': ['alpha']},
        ])

    def test_explicit_selection_keeps_duplicate_consumer_rejection(self):
        row = copy.deepcopy(self.row)
        row['consumer_packages'].append(copy.deepcopy(self.context))
        with self.assertRaisesRegex(ValueError, 'duplicate consumer'):
            self.select(row)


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



class OracleComponentRouteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-oracle-route-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.put("codex-rs/Cargo.toml", '[workspace.dependencies]\n'
                 'codex-bridge = { path = "bridge" }\n')
        self.put("codex-rs/bridge/Cargo.toml", '[package]\nname = "codex-bridge"\n'
                 '[features]\nhia-native = []\nalpha = ["hia-native"]\n'
                 'old-alpha = ["hia-native"]\n')
        self.put("codex-rs/bridge/build.rs", 'fn main() {\n'
                 'if std::env::var_os("CARGO_FEATURE_ALPHA").is_some() '
                 '{ hia::link_native("alpha"); }\n'
                 'if std::env::var_os("CARGO_FEATURE_OLD_ALPHA").is_some() '
                 '{ hia::link_native("old_alpha"); }\n}\n')
        self.declaration = ('[package]\nname = "codex-context"\n[features]\n'
                            'hia-native = ["dep:codex-bridge", "codex-bridge/alpha"]\n'
                            'hia-oracle-components = ["hia-native", "codex-bridge/old-alpha"]\n'
                            '[dependencies]\n'
                            'codex-bridge = { workspace = true, optional = true }\n')
        self.cargo = self.repo / "codex-rs/context/Cargo.toml"
        self.put("codex-rs/context/Cargo.toml", self.declaration)
        self.rows = []
        for name in ("old_alpha", "alpha"):
            source = (name + " source inventory fixture\n").encode()
            self.put("hia/" + name + ".hepta", source.decode())
            self.rows.append({"module": name, "hia_source": "hia/" + name + ".hepta",
                              "source_sha256": hashlib.sha256(source).hexdigest(),
                              "entry_profile": "borrowed-buffers-u32-v1"})
        self.retired, self.current = self.rows
        self.retired.update({
            "role": "retained_oracle_only", "production_link_sites": [],
            "production_protocol_superseded": True, "replacement": "alpha",
            "oracle_link_sites": ["codex-rs/bridge/build.rs"],
            "oracle_consumer_packages": [{"package": "codex-context", "path": "codex-rs/context",
                                          "feature": "hia-oracle-components",
                                          "link_feature": "old-alpha"}],
        })
        self.current.update({
            "role": "current_opt_in_production",
            "production_link_sites": ["codex-rs/bridge/build.rs"],
            "consumer_packages": [{"package": "codex-context", "path": "codex-rs/context"}],
        })
        self.put("hia/toolchain.json", json.dumps({
            "schema": "codex.hia.toolchain.v1", "revision": "a" * 40,
            "target": "x86_64-unknown-linux-gnu", "modules": ["old_alpha", "alpha"],
        }))

    def put(self, relative, body):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)

    def manifest(self):
        self.put("hia/joint_module_roles.json", json.dumps({
            "schema": "codex.hia.joint-module-roles.v1", "modules": self.rows,
        }))
        return validate.manifest(self.repo)

    def test_oracle_components_do_not_enter_production_consumer_selection(self):
        self.assertEqual(self.manifest()["owners"], [{
            "package": "codex-context", "path": "codex-rs/context", "modules": ["alpha"],
        }])

    def test_ordinary_native_feature_cannot_reenable_retired_component(self):
        self.cargo.write_text(self.declaration.replace(
            '"codex-bridge/alpha"]', '"codex-bridge/alpha", "codex-bridge/old-alpha"]'))
        with self.assertRaisesRegex(ValueError, "enabled by the production feature"):
            self.manifest()

    def test_oracle_components_require_their_explicit_feature(self):
        self.cargo.write_text(self.declaration.replace(
            'hia-oracle-components = ["hia-native", "codex-bridge/old-alpha"]\n', ''))
        with self.assertRaisesRegex(ValueError, "missing consumer feature"):
            self.manifest()

    def test_oracle_role_cannot_mix_with_production_links(self):
        self.retired["role"] = "current_opt_in_production"
        self.retired["production_link_sites"] = ["codex-rs/bridge/build.rs"]
        with self.assertRaisesRegex(ValueError, "invalid oracle link sites"):
            self.manifest()

    def test_replacement_must_be_another_current_production_module(self):
        for replacement in ("missing", "old_alpha"):
            with self.subTest(replacement=replacement):
                self.retired["replacement"] = replacement
                with self.assertRaisesRegex(ValueError, "lacks a current replacement"):
                    self.manifest()
        self.retired["replacement"] = "alpha"
        self.current["role"] = "retained_oracle_only"
        with self.assertRaisesRegex(ValueError, "replacement is not a production module"):
            self.manifest()


if __name__ == "__main__":
    unittest.main()
