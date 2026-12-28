from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main

from consume_run import exercise
from consume_verify import run,verify,decode
from public_consumer import Denied,PIN,run as step
from public_handoff import inputs,payload

HERE=Path(__file__).resolve().parent


class Consumer(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state,cls.data=inputs()
        cls.raw=payload(cls.state,cls.data)

    def test_two_devices(self):
        actual=run([HERE/"consume_darwin.json",HERE/"consume_linux.json"])
        self.assertEqual(actual,json.loads((HERE/"consumer_result.json").read_bytes()))
        self.assertEqual(actual[0]["result"],actual[1]["result"])
        self.assertEqual(actual[0]["result"]["disagreement"],[0]*3)
        self.assertTrue(actual[0]["result"]["restored"])

    def test_closed_readout_after_restart(self):
        with TemporaryDirectory() as name:
            folder=Path(name)
            path=folder/"panel.bin"
            path.write_bytes(self.raw)
            self.assertEqual(sha256(self.raw).hexdigest(),PIN)
            actual=exercise(path,folder/"db")
            self.assertEqual(verify(actual,self.state,self.data)["correct"],[970,969,970])
            self.assertEqual(step(folder/"db"/"consumer.sqlite3","status"),[4,0,0,3])

    def test_wrong_fixture_or_operation(self):
        with TemporaryDirectory() as name:
            folder=Path(name)
            packet=folder/"panel.bin"
            db=folder/"cache.sqlite3"
            packet.write_bytes(self.raw)
            step(db,"init",str(packet))
            packet.write_bytes(self.raw[:-1])
            for op,arg in (("allow-public-s",str(packet)),("grant",""),("revoke",""),("consume","1")):
                with self.assertRaises(Denied):
                    step(db,op,arg)
                self.assertEqual(step(db,"status"),[0,0,0,0])

    def test_receipt_invariants(self):
        fixture=json.loads((HERE/"consume_linux.json").read_bytes())
        with self.assertRaises(ValueError):
            decode("QQ==",self.state.task.owner)
        for key,value in [("packet","different"),("consumer","different"),("scope","external"),
                          ("expired",0),("phases",[]),("race",[0,0]),("results",[])]:
            with self.assertRaises(ValueError):
                verify({**fixture,key:value},self.state,self.data)


if __name__=="__main__":
    main()
