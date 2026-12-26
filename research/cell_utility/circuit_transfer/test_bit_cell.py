from hashlib import sha256
import json
import struct
import unittest

from bit_cell import Cell,TOOLS
from bit_trial import HERE,PLAN,PREVIOUS,possible


class Inline:
    def call(self,data,size):
        k,a,b=struct.unpack("<BHH",data)
        return 0,struct.pack("<BHH",2 if a==2*b else int(a<2*b),a+(k>0),b+(k==2))


class TestBit(unittest.TestCase):
    def test_permission(self):
        with self.assertRaises(ValueError):
            Cell(Inline(),True,learn=True)
        with self.assertRaises(ValueError):
            Cell(Inline(),False)
        c=Cell(Inline(),True,learn=True,allow_bit=True)
        called=[]
        with self.assertRaises(ValueError):
            c.accept("x"*64,TOOLS[0],True,"learned",read=lambda:called.append(1))
        self.assertFalse(called)
        with self.assertRaises(ValueError):
            c.freeze(shadow=True)
        c.freeze(shadow=True,allow_bit=True)
        with self.assertRaises(ValueError):
            c.wants_more(TOOLS[0],read=lambda:called.append(1))
        self.assertFalse(called)
        with self.assertRaises(ValueError):
            c.wants_more(TOOLS[0],read=lambda:1,approved=True)
        def end():
            c.remove()
            return True
        with self.assertRaises(ValueError):
            c.wants_more(TOOLS[0],read=end,approved=True)

    def test_no_bit(self):
        t=Cell(Inline(),False,learn=True)
        for k,v in enumerate((False,True)):
            self.assertTrue(t.accept(str(k)*64,TOOLS[0],v,"learned"))
        t.freeze(shadow=True)
        self.assertIsNone(t.wants_more(TOOLS[0]))
        with self.assertRaises(ValueError):
            t.wants_more(TOOLS[1],read=lambda:False,approved=True)
        self.assertEqual(t.report()["inspected"],0)

    def test_update(self):
        c=Cell(Inline(),True,learn=True,allow_bit=True)
        for i,a in enumerate([False,True]):
            s=str(i)*64
            self.assertFalse(c.accept(s,TOOLS[0],not a,"failed"))
            self.assertTrue(c.accept(s,TOOLS[0],not a,"learned",read=lambda:a,approved=True))
            self.assertFalse(c.accept(s,TOOLS[0],not a,"learned"))
            self.assertFalse(c.accept(s,TOOLS[0],not a,"duplicate"))
        c.freeze(shadow=True,allow_bit=True)
        self.assertEqual(c.report()["bins"],[[1,1],[1,0],[0,0],[0,0]])
        for a in (True,False):
            self.assertIs(c.wants_more(TOOLS[0],read=lambda:a,approved=True),not a)
        self.assertIsNone(c.wants_more(TOOLS[1],read=lambda:True,approved=True))
        with self.assertRaises(ValueError):
            c.accept("z"*64,TOOLS[0],True,"learned",read=lambda:False,approved=True)
        c.remove()
        self.assertFalse(c.used)
        self.assertFalse(any(any(d) for d in c.state))
        with self.assertRaises(ValueError):
            c.wants_more(TOOLS[1],read=lambda:True,approved=True)

    def test_full_information(self):
        cases=((10,20),(10,None),(None,25),(None,None))
        self.assertEqual(possible(cases,0,1,0),dict(n=4,calls=6,ok=4,fifths=14))
        self.assertEqual(possible(cases,1,0,0),dict(n=4,calls=4,ok=1,fifths=1))

    def test_receipt(self):
        record=json.loads((HERE/"bit_result.json").read_bytes())
        for file,pin in {**record["code"],"BIT_PLAN.md":PLAN,"mcp_result.json":PREVIOUS}.items():
            self.assertEqual(sha256((HERE/file).read_bytes()).hexdigest(),pin)
        self.assertTrue(record["mechanism"])
        self.assertFalse(record["superior"])
        self.assertEqual(set(record["ceiling"]),{format(i,"03b") for i in range(8)})
        self.assertEqual(max(r["fifths"] for r in record["ceiling"].values()),599)
        self.assertEqual(min(r["calls"] for r in record["ceiling"].values() if r["ok"]==176),330)
        decisions=total=0
        for p in record["measurements"].values():
            a,b=(p["policies"][k] for k in ("tool","availability"))
            classes=b["head"]["bins"]
            self.assertEqual(a["head"]["bins"],[[x+y for x,y in zip(*classes[i:i+2],strict=True)]
                                                 for i in (0,2)])
            self.assertEqual(a["head"]["inspected"],0)
            self.assertEqual(b["head"]["inspected"],b["head"]["updates"]+b["n"])
            self.assertEqual((a["ok"],a["calls"],a["premature"]),(22,176,154))
            self.assertEqual((b["ok"],b["calls"],b["continued"]),(176,330,154))
            total+=a["calls"]+b["calls"]+p["training"]["labels"]
            decisions+=a["n"]+b["n"]+p["training"]["learned"]+p["training"]["failed"]
        self.assertEqual(total,sum(record["mcp"]["received"]["method_calls"]))
        self.assertEqual(record["mcp"]["verified"],total+decisions)
