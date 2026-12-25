import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
import zipfile

from materialize_reproduction import bundled_source, checked_manifest, filename, unpack_archive, verified_files


class MaterializeTests(unittest.TestCase):
    def test_source_is_decoded_without_executing_runner(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("input.txt", b"sample")
        encoded = base64.b64encode(buffer.getvalue()).decode()
        code = ('raise RuntimeError("must not execute")\npayload = base64.b64decode("'
                + encoded + '", validate=True)\n').encode()
        self.assertEqual(bundled_source(code), {"input.txt": b"sample"})
        with self.assertRaises(ValueError):
            bundled_source(code + code)

    def test_manifest_binds_every_selected_byte(self):
        content = b"sample"
        record = dict(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
        manifest = dict(schema="hepta.ndu.portfolio-reproduction.v1", files={"input.txt": record})
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "MANIFEST.json").write_text(json.dumps(manifest))
            (directory / "input.txt").write_bytes(content)
            self.assertEqual(verified_files(directory)[1]["input.txt"], content)
            (directory / "input.txt").write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                verified_files(directory)
        captured = {"input.txt": content, "INPUT_MANIFEST.json": json.dumps(manifest).encode()}
        self.assertEqual(checked_manifest(captured, "INPUT_MANIFEST.json"), manifest)

    def test_tar_outputs_are_create_only_and_reject_links(self):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            member = tarfile.TarInfo("training/result.txt")
            member.size = 6
            archive.addfile(member, io.BytesIO(b"sample"))
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "new"
            self.assertEqual(unpack_archive(buffer.getvalue(), output), 1)
            self.assertEqual((output / "training/result.txt").read_bytes(), b"sample")
            with self.assertRaises(FileExistsError):
                unpack_archive(buffer.getvalue(), output)
            link_buffer = io.BytesIO()
            with tarfile.open(fileobj=link_buffer, mode="w:gz") as archive:
                member = tarfile.TarInfo("outside")
                member.type = tarfile.SYMTYPE
                member.linkname = "/tmp/forbidden"
                archive.addfile(member)
            with self.assertRaises(ValueError):
                unpack_archive(link_buffer.getvalue(), Path(temporary) / "rejected")

    def test_member_names_reject_escape_and_duplicates(self):
        for name in ("../outside", "/absolute", ".", "..", "", "a/b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                filename(name)
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            for _ in range(2):
                member = tarfile.TarInfo("same")
                member.size = 1
                archive.addfile(member, io.BytesIO(b"x"))
        with tempfile.TemporaryDirectory() as temporary, self.assertRaises(ValueError):
            unpack_archive(buffer.getvalue(), Path(temporary) / "new")


if __name__ == "__main__":
    unittest.main()
