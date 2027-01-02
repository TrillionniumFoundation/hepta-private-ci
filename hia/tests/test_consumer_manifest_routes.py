"""Validate shared native and direct utility consumer routes from Cargo declarations."""

import copy
import hashlib
import json
import os
import subprocess
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "hia"))
from consumer_manifest import select_consumers
import validate
import test_hia_bridge_feature_routes as bridge_features
from test_gaussian_cfg_route import GaussianCfgRouteTests
from test_gaussian_cfg_source_revision import GaussianCfgSourceRevisionTests
from test_python_consumer_source_revision import PythonConsumerSourceRevisionTests


class ConsumerRouteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-consumer-routes-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.stream = {"package": "codex-stream", "path": "codex-rs/stream"}
        self.bridge = {"package": "codex-bridge", "path": "codex-rs/bridge"}
        self.context = {
            "package": "codex-context",
            "path": "codex-rs/context",
            "link_site": "codex-rs/bridge/build.rs",
            "link_feature": "alpha",
        }
        declarations = {
            "stream": '[package]\nname = "codex-stream"\n[features]\nhia-native = []\n',
            "bridge": '[package]\nname = "codex-bridge"\n[features]\n'
            'hia-native = []\nalpha = ["hia-native"]\n',
            "context": '[package]\nname = "codex-context"\n[features]\n'
            'hia-native = ["dep:codex-bridge", "codex-bridge/alpha"]\n'
            "[dependencies]\ncodex-bridge = { workspace = true, optional = true }\n",
        }
        for name, text in declarations.items():
            root = self.repo / "codex-rs" / name
            root.mkdir(parents=True)
            (root / "Cargo.toml").write_text(text)
        (self.repo / "codex-rs/Cargo.toml").write_text(
            '[workspace.dependencies]\ncodex-bridge = { path = "bridge" }\n'
        )
        (self.repo / "codex-rs/bridge/build.rs").write_text(
            'fn main() { if std::env::var_os("CARGO_FEATURE_ALPHA").is_some() '
            '{ hia::link_native("alpha"); } }\n'
        )
        self.owners = {
            row["package"]: {**row, "modules": ["alpha"]}
            for row in (self.stream, self.bridge)
        }
        self.row = {
            "module": "alpha",
            "production_link_sites": [
                "codex-rs/stream/build.rs",
                "codex-rs/bridge/build.rs",
            ],
            "consumer_packages": [self.stream, self.context],
        }

    def select(self, row=None):
        return select_consumers(
            self.repo, [self.row if row is None else row], self.owners
        )

    def test_shared_module_retains_direct_and_exact_bridged_consumers(self):
        self.assertEqual(
            self.select(),
            [
                {
                    "package": "codex-context",
                    "path": "codex-rs/context",
                    "modules": ["alpha"],
                },
                {
                    "package": "codex-stream",
                    "path": "codex-rs/stream",
                    "modules": ["alpha"],
                },
            ],
        )

    def test_ambiguous_absent_or_undeclared_link_sites_are_refused(self):
        for site in (
            None,
            "",
            "codex-rs/unknown/build.rs",
            "../bridge/build.rs",
            False,
            [],
        ):
            with self.subTest(site=site):
                row = copy.deepcopy(self.row)
                if site is None:
                    del row["consumer_packages"][1]["link_site"]
                else:
                    row["consumer_packages"][1]["link_site"] = site
                with self.assertRaises(ValueError):
                    self.select(row)

    def test_explicit_route_preserves_feature_dependency_and_optional_checks(self):
        path = self.repo / "codex-rs/context/Cargo.toml"
        original = path.read_text()
        for broken in (
            original.replace(', "codex-bridge/alpha"', ""),
            original.replace("optional = true", "optional = false"),
        ):
            with self.subTest(declaration=broken):
                path.write_text(broken)
                with self.assertRaises(ValueError):
                    self.select()
        path.write_text(original)
        (self.repo / "codex-rs/Cargo.toml").write_text(
            '[workspace.dependencies]\ncodex-bridge = { path = "stream" }\n'
        )
        with self.assertRaisesRegex(ValueError, "dependency path"):
            self.select()

    def test_direct_consumers_cannot_select_another_owners_link_site(self):
        row = copy.deepcopy(self.row)
        row["consumer_packages"][0]["link_site"] = "codex-rs/bridge/build.rs"
        with self.assertRaisesRegex(ValueError, "own native link site"):
            self.select(row)

    def test_original_single_site_route_keeps_implicit_owner_selection(self):
        row = copy.deepcopy(self.row)
        row["production_link_sites"] = ["codex-rs/bridge/build.rs"]
        row["consumer_packages"] = [row["consumer_packages"][1]]
        del row["consumer_packages"][0]["link_site"]
        self.assertEqual(
            self.select(row),
            [
                {
                    "package": "codex-context",
                    "path": "codex-rs/context",
                    "modules": ["alpha"],
                },
            ],
        )
        row = {"module": "alpha", "production_link_sites": ["codex-rs/stream/build.rs"]}
        self.assertEqual(
            self.select(row),
            [
                {
                    "package": "codex-stream",
                    "path": "codex-rs/stream",
                    "modules": ["alpha"],
                },
            ],
        )

    def test_explicit_selection_keeps_duplicate_consumer_rejection(self):
        row = copy.deepcopy(self.row)
        row["consumer_packages"].append(copy.deepcopy(self.context))
        with self.assertRaisesRegex(ValueError, "duplicate consumer"):
            self.select(row)


class ConsumerManifestRoutes(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name).resolve()
        self.owner = {"package": "codex-utils-string", "path": "codex-rs/utils/string"}
        self.consumer = {
            "package": "codex-skills-extension",
            "path": "codex-rs/ext/skills",
            "route_kind": "direct-utility-owner-v1",
        }
        self.row = {
            "module": "token_budget",
            "production_link_sites": ["codex-rs/utils/string/build.rs"],
            "consumer_packages": [self.owner, self.consumer],
        }
        self.owners = {"string": self.owner}
        self.put(
            "codex-rs/Cargo.toml",
            "[workspace.dependencies]\n"
            'codex-utils-string = { path = "utils/string" }\n',
        )
        self.put(
            "codex-rs/utils/string/Cargo.toml",
            '[package]\nname = "codex-utils-string"\n[features]\nhia-native = []\n',
        )
        self.put(
            "codex-rs/ext/skills/Cargo.toml",
            '[package]\nname = "codex-skills-extension"\n'
            '[features]\nhia-native = ["codex-utils-string/hia-native"]\n'
            "[dependencies]\ncodex-utils-string = { workspace = true }\n",
        )
        self.put(
            "codex-rs/utils/string/build.rs",
            'include!("../../../hia/cargo_build.rs");\n'
            'fn main() {\n    link_native("token_budget");\n}\n',
        )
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
        self.assertEqual(
            self.select(),
            [
                {
                    "package": "codex-skills-extension",
                    "path": "codex-rs/ext/skills",
                    "modules": ["token_budget"],
                },
                {
                    "package": "codex-utils-string",
                    "path": "codex-rs/utils/string",
                    "modules": ["token_budget"],
                },
            ],
        )

    def test_direct_utility_requires_forwarding(self):
        self.replace(
            "codex-rs/ext/skills/Cargo.toml", '["codex-utils-string/hia-native"]', "[]"
        )
        with self.assertRaisesRegex(ValueError, "does not enable"):
            self.select()

    def test_direct_utility_requires_exact_dependency_path(self):
        (self.repo / "codex-rs/other").mkdir()
        self.replace("codex-rs/Cargo.toml", '"utils/string"', '"other"')
        with self.assertRaisesRegex(ValueError, "path differs"):
            self.select()

    def test_direct_utility_rejects_optional_dependency(self):
        for relative, before, after in [
            (
                "codex-rs/ext/skills/Cargo.toml",
                "workspace = true",
                "workspace = true, optional = true",
            ),
            (
                "codex-rs/Cargo.toml",
                'path = "utils/string"',
                'path = "utils/string", optional = true',
            ),
        ]:
            with self.subTest(relative=relative):
                path = self.repo / relative
                original = path.read_text()
                self.replace(relative, before, after)
                with self.assertRaisesRegex(ValueError, "non-optional"):
                    self.select()
                path.write_text(original)

    def test_direct_utility_requires_owner_feature(self):
        self.replace(
            "codex-rs/utils/string/Cargo.toml", "hia-native = []", "other = []"
        )
        with self.assertRaisesRegex(ValueError, "missing consumer feature"):
            self.select()

    def test_direct_utility_requires_declared_module_once(self):
        path = self.repo / "codex-rs/utils/string/build.rs"
        original = path.read_text()
        for replacement in [
            'link_native("other");',
            'link_native("token_budget"); link_native("token_budget");',
        ]:
            with self.subTest(replacement=replacement):
                path.write_text(
                    original.replace('link_native("token_budget");', replacement)
                )
                with self.assertRaisesRegex(ValueError, "exactly once"):
                    self.select()

    def test_direct_utility_requires_canonical_include(self):
        path = self.repo / "codex-rs/utils/string/build.rs"
        original = path.read_text()
        for include in [
            "../../../hia/../hia/cargo_build.rs",
            "../../hia/cargo_build.rs",
            "../../../hia/other.rs",
        ]:
            with self.subTest(include=include):
                path.write_text(
                    original.replace("../../../hia/cargo_build.rs", include)
                )
                with self.assertRaisesRegex(ValueError, "canonical include"):
                    self.select()

    def test_direct_utility_requires_exact_shared_builder(self):
        path = self.repo / "hia/cargo_build.rs"
        path.write_text(path.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "builder identity"):
            self.select()

    def test_direct_utility_rejects_extra_build_statements(self):
        self.replace(
            "codex-rs/utils/string/build.rs",
            'link_native("token_budget");',
            'link_native("token_budget");\n    println!("extra");',
        )
        with self.assertRaisesRegex(ValueError, "only its canonical include"):
            self.select()

    def test_direct_utility_rejects_route_overrides(self):
        for key, value in [
            ("via", []),
            ("via", None),
            ("link_feature", "token-budget"),
        ]:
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
                with self.assertRaisesRegex(
                    ValueError, "unknown native consumer route kind"
                ):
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
        self.put(
            "codex-rs/bridge/Cargo.toml",
            '[package]\nname = "codex-hia-bridge"\n'
            '[features]\nhia-native = []\ntoken-budget = ["hia-native"]\n',
        )
        # These are route-validation text fixtures. No fixture build script is executed.
        self.put(
            "codex-rs/bridge/build.rs",
            "fn main() {\n"
            '    if std::env::var_os("CARGO_FEATURE_TOKEN_BUDGET").is_none() { return; }\n'
            "}\n",
        )
        self.put(
            "codex-rs/ext/skills/Cargo.toml",
            '[package]\nname = "codex-skills-extension"\n'
            '[features]\nhia-native = ["dep:codex-hia-bridge", "codex-hia-bridge/token-budget"]\n'
            '[dependencies]\ncodex-hia-bridge = { path = "../../bridge", optional = true }\n',
        )
        self.consumer.pop("route_kind")
        self.row["production_link_sites"] = ["codex-rs/bridge/build.rs"]
        self.row["consumer_packages"] = [self.consumer]
        self.owners = {"bridge": bridge}
        self.assertEqual(
            self.select(),
            [
                {
                    "package": "codex-skills-extension",
                    "path": "codex-rs/ext/skills",
                    "modules": ["token_budget"],
                }
            ],
        )
        self.replace("codex-rs/ext/skills/Cargo.toml", ", optional = true", "")
        with self.assertRaisesRegex(ValueError, "optional domain dependency"):
            self.select()


class InferCoreTypesRouteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-infer-core-types-route-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name).resolve()
        for relative in (
            "codex-rs/Cargo.toml",
            "codex-rs/hepta-infer-core/Cargo.toml",
            "codex-rs/hepta-types/Cargo.toml",
            "codex-rs/utils/hia-native/Cargo.toml",
            "codex-rs/utils/hia-native/build.rs",
        ):
            target = self.repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())
        roles = json.loads((ROOT / "hia/joint_module_roles.json").read_text())
        self.row = deepcopy(
            next(row for row in roles["modules"] if row["module"] == "types_identity")
        )
        consumers = [
            row
            for row in self.row["consumer_packages"]
            if row["package"] == "codex-hepta-infer-core"
        ]
        self.assertEqual(
            consumers,
            [
                {
                    "package": "codex-hepta-infer-core",
                    "path": "codex-rs/hepta-infer-core",
                    "via": [
                        {"package": "codex-hepta-types", "path": "codex-rs/hepta-types"}
                    ],
                }
            ],
        )
        self.row["consumer_packages"] = consumers
        self.owners = {
            "bridge": {
                "package": "codex-utils-hia-native",
                "path": "codex-rs/utils/hia-native",
            }
        }

    def select(self):
        return select_consumers(self.repo, [self.row], self.owners)

    def test_standalone_infer_core_selects_the_existing_identity_owner(self):
        self.assertEqual(
            self.select(),
            [
                {
                    "package": "codex-hepta-infer-core",
                    "path": "codex-rs/hepta-infer-core",
                    "modules": ["types_identity"],
                }
            ],
        )

    def test_types_native_declaration_cannot_replace_the_missing_consumer_forward(self):
        self.select()
        cargo = self.repo / "codex-rs/hepta-infer-core/Cargo.toml"
        source = cargo.read_text()
        edge = '"codex-hepta-types/hia-native", '
        self.assertEqual(source.count(edge), 1)
        cargo.write_text(source.replace(edge, ""))
        with self.assertRaisesRegex(ValueError, "does not enable.*codex-hepta-types"):
            self.select()


class TimeConsumerRouteTests(unittest.TestCase):
    CONSUMERS = {
        "codex-api": "codex-rs/codex-api",
        "codex-login": "codex-rs/login",
        "codex-memories-write": "codex-rs/memories/write",
        "codex-models-manager": "codex-rs/models-manager",
    }

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-time-consumer-route-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name).resolve()
        paths = [
            "codex-rs/Cargo.toml",
            "codex-rs/core/Cargo.toml",
            "codex-rs/cli/Cargo.toml",
            "codex-rs/utils/time/Cargo.toml",
            "codex-rs/utils/hia-native/Cargo.toml",
            "codex-rs/utils/hia-native/build.rs",
            *(path + "/Cargo.toml" for path in self.CONSUMERS.values()),
        ]
        for relative in paths:
            target = self.repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())
        roles = json.loads((ROOT / "hia/joint_module_roles.json").read_text())
        self.row = deepcopy(
            next(
                row
                for row in roles["modules"]
                if row["module"] == "timestamp_validation"
            )
        )
        self.owners = {
            "bridge": {
                "package": "codex-utils-hia-native",
                "path": "codex-rs/utils/hia-native",
            }
        }

    def select(self, consumers):
        row = deepcopy(self.row)
        row["consumer_packages"] = consumers
        return select_consumers(self.repo, [row], self.owners)

    def test_time_consumers_are_selected_independently(self):
        for package, path in self.CONSUMERS.items():
            with self.subTest(package=package):
                consumers = [
                    row
                    for row in self.row["consumer_packages"]
                    if row["package"] == package
                ]
                self.assertEqual(
                    self.select(consumers),
                    [
                        {
                            "package": package,
                            "path": path,
                            "modules": ["timestamp_validation"],
                        }
                    ],
                )

    def test_core_and_cli_routes_cannot_supply_a_missing_consumer_forward(self):
        time_owner = {"package": "codex-utils-time", "path": "codex-rs/utils/time"}
        core = {"package": "codex-core", "path": "codex-rs/core"}
        controls = [
            {**core, "via": [time_owner]},
            {"package": "codex-cli", "path": "codex-rs/cli", "via": [core, time_owner]},
        ]
        expected_controls = self.select(controls)
        for package, path in self.CONSUMERS.items():
            with self.subTest(package=package):
                consumers = [
                    row
                    for row in self.row["consumer_packages"]
                    if row["package"] == package
                ]
                self.select(consumers)
                cargo = self.repo / path / "Cargo.toml"
                source = cargo.read_text()
                features = tomllib.loads(source)["features"]["hia-native"]
                features.remove("codex-utils-time/hia-native")
                start = source.index("hia-native = ")
                end = source.index("]", start) + 1
                replacement = "hia-native = " + json.dumps(features)
                cargo.write_text(source[:start] + replacement + source[end:])
                try:
                    self.assertEqual(self.select(controls), expected_controls)
                    with self.assertRaisesRegex(
                        ValueError, "does not enable.*codex-utils-time"
                    ):
                        self.select([*controls, *consumers])
                finally:
                    cargo.write_text(source)


class OracleComponentRouteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-oracle-route-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.put(
            "codex-rs/Cargo.toml",
            '[workspace.dependencies]\ncodex-bridge = { path = "bridge" }\n',
        )
        self.put(
            "codex-rs/bridge/Cargo.toml",
            '[package]\nname = "codex-bridge"\n'
            '[features]\nhia-native = []\nalpha = ["hia-native"]\n'
            'old-alpha = ["hia-native"]\n',
        )
        self.put(
            "codex-rs/bridge/build.rs",
            "fn main() {\n"
            'if std::env::var_os("CARGO_FEATURE_ALPHA").is_some() '
            '{ hia::link_native("alpha"); }\n'
            'if std::env::var_os("CARGO_FEATURE_OLD_ALPHA").is_some() '
            '{ hia::link_native("old_alpha"); }\n}\n',
        )
        self.declaration = (
            '[package]\nname = "codex-context"\n[features]\n'
            'hia-native = ["dep:codex-bridge", "codex-bridge/alpha"]\n'
            'hia-oracle-components = ["hia-native", "codex-bridge/old-alpha"]\n'
            "[dependencies]\n"
            "codex-bridge = { workspace = true, optional = true }\n"
        )
        self.cargo = self.repo / "codex-rs/context/Cargo.toml"
        self.put("codex-rs/context/Cargo.toml", self.declaration)
        self.rows = []
        for name in ("old_alpha", "alpha"):
            source = (name + " source inventory fixture\n").encode()
            self.put("hia/" + name + ".hepta", source.decode())
            self.rows.append(
                {
                    "module": name,
                    "hia_source": "hia/" + name + ".hepta",
                    "source_sha256": hashlib.sha256(source).hexdigest(),
                    "entry_profile": "borrowed-buffers-u32-v1",
                }
            )
        self.retired, self.current = self.rows
        self.retired.update(
            {
                "role": "retained_oracle_only",
                "production_link_sites": [],
                "production_protocol_superseded": True,
                "replacement": "alpha",
                "oracle_link_sites": ["codex-rs/bridge/build.rs"],
                "oracle_consumer_packages": [
                    {
                        "package": "codex-context",
                        "path": "codex-rs/context",
                        "feature": "hia-oracle-components",
                        "link_feature": "old-alpha",
                    }
                ],
            }
        )
        self.current.update(
            {
                "role": "current_opt_in_production",
                "production_link_sites": ["codex-rs/bridge/build.rs"],
                "consumer_packages": [
                    {"package": "codex-context", "path": "codex-rs/context"}
                ],
            }
        )
        self.put(
            "hia/toolchain.json",
            json.dumps(
                {
                    "schema": "codex.hia.toolchain.v1",
                    "revision": "a" * 40,
                    "target": "x86_64-unknown-linux-gnu",
                    "modules": ["old_alpha", "alpha"],
                }
            ),
        )

    def put(self, relative, body):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)

    def manifest(self):
        self.put(
            "hia/joint_module_roles.json",
            json.dumps(
                {
                    "schema": "codex.hia.joint-module-roles.v1",
                    "modules": self.rows,
                }
            ),
        )
        return validate.manifest(self.repo)

    def test_oracle_components_do_not_enter_production_consumer_selection(self):
        self.assertEqual(
            self.manifest()["owners"],
            [
                {
                    "package": "codex-context",
                    "path": "codex-rs/context",
                    "modules": ["alpha"],
                }
            ],
        )

    def test_ordinary_native_feature_cannot_reenable_retired_component(self):
        self.cargo.write_text(
            self.declaration.replace(
                '"codex-bridge/alpha"]',
                '"codex-bridge/alpha", "codex-bridge/old-alpha"]',
            )
        )
        with self.assertRaisesRegex(ValueError, "enabled by the production feature"):
            self.manifest()

    def test_oracle_components_require_their_explicit_feature(self):
        self.cargo.write_text(
            self.declaration.replace(
                'hia-oracle-components = ["hia-native", "codex-bridge/old-alpha"]\n', ""
            )
        )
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
        with self.assertRaisesRegex(
            ValueError, "replacement is not a production module"
        ):
            self.manifest()


class BridgeFeatureDependencies(unittest.TestCase):
    def test_cargo_timeout_terminates_its_live_child_before_returning(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            child = root / "child.py"
            child.write_text(
                "import pathlib,time,os\n"
                "p=pathlib.Path(__file__).parent\n"
                "(p/'child-ready').write_text(str(os.getpid()))\n"
                "time.sleep(5)\n"
                "(p/'child-finished').write_text('unexpected completion')\n"
            )
            parent = root / "parent.py"
            parent.write_text(
                "import pathlib,signal,subprocess,sys,time\n"
                "p=pathlib.Path(__file__).parent\n"
                "child=subprocess.Popen([sys.executable,str(p/'child.py')])\n"
                "def term(signum,frame):\n"
                "    child.wait(timeout=2)\n"
                "    raise SystemExit(0)\n"
                "signal.signal(signal.SIGTERM,term)\n"
                "time.sleep(20)\n"
            )
            owner = {}
            with (
                (root / "stdout").open("xb") as out,
                (root / "stderr").open("xb") as err,
            ):
                bridge_features.cargo_process(
                    [sys.executable, str(parent)],
                    cwd=root,
                    stdout=out,
                    stderr=err,
                    environment=os.environ.copy(),
                    owner=owner,
                    timeout_seconds=2,
                )
            self.assertTrue(
                (root / "child-ready").is_file(), "fixture child never started"
            )
            self.assertFalse((root / "child-finished").exists())
            self.assertTrue(owner["timed_out"])
            self.assertTrue(owner["direct_process_reaped"])
            self.assertTrue(owner["cleanup"]["complete"])

    def test_cargo_cleanup_failure_cannot_continue_as_a_completed_timeout(self):
        process = Mock(pid=43001)
        process.wait.side_effect = [subprocess.TimeoutExpired(["cargo"], 60), 0]
        owner = {}
        with (
            patch.object(bridge_features.sys, "platform", "linux"),
            patch.object(bridge_features.subprocess, "Popen", return_value=process),
            patch.object(
                bridge_features.os, "killpg", side_effect=PermissionError("refused")
            ),
        ):
            with self.assertRaisesRegex(RuntimeError, "stop subsequent features"):
                bridge_features.cargo_process(
                    ["cargo"],
                    cwd=Path("."),
                    stdout=None,
                    stderr=None,
                    environment={},
                    owner=owner,
                )
        self.assertTrue(owner["timed_out"])
        self.assertFalse(owner["cleanup"]["complete"])
        process.kill.assert_called_once_with()

    def test_windows_cargo_timeout_terminates_tree_before_reaping(self):
        events = []
        process = Mock(pid=43002, returncode=1)

        def wait(*, timeout):
            events.append("wait")
            if len(events) == 1:
                raise subprocess.TimeoutExpired(["cargo"], 60)
            return 1

        process.wait.side_effect = wait

        def terminate(command, **kwargs):
            events.append("tree")
            self.assertEqual(command, ["taskkill", "/F", "/T", "/PID", "43002"])
            self.assertGreater(kwargs["timeout"], 0)
            self.assertLessEqual(kwargs["timeout"], 3)
            return subprocess.CompletedProcess(command, 0)

        owner = {}
        with (
            patch.object(bridge_features.sys, "platform", "win32"),
            patch.object(
                bridge_features.subprocess, "CREATE_NEW_PROCESS_GROUP", 512, create=True
            ),
            patch.object(
                bridge_features.subprocess, "Popen", return_value=process
            ) as spawned,
            patch.object(bridge_features.subprocess, "run", side_effect=terminate),
        ):
            bridge_features.cargo_process(
                ["cargo"],
                cwd=Path("."),
                stdout=None,
                stderr=None,
                environment={},
                owner=owner,
            )
        self.assertEqual(events, ["wait", "tree", "wait"])
        self.assertEqual(spawned.call_args.kwargs["creationflags"], 512)
        self.assertTrue(owner["cleanup"]["complete"])
        process.kill.assert_not_called()

    def test_optional_aliases_are_separate_from_transitive_features(self):
        features = {"capture": ["base", "dep:public_alias"], "base": ["capture"]}
        dependencies = {"public_alias": {"package": "actual-package", "optional": True}}
        self.assertEqual(
            bridge_features.closure(features, ["capture"], dependencies),
            (["base", "capture"], ["public_alias"]),
        )
        self.assertEqual(bridge_features.closure(features, [], dependencies), ([], []))
        for token, declaration in [
            ("dep:actual-package", dependencies),
            ("dep:public_alias", {}),
            ("dep:public_alias", {"public_alias": {"optional": False}}),
            ("dep:public_alias", {"public_alias": {"optional": 1}}),
            ("dep:public_alias", {"public_alias": "1.0"}),
            ("dep:public_alias/feature", dependencies),
        ]:
            with self.subTest(token=token, declaration=declaration):
                with self.assertRaisesRegex(ValueError, "explicitly declared optional"):
                    bridge_features.closure(
                        {"capture": [token]}, ["capture"], declaration
                    )

    def cargo_fixture(self, root):
        bridge = root / "bridge"
        (bridge / "src").mkdir(parents=True)
        (bridge / "Cargo.toml").write_text(
            '[package]\nname = "codex-utils-hia-native"\n'
        )
        (bridge / "src/lib.rs").write_text(
            "// Parser fixture; no compiler or build script runs.\n"
        )
        target = root / "target"
        target.mkdir()
        metadata = target / "libcodex_utils_hia_native.rmeta"
        metadata.write_bytes(b"parser-fixture-metadata")
        events = [
            {
                "reason": "compiler-artifact",
                "manifest_path": str(bridge / "Cargo.toml"),
                "target": {
                    "name": "codex_utils_hia_native",
                    "kind": ["lib"],
                    "src_path": str(bridge / "src/lib.rs"),
                },
                "fresh": False,
                "features": ["capture", "hia-native"],
                "filenames": [str(metadata)],
            },
            {"reason": "build-finished", "success": True},
        ]
        return bridge, target, metadata, events

    def test_cargo_success_requires_exact_source_and_isolated_features(self):
        with tempfile.TemporaryDirectory() as directory:
            bridge, target, metadata, events = self.cargo_fixture(
                Path(directory).resolve()
            )
            enabled = ["capture", "hia-native"]
            self.assertEqual(
                bridge_features.cargo_metadata(events, bridge, target, enabled),
                (metadata, events[0]),
            )
            other_source = bridge / "src/other.rs"
            other_source.write_text("// Other source\n")
            other_manifest = bridge / "other.toml"
            other_manifest.write_text("// Other manifest\n")
            for field, replacement in [
                ("features", ["capture"]),
                ("fresh", True),
                ("manifest_path", str(other_manifest)),
                ("filenames", []),
            ]:
                with self.subTest(field=field):
                    changed = deepcopy(events)
                    changed[0][field] = replacement
                    with self.assertRaises(ValueError):
                        bridge_features.cargo_metadata(changed, bridge, target, enabled)
            changed = deepcopy(events)
            changed[0]["target"]["src_path"] = str(other_source)
            with self.assertRaisesRegex(ValueError, "different bridge source"):
                bridge_features.cargo_metadata(changed, bridge, target, enabled)
            outside = bridge / "outside.rmeta"
            outside.write_bytes(b"outside-target")
            changed = deepcopy(events)
            changed[0]["filenames"] = [str(outside)]
            with self.assertRaisesRegex(ValueError, "outside its private target"):
                bridge_features.cargo_metadata(changed, bridge, target, enabled)
            metadata.write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "empty"):
                bridge_features.cargo_metadata(events, bridge, target, enabled)

    def test_cargo_failed_or_incomplete_stream_is_not_success(self):
        with tempfile.TemporaryDirectory() as directory:
            bridge, target, metadata, events = self.cargo_fixture(
                Path(directory).resolve()
            )
            for changed in [
                events[:-1],
                events + [events[-1]],
                [events[0], {"reason": "build-finished", "success": False}],
                events + [{"reason": "compiler-message"}],
                [events[-1]],
                [events[0], events[0], events[-1]],
            ]:
                with self.subTest(events=changed):
                    with self.assertRaises(ValueError):
                        bridge_features.cargo_metadata(
                            changed, bridge, target, ["capture", "hia-native"]
                        )


if __name__ == "__main__":
    unittest.main()
