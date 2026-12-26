from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest
import peer_menu as r


class PeerMenu(unittest.TestCase):
    def test_values(self):
        data = json.loads(Path(__file__).with_name("peer_menu.json").read_bytes())
        for q,row in data["menus"].items():
            self.assertEqual(r.price(F(q),F(293,330)),row)
        self.assertEqual(data["at_true_probability"]["groups"],115)
        self.assertEqual(data["menus"]["293/330"]["groups"],116)
        self.assertEqual(data["flight_verified"],147)

    def test_decoder_limitation(self):
        r0 = F(9,10)
        # A decoder returning zero with probability .99 regardless of the noisy input.
        # With skewed sign frequencies its average can exceed r0, though its minimum cannot.
        success0 = r0*F(99,100)+(1-r0)*F(99,100)
        success1 = 1-success0
        self.assertGreater(F(99,100)*success0+F(1,100)*success1,r0)
        self.assertLess(min(success0,success1),r0)

    @unittest.skipUnless(os.getenv("PEER49"),"peer panel unavailable")
    def test_raw(self):
        data = json.loads(Path(__file__).with_name("peer_menu.json").read_bytes())
        self.assertEqual(r.reconcile(Path(os.environ["PEER49"])),data)
