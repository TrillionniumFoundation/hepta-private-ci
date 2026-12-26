from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest

from rust_compare import HERE
from rust_four import audit,validate
from rust_offline import registry_members,unpack


def archive():
    data=BytesIO()
    with tarfile.open(fileobj=data,mode="w:gz") as tar:
        for member,content in [("Cargo.toml",b"[package]"),("src/lib.rs",b"// test")]:
            item=tarfile.TarInfo("sample-0.1/"+member)
            item.size=len(content)
            tar.addfile(item,BytesIO(content))
    return data.getvalue()


class Offline(unittest.TestCase):
    def test_registry_scope(self):
        text='[[package]]\nsource = "git+local"\n'
        self.assertEqual(registry_members(text,strict=False),[])
        with self.assertRaisesRegex(ValueError,"registry"):
            registry_members(text)

    def test_example(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            raw=archive()
            digest=sha256(raw).hexdigest()
            with self.assertRaisesRegex(ValueError,"crate integrity"):
                unpack(root,"sample-0.1",raw,"8"*64)
            unpack(root,"sample-0.1",raw,digest)
            obj=json.loads((root/"sample-0.1"/".cargo-checksum.json").read_bytes())
            self.assertEqual(obj,dict(package=digest,files={
                "Cargo.toml":sha256(b"[package]").hexdigest(),"src/lib.rs":sha256(b"// test").hexdigest()}))

    def test_evidence(self):
        read=lambda name:json.loads((HERE/name).read_bytes())
        self.assertEqual(audit(),read("rust_four.json"))
        row,=read("rust_mac.json")
        row["worker"]["registry"]["staged"].pop()
        with self.assertRaisesRegex(ValueError,"registry"):
            validate(row,read("rust_expected.json")["expected"])
