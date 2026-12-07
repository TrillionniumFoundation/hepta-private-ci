#!/usr/bin/python3
"""Mutate copies of a real newly built OCI image and exercise its verifier."""

import copy
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
SOURCE, EVIDENCE = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(SOURCE / ".github/rbe-openssh"))
from build_image import retained_files
from verify_image import HELPER, RECEIPTS, verify


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


class RealImageTamperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        candidate = json.loads((EVIDENCE / "verification-input.json").read_bytes())
        assert candidate["schema"] == "hepta.rbe-new-baseline.verification-candidate.v1"
        cls.identity, cls.labels = candidate["identity"], candidate["labels"]
        cls.baseline = json.loads(
            (EVIDENCE / "ubuntu-baseline-image.json").read_bytes()
        )
        cls.arch = candidate["architecture"]
        with tarfile.open(EVIDENCE / "image.oci.tar", "r:") as archive:
            cls.original = {
                member.name: archive.extractfile(member).read()
                for member in archive
                if member.isfile()
            }
        cls.index = json.loads(cls.original["index.json"])
        cls.descriptor = cls.index["manifests"][0]
        cls.manifest = json.loads(
            cls.original["blobs/sha256/" + cls.descriptor["digest"][7:]]
        )
        cls.config = json.loads(
            cls.original["blobs/sha256/" + cls.manifest["config"]["digest"][7:]]
        )

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(
            prefix="hepta-rbe-oci-regression-", dir=EVIDENCE.parent
        )
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def image(self, *, config_edit=None, extra_file=None, corrupt_blob=False):
        entries = dict(self.original)
        config, manifest, descriptor = (
            copy.deepcopy(self.config),
            copy.deepcopy(self.manifest),
            copy.deepcopy(self.descriptor),
        )

        def blob(data, media):
            digest = hashlib.sha256(data).hexdigest()
            entries["blobs/sha256/" + digest] = data
            return {"digest": "sha256:" + digest, "size": len(data), "mediaType": media}

        if extra_file is not None:
            name, data, mode = extra_file
            buffer = io.BytesIO()
            with tarfile.open(fileobj=buffer, mode="w") as archive:
                member = tarfile.TarInfo(name)
                member.size, member.mode, member.uid, member.gid = len(data), mode, 0, 0
                archive.addfile(member, io.BytesIO(data))
            layer = buffer.getvalue()
            manifest["layers"].append(
                blob(layer, "application/vnd.oci.image.layer.v1.tar")
            )
            config["rootfs"]["diff_ids"].append(
                "sha256:" + hashlib.sha256(layer).hexdigest()
            )
        if config_edit is not None:
            config_edit(config)
        manifest["config"] = blob(
            encoded(config), "application/vnd.oci.image.config.v1+json"
        )
        descriptor.update(
            blob(encoded(manifest), "application/vnd.oci.image.manifest.v1+json")
        )
        index = copy.deepcopy(self.index)
        index["manifests"] = [descriptor]
        entries["index.json"] = encoded(index)
        if corrupt_blob:
            name = "blobs/sha256/" + manifest["config"]["digest"][7:]
            entries[name] = b"!" + entries[name][1:]
        image = self.root / "image.oci.tar"
        with tarfile.open(image, "w") as archive:
            for name, data in entries.items():
                member = tarfile.TarInfo(name)
                member.size, member.mode = len(data), 0o644
                archive.addfile(member, io.BytesIO(data))
        return image

    def verify(self, source=SOURCE):
        return verify(
            self.root, source, self.arch, self.identity, self.baseline, self.labels
        )

    def test_actual_native_image_positive_control(self):
        shutil.copyfile(EVIDENCE / "image.oci.tar", self.root / "image.oci.tar")
        result = self.verify()
        self.assertEqual(result["status"], "new-baseline-image-only-qualified")
        self.assertEqual(result["sshsig_smoke_cases"], 6)
        self.assertFalse(result["original_operator_tests_run"])

    def test_blob_content_cannot_change_under_existing_digest(self):
        self.image(corrupt_blob=True)
        with self.assertRaisesRegex(RuntimeError, "OCI blob digest mismatch"):
            self.verify()

    def test_coherently_rehashed_root_user_is_rejected(self):
        self.image(config_edit=lambda config: config["config"].update(User="root"))
        with self.assertRaisesRegex(RuntimeError, "run identity mismatch"):
            self.verify()

    def test_coherently_rehashed_wrong_source_label_is_rejected(self):
        self.image(
            config_edit=lambda config: config["config"]["Labels"].update(
                {"io.hepta.source.snapshot": "0" * 64}
            )
        )
        with self.assertRaisesRegex(RuntimeError, "source labels mismatch"):
            self.verify()

    def test_false_uncompressed_layer_identity_is_rejected(self):
        def change(config):
            config["rootfs"]["diff_ids"][-1] = "sha256:" + "0" * 64

        self.image(config_edit=change)
        with self.assertRaisesRegex(RuntimeError, "uncompressed layer differs"):
            self.verify()

    def test_critical_file_change_after_smoke_is_rejected(self):
        installed = json.loads((EVIDENCE / "install.json").read_bytes())
        expected = installed["before_critical_files"][0]
        path = expected["resolved"].removeprefix("/")
        raw, mode = retained_files(EVIDENCE / "oci", self.manifest, {path})[path]
        self.image(extra_file=(path, raw, mode["mode"] ^ 0o020))
        with self.assertRaisesRegex(RuntimeError, "final critical file differs"):
            self.verify()

    def test_forged_wrong_namespace_success_is_rejected(self):
        smoke = json.loads((EVIDENCE / "tool-test.json").read_bytes())
        smoke["cases"][1].update(accepted=True, actual_exit_code=0)
        self.image(extra_file=(RECEIPTS + "tool-test.json", encoded(smoke), 0o444))
        with self.assertRaisesRegex(RuntimeError, "real SSHSIG cases differ"):
            self.verify()

    def test_protected_helper_change_after_smoke_is_rejected(self):
        source = (SOURCE / ".github/rbe-openssh/image_prepare.py").read_bytes()
        self.image(
            extra_file=(
                HELPER + "image_prepare.py",
                source + b"\n# changed after smoke\n",
                0o444,
            )
        )
        with self.assertRaisesRegex(RuntimeError, "protected image source changed"):
            self.verify()


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RealImageTamperTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(
        json.dumps(
            {
                "tests_run": result.testsRun,
                "failures": len(result.failures),
                "errors": len(result.errors),
                "input_kind": "retained-native-build-OCI",
                "fixture_qualification_only": True,
            }
        ),
        flush=True,
    )
    raise SystemExit(0 if result.wasSuccessful() and result.testsRun == 8 else 1)
