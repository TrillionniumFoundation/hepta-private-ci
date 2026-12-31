"""Ensure platform linking cannot weaken the pure HIA inventory."""
import json
from pathlib import Path
import tempfile
import unittest

import test_validate as fixture

validate = fixture.validate


class PlatformManifestTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="hia-platform-manifest-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = fixture.ValidationTests.make_manifest(self)
        hia = self.repo / "hia"
        self.lock_path = hia / "toolchain.json"
        self.roles_path = hia / "joint_module_roles.json"
        self.lock = json.loads(self.lock_path.read_text())
        self.roles = json.loads(self.roles_path.read_text())
        self.lock.update(platform_components=["fd_transfer"], fd_transfer_profile="inherited-fd-transfer-v1")
        source = hia / "fd_transfer.hepta"; source.write_text("bound FD policy\n")
        (hia / "tests").mkdir()
        (hia / "tests/test_fd_transfer_abi.py").write_text("# independent raw gate fixture\n")
        additional = {}
        for name in ("fd_transfer_syscalls.S", "fd_transfer.contract.json", "fd_transfer.provenance.json"):
            path = hia / name; path.write_text("bound input\n"); additional["hia/" + name] = validate.sha(path)
        self.row = {"module": "fd_transfer", "hia_source": "hia/fd_transfer.hepta",
                    "source_sha256": validate.sha(source), "entry_profile": "inherited-fd-transfer-v1",
                    "role": "current_opt_in_production", "raw_abi_gate": "test_fd_transfer_abi.py",
                    "additional_sources": additional, "production_link_sites": ["codex-rs/example/build.rs"]}
        self.roles["platform_components"] = [self.row]
        self.build = self.repo / "codex-rs/example/build.rs"
        self.build.write_text('fn main(){link_native("alpha");link_native_fd("fd_transfer");}\n')
        self.save()

    def save(self):
        self.lock_path.write_text(json.dumps(self.lock))
        self.roles_path.write_text(json.dumps(self.roles))

    def test_platform_is_counted_separately_and_its_owner_still_runs(self):
        result = validate.manifest(self.repo)
        self.assertEqual((result["module_count"], result["platform_count"]), (1, 1))
        self.assertEqual(result["owners"][0]["modules"], ["alpha", "fd_transfer"])
        self.assertIn("fd_transfer", result["domain_abi_modules"])

    def test_sync_has_its_own_profile_and_real_link_site(self):
        hia = self.repo / "hia"
        self.lock["platform_components"].append("fd_sync")
        self.lock["fd_sync_profile"] = "inherited-fd-sync-v1"
        additional = {}
        for suffix in ("_syscalls.S", ".contract.json", ".provenance.json"):
            path = hia / ("fd_sync" + suffix)
            path.write_text("bound sync input\n")
            additional["hia/" + path.name] = validate.sha(path)
        source = hia / "fd_sync.hepta"; source.write_text("bound sync policy\n")
        (hia / "tests/test_fd_sync_abi.py").write_text("# independent raw sync gate\n")
        row = dict(self.row, module="fd_sync", hia_source="hia/fd_sync.hepta",
                   source_sha256=validate.sha(source), entry_profile="inherited-fd-sync-v1",
                   raw_abi_gate="test_fd_sync_abi.py", additional_sources=additional)
        self.roles["platform_components"].append(row)
        self.build.write_text(self.build.read_text() + 'fn sync(){link_native_fd("fd_sync");}\n')
        self.save()
        result = validate.manifest(self.repo)
        self.assertEqual((result["module_count"], result["platform_count"]), (1, 2))
        self.assertIn("fd_sync", result["domain_abi_modules"])
        self.lock["fd_sync_profile"] = "inherited-fd-transfer-v1"; self.save()
        with self.assertRaisesRegex(ValueError, "unsupported FD platform profile"):
            validate.manifest(self.repo)

    def test_platform_cannot_use_the_pure_hia_link_helper(self):
        self.build.write_text('fn main(){link_native("alpha");link_native("fd_transfer");}\n')
        with self.assertRaisesRegex(ValueError, "link profiles must stay separate"):
            validate.manifest(self.repo)

    def test_platform_cannot_be_double_counted_as_a_pure_module(self):
        self.lock["modules"].append("fd_transfer"); self.roles["modules"].append(self.row); self.save()
        with self.assertRaisesRegex(ValueError, "overlaps pure HIA"):
            validate.manifest(self.repo)

    def test_changed_adapter_and_unknown_profile_block_selection(self):
        path = self.repo / "hia/fd_transfer_syscalls.S"
        original = path.read_text(); path.write_text(original + "changed")
        with self.assertRaisesRegex(ValueError, "FD source changed"):
            validate.manifest(self.repo)
        path.write_text(original)
        self.lock["fd_transfer_profile"] = "borrowed-buffers-u32-v1"; self.save()
        with self.assertRaisesRegex(ValueError, "unsupported FD platform profile"):
            validate.manifest(self.repo)


if __name__ == "__main__":
    unittest.main()
