"""SDK handoffs, exact operands and known frozen totals."""
from fractions import Fraction as F
from pathlib import Path
import json
import unittest
try:
    import agents
except ModuleNotFoundError:
    agents = None
if agents is not None:
    import calc_sdk as sdk


@unittest.skipIf(agents is None,"needs the pinned SDK")
class Execution(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        sdk.init()

    async def test_rebind(self):
        plan = [["/",["x",0],["x",1]],["+",["r",0],["c",1]]]
        operands = [F(1),F(3)]
        v,log = await sdk.run_one(plan,operands)
        self.assertEqual(v,"4/3")
        self.assertEqual(log,[["/","1","3","1/3"],["+","1/3","1","4/3"]])
        self.assertEqual(sdk.verify_chain(plan,operands,log),v)
        with self.assertRaisesRegex(ValueError,"partial"):
            sdk.verify_chain(plan,operands,log[:-1])
        for i in range(4):
            bad = [row[:] for row in log]
            bad[-1][i] = "9"
            with self.assertRaises(ValueError):
                sdk.verify_chain(plan,operands,bad)

    async def test_first_invalid_stops(self):
        plan = [["/",["x",0],["x",1]],["+",["r",0],["c",1]]]
        slots = [F(-4),F(0)]
        value,log = await sdk.run_one(plan,slots)
        self.assertIsNone(value)
        self.assertEqual(log,[["/","-4","0","invalid"]])
        self.assertIsNone(sdk.verify_chain(plan,slots,log))
        with self.assertRaisesRegex(ValueError,"failure"):
            sdk.verify_chain(plan,slots,log+log)

    def test_fraction(self):
        for value in (1,"1.5","+1","01","2/4","-0","-3/0","1/-2",str(2**128)):
            with self.assertRaises(ValueError):
                sdk.fraction(value)


class Receipt(unittest.TestCase):
    def test_frozen(self):
        folder = Path(__file__).resolve().parent
        result,reference = (json.loads((folder/k).read_bytes()) for k in ("calc_sdk.json","calc_stream.json"))
        self.assertEqual(set(result["counts"]),{"local","shared","human","combined"})
        self.assertEqual((result["runners"],result["commands"]),(4857,18271))
        self.assertEqual(len(set(result["batch_receipts"])),8)
        self.assertEqual(sum(row[1]-row[2] for row in result["counts"].values()),2)
        for arm,row in result["counts"].items():
            self.assertEqual(row,reference["total"][arm][:5])
        self.assertFalse(result["production"] or result["provider_calls"])
