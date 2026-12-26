import json
from pathlib import Path
import unittest

HERE=Path(__file__).resolve().parent


class Receipt(unittest.TestCase):
    def test_reconciliation(self):
        x=json.loads((HERE/"changes1739.json").read_bytes())
        for key,expected in [("hepta",(10,1082,808,12362583,407,1)),
                              ("chain",(4,212,203,1667374,112,0))]:
            docs=x[key]
            counts=tuple(sum(r.get(name,0) for r in docs.values())
                         for name in ("paths","read","bytes","json","invalid_json"))
            self.assertEqual((len(docs),*counts),expected)
        self.assertEqual(x["invalid"]["line"],234)
        self.assertEqual(x["service"]["files"],473304)
        self.assertEqual(x["drift"]["repriced"],44)
        self.assertEqual(x["retention"]["second"],dict(correct=2300,literal=2304))
        self.assertEqual(x["propagate"]["PerStep/propagate"]["changed"],3944)
        self.assertEqual(x["propagate"]["PerStep/propagate"]["flips"],0)

    def test_prices(self):
        x=json.loads((HERE/"changes1739.json").read_bytes())["prices"]
        rows=x["common"]["steps"]
        self.assertEqual([a["exclude"] for a in rows],[True]*6+[False])
        self.assertEqual([a["floor"] for a in rows[5]["axes"]],[3643,307739])
        self.assertEqual(x["charge"],[332,100,1])
        self.assertEqual(x["comparison"],[-143,-61164,-388164,-7069])
        self.assertEqual(rows[6]["witness"]["removed"],[22,50,63,96,101,110])
