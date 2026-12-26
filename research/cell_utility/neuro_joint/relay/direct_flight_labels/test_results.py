from fractions import Fraction as F
import json
from unittest import TestCase
from .run import HERE,LIVE,lock,digest,MODES
from .opening import CLOCK
from ..direct_flight_socket.protocol import HEADER,ACK


class Results(TestCase):
    def test_open(self):
        data = json.loads((HERE/"results.json").read_bytes())
        tape = json.loads((LIVE/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["history"],digest(tape))
        self.assertEqual(data["wire"]["name"],[HEADER.size,1,ACK.size,1])
        self.assertEqual(data["sunk"],HEADER.size+8)
        self.assertEqual(data["states"]["append"],data["states"]["name"])
        for role in ("original","exchanged"):
            panels = tape[role]["observed"]["panels"]
            for label,rows in (("old",panels[:1]),("fresh",panels[1:])):
                for mode,rec in data[role][label].items():
                    gain = sum(p["methods"][mode]["cash"][1]-p["methods"][mode]["cash"][0] for p in rows)
                    self.assertEqual(gain,rec["net"]["name"])
                    self.assertEqual(rec["net"]["append"],gain-2*len(rows))
                    self.assertEqual(rec["previous"],gain-18*len(rows))
                    if rec["cutoff"]:
                        p = F(rec["cutoff"])
                        self.assertTrue(0<p<1)
                        self.assertEqual((1-p)*gain,p*len(rows)*data["sunk"])
                    else:
                        self.assertLessEqual(gain,0)

    def test_clocks(self):
        for i,name in enumerate(("time.json","time_repeat.json")):
            c = json.loads((HERE/name).read_bytes())
            self.assertEqual(c["reverse"],i)
            self.assertEqual(c["labels"],list(CLOCK))
            for key in (*MODES,"missing","different"):
                expected = 256 if key in MODES else 4
                self.assertEqual(c[key]["time"]["samples"],expected)
                self.assertTrue(all(z>=expected*(1+(key=="append")) for z in c[key]["reads"]["sum"]))
                cpu,peer_time,compose,prepare,identify = c[key]["time"]["sum"][2:]
                self.assertTrue(cpu>=compose>0 and peer_time>=prepare+identify>0)
