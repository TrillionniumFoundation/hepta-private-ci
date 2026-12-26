"""Validate route metadata without compiling or executing fixture build scripts."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from consumer_manifest import select_consumers
import test_hia_bridge_feature_routes as bridge_features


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


class BridgeFeatureDependencies(unittest.TestCase):
    def test_cargo_timeout_terminates_its_live_child_before_returning(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            child = root / "child.py"
            child.write_text("import pathlib,time,os\n"
                             "p=pathlib.Path(__file__).parent\n"
                             "(p/'child-ready').write_text(str(os.getpid()))\n"
                             "time.sleep(5)\n"
                             "(p/'child-finished').write_text('unexpected completion')\n")
            parent = root / "parent.py"
            parent.write_text("import pathlib,signal,subprocess,sys,time\n"
                              "p=pathlib.Path(__file__).parent\n"
                              "child=subprocess.Popen([sys.executable,str(p/'child.py')])\n"
                              "def term(signum,frame):\n"
                              "    child.wait(timeout=2)\n"
                              "    raise SystemExit(0)\n"
                              "signal.signal(signal.SIGTERM,term)\n"
                              "time.sleep(20)\n")
            owner = {}
            with (root / "stdout").open("xb") as out, (root / "stderr").open("xb") as err:
                bridge_features.cargo_process([sys.executable, str(parent)], cwd=root,
                                              stdout=out, stderr=err, environment=os.environ.copy(),
                                              owner=owner, timeout_seconds=2)
            self.assertTrue((root / "child-ready").is_file(), "fixture child never started")
            self.assertFalse((root / "child-finished").exists())
            self.assertTrue(owner["timed_out"])
            self.assertTrue(owner["direct_process_reaped"])
            self.assertTrue(owner["cleanup"]["complete"])

    def test_cargo_cleanup_failure_cannot_continue_as_a_completed_timeout(self):
        process = Mock(pid=43001)
        process.wait.side_effect = [subprocess.TimeoutExpired(["cargo"], 60), 0]
        owner = {}
        with patch.object(bridge_features.sys, "platform", "linux"), \
                patch.object(bridge_features.subprocess, "Popen", return_value=process), \
                patch.object(bridge_features.os, "killpg", side_effect=PermissionError("refused")):
            with self.assertRaisesRegex(RuntimeError, "stop subsequent features"):
                bridge_features.cargo_process(["cargo"], cwd=Path("."), stdout=None, stderr=None,
                                              environment={}, owner=owner)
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
        with patch.object(bridge_features.sys, "platform", "win32"), \
                patch.object(bridge_features.subprocess, "CREATE_NEW_PROCESS_GROUP", 512, create=True), \
                patch.object(bridge_features.subprocess, "Popen", return_value=process) as spawned, \
                patch.object(bridge_features.subprocess, "run", side_effect=terminate):
            bridge_features.cargo_process(["cargo"], cwd=Path("."), stdout=None, stderr=None,
                                          environment={}, owner=owner)
        self.assertEqual(events, ["wait", "tree", "wait"])
        self.assertEqual(spawned.call_args.kwargs["creationflags"], 512)
        self.assertTrue(owner["cleanup"]["complete"])
        process.kill.assert_not_called()

    def test_optional_aliases_are_separate_from_transitive_features(self):
        features = {"capture": ["base", "dep:public_alias"], "base": ["capture"]}
        dependencies = {"public_alias": {"package": "actual-package", "optional": True}}
        self.assertEqual(bridge_features.closure(features, ["capture"], dependencies),
                         (["base", "capture"], ["public_alias"]))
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
                    bridge_features.closure({"capture": [token]}, ["capture"], declaration)

    def cargo_fixture(self, root):
        bridge = root / "bridge"
        (bridge / "src").mkdir(parents=True)
        (bridge / "Cargo.toml").write_text('[package]\nname = "codex-utils-hia-native"\n')
        (bridge / "src/lib.rs").write_text("// Parser fixture; no compiler or build script runs.\n")
        target = root / "target"
        target.mkdir()
        metadata = target / "libcodex_utils_hia_native.rmeta"
        metadata.write_bytes(b"parser-fixture-metadata")
        events = [{"reason": "compiler-artifact", "manifest_path": str(bridge / "Cargo.toml"),
                   "target": {"name": "codex_utils_hia_native", "kind": ["lib"],
                              "src_path": str(bridge / "src/lib.rs")},
                   "fresh": False, "features": ["capture", "hia-native"],
                   "filenames": [str(metadata)]}, {"reason": "build-finished", "success": True}]
        return bridge, target, metadata, events

    def test_cargo_success_requires_exact_source_and_isolated_features(self):
        with tempfile.TemporaryDirectory() as directory:
            bridge, target, metadata, events = self.cargo_fixture(Path(directory).resolve())
            enabled = ["capture", "hia-native"]
            self.assertEqual(bridge_features.cargo_metadata(events, bridge, target, enabled),
                             (metadata, events[0]))
            other_source = bridge / "src/other.rs"
            other_source.write_text("// Other source\n")
            other_manifest = bridge / "other.toml"
            other_manifest.write_text("// Other manifest\n")
            for field, replacement in [("features", ["capture"]), ("fresh", True),
                                       ("manifest_path", str(other_manifest)), ("filenames", [])]:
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
            bridge, target, metadata, events = self.cargo_fixture(Path(directory).resolve())
            for changed in [events[:-1], events + [events[-1]],
                            [events[0], {"reason": "build-finished", "success": False}],
                            events + [{"reason": "compiler-message"}],
                            [events[-1]], [events[0], events[0], events[-1]]]:
                with self.subTest(events=changed):
                    with self.assertRaises(ValueError):
                        bridge_features.cargo_metadata(changed, bridge, target, ["capture", "hia-native"])


if __name__ == "__main__":
    unittest.main()
