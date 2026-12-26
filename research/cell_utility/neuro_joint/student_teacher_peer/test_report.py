from collections import Counter
import json
from unittest import TestCase

from . import measure as m


class Measurements(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((m.HERE/"results.json").read_bytes())
        cls.wire = cls.report["direct"]

    def test_anchors(self):
        v = self.report
        self.assertEqual(v["files"],m.identity())
        self.assertEqual(v["panels"],16)
        self.assertEqual(v["workers"],48)
        self.assertEqual(v["events"],48*128)
        self.assertEqual(v["rust"]["vectors"],1944)
        self.assertEqual(sum(mes["published"] for mes in self.wire.values()),1944)
        self.assertLessEqual(v["active_links"],v["allocated_links"])
        self.assertTrue(v["no_model"] and v["passed"])
        prior = json.loads((m.prior.HERE/"selection.json").read_bytes())
        self.assertEqual(v["hia"],prior["native"]["hia"])
        self.assertEqual(v["rust_binary"],prior["native"]["rust_binary"])

    def test_sums(self):
        for name,row in self.wire.items():
            self.assertEqual(row["data"],row["flags"])
            self.assertEqual(row["peer_bytes"],row["payload"]+9*row["flags"])
            n = row["published"]
            stopped = row.get("stopped",0)
            host = self.report["control"][name]
            self.assertEqual(host["audit_frames"],n+stopped)
            self.assertEqual(host["audit_sent"],(n+stopped)*5)
            self.assertEqual(host["audit_received"],(m.p.PUBLICATION.size+4)*n+(4+len(m.p.NO))*stopped)
        self.assertEqual(self.wire["incomplete"]["stopped"],16)
        self.assertEqual(self.wire["incomplete"]["published"],32)
        self.assertEqual(self.wire["retry"]["published"],16)
        self.assertEqual(self.wire["incomplete"]["missing"],1)
        self.assertEqual(self.wire["incomplete"]["calls"],191)
        self.assertEqual(self.wire["retry"]["calls"],64)

    def test_sizes(self):
        basis = self.report["basis"]
        self.assertEqual(basis["rank"],len(basis["fields"]))
        self.assertLess(basis["rank"],basis["atoms"])
        self.assertEqual(self.wire["raw"]["payload"],504*48*4*16)
        payload = 0
        for step in (128,256,512,1024):
            size = basis["sizes"][str(step)]["basis"]
            self.assertEqual(size,m.p.basis.length((d for key,low,d in basis["fields"]),step))
            payload += 48*16*size
        self.assertEqual(self.wire["compressed"]["payload"],payload)
        self.assertLess(self.wire["compressed"]["peer_bytes"],self.wire["raw"]["peer_bytes"])

    def test_withdrawal(self):
        totals = Counter()
        for k in range(1,16):
            row = self.wire["remaining_%02d"%k]
            self.assertEqual(row["published"],k*3)
            self.assertEqual(row["calls"],3*(k-1))
            self.assertEqual(row["data"],6*(k-1))
            totals.update(row)
        self.assertEqual(totals["calls"],315)
        self.assertEqual(totals["published"],360)
        self.assertNotIn("remaining_00",self.wire)
        self.assertIn("remaining_00",self.report["control"])
