from hashlib import sha256
import json
import unittest

from . import restore,train


class Restored(unittest.TestCase):
    def test_source_and_binary(self):
        record=json.loads((train.HERE/"restore.json").read_bytes())
        for k,v in record["sources"].items():
            self.assertEqual(sha256((train.HERE/k).read_bytes()).hexdigest(),v)
        lock=json.loads((train.prior.HERE/"lock.json").read_bytes())
        self.assertEqual(lock["rust"],record["binary"])
        self.assertEqual(record["fields"],["diagnostics","gate","pristine","results","sources"])

    def test_mismatch(self):
        a={"backend":"rust_checked","gate":True}
        for prior in ({"backend":"reference","gate":False},{"backend":"reference","gate":True,"extra":0}):
            with self.assertRaises(ArithmeticError):
                restore.receipt(a,prior,None)
