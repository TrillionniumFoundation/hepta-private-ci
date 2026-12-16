"""Check complete Cargo forwarding routes and real runtime fault-fixture isolation."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from consumer_manifest import select_consumers
from runtime_test_support import prepare_runtime_support

SPEC = importlib.util.spec_from_file_location("hia_validation", Path(__file__).resolve().parents[1] / "validate.py")
validate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validate)


class ConsumerRouteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-route-test-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.workspace = self.repo / "codex-rs"
        self.workspace.mkdir()
        self.bridge = {"package": "codex-bridge", "path": "codex-rs/bridge"}
        self.domain = {"package": "codex-domain", "path": "codex-rs/domain"}
        self.upper = {"package": "codex-upper", "path": "codex-rs/upper", "via": [self.domain]}
        self.row = {"module": "alpha", "production_link_sites": ["codex-rs/bridge/build.rs"],
                    "consumer_packages": [self.domain, self.upper]}
        self.files = {
            "bridge": '[package]\nname="codex-bridge"\n[features]\nhia-native=[]\nalpha=["hia-native"]\n',
            "domain": '[package]\nname="codex-domain"\n[features]\n'
                      'hia-native=["dep:codex-bridge", "codex-bridge/alpha"]\n'
                      '[dependencies]\ncodex-bridge={ workspace=true, optional=true }\n',
            "upper": '[package]\nname="codex-upper"\n[features]\n'
                     'hia-native=["codex-domain/hia-native"]\n'
                     '[dependencies]\ncodex-domain={ workspace=true }\n'}
        for name, content in self.files.items():
            root = self.workspace / name
            root.mkdir()
            (root / "Cargo.toml").write_text(content)
        (self.workspace / "Cargo.toml").write_text(
            '[workspace.dependencies]\ncodex-bridge={path="bridge"}\ncodex-domain={path="domain"}\n')
        (self.workspace / "bridge/build.rs").write_text(
            'if std::env::var_os("CARGO_FEATURE_ALPHA").is_some() { link_native("alpha"); }\n')

    def select(self):
        return select_consumers(self.repo, [self.row], {"codex-bridge": self.bridge})

    def test_actual_upper_route_selects_both_product_owners(self):
        self.assertEqual(self.select(), [
            {"package": "codex-domain", "path": "codex-rs/domain", "modules": ["alpha"]},
            {"package": "codex-upper", "path": "codex-rs/upper", "modules": ["alpha"]}])

    def test_each_feature_edge_must_forward_to_the_next_package(self):
        for name, old, new in (
                ("upper", '"codex-domain/hia-native"', '"codex-domain?/hia-native"'),
                ("upper", '"codex-domain/hia-native"', ""),
                ("domain", ', "codex-bridge/alpha"', ""),
                ("domain", '"dep:codex-bridge", ', "")):
            with self.subTest(package=name, new=new):
                path = self.workspace / name / "Cargo.toml"
                path.write_text(self.files[name].replace(old, new))
                with self.assertRaises(ValueError):
                    self.select()
                path.write_text(self.files[name])

    def test_optional_intermediate_requires_activation_and_preserves_feature_aliases(self):
        path = self.workspace / "upper/Cargo.toml"
        content = self.files["upper"].replace('workspace=true', 'workspace=true, optional=true')
        path.write_text(content)
        with self.assertRaisesRegex(ValueError, "activate"):
            self.select()
        path.write_text(content.replace('hia-native=["codex-domain/hia-native"]',
            'hia-native=["enable-native"]\nenable-native=["dep:codex-domain", "codex-domain/hia-native"]'))
        self.assertEqual(len(self.select()), 2)

    def test_workspace_dependency_path_and_package_identity_are_checked(self):
        path = self.workspace / "Cargo.toml"
        original = path.read_text()
        for broken in (original.replace('path="domain"', 'path="upper"'),
                       original.replace('path="domain"', 'path="domain", package="codex-upper"')):
            with self.subTest(value=broken):
                path.write_text(broken)
                with self.assertRaisesRegex(ValueError, "dependency path"):
                    self.select()
        path.write_text(original)

    def test_cycles_missing_hops_and_path_aliases_are_rejected(self):
        for via in ([self.domain, self.upper], [self.domain, self.domain], [],
                    [{"package": "codex-domain", "path": "codex-rs/upper/../domain"}]):
            with self.subTest(via=via):
                self.upper["via"] = via
                with self.assertRaises(ValueError):
                    self.select()
        self.upper["via"] = [self.domain]

    def test_final_native_link_guard_and_optional_bridge_remain_required(self):
        build = self.workspace / "bridge/build.rs"
        original = build.read_text()
        build.write_text(original.replace("CARGO_FEATURE_ALPHA", "CARGO_FEATURE_OTHER"))
        with self.assertRaisesRegex(ValueError, "declared domain feature"):
            self.select()
        build.write_text(original)
        path = self.workspace / "domain/Cargo.toml"
        path.write_text(self.files["domain"].replace("optional=true", "optional=false"))
        with self.assertRaisesRegex(ValueError, "optional"):
            self.select()


class RuntimeFixtureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-runtime-fixture-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.output = self.root / "evidence"
        self.output.mkdir()
        self.run = validate.Run(self.output)
        self.repo = Path(__file__).resolve().parents[2]
        self.environment = {**os.environ, "TMPDIR": str(self.output / "tmp"),
                            "PYTHONDONTWRITEBYTECODE": "1", "LD_PRELOAD": "/unrecorded/interposer.so"}

    def runner(self):
        binary = self.root / "bin"
        binary.mkdir()
        just = binary / "just"
        just.write_text("#!" + sys.executable + "\n" + r'''
import json, os, sys, tomllib
from pathlib import Path
config = Path(sys.argv[sys.argv.index("--config-file") + 1])
report = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text('<testsuite tests="1"><testcase name="executed"/></testsuite>')
with Path(os.environ["CAPTURE"]).open("a") as output:
    output.write(json.dumps({"package": sys.argv[sys.argv.index("-p") + 1],
                            "preload": os.environ.get("LD_PRELOAD")}) + "\n")
print("Summary: 1 test run, 1 passed, 0 skipped", file=sys.stderr)
''')
        just.chmod(0o755)
        environment = {**self.environment, "PATH": str(binary) + os.pathsep + os.environ["PATH"],
                       "CAPTURE": str(self.root / "capture")}
        config = self.output / "nextest.toml"
        config.write_text("[store]\ndir=" + json.dumps(str(self.output / "nextest")) + "\n")
        return environment, config

    def test_real_marker_scoped_probe_and_both_mode_environment_isolation(self):
        owners = [{"package": "codex-hepta-runtime"}, {"package": "codex-independent"}]
        support = prepare_runtime_support(self.run, self.repo, owners, self.environment)
        self.assertEqual(support["stage"]["status"], "passed", self.run.summary)
        self.assertEqual(support["stage"]["result"]["checks"], 9)
        environment, config = self.runner()
        for native in (False, True):
            validate.owner_tests(self.run, self.repo, owners, native, config, environment, (), support)
        observed = [json.loads(row) for row in (self.root / "capture").read_text().splitlines()]
        self.assertEqual(observed, [
            {"package": "codex-hepta-runtime", "preload": support["library"]},
            {"package": "codex-independent", "preload": None}] * 2)
        self.assertEqual(environment["LD_PRELOAD"], "/unrecorded/interposer.so")
        self.assertEqual(self.run.finish(), 0)

    def test_unavailable_fixture_blocks_runtime_and_keeps_other_owner_running(self):
        environment, config = self.runner()
        owners = [{"package": "codex-hepta-runtime"}, {"package": "codex-independent"}]
        validate.owner_tests(self.run, self.repo, owners, False, config, environment, ())
        self.assertEqual([item["status"] for item in self.run.summary["stages"]], ["blocked", "passed"])
        self.assertEqual(json.loads((self.root / "capture").read_text()),
                         {"package": "codex-independent", "preload": None})

    def test_changed_fixture_cannot_build_or_satisfy_runtime_prerequisite(self):
        repo = self.root / "changed-source"
        from runtime_test_support import SOURCE
        source = repo / SOURCE
        source.parent.mkdir(parents=True)
        source.write_text("int fsync(int fd) { return 0; }\n")
        support = prepare_runtime_support(self.run, repo, [{"package": "codex-hepta-runtime"}],
                                          self.environment)
        self.assertEqual([item["status"] for item in self.run.summary["stages"]],
                         ["failed", "blocked", "blocked"])
        self.assertEqual(support["stage"]["status"], "blocked")
        self.assertFalse(Path(support["library"]).exists())


if __name__ == "__main__":
    unittest.main()
