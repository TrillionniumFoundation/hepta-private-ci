"""Check the reviewed Gaussian route using copied current Cargo and Rust sources."""
import json
from pathlib import Path
import tempfile
import tomllib
import unittest

from consumer_manifest import GAUSSIAN_CONSUMER, gaussian_owned_route

ROOT = Path(__file__).resolve().parents[2]
PATHS = ("codex-rs/Cargo.toml", "codex-rs/hepta-neuron/Cargo.toml",
         "codex-rs/utils/hia-native/Cargo.toml", "codex-rs/utils/hia-native/build.rs",
         "hia/cargo_owned_build.rs", "hia/toolchain.json")


class GaussianCfgRouteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-gaussian-cfg-route-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        for name in PATHS:
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        self.row, = [r for r in json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())["modules"]
                     if r["module"] == "gaussian_pairwise_frame"]
        self.workspace = tomllib.loads((self.repo / PATHS[0]).read_text())
        self.build = self.repo / PATHS[3]

    def route(self):
        return gaussian_owned_route(
            self.repo, self.workspace, GAUSSIAN_CONSUMER,
            {"package": "codex-utils-hia-native", "path": "codex-rs/utils/hia-native"}, self.row)

    def test_reviewed_route_is_accepted_without_rewriting_sources(self):
        before = {name: (self.repo / name).read_bytes() for name in PATHS}
        self.assertIsNone(self.route())
        self.assertEqual(before, {name: (self.repo / name).read_bytes() for name in PATHS})

    def test_changed_default_or_active_routing_cannot_reuse_reviewed_identity(self):
        original = self.build.read_text()
        branch = ('    if cfg!(feature = "gaussian-pairwise-frame") {\n'
                  '        gaussian_owned::link_owned_native("gaussian_pairwise_frame");\n'
                  '    }\n')
        qualified = 'gaussian_owned::link_owned_native("gaussian_pairwise_frame");'
        changes = (
            ("conditional-helper", "mod gaussian_owned {",
             '#[cfg(feature = "gaussian-pairwise-frame")]\nmod gaussian_owned {'),
            ("old-attribute-call", branch,
             '    #[cfg(feature = "gaussian-pairwise-frame")]\n    ' + qualified + "\n"),
            ("wrong-feature", 'if cfg!(feature = "gaussian-pairwise-frame")',
             'if cfg!(feature = "hia-native")'),
            ("inactive-only", 'if cfg!(feature = "gaussian-pairwise-frame")',
             'if !cfg!(feature = "gaussian-pairwise-frame")'),
            ("never-active", 'if cfg!(feature = "gaussian-pairwise-frame")', "if false"),
            ("unconditional-link", branch, "    " + qualified + "\n"),
            ("duplicate-branch", branch, branch + branch),
            ("wrong-include",
             'mod gaussian_owned {\n    include!("../../../hia/cargo_owned_build.rs");',
             'mod gaussian_owned {\n    include!("../../../hia/cargo_build.rs");'),
            ("wrong-callee", "gaussian_owned::link_owned_native", "link_native"),
            ("comment-only-branch", branch, "/*\n" + branch + "*/\n"),
            ("disabled-build", original, "#![cfg(any())]\n" + original),
        )
        for name, before, after in changes:
            with self.subTest(change=name):
                self.assertEqual(original.count(before), 1)
                changed = original.replace(before, after, 1)
                self.assertNotEqual(changed, original)
                self.build.write_text(changed)
                with self.assertRaisesRegex(ValueError, "reviewed fixed helper closure"):
                    self.route()
                self.assertEqual(self.build.read_text(), changed)
        self.build.write_text(original)
        self.assertIsNone(self.route())

    def test_build_symlink_cannot_substitute_the_same_bytes(self):
        alias = self.build.with_name("build-copy.rs")
        alias.write_bytes(self.build.read_bytes())
        self.build.unlink()
        try:
            self.build.symlink_to(alias.name)
        except OSError:
            self.skipTest("symlink creation unavailable")
        with self.assertRaisesRegex(ValueError, "regular file"):
            self.route()
