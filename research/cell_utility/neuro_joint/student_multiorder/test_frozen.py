import json
from types import SimpleNamespace as Obj
import unittest

from . import freeze as f, scenario as q, search as s


class ClosedLoop(unittest.TestCase):
    def test_visible_metadata_only(self):
        form = s.l.Form("visible", 0, False, ())
        roster = ("A", "B", "C", "D")
        self.assertEqual(s.scope(q.Request(form, "order", "B"), roster), ("B",))
        self.assertEqual(s.scope(q.Request(form, "order", "Z"), roster), ())
        self.assertEqual(s.scope(q.Request(form, "name", "B"), roster), roster)
        self.assertEqual(q.attach(form, "B").slots, (("request.reference", "B"),))
        with self.assertRaises(ArithmeticError):
            q.attach(q.attach(form, "A"), "B")

    def test_no_unauthorized_or_duplicate(self):
        client = s.Client("id", ("A", "B"), ("A",), q.Request(s.l.Form("",0,False,()), "order", "A"),
                          None, {})
        for batch in (("B",), ("A", "A")):
            with self.assertRaises(ArithmeticError):
                client.read(batch)
        client.used.add("A")
        with self.assertRaises(ArithmeticError):
            client.read(("A",))

    def test_match(self):
        item = Obj(item_id="item", name="Book")
        order = Obj(order_id="A", items=[item])
        form = s.l.Form("", 0, False, ())
        self.assertTrue(s.match(q.Request(form, "variant", "item"), order))
        self.assertFalse(s.match(q.Request(form, "variant", "Book"), order))
        self.assertTrue(s.match(q.Request(form, "name", "Book"), order))
        self.assertFalse(s.match(q.Request(form, "order", "B"), order))

    def test_stop_and_rescue(self):
        obs = s.r.batch.Observation(("B", "A"), frozenset(), (), "known")
        models = ({"7": {"primary": {"1001": "none"}}}, {})
        self.assertEqual(s.choose("pooled_guard", obs, ("B", "A"), models, None), (("B",),True,0))
        self.assertEqual(s.choose("pooled_raw", obs, ("B", "A"), models, None), ((),False,0))
        self.assertEqual(s.choose("all", obs, ("B", "A"), models, None), (("B","A"),False,0))
        self.assertEqual(s.choose("serial", obs, ("A",), models, None), (("A",),False,0))

    def test_integrity(self):
        lock = json.loads((f.HERE/"lock.json").read_bytes())
        for k, v in f.stamp().items():
            self.assertEqual(lock[k], v)
        self.assertTrue(lock["development"]["gate"]["checks"]["scope"])
        self.assertTrue(lock["development"]["gate"]["checks"]["consent"])
