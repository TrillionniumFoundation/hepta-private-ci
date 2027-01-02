"""Exercise the two closed Gaussian Cargo routes without running HIA code."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
import consumer_manifest as consumers
import owned_allocator_backend as owned
from platform_manifest import native_links


class GaussianForecastRegistrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-gaussian-routes-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        for relative in (
            "codex-rs/hepta-neuron/Cargo.toml",
            "codex-rs/utils/hia-native/Cargo.toml",
            "codex-rs/utils/hia-native/build.rs",
            "hia/cargo_owned_build.rs",
            "hia/toolchain.json",
        ):
            target = self.repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())
        (self.repo / "codex-rs/Cargo.toml").write_text(
            '[workspace.dependencies]\n'
            'codex-utils-hia-native = { path = "utils/hia-native" }\n'
        )
        self.rows = [
            row for row in json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())["modules"]
            if row["module"] in owned.MODULES
        ]
        self.owners = {"codex-utils-hia-native": {
            "package": "codex-utils-hia-native", "path": "codex-rs/utils/hia-native",
            "modules": list(owned.MODULES),
        }}

    def test_both_closed_routes_retain_their_independent_native_features(self):
        result = consumers.select_consumers(self.repo, self.rows, self.owners)
        self.assertEqual(
            consumers.select_consumers(self.repo, list(reversed(self.rows)), self.owners),
            result,
        )
        command = ["just", "test", "-p", "codex-hepta-neuron", "--features",
                   "codex-hepta-neuron/hia-native"]
        self.assertEqual(consumers.selected_native_command(result[0], False, command), command)
        self.assertEqual(
            consumers.selected_native_command(result[0], True, command),
            command[:-1] + ["codex-hepta-neuron/hia-native,"
                           "codex-hepta-neuron/gaussian-pairwise-forecast-native,"
                           "codex-hepta-neuron/gaussian-pairwise-native"],
        )
        frame = [row for row in self.rows if row["module"] == "gaussian_pairwise_frame"]
        original = consumers.select_consumers(self.repo, frame, self.owners)
        self.assertEqual(
            consumers.selected_native_command(original[0], True, command),
            command[:-1] + ["codex-hepta-neuron/hia-native,"
                           "codex-hepta-neuron/gaussian-pairwise-native"],
        )

    def test_crossed_feature_and_missing_exact_helper_are_rejected(self):
        crossed = copy.deepcopy(self.rows)
        row = next(row for row in crossed if row["module"] == "gaussian_pairwise_forecast")
        row["consumer_packages"][0]["link_feature"] = "gaussian-pairwise-frame"
        with self.assertRaisesRegex(ValueError, "exact independent opt-in"):
            consumers.select_consumers(self.repo, crossed, self.owners)
        build = self.repo / "codex-rs/utils/hia-native/build.rs"
        build.write_text(build.read_text().replace("mod gaussian_forecast_owned {",
                                                  "mod other_owned {"))
        with self.assertRaisesRegex(ValueError, "reviewed fixed helper closure"):
            consumers.select_consumers(self.repo, self.rows, self.owners)

    def test_forecast_cannot_use_the_legacy_or_crossed_owned_link_helper(self):
        self.assertEqual(
            native_links('gaussian_forecast_owned::link_owned_native("gaussian_pairwise_forecast");', []),
            ["gaussian_pairwise_forecast"],
        )
        for statement in (
            'link_native("gaussian_pairwise_forecast");',
            'gaussian_owned::link_owned_native("gaussian_pairwise_forecast");',
            'gaussian_forecast_owned::link_owned_native("gaussian_pairwise_frame");',
            'gaussian_forecast_owned::link_owned_native("another_module");',
        ):
            with self.subTest(statement=statement), self.assertRaises(ValueError):
                native_links(statement, [])

    def test_both_modules_keep_the_exact_entry_and_full_fixed_point_requirement(self):
        lock = json.loads((self.repo / "hia/toolchain.json").read_bytes())
        self.assertEqual(owned.admitted_profile(lock, seed_only=False), owned.PROFILE)
        with self.assertRaisesRegex(ValueError, "complete B3"):
            owned.admitted_profile(lock, seed_only=True)
        for module in owned.MODULES:
            changed = copy.deepcopy(lock)
            changed["entry_profiles"][module] = "u64-pair-to-u64-v1"
            with self.subTest(module=module), self.assertRaisesRegex(ValueError, "borrowed-buffer ABI"):
                owned.admitted_profile(changed, seed_only=False)
        duplicate = copy.deepcopy(lock)
        duplicate["modules"].append("gaussian_pairwise_forecast")
        with self.assertRaisesRegex(ValueError, "borrowed-buffer ABI"):
            owned.admitted_profile(duplicate, seed_only=False)


if __name__ == "__main__":
    unittest.main()
