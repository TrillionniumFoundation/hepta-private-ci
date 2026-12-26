"""Negative controls for the weekly reader and the host's metering boundary."""
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from weekly_frozen import load
from weekly_service import charge
from weekly_train import digest
from weekly_worker import book,decide


class Trials(unittest.TestCase):
    def test_forest(self):
        with TemporaryDirectory() as root:
            t = Path(root)/"bad"
            t.write_bytes(bytes(48*4))
            with self.assertRaisesRegex(ValueError,"forest identity"):
                load(t,"",35)
            with self.assertRaisesRegex(ValueError,"node counts"):
                load(t,digest(t.read_bytes()),35)
            t.write_bytes((1).to_bytes(4,"little")*48)
            with self.assertRaisesRegex(ValueError,"size"):
                load(t,digest(t.read_bytes()),35)

    def test_billing(self):
        with TemporaryDirectory() as root:
            f = Path(root)/"responses"
            f.write_bytes((149).to_bytes(8,"big"))
            with f.open("rb") as stream:
                trace = io.BytesIO()
                charge(stream.fileno(),0,[1]+[0]*27,trace)
                self.assertEqual(trace.getvalue(),(149).to_bytes(12,"big"))
                with self.assertRaisesRegex(ValueError,"invalid request"):
                    charge(stream.fileno(),0,[True]+[0]*27,trace)
                with self.assertRaisesRegex(ValueError,"incomplete"):
                    charge(stream.fileno(),0,[0,1]+[0]*26,trace)
                self.assertEqual(trace.tell(),12)

    def test_hidden_field(self):
        table = book()[0]
        with self.assertRaisesRegex(ValueError,"row"):
            decide(0,table,[[1]+[0]*28+[99]],{},{},None,{})
        with self.assertRaisesRegex(ValueError,"load range"):
            decide(0,table,[[1]+[0]*27+[True]],{},{},None,{})

    def test_commitment(self):
        self.assertEqual([g["group"] for g in book()],list(range(10)))


if __name__=="__main__":
    unittest.main()
